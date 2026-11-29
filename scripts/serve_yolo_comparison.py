"""Local browser interface for uploading two aligned RGB images to the paired YOLO model."""
import argparse
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import tempfile
from types import SimpleNamespace

from PIL import Image, UnidentifiedImageError

from compare_yolo_pair import compare, load_pair_model

FORM = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compare two satellite images</title><style>*{box-sizing:border-box}body{background:#f3f3ed;color:#12251f;font:17px/1.5 system-ui}
main{max-width:46rem;margin:6vh auto;padding:1.6rem}h1{font-size:clamp(2rem,5vw,3rem);line-height:1.1}
label{display:block;margin:1.5em 0;font-weight:600}input{display:block;margin:.4em 0}button{font:inherit;background:#154a37;color:white;border:0;border-radius:.3em;padding:.6em 1em}
small{display:block;margin:.8em 0}</style><main><h1>Compare two satellite images</h1>
<p>Select an earlier and later RGB image of the same area. The images must align and have the same dimensions.</p>
<form method="post" action="/compare" enctype="multipart/form-data">
<label>Earlier image<input name="before" type="file" required accept="image/png,image/jpeg"></label>
<label>Later image<input name="after" type="file" required accept="image/png,image/jpeg"></label>
<small>PNG or JPEG · up to 16 MiB combined · up to 4096 × 4096 pixels per image</small>
<button>Show predicted changes</button></form></main></html>"""


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content, mime="text/html; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        if self.path == "/":
            form = FORM
            if self.server.example:
                form = form.replace("</form>", '</form><p><a href="/example">Open a benchmark comparison</a></p>')
            self.reply(200, form.encode())
        elif self.path == "/example" and self.server.example:
            self.reply(200, self.server.example.read_bytes())
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/compare":
            return self.send_error(404)
        allowed = {f"{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")}
        if self.headers.get("Host") not in allowed or self.headers.get("Origin") not in (
                None, *(f"http://{host}" for host in allowed)):
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 16*1024*1024:
                return self.send_error(413)
            ctype = self.headers.get("Content-Type", "")
            if not ctype.startswith("multipart/form-data;"):
                return self.send_error(415)
            message = BytesParser(policy=policy.default).parsebytes(
                ("Content-Type: "+ctype+"\r\n\r\n").encode("ascii")+self.rfile.read(length))
            with tempfile.TemporaryDirectory(prefix="nvip-yolo-") as temp:
                folder = Path(temp)
                images = {}
                for part in message.iter_parts():
                    name = part.get_param("name", header="Content-Disposition")
                    if name not in ("before", "after") or name in images:
                        raise ValueError("Expected one earlier and one later image")
                    path = folder / name
                    path.write_bytes(part.get_payload(decode=True))
                    with Image.open(path) as im:
                        if im.format not in ("PNG", "JPEG") or im.mode != "RGB" or max(im.size) > 4096:
                            raise ValueError("Choose RGB PNG or JPEG images up to 4096 pixels per side")
                        im.verify()
                    images[name] = path
                if set(images) != {"before", "after"}:
                    raise ValueError("Select both image files")
                args = SimpleNamespace(**images, out=folder/"report", checkpoint=self.server.checkpoint, pair=None)
                compare(args, self.server.loaded_model)
                result = (args.out/"comparison.html").read_bytes()
            self.reply(200, result)
        except (ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError) as err:
            self.reply(400, str(err).encode("utf-8"), "text/plain; charset=utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--example", type=Path, help="Generated comparison.html to display alongside the upload form")
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.checkpoint = args.checkpoint
        server.example = args.example.resolve(strict=True) if args.example else None
        server.loaded_model = load_pair_model(args.checkpoint)
        print(f"YOLO comparison ready at http://127.0.0.1:{args.port}/", flush=True)
        server.serve_forever()
