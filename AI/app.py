"""Same-origin HTTP API and demo, runnable locally or on Azure App Service."""
import base64
import binascii
import hashlib
from itertools import islice
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from mimetypes import guess_type
import os
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError
from AI.inference import Classifier, ROOT, research_priority
from AI.transit import numeric_features, visual_features
from src.nvip_imagery.change_prediction import ChangeModelCatalog
from src.nvip_imagery.change_upload import ChangeUploadError, ROUTE, prepare_comparison, read_upload

STATIC = Path(__file__).resolve().parent / "static"
FRONTEND = STATIC.parents[1] / "frontend" / "dist"
DEPLOYMENT_MARKER = STATIC.parent / "deployment-commit.txt"
DEPLOYMENT_COMMIT = DEPLOYMENT_MARKER.read_text(encoding="ascii").strip() if DEPLOYMENT_MARKER.is_file() else None
MANIFEST = json.loads((ROOT/"manifest.json").read_text(encoding="utf-8"))
if hashlib.sha256((ROOT/"priority_policy.json").read_bytes()).hexdigest()!=MANIFEST["priority_policy_sha256"]:
    raise ValueError("Invalid priority policy checksum.")
MODELS = {name:Classifier(name) for name in ("tabular","visual")}
catalog_bytes=(ROOT/"priority_catalog.json").read_bytes()
if hashlib.sha256(catalog_bytes).hexdigest()!=MANIFEST["priority_catalog"]["sha256"]:
    raise ValueError("Invalid priority catalog checksum.")
CATALOG = json.loads(catalog_bytes)
CATALOG.sort(key=lambda r:(r["priority"]!="high priority",-r["score"],r["id"]))
CHANGE_SLOT = BoundedSemaphore(1)


def load_satellite_model():
    return ChangeModelCatalog()


