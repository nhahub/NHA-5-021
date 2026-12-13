from base64 import b64encode
from contextlib import contextmanager
import json
import sys
from threading import Thread
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from AI.app import DemoServer, STATIC
from AI.web_accounts import COOKIE, digest, run_action
from AI.workspace_messages import handle_messages

EXPLORER = "E" * 43
RESEARCHER = "R" * 43


@contextmanager
def application():
    with DemoServer(("127.0.0.1", 0)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


class RoleAccessTests(TestCase):
    def test_scientific_http_routes_authenticate_cookie_and_bearer(self):
        cursor = MagicMock()
        cursor.execute.return_value = cursor
        cursor.fetchone.side_effect = lambda: {
            digest(EXPLORER): SimpleNamespace(role="explorer"),
            digest(RESEARCHER): SimpleNamespace(role="researcher"),
        }.get(cursor.execute.call_args.args[1])
        connection = MagicMock()
        connection.cursor.return_value = cursor

        with patch.dict("os.environ", {"NVIP_SQL_SERVER": "test.database.windows.net"}), \
             patch("AI.request_access.connect", return_value=connection), \
             patch("AI.request_access.get_user_for_token", side_effect=lambda token:
                   {"role": {"old-explorer": "explorer", "old-researcher": "Researcher"}.get(token)}), \
             patch("AI.app.serve_discovery", side_effect=lambda handler, *_: handler.respond(200, {"results": []})), \
             patch("AI.app.serve_science", side_effect=lambda handler, *_: handler.respond(200, {"results": []})), \
             application() as origin:
            def request(path, headers=None, data=None):
                request_headers = {"Content-Type": "application/json", **(headers or {})}
                req = Request(origin + path, headers=request_headers, data=json.dumps(data).encode() if data is not None else None)
                try:
                    response = urlopen(req, timeout=8)
                except HTTPError as error:
                    response = error
                with response:
                    return response.status, json.load(response)

            explorer = {"Cookie": f"{COOKIE}={EXPLORER}", "X-Role": "researcher"}
            researcher = {"Cookie": f"{COOKIE}={RESEARCHER}"}
            image = b64encode((STATIC / "examples" / "planet.png").read_bytes()).decode("ascii")
            restricted = [
                ("/api/classify/image", {"image": image}, "image-classification"),
                ("/api/priority", {"mission": "Kepler", "planet_radius": 1}, "research-prioritization"),
                ("/api/research/papers?q=transit", None, "researcher-literature"),
                ("/api/science/signals?mission=TESS", None, "light-curves"),
            ]
            for path in ("/api/research/ask", "/api/research/conversations"):
                self.assertEqual(request(path, data={"question":"What is a transit?"})[0], 401)
                self.assertEqual(request(path, explorer, {"question":"What is a transit?"})[0], 403)
            for path, data, permission in restricted:
                with self.subTest(path=path):
                    self.assertEqual(request(path, {"X-Role": "researcher"}, data)[0], 401)
                    self.assertEqual(request(path, {"Cookie": f"{COOKIE}={'X' * 43}"}, data)[0], 401)
                    self.assertEqual(request(path, explorer, data), (
                        403, {"error": "This feature requires a Researcher account.", "required_permission": permission},
                    ))
                    self.assertEqual(request(path, {"Authorization": "Bearer old-explorer"}, data)[0], 403)
                    self.assertEqual(request(path, {"Authorization": "invalid", **researcher}, data)[0], 401)
                    self.assertEqual(request(path, researcher, data)[0], 200)
            self.assertEqual(request("/api/research/papers?q=transit", {"Authorization": "Bearer old-researcher"})[0], 200)
            self.assertEqual(request("/api/research/knowledge?q=transit", explorer)[0], 200)
            self.assertEqual(request("/api/classify/tabular", explorer, {
                "mission": "Kepler", "period_days": 9.488, "duration_hr": 2.9575, "depth_ppm": 615.8,
            })[0], 200)

    def test_workspace_role_check_precedes_room_action(self):
        cursor = Mock()
        cursor.execute.return_value = cursor
        for role, expected in [(None, 401), ("explorer", 403), ("invalid", 401)]:
            cursor.reset_mock()
            cursor.fetchone.return_value = SimpleNamespace(role=role) if role else None
            status, _, _ = run_action(cursor, "/api/workspaces", "POST", {"title": "Example", "role": "researcher"}, "token")
            self.assertEqual(status, expected)
            cursor.execute.assert_called_once_with("EXEC auth.WebSession ?", "token")

    def test_messages_still_require_workspace_membership(self):
        headers = {"Cookie": f"{COOKIE}={RESEARCHER}"}
        handler = Mock(command="GET", headers=headers)
        db = MagicMock()
        cursor = db.cursor.return_value
        current = Mock()
        class SqlError(Exception):
            pass

        with patch.dict("os.environ", {"NVIP_SQL_SERVER": "test.database.windows.net"}), \
             patch("AI.workspace_messages.connect", return_value=db), \
             patch.dict(sys.modules, {"pyodbc": SimpleNamespace(Error=SqlError)}):
            current.fetchone.return_value = SimpleNamespace(role="explorer")
            cursor.execute.return_value = current
            workspace = "11111111-1111-1111-1111-111111111111"
            handle_messages(handler, workspace, "")
            self.assertEqual(handler.respond.call_args.args[1]["required_permission"], "research-workspaces")
            cursor.execute.reset_mock()
            current.fetchone.return_value = SimpleNamespace(role="researcher")
            cursor.execute.side_effect = [current, SqlError("Workspace access denied (51001)")]
            handle_messages(handler, workspace, "")
            self.assertEqual(handler.respond.call_args.args, (403, {"error": "Workspace access denied."}))
            self.assertIn("auth.WebSession", cursor.execute.call_args_list[0].args[0])
            self.assertIn("research.ReadMessages", cursor.execute.call_args_list[1].args[0])
            cursor.execute.side_effect = [current, []]
            handle_messages(handler, workspace, "")
            self.assertEqual(handler.respond.call_args.args, (200, {"messages": []}))
