"""Local reference HTTP endpoint for the website change model."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nvip_imagery.change_prediction import ChangePredictor, DEFAULT_RELEASE
from nvip_imagery.change_upload import ChangeUploadError, ROUTE, prepare_comparison, read_parts, read_upload


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, value):
        data = json.dumps(value, allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != ROUTE:
            return self.send_json(404, {"error": "Unknown endpoint"})
        try:
            details = {}
            images, geometry = prepare_comparison(read_upload(self.headers, self.rfile, details))
            result = self.server.predictor.predict(**images)
            result["input_geometry"] = geometry
            result["input_formats"] = details
        except ChangeUploadError as exc:
            return self.send_json(exc.status, {"error": str(exc)})
        except (ValueError, OSError, Image.DecompressionBombError) as exc:
            return self.send_json(400, {"error":str(exc)})
        self.send_json(200, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=DEFAULT_RELEASE)
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    import torch
    torch.set_num_threads(4)
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.predictor = ChangePredictor(args.release)
        print(f"Change prediction endpoint: http://127.0.0.1:{server.server_port}{ROUTE}", flush=True)
        server.serve_forever()
