"""Exercise model selection in the built React app, with a local server and an isolated Edge profile."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from threading import Thread
import time
import unittest
from urllib.request import urlopen

from AI.app import DemoServer, FRONTEND, Handler, load_satellite_model
from test_headless_e2e import EDGE_PATH, SimpleCDPClient


def wait_for(check, timeout=25):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = check()
        if result:
            return result
        time.sleep(0.1)
    raise TimeoutError("Browser state did not arrive")


@unittest.skipUnless(Path(EDGE_PATH).exists() and (FRONTEND / "index.html").is_file()
                     and importlib.util.find_spec("onnxruntime"), "Requires Edge, the built frontend and ONNX Runtime")
class SatelliteSelectorBrowserTests(unittest.TestCase):
    def test_catalog_choices_use_distinct_models_without_losing_the_input_pair(self):
        catalog = load_satellite_model()
        with DemoServer(("127.0.0.1", 0), catalog) as server, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            class TestSessionHandler(Handler):
                def do_GET(self):
                    if self.path == "/api/web/auth/me":
                        return self.respond(200, {"user": {"name": "Integration test", "role": "researcher"}})
                    return super().do_GET()

            server.RequestHandlerClass = TestSessionHandler
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_port}"
            page = base + "/earth/change-detection?pair=dynamic-earthnet-april-2018-2019"
            browser = subprocess.Popen([EDGE_PATH, "--headless=new", "--disable-gpu", "--disable-extensions",
                "--no-first-run", "--no-default-browser-check", "--remote-debugging-port=0",
                f"--user-data-dir={profile}", page], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                def tab():
                    try:
                        port = (Path(profile) / "DevToolsActivePort").read_text().splitlines()[0]
                        with urlopen(f"http://127.0.0.1:{port}/json", timeout=2) as response:
                            return next((item for item in json.load(response) if item["type"] == "page"), None)
                    except (FileNotFoundError, IndexError, OSError):
                        return None
                client = SimpleCDPClient(wait_for(tab)["webSocketDebuggerUrl"])
                try:
                    selector = "document.querySelector('form.earth-panel select')"
                    wait_for(lambda: client.eval_js(f"{selector}?.options.length === {len(catalog.options)}"))
                    ids = client.eval_js(f"Array.from({selector}.options, o => o.value)")
                    self.assertEqual(ids, [o["id"] for o in catalog.options])
                    self.assertEqual(client.eval_js(f"{selector}.value"), catalog.default)
                    for model_id in ids:
                        client.eval_js(f"var s={selector}; s.value={json.dumps(model_id)}; s.dispatchEvent(new Event('change',{{bubbles:true}}))")
                        wait_for(lambda: client.eval_js("!document.querySelector('#earth-result-title')"))
                        client.eval_js("document.querySelector('form.earth-panel button[type=submit]').click()")
                        wait_for(lambda: client.eval_js("!!document.querySelector('#earth-result-title')"))
                        shown = client.eval_js("document.getElementById('earth-result-title').closest('section').querySelector('.earth-code').textContent")
                        self.assertEqual(shown, model_id)
                        self.assertTrue(client.eval_js("!!document.querySelector('img[alt^=\"Yellow marks visible differences\"]')"))
                        client.eval_js("Array.from(document.querySelectorAll('.earth-view button')).find(b => b.textContent.includes('land-cover')).click()")
                        wait_for(lambda: client.eval_js("!!document.querySelector('img[alt^=\"Experimental vegetation\"]')"))
                finally:
                    client.close()
            finally:
                browser.terminate()
                browser.wait(timeout=10)
                server.shutdown()
                thread.join(timeout=3)
