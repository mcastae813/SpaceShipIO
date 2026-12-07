#!/usr/bin/env python3
"""Tiny local HTTP service: POST /kanban/create → hermes kanban create.
Listens on 127.0.0.1:9120 only (not LAN-accessible).

Request fields are untrusted (they come from n8n error payloads), so they are
validated and passed to the hermes CLI without a shell and without any chance
of being parsed as CLI options:
  * the body goes in on stdin (``--body-file -``), never on argv;
  * the idempotency key must match a strict pattern and uses ``--opt=value``;
  * the title is placed after ``--`` so argparse treats it as positional only.
"""
from http.server import HTTPServer, BaseHTTPRequestHandler
import json, os, re, subprocess

HERMES = os.path.expanduser("~/.local/bin/hermes")
MAX_REQUEST_BYTES = 64 * 1024
MAX_TITLE = 200
MAX_BODY = 32 * 1024
IDEM_KEY_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def _clean_title(value):
    if not isinstance(value, str) or not value.strip():
        return "SpaceShipIO Error"
    # single line, no control characters, bounded length
    return CONTROL_CHARS_RE.sub(" ", value.replace("\n", " ")).strip()[:MAX_TITLE]


def _clean_body(value):
    if not isinstance(value, str):
        return ""
    return value.replace("\x00", "")[:MAX_BODY]


def build_command(title, idem_key=""):
    """argv for `hermes kanban create`; the body is fed on stdin."""
    args = [HERMES, "kanban", "create",
            "--body-file", "-",
            "--assignee", "default",
            "--workspace", "scratch",
            "--json"]
    if idem_key:
        args.append(f"--idempotency-key={idem_key}")
    args += ["--", title]
    return args


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code, payload):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(payload.encode())

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if length < 0 or length > MAX_REQUEST_BYTES:
                return self._reply(413, json.dumps({"error": "request too large"}))
            body = json.loads(self.rfile.read(length)) if length else {}
            if not isinstance(body, dict):
                return self._reply(400, json.dumps({"error": "expected a JSON object"}))

            title     = _clean_title(body.get("title"))
            task_body = _clean_body(body.get("body"))
            idem_key  = body.get("idempotencyKey") or ""
            if idem_key and not (isinstance(idem_key, str) and IDEM_KEY_RE.fullmatch(idem_key)):
                return self._reply(400, json.dumps({"error": "invalid idempotencyKey"}))

            # Fixed executable, list argv (no shell), user values cannot become options (see docstring).
            r = subprocess.run(build_command(title, idem_key), input=task_body,  # nosemgrep: python.lang.security.dangerous-subprocess-use, python.lang.security.audit.dangerous-subprocess-use-audit
                               capture_output=True, text=True, timeout=30, shell=False)
            self._reply(200, r.stdout.strip() or r.stderr.strip())
        except Exception as e:
            self._reply(500, json.dumps({"error": str(e)}))

    def log_message(self, fmt, *args):
        pass  # silent

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 9120), Handler)
    print("Kanban service listening on 127.0.0.1:9120", flush=True)
    server.serve_forever()
