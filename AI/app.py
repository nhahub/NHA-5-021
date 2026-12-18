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
import re
from socket import SHUT_WR
from threading import BoundedSemaphore, Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageOps, UnidentifiedImageError
from AI.auth import (
    DuplicateEmailError,
    get_user_for_token,
    get_user_preferences,
    login_user,
    logout_user,
    register_user,
    update_user_preferences,
)
from AI.inference import Classifier, ROOT, research_priority
from AI.rag.assistant import ROUTE as RESEARCH_ROUTE, get_assistant, validate_question
from AI.rag.discovery import CONVERSATION, KNOWLEDGE, PAPERS, conversation_query, serve_discovery
from AI.speech import SPEECH_ROUTE, SPEECH_SLOT, SpeechUnavailable, synthesize_local_speech, validate_speech_style
from AI.studentchatbot import (
    get_student_chatbot,
    validate_chat_payload,
    validate_simulation_payload,
)
from AI.sql_catalog import CatalogUnavailable, search_sql_catalog
from AI.site_mode import quota_pause, test_site
from AI.science_api import pagination, parameters, serve_science
from AI.workspace_messages import MESSAGE_ROUTE, handle_messages
from AI.web_accounts import ACCOUNT_PATHS, RequestError, handle_account
from AI.permissions import SCIENTIFIC_PERMISSIONS, researcher_denial
from AI.pilot_identity import edge_role
from AI.request_access import scientific_denial, verified_role
from AI import guide, security, account_security
from AI.rag import feed, paper_snapshot
from AI.transit import numeric_features, screen_plot
from src.nvip_imagery.change_prediction import ChangeModelCatalog
from src.nvip_imagery.change_upload import (
    ChangeUploadError, MAX_BYTES, ROUTE, check_upload_type, prepare_comparison, read_upload, upload_length,
)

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
RESEARCH_SLOT = BoundedSemaphore(1)
STUDENT_OVERVIEW_ROUTE = "/api/student/overview"
STUDENT_CHAT_ROUTE = "/api/student/chat"
STUDENT_SIMULATE_ROUTE = "/api/student/simulate"
REJECTED_UPLOAD_TIMEOUT = 5
REJECTED_FRAMING_LINGER = 1
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_FAILURES = 5
LOGIN_FAILURES = {}
LOGIN_FAILURES_LOCK = Lock()


def _recent_login_failures(client_ip, now):
    failures = LOGIN_FAILURES.get(client_ip, [])
    failures = [
        timestamp
        for timestamp in failures
        if now - timestamp < LOGIN_WINDOW_SECONDS
    ]
    if failures:
        LOGIN_FAILURES[client_ip] = failures
    else:
        LOGIN_FAILURES.pop(client_ip, None)
    return failures


def login_is_limited(client_ip):
    with LOGIN_FAILURES_LOCK:
        return len(_recent_login_failures(client_ip, monotonic())) >= LOGIN_MAX_FAILURES


def record_login_failure(client_ip):
    with LOGIN_FAILURES_LOCK:
        now = monotonic()
        failures = _recent_login_failures(client_ip, now)
        failures.append(now)
        LOGIN_FAILURES[client_ip] = failures
        if len(LOGIN_FAILURES) > 8192:
            LOGIN_FAILURES.pop(next(iter(LOGIN_FAILURES)))


def clear_login_failures(client_ip):
    with LOGIN_FAILURES_LOCK:
        LOGIN_FAILURES.pop(client_ip, None)


def load_satellite_model():
    return ChangeModelCatalog()