def satellite_preview(image):
    preview = ImageOps.contain(image, (768, 768), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    preview.save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body, kind="application/json"):
        if kind=="application/json":
            body=json.dumps(body,allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url=urlsplit(self.path)
        static={"/":("index.html","text/html; charset=utf-8"),
                "/style.css":("style.css","text/css"),
                "/app.js":("app.js","application/javascript"),
                "/satellite-change":("satellite.html","text/html; charset=utf-8"),
                "/satellite.css":("satellite.css","text/css"),
                "/satellite.js":("satellite.js","application/javascript"),
                "/examples/satellite-2018.jpg":("examples/satellite-2018.jpg","image/jpeg"),
                "/examples/satellite-2019.jpg":("examples/satellite-2019.jpg","image/jpeg"),
                "/examples/planet.png":("examples/planet.png","image/png"),
                "/examples/not_planet.png":("examples/not_planet.png","image/png"),
                "/examples/negative_correct.png":("examples/negative_correct.png","image/png")}
        frontend_index = FRONTEND / "index.html"
        has_frontend = frontend_index.is_file()
        if url.path in static and (url.path != "/" or not has_frontend):
            rel,mime=static[url.path]
            return self.respond(200,(STATIC/rel).read_bytes(),mime)
        if url.path=="/api/health":
            return self.respond(200,{"status":"ok","version":MANIFEST["version"],"models":list(MODELS),
                                     "deployment_commit":DEPLOYMENT_COMMIT,
                                     "satellite_change":self.server.change_predictor is not None,
                                     "satellite_models":self.server.satellite_models,
                                     "satellite_default_model":self.server.satellite_default_model,
                                     "satellite_upload_policy":"raster-resize-v1"})
        if url.path=="/api/metrics":
            return self.respond(200,MANIFEST)
        if url.path=="/api/catalog":
            q=parse_qs(url.query)
            search=q.get("q",[""])[0].strip().casefold()[:100]
            mission=q.get("mission",[""])[0]
            priority=q.get("priority",[""])[0]
            rows=(r for r in CATALOG if (not search or search in r["id"].casefold()) and
                  (not mission or r["mission"]==mission) and (not priority or r["priority"]==priority))
            return self.respond(200,{"results":list(islice(rows,40))})
        if has_frontend and (url.path == "/favicon.svg" or url.path.startswith(("/assets/", "/imagery/"))):
            relative_path = url.path.lstrip("/")
            asset = (FRONTEND / relative_path).resolve()
            if asset.is_relative_to(FRONTEND.resolve()) and asset.is_file():
                media_type = guess_type(asset.name)[0] or "application/octet-stream"
                return self.respond(200, asset.read_bytes(), media_type)
        elif (has_frontend and url.path != "/api" and not url.path.startswith("/api/")
              and "." not in url.path.rstrip("/").rsplit("/", 1)[-1]):
            return self.respond(200, frontend_index.read_bytes(), "text/html; charset=utf-8")
        self.respond(404,{"error":"Unknown endpoint."})

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path == ROUTE:
            query = parse_qs(url.query, keep_blank_values=True)
            requested = query.get("model", [self.server.satellite_default_model])
            if len(requested) != 1:
                return self.respond(400, {"error": "Choose one satellite model."})
            return self.predict_satellite_change(requested[0], previews=query.get("previews") == ["1"])
        if self.path not in ("/api/classify/tabular","/api/classify/image","/api/priority"):
            return self.respond(404,{"error":"Unknown endpoint."})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=1_500_000:
                return self.respond(413,{"error":"Request size must be between 1 byte and 1.5 MB."})
            if self.headers.get_content_type()!="application/json":
                return self.respond(415,{"error":"Use application/json."})
            payload=json.loads(self.rfile.read(size))
            if not isinstance(payload,dict):
                raise ValueError("Expected a JSON object.")
            if self.path=="/api/classify/tabular":
                vector=numeric_features(payload["mission"],payload["period_days"],payload["duration_hr"],payload["depth_ppm"])
                result=MODELS["tabular"].predict(vector)
            elif self.path=="/api/classify/image":
                blob=base64.b64decode(payload["image"],validate=True)
                with Image.open(BytesIO(blob)) as im:
                    if im.format!="PNG":
                        raise ValueError("Upload a standardized PNG plot.")
                    result=MODELS["visual"].predict(visual_features(im))
            else:
                result=research_priority(payload["mission"],payload.get("planet_radius"),
                     payload.get("insolation"),payload.get("depth_ppm"),payload.get("magnitude"))
            self.respond(200,result)
        except (KeyError, TypeError, ValueError, OverflowError, binascii.Error, UnidentifiedImageError,
                OSError, Image.DecompressionBombError) as error:
            self.respond(400,{"error":"Invalid input: "+str(error)[:220]})

    def predict_satellite_change(self, model_id, previews=False):
        predictor = self.server.change_predictor
        if predictor is None:
            return self.respond(503, {"error": "Satellite comparison is unavailable."})
        if model_id not in self.server.satellite_ids:
            return self.respond(400, {"error": "Unknown satellite model."})
        if not CHANGE_SLOT.acquire(blocking=False):
            return self.respond(429, {"error": "One comparison is already running. Try again shortly."})
        prior_timeout = self.connection.gettimeout()
        try:
            self.connection.settimeout(30)
            details = {}
            images, geometry = prepare_comparison(read_upload(self.headers, self.rfile, details))
            if isinstance(predictor, ChangeModelCatalog):
                try:
                    predictor = predictor.select(model_id)
                except (OSError, ValueError, RuntimeError) as error:
                    self.log_error("Satellite release unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error": "The selected satellite model is unavailable."})
            result = predictor.predict(**images)
            result["input_geometry"] = geometry
            result["input_formats"] = details
            if previews:
                result["previews"] = {role: satellite_preview(images[role]) for role in ("before", "after")}
        except ChangeUploadError as error:
            return self.respond(error.status, {"error": str(error)})
        except TimeoutError:
            return self.respond(408, {"error": "The upload timed out. Try a smaller image pair."})
        except (ValueError, OSError, Image.DecompressionBombError) as error:
            return self.respond(400, {"error": str(error)[:220]})
        except Exception as error:
            self.log_error("Satellite inference failed: %s", type(error).__name__)
            return self.respond(500, {"error": "Satellite inference failed."})
        else:
            return self.respond(200, result)
        finally:
            CHANGE_SLOT.release()
            self.connection.settimeout(prior_timeout)


class DemoServer(ThreadingHTTPServer):
    def __init__(self, address, change_predictor=None):
        self.change_predictor = change_predictor
        self.satellite_models = []
        self.satellite_default_model = None
        if isinstance(change_predictor, ChangeModelCatalog):
            self.satellite_models = change_predictor.options
            self.satellite_default_model = change_predictor.default
        elif change_predictor is not None:
            self.satellite_default_model = change_predictor.manifest["model_id"]
            self.satellite_models = [{"id": self.satellite_default_model, "label": self.satellite_default_model}]
        self.satellite_ids = {model["id"] for model in self.satellite_models}
        super().__init__(address, Handler)


if __name__=="__main__":
    port=int(os.environ.get("PORT","8000"))
    predictor = load_satellite_model() if os.environ.get("NVIP_ENABLE_SATELLITE_CHANGE") == "1" else None
    with DemoServer(("0.0.0.0", port), predictor) as server:
        print(f"NVIP demo listening on port {port}",flush=True)
        server.serve_forever()
