from io import BytesIO
from email.message import Message
import json
from unittest import TestCase, mock

from AI.workspace_messages import handle_messages


class WorkspaceRequestTests(TestCase):
    workspace = "564a125e-d10e-44df-a55b-7d9513aaa9f1"

    def request(self, method, body=None, auth=None, query=""):
        request = mock.Mock(command=method, headers=Message())
        if auth:
            request.headers["Authorization"] = auth
        data = json.dumps(body).encode("utf-8")
        request.headers["Content-Length"] = str(len(data))
        request.headers["Content-Type"] = "application/json"
        request.rfile = BytesIO(data)
        handle_messages(request, self.workspace, query)
        return request.respond.call_args.args

    def test_preview_has_no_access(self):
        for method in ("GET", "POST"):
            self.assertEqual(self.request(method)[0], 401)

    def test_client_cannot_supply_an_author_or_invalid_cursor(self):
        body = {"client_id": self.workspace, "author_id": "alice", "body": "note"}
        self.assertEqual(self.request("POST", body, "Bearer sample")[0], 400)
        for query in ("after=-1", "after=99999999999999999999", "after=1&after=2"):
            self.assertEqual(self.request("GET", auth="Bearer sample", query=query)[0], 400)

    def test_payload_size_matches_sql_unicode_storage(self):
        body = {"client_id": self.workspace, "body": "🌙" * 1001}
        self.assertEqual(self.request("POST", body, "Bearer sample")[0], 400)