def satellite_preview(image):
    preview = ImageOps.contain(image, (768, 768), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    preview.save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


# Only public, informational pages belong in the search index.
SEARCH_ORIGIN = "https://ai-in-space.azurewebsites.net"
PUBLIC_PAGES = ("/", "/methodology")


_fallback_traffic = security.Traffic()


class Handler(BaseHTTPRequestHandler):
    server_version = "NVIP"
    sys_version = ""

    def end_headers(self):
        for name, value in security.browser_headers(getattr(self, "_html", None)).items():
            self.send_header(name, value)
        super().end_headers()

    def parse_request(self):
        self._html = None
        if not super().parse_request():
            return False
        try:
            path = urlsplit(self.path).path
        except ValueError:
            self.send_error(400)
            return False
        if self.command in ("POST", "PATCH") and (
                len(self.headers.get_all("Content-Length", [])) > 1
                or self.headers.get("Transfer-Encoding") is not None
        ) and path != ROUTE:
            self.respond(400, {"error": "Expected a single request length."})
            return False
        if not path.startswith("/api/"):
            return True
        if self.command in ("POST", "PATCH") and security.foreign_write(self.headers, self.headers.get("Host", "")):
            self.respond(403, {"error": "Submit through the website."})
            return False
        if quota_pause() and path.startswith(("/api/web/auth/", "/api/auth/", "/api/user/",
                                              "/api/workspaces", "/api/science/")):
            if path == "/api/web/auth/me" and self.command == "GET":
                self.respond(200, {"user": None})
            else:
                self.respond(503, {"error": "Account database paused until January 1, 2027.",
                                   "code": "database_paused"})
            return False
        group = security.budget(path, self.command)
        if not getattr(self.server, "traffic", _fallback_traffic).allow(security.peer(self), group):
            self.respond(429, {"error": "Too many requests. Please try again later."},
                         headers={"Retry-After": str(max(1, -(-60 // group[1])))})
            return False
        return True

    def respond(self, code, body, kind="application/json", *, cookie=None, headers=None, cache="no-store"):
        if kind=="application/json":
            body=json.dumps(body,allow_nan=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type",kind)
        self.send_header("Content-Length",str(len(body)))
        if code in (401, 403) and self.command in ("POST", "PATCH"):
            self.log_message("security_event=access_denied status=%s", code)
        self._html = body if kind.startswith("text/html") else None
        self.send_header("Cache-Control",cache)
        if headers:
            for name, value in headers.items():
                self.send_header(name, value)
        if cookie:
            self.send_header("Set-Cookie",cookie)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        # An early refusal can race a small POST/PATCH body on Windows. Finish
        # writing the response and drain only in-flight bytes for a bounded time.
        if (code >= 400 and self.command in ("POST", "PATCH") and self.close_connection
                and self.path.split("?", 1)[0] != ROUTE and self.headers.get("Content-Length")):
            try:
                self.connection.shutdown(SHUT_WR)
                self.discard_satellite_body(32768, 0.15)
            except (OSError, ChangeUploadError):
                pass

    def log_request(self, code="-", size="-"):
        # Query strings may contain research questions or account recovery information.
        try:
            path = urlsplit(self.path).path
        except ValueError:
            path = "/invalid"
        if path.startswith("/api/workspaces/"):
            path = "/api/workspaces/[private]"
        self.log_message("%s %s %s %s", self.command, path, code, size)

    def do_HEAD(self):
        # Some link preview clients check the page and image before fetching them.
        path = urlsplit(self.path).path
        if path in PUBLIC_PAGES or path == "/imagery/nvip-saturn.jpg":
            return self.do_GET()
        self.send_error(501)

    def do_GET(self):
        url=urlsplit(self.path)
        if permission := SCIENTIFIC_PERMISSIONS.get((self.command, url.path)):
            if denial := scientific_denial(self, permission):
                return self.respond(*denial)
        if url.path in ACCOUNT_PATHS:
            return handle_account(self, url.path)
        if url.path == "/api/auth/me":
            scheme, separator, token = self.headers.get("Authorization", "").partition(" ")
            if not separator or scheme.lower() != "bearer" or not token.strip():
                return self.respond(401, {"error": "Authentication required."})
            try:
                user = get_user_for_token(token.strip())
            except Exception as error:
                self.log_error("Session lookup failed: %s", type(error).__name__)
                return self.respond(503, {"error": "Authentication is temporarily unavailable."})
            if user is None:
                return self.respond(401, {"error": "Invalid or expired session."})
            return self.respond(200, {"user": user})
        if url.path == "/api/user/preferences":
            scheme, separator, token = self.headers.get("Authorization", "").partition(" ")
            if not separator or scheme.lower() != "bearer" or not token.strip():
                return self.respond(401, {"error": "Authentication required."})
            try:
                user = get_user_for_token(token.strip())
                if user is None:
                    return self.respond(401, {"error": "Invalid or expired session."})
                preferences = get_user_preferences(user["user_id"])
                return self.respond(200, {"preferences": preferences})
            except Exception as error:
                self.log_error("Preferences lookup failed: %s", type(error).__name__)
                return self.respond(503, {"error": "Preferences are temporarily unavailable."})
        if url.path.startswith("/api/science/"):
            return serve_science(self, url)
        if url.path == "/api/pilot/capabilities":
            return self.respond(200, {**account_security.capabilities(), "paper_feed": feed.enabled(),
                                      "accounts_paused": quota_pause(), "test_site": test_site()})
        if url.path == "/api/research/paper-sync":
            sync = feed.request("paper-sync")
            if not sync or not isinstance(sync.get("sources"), list):
                return self.respond(503, {"error": "Paper synchronization status unavailable."})
            return self.respond(200, {
                "expected_sources": sync.get("expected_sources", []),
                "sources": [{"source": s.get("source"), "last_success": s.get("last_success"),
                             "last_error": "unavailable" if s.get("last_error") else None}
                            for s in sync["sources"] if isinstance(s, dict)],
            })
        if url.path in (KNOWLEDGE, PAPERS):
            return serve_discovery(self, url, RESEARCH_SLOT)
        if url.path == STUDENT_OVERVIEW_ROUTE:
            try:
                return self.respond(200, get_student_chatbot().store.overview_payload())
            except FileNotFoundError as error:
                self.log_error("Student chatbot data unavailable: %s", str(error))
                return self.respond(503, {"error": "The student learning and simulation datasets are unavailable."})
            except Exception as error:
                self.log_error("Student overview failed: %s", type(error).__name__)
                return self.respond(503, {"error": "The student chatbot service is unavailable."})
        if match := MESSAGE_ROUTE.fullmatch(url.path):
            return handle_messages(self, match[1], url.query)
        frontend_index = FRONTEND / "index.html"
        has_frontend = frontend_index.is_file()
        if has_frontend and url.path == "/robots.txt":
            if test_site():
                return self.respond(200, b"User-agent: *\nDisallow: /\n", "text/plain; charset=utf-8")
            policy = f"User-agent: *\nDisallow: /api/\nSitemap: {SEARCH_ORIGIN}/sitemap.xml\n"
            return self.respond(200, policy.encode(), "text/plain; charset=utf-8")
        if has_frontend and url.path == "/sitemap.xml":
            urls = "".join(f"<url><loc>{SEARCH_ORIGIN}{path}</loc></url>" for path in PUBLIC_PAGES)
            sitemap = f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
            return self.respond(200, sitemap.encode(), "application/xml; charset=utf-8")
        if url.path == "/satellite-change":
            self.send_response(301)
            self.send_header("Location", "/earth/change-detection")
            self.end_headers()
            return
        if url.path in {"/examples/" + name for name in (
            "satellite-2018.jpg", "satellite-2019.jpg", "planet.png", "not_planet.png", "negative_correct.png"
        )}:
            mime = "image/png" if url.path.endswith(".png") else "image/jpeg"
            return self.respond(200, (STATIC / url.path[1:]).read_bytes(), mime)
        if url.path=="/api/health":
            return self.respond(200,{"status":"ok","version":MANIFEST["version"],"models":list(MODELS),
                                     "deployment_commit":DEPLOYMENT_COMMIT,
                                     "research_index": "local+feed-configured" if feed.enabled() else "local",
                                     "paper_snapshot": paper_snapshot.counts(),
                                     "satellite_change":self.server.change_predictor is not None,
                                     "satellite_models":self.server.satellite_models,
                                     "urban_vegetation": False,
                                     "satellite_default_model":self.server.satellite_default_model,
                                     "satellite_upload_policy":"raster-resize-v1"})
        if url.path=="/api/metrics":
            return self.respond(200,MANIFEST)
        if url.path in ("/api/catalog", "/api/catalog/snapshot"):
            q=parse_qs(url.query)
            search=q.get("q",[""])[0].strip().casefold()[:100]
            mission=q.get("mission",[""])[0]
            priority=q.get("priority",[""])[0]
            paged = any(k in parse_qs(url.query, keep_blank_values=True) for k in ("limit", "offset"))
            try:
                limit, offset = pagination(parameters(url.query, {"q","mission","priority","limit","offset"})) if paged else (40, 0)
            except ValueError:
                return self.respond(400, {"error": "Invalid catalog pagination."})
            server = os.environ.get("NVIP_SQL_SERVER")
            snapshot = url.path.endswith("/snapshot") or quota_pause()
            if server and not snapshot:
                try:
                    results = search_sql_catalog(
                        server, MANIFEST["priority_catalog"]["sha256"], search, mission, priority,
                        **({"limit": limit+1, "offset": offset} if paged else {})
                    )
                except CatalogUnavailable as error:
                    self.log_error("SQL catalog unavailable: %s", str(error))
                    return self.respond(503, {"error": "The catalog database is unavailable."})
            else:
                rows=(r for r in CATALOG if (not search or search in r["id"].casefold()) and
                      (not mission or r["mission"]==mission) and (not priority or r["priority"]==priority))
                results = list(islice(rows, offset, offset+limit+int(paged)))
            response = {"results": results[:limit]}
            if snapshot:
                response.update(source="release-snapshot", release_sha=MANIFEST["priority_catalog"]["sha256"])
            elif server:
                response["source"] = "azure-sql"
            if paged:
                response.update(limit=limit, offset=offset, next_offset=offset+limit if len(results)>limit else None)
            return self.respond(200,response)
        if has_frontend and (url.path in ("/favicon.svg", "/favicon.png") or url.path.startswith(
            ("/assets/", "/imagery/", "/audio/music/", "/audio/narration/", "/audio/effects/")
        )):
            relative_path = url.path.lstrip("/")
            asset = (FRONTEND / relative_path).resolve()
            if asset.is_relative_to(FRONTEND.resolve()) and asset.suffix != ".gz" and asset.is_file():
                audio_types = {".ogg": "audio/ogg", ".mp3": "audio/mpeg"}
                media_type = audio_types.get(asset.suffix.lower()) or guess_type(asset.name)[0]
                media_type = media_type or "application/octet-stream"
                cache = "no-store"
                headers = {}
                if url.path.startswith("/assets/") and re.fullmatch(r".+-[A-Za-z0-9_-]{8}\.[a-z0-9]+", asset.name):
                    cache = "public, max-age=31536000, immutable"
                    compressed = asset.with_name(asset.name + ".gz")
                    if asset.suffix in (".js", ".css") and compressed.is_file():
                        headers["Vary"] = "Accept-Encoding"
                        for entry in self.headers.get("Accept-Encoding", "").lower().split(","):
                            coding, _, quality = entry.strip().partition(";")
                            if coding.strip() == "gzip" and (not quality or re.fullmatch(r"\s*q\s*=\s*(?:1(?:\.0*)?|0?\.0*[1-9][0-9]*)\s*", quality)):
                                asset = compressed
                                headers["Content-Encoding"] = "gzip"
                                break
                return self.respond(200, asset.read_bytes(), media_type, headers=headers, cache=cache)
        elif (has_frontend and url.path != "/api" and not url.path.startswith("/api/")
              and "." not in url.path.rstrip("/").rsplit("/", 1)[-1]):
            headers = {} if url.path in PUBLIC_PAGES and not test_site() else {"X-Robots-Tag": "noindex"}
            html = frontend_index.read_bytes()
            # Only advertise canonical public URLs. Never copy query strings or private IDs.
            if url.path in PUBLIC_PAGES and not test_site():
                tag = f'<meta property="og:url" content="{SEARCH_ORIGIN}{url.path}" />'
                html = html.replace(b"</head>", tag.encode() + b"</head>", 1)
            if test_site() or quota_pause():
                mode = b"test" if test_site() else b"paused"
                html = html.replace(b"<html ", b'<html data-nvip-site="' + mode + b'" ', 1)
            return self.respond(200, html, "text/html; charset=utf-8", headers=headers)
        self.respond(404,{"error":"Unknown endpoint."})

    def do_PATCH(self):
        url = urlsplit(self.path)
        if url.path in ACCOUNT_PATHS:
            return handle_account(self, url.path)
        if url.path != "/api/user/preferences":
            return self.respond(404, {"error": "Unknown endpoint."})
        scheme, separator, token = self.headers.get("Authorization", "").partition(" ")
        if not separator or scheme.lower() != "bearer" or not token.strip():
            return self.respond(401, {"error": "Authentication required."})
        try:
            user = get_user_for_token(token.strip())
        except Exception as error:
            self.log_error("Session lookup failed: %s", type(error).__name__)
            return self.respond(503, {"error": "Authentication is temporarily unavailable."})
        if user is None:
            return self.respond(401, {"error": "Invalid or expired session."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 10_000:
                return self.respond(413, {"error": "Invalid request size."})
            if self.headers.get_content_type() != "application/json":
                return self.respond(415, {"error": "Use application/json."})
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise ValueError("Expected a JSON object.")
            preferences = update_user_preferences(user["user_id"], payload)
            return self.respond(200, {"preferences": preferences})
        except (ValueError, TypeError) as error:
            return self.respond(400, {"error": str(error)})
        except Exception as error:
            self.log_error("Preferences update failed: %s", type(error).__name__)
            return self.respond(503, {"error": "Preferences are temporarily unavailable."})

    def receive_paper_snapshot(self):
        self.close_connection = True
        if not paper_snapshot.configured():
            return self.respond(404, {"error": "Unknown endpoint."})
        if not paper_snapshot.authorized(self.headers.get("Authorization", "")):
            return self.respond(401, {"error": "Authentication required."})
        if self.headers.get_content_type() != "application/json":
            return self.respond(415, {"error": "Use application/json."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= paper_snapshot.MAX_BYTES:
                return self.respond(413, {"error": "Snapshot size is outside the accepted range."})
            self.connection.settimeout(15)
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Incomplete snapshot.")
            receipt = paper_snapshot.publish(raw)
        except FileExistsError:
            return self.respond(409, {"error": "An equal or newer snapshot is active."})
        except (ValueError, TypeError):
            return self.respond(400, {"error": "Invalid paper snapshot."})
        except OSError as error:
            self.log_error("Snapshot storage unavailable: %s", type(error).__name__)
            return self.respond(503, {"error": "Paper snapshot is temporarily unavailable."})
        return self.respond(200, receipt)

    def do_POST(self):
        url = urlsplit(self.path)
        if url.path == paper_snapshot.ROUTE and not url.query:
            return self.receive_paper_snapshot()
        if url.path in ACCOUNT_PATHS:
            return handle_account(self, url.path)
        if match := MESSAGE_ROUTE.fullmatch(url.path):
            return handle_messages(self, match[1], url.query)
        if url.path == ROUTE:
            return self.handle_satellite_upload(parse_qs(url.query, keep_blank_values=True))
        if self.path not in ("/api/classify/tabular", "/api/classify/image", "/api/priority", RESEARCH_ROUTE, CONVERSATION,
                             SPEECH_ROUTE, STUDENT_CHAT_ROUTE, STUDENT_SIMULATE_ROUTE, guide.ROUTE, guide.EVIDENCE_ROUTE,
                             "/api/auth/register", "/api/auth/login", "/api/auth/logout"):
            return self.respond(404,{"error":"Unknown endpoint."})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if self.path in (guide.ROUTE, guide.EVIDENCE_ROUTE) and size > 32768:
                return self.respond(413, {"error":"Assistant request exceeds 32 KiB."})
            if self.path == SPEECH_ROUTE and size > 8_192:
                return self.respond(413, {"error":"Speech request exceeds 8 KiB."})
            if self.path == RESEARCH_ROUTE and size > 32_768:
                return self.respond(413, {"error":"Research request exceeds 32 KiB."})
            if self.path in (CONVERSATION, STUDENT_CHAT_ROUTE, STUDENT_SIMULATE_ROUTE) and size > 65_536:
                return self.respond(413, {"error":"Conversation request exceeds 64 KiB."})
            if not 0<size<=1_500_000:
                return self.respond(413,{"error":"Request size must be between 1 byte and 1.5 MB."})
            if self.headers.get_content_type()!="application/json":
                return self.respond(415,{"error":"Use application/json."})
            raw = self.rfile.read(size)
            try:
                edge = edge_role(self.headers, self.command, url.path, raw)
            except PermissionError:
                return self.respond(403, {"error": "Staging identity verification failed."})
            if permission := SCIENTIFIC_PERMISSIONS.get((self.command, url.path)):
                denial = researcher_denial(edge, permission) if edge else scientific_denial(self, permission)
                if denial:
                    return self.respond(*denial)
            if url.path == guide.EVIDENCE_ROUTE and edge != "researcher":
                return self.respond(403, {"error": "A verified staging Researcher session is required."})
            payload=json.loads(raw)
            if not isinstance(payload,dict):
                raise ValueError("Expected a JSON object.")
            if url.path in (guide.ROUTE, guide.EVIDENCE_ROUTE):
                if self.headers.get("X-NVIP-Request") != "1" or self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site"):
                    return self.respond(403, {"error":"Submit through the website."})
                try:
                    role = edge or verified_role(self.headers)
                    role = role.casefold() if isinstance(role, str) else None
                except Exception as error:
                    self.log_error("Assistant authorization unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error":"Account verification is unavailable."})
                if role not in ("explorer", "student", "researcher"):
                    return self.respond(401, {"error":"Sign in to use the assistant."})
                if not RESEARCH_SLOT.acquire(blocking=False):
                    return self.respond(429, {"error":"Another question is running. Try again shortly."})
                try:
                    if url.path == guide.EVIDENCE_ROUTE:
                        return self.respond(200, {"citations": guide.evidence(payload)})
                    status, result = guide.answer(role, payload)
                    return self.respond(status, result)
                except (ValueError, TypeError) as error:
                    return self.respond(400, {"error":str(error)[:220]})
                except Exception as error:
                    self.log_error("Assistant tool unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error":"This assistant tool is temporarily unavailable."})
                finally:
                    RESEARCH_SLOT.release()
            if url.path == "/api/auth/register":
                try:
                    user = register_user(payload.get("full_name"), payload.get("email"), payload.get("password"))
                except RequestError as error:
                    return self.respond(error.status, {"error": str(error)})
                except DuplicateEmailError:
                    return self.respond(409, {"error": "Email already registered."})
                except ValueError as error:
                    return self.respond(400, {"error": str(error)})
                except Exception as error:
                    self.log_error("Registration failed: %s", type(error).__name__)
                    return self.respond(503, {"error": "Registration is temporarily unavailable."})
                return self.respond(201, {"user": user})
            if url.path == "/api/auth/login":
                client_ip = security.peer(self)
                if login_is_limited(client_ip):
                    return self.respond(429, {"error": "Too many login attempts. Try again later."})
                try:
                    result = login_user(payload.get("email"), payload.get("password"), payload.get("code"))
                except RequestError as error:
                    return self.respond(error.status, {"error": str(error)})
                except Exception as error:
                    self.log_error("Login failed: %s", type(error).__name__)
                    return self.respond(503, {"error": "Login is temporarily unavailable."})
                if result is None:
                    record_login_failure(client_ip)
                    return self.respond(401, {"error": "Username or password is incorrect"})
                clear_login_failures(client_ip)
                return self.respond(200, result)
            if url.path == "/api/auth/logout":
                scheme, separator, token = self.headers.get("Authorization", "").partition(" ")
                if not separator or scheme.lower() != "bearer" or not token.strip():
                    return self.respond(401, {"error": "Authentication required."})
                try:
                    logged_out = logout_user(token.strip())
                except Exception as error:
                    self.log_error("Logout failed: %s", type(error).__name__)
                    return self.respond(503, {"error": "Logout is temporarily unavailable."})
                if not logged_out:
                    return self.respond(401, {"error": "Invalid or expired session."})
                return self.respond(200, {"message": "Logged out."})
            if self.path == STUDENT_CHAT_ROUTE:
                validate_chat_payload(payload)
                try:
                    chatbot = get_student_chatbot()
                except FileNotFoundError as error:
                    self.log_error("Student chatbot data unavailable: %s", str(error))
                    return self.respond(503, {"error": "The student learning and simulation datasets are unavailable."})
                except Exception as error:
                    self.log_error("Student chatbot unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error": "The student chatbot is unavailable."})
                return self.respond(200, chatbot.answer(payload))
            if self.path == STUDENT_SIMULATE_ROUTE:
                try:
                    chatbot = get_student_chatbot()
                except FileNotFoundError as error:
                    self.log_error("Student simulation data unavailable: %s", str(error))
                    return self.respond(503, {"error": "The student learning and simulation datasets are unavailable."})
                except Exception as error:
                    self.log_error("Student simulator unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error": "The student simulator is unavailable."})
                inputs = validate_simulation_payload(payload, chatbot.store)
                return self.respond(200, chatbot.simulator.run(inputs))
            if self.path == SPEECH_ROUTE:
                if self.headers.get("X-NVIP-Request") != "1":
                    return self.respond(403, {"error": "Submit through the website."})
                if not SPEECH_SLOT.acquire(blocking=False):
                    return self.respond(429, {"error": "Speech synthesis is busy. Please retry."})
                extra_headers = None
                try:
                    resolved_style = validate_speech_style(payload.get("style"))
                    wav_bytes = synthesize_local_speech(
                        payload.get("text"),
                        rate=payload.get("rate"),
                        style=resolved_style,
                        language=payload.get("language"),
                    )
                except SpeechUnavailable as error:
                    reply = (501, {"error": str(error)})
                except ValueError as error:
                    reply = (400, {"error": str(error)})
                except Exception as error:
                    self.log_error("Local speech synthesis failed: %s", type(error).__name__)
                    reply = (503, {"error": "Local speech synthesis is unavailable."})
                else:
                    reply = (200, wav_bytes, "audio/wav")
                    extra_headers = {"X-NVIP-Voice-Style": resolved_style}
                finally:
                    SPEECH_SLOT.release()
                return self.respond(*reply, headers=extra_headers)
            if self.path in (RESEARCH_ROUTE, CONVERSATION):
                question = conversation_query(payload) if self.path == CONVERSATION else validate_question(payload)
                if not RESEARCH_SLOT.acquire(blocking=False):
                    return self.respond(429, {"error":"Another research question is running. Please retry."})
                try:
                    result = get_assistant().answer(question)
                except Exception as error:
                    self.log_error("Research model unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error":"The research assistant is unavailable."})
                finally:
                    RESEARCH_SLOT.release()
                return self.respond(200, result)
            if self.path=="/api/classify/tabular":
                vector=numeric_features(payload["mission"],payload["period_days"],payload["duration_hr"],payload["depth_ppm"])
                result=MODELS["tabular"].predict(vector)
            elif self.path=="/api/classify/image":
                blob=base64.b64decode(payload["image"],validate=True)
                with Image.open(BytesIO(blob)) as im:
                    if im.format!="PNG":
                        raise ValueError("Upload a standardized PNG plot.")
                    result=screen_plot(MODELS["visual"], im)
            else:
                result=research_priority(payload["mission"],payload.get("planet_radius"),
                     payload.get("insolation"),payload.get("depth_ppm"),payload.get("magnitude"))
            self.respond(200,result)
        except (KeyError, TypeError, ValueError, OverflowError, binascii.Error, UnidentifiedImageError,
                OSError, Image.DecompressionBombError) as error:
            self.respond(400,{"error":"Invalid input: "+str(error)[:220]})

    def discard_satellite_body(self, length, timeout):
        deadline = monotonic() + timeout
        prior_timeout = self.connection.gettimeout()
        try:
            while length:
                remaining_time = deadline - monotonic()
                if remaining_time <= 0:
                    raise TimeoutError
                self.connection.settimeout(remaining_time)
                chunk = self.rfile.read1(min(length, 64 * 1024))
                if not chunk:
                    raise ChangeUploadError(400, "Incomplete upload")
                length -= len(chunk)
        finally:
            self.connection.settimeout(prior_timeout)

    def reject_satellite_upload(self, length, status, message):
        # A proxy can still be writing the request when a small JSON error is ready.
        try:
            self.discard_satellite_body(length, REJECTED_UPLOAD_TIMEOUT)
        except ChangeUploadError as error:
            return self.respond(error.status, {"error": str(error)})
        except TimeoutError:
            return self.respond(408, {"error": "The upload timed out. Try a smaller image pair."})
        except ConnectionError:
            return
        return self.respond(status, {"error": message})

    def reject_satellite_framing(self, error):
        # Reply before reading an oversized or untrusted length. Send a FIN first
        # and give in-flight bytes a brief, capped discard window to avoid a reset.
        self.close_connection = True
        try:
            self.respond(error.status, {"error": str(error)})
            self.connection.shutdown(SHUT_WR)
            self.discard_satellite_body(MAX_BYTES, REJECTED_FRAMING_LINGER)
        except (OSError, ChangeUploadError):
            pass

    def handle_satellite_upload(self, query):
        try:
            length = upload_length(self.headers)
        except ChangeUploadError as error:
            return self.reject_satellite_framing(error)
        urban = query.get("urban_vegetation", ["0"])
        if urban not in (["0"], ["1"]):
            return self.reject_satellite_upload(length, 400, "Choose one urban vegetation setting.")
        requested = query.get("model", [self.server.satellite_default_model])
        if len(requested) != 1:
            return self.reject_satellite_upload(length, 400, "Choose one satellite model.")
        model_id = requested[0]
        predictor = self.server.change_predictor
        if predictor is None:
            return self.reject_satellite_upload(length, 503, "Satellite comparison is unavailable.")
        if model_id not in self.server.satellite_ids:
            return self.reject_satellite_upload(length, 400, "Unknown satellite model.")
        try:
            check_upload_type(self.headers)
        except ChangeUploadError as error:
            return self.reject_satellite_upload(length, error.status, str(error))
        if not CHANGE_SLOT.acquire(blocking=False):
            return self.reject_satellite_upload(length, 429, "One comparison is already running. Try again shortly.")
        return self.predict_satellite_change(predictor, model_id, previews=query.get("previews") == ["1"], urban=urban == ["1"])

    def predict_satellite_change(self, predictor, model_id, previews=False, urban=False):
        prior_timeout = self.connection.gettimeout()
        try:
            self.connection.settimeout(30)
            details = {}
            images, geometry = prepare_comparison(read_upload(self.headers, self.rfile, details), register=not isinstance(predictor, ChangeModelCatalog))
            if isinstance(predictor, ChangeModelCatalog):
                try:
                    predictor = predictor.select(model_id)
                except (OSError, ValueError, RuntimeError) as error:
                    self.log_error("Satellite release unavailable: %s", type(error).__name__)
                    return self.respond(503, {"error": "The selected satellite model is unavailable."})
            result = predictor.predict(**images)
            result["model_id"] = model_id
            if urban:
                # Older clients can request the vegetation overlay a second way.
                # Return the same inference, including the comparable-cell mask.
                result["urban_vegetation"] = {
                    "model_id": "urban-vegetation-v3", "model_sha256": result["model_sha256"],
                    "assessment": "insufficient_coverage" if result.get("inconclusive_reason") else "evaluated",
                    "valid_pixels": result["valid_pixels"], "gain_pixels": result["changes"]["vegetation_gain"]["pixels"],
                    "loss_pixels": result["changes"]["vegetation_loss"]["pixels"], "overlay_png": result["overlay_png"],
                }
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
        self.traffic = security.Traffic()
        self.change_predictor = change_predictor
        self.satellite_models = []
        self.satellite_default_model = None
        if isinstance(change_predictor, ChangeModelCatalog):
            self.satellite_models = change_predictor.options
            self.satellite_default_model = change_predictor.default
        elif change_predictor is not None:
            self.satellite_default_model = change_predictor.manifest["model_id"]
            self.satellite_models = [{"id": self.satellite_default_model, "label": self.satellite_default_model}]
        self.satellite_ids = change_predictor.ids if isinstance(change_predictor, ChangeModelCatalog) else {model["id"] for model in self.satellite_models}
        super().__init__(address, Handler)


if __name__=="__main__":
    port=int(os.environ.get("PORT","8000"))
    predictor = load_satellite_model() if os.environ.get("NVIP_ENABLE_SATELLITE_CHANGE") == "1" else None
    with DemoServer(("0.0.0.0", port), predictor) as server:
        print(f"NVIP demo listening on port {port}",flush=True)
        server.serve_forever()
