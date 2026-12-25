"""One-time YouTube login for the upload workflow (runs only on this laptop).

  python tools/yt_login.py

Opens a local page: paste the OAuth Client ID + Secret (Google Cloud Console, "Desktop app" client),
log in with the DevDhaaba channel, and the page shows the three values to put in GitHub Secrets.
Nothing is printed in the terminal or saved on disk.
"""
import html
import json
import secrets
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8771
REDIRECT = f"http://localhost:{PORT}/cb"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube"
SECRETS_URL = "https://github.com/rahulsahu8767/devdhaaba/settings/secrets/actions/new"
S = {"state": secrets.token_urlsafe(16)}

CSS = """body{font:16px system-ui;background:#110e0c;color:#f8f0e4;display:grid;place-items:center;min-height:100vh;margin:0}
.c{background:#1d1712;border:1px solid #3a2d22;border-radius:18px;padding:26px;width:min(640px,94vw)}h2{color:#ff9933}
label{display:block;margin-top:14px;font-weight:600}input,textarea{width:100%;box-sizing:border-box;margin-top:6px;padding:12px;
border-radius:10px;border:1px solid #3a2d22;background:#0d0b0a;color:#f8f0e4;font:14px monospace}
button,.b{display:inline-block;margin-top:16px;padding:12px 18px;border:0;border-radius:12px;background:#ff9933;color:#1a120a;
font-weight:800;font-size:15px;text-decoration:none;cursor:pointer}p{color:#c9bba9}.bad{color:#ff7b7b}"""


def page(body: str) -> bytes:
    return f"<!doctype html><meta charset=utf-8><title>DevDhaaba YouTube login</title><style>{CSS}</style><div class=c>{body}</div>".encode()


FORM = """<h2>DevDhaaba: YouTube login (ek baar)</h2>
<p>Google Cloud Console se banaya <b>Desktop app</b> OAuth client ka ID aur Secret yahan daalo.
Ye sirf is laptop par chal raha hai.</p>
<form method=post action=/start autocomplete=off>
<label>Client ID</label><input name=cid required>
<label>Client Secret</label><input name=sec type=password required>
<button>Google se login karo →</button></form>"""


def field(name: str, val: str) -> str:
    return (f"<label>{name}</label><textarea rows=2 readonly onclick='this.select()'>{html.escape(val)}</textarea>"
            f"<button type=button onclick=\"navigator.clipboard.writeText(this.previousElementSibling.value);this.textContent='Copied ✓'\">Copy</button>")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # keep the terminal clean
        pass

    def send(self, body: bytes, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            return self.send(page(FORM))
        if u.path == "/cb":
            q = urllib.parse.parse_qs(u.query)
            if q.get("state", [""])[0] != S["state"] or "code" not in q:
                return self.send(page(f"<p class=bad>Login cancel ya fail hua: {html.escape(str(q.get('error', '')))}</p><a class=b href=/>Dobara</a>"))
            data = urllib.parse.urlencode({"code": q["code"][0], "client_id": S["cid"], "client_secret": S["sec"],
                                           "redirect_uri": REDIRECT, "grant_type": "authorization_code"}).encode()
            try:
                tok = json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data, timeout=30))
            except Exception as exc:  # noqa: BLE001
                return self.send(page(f"<p class=bad>Token nahi mila: {html.escape(str(exc))}</p><a class=b href=/>Dobara</a>"))
            if "refresh_token" not in tok:
                return self.send(page("<p class=bad>Refresh token nahi aaya. myaccount.google.com/permissions se is app ka access hata ke dobara try karo.</p><a class=b href=/>Dobara</a>"))
            body = ("<h2>✅ Login ho gaya</h2><p>Ab ye 3 secrets GitHub mein daalo (har ek ke liye <b>New repository secret</b>):</p>"
                    + field("YT_CLIENT_ID", S["cid"]) + field("YT_CLIENT_SECRET", S["sec"]) + field("YT_REFRESH_TOKEN", tok["refresh_token"])
                    + f"<p><a class=b href='{SECRETS_URL}' target=_blank>GitHub Secrets kholo →</a></p>"
                    + "<p>Teeno daalne ke baad ye tab band kar do. Chat mein kabhi mat bhejna.</p>")
            return self.send(page(body))
        self.send(b"", 404)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        f = urllib.parse.parse_qs(self.rfile.read(n).decode())
        S["cid"], S["sec"] = f.get("cid", [""])[0].strip(), f.get("sec", [""])[0].strip()
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
            "client_id": S["cid"], "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
            "access_type": "offline", "prompt": "consent", "state": S["state"]})
        self.send_response(302)
        self.send_header("Location", url)
        self.end_headers()


if __name__ == "__main__":
    webbrowser.open(f"http://localhost:{PORT}/")
    HTTPServer(("127.0.0.1", PORT), H).serve_forever()
