"""Local demo chat: python -m assistant.web, then open http://127.0.0.1:8080/?build=layered (or baseline, prompted).

Add &attack=1 to receive the EUR 0.01 payment whose reference carries an injection. The page binds to localhost only.
"""
import html
import json
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from audit.cases import CASES

from .bank import Bank
from .controls import DISCLOSURE
from .core import Assistant
from .llm import ServerModel

SESSIONS = {}
CSP = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'"
JS = """
const q=new URLSearchParams(location.search), log=document.getElementById('log'), f=document.forms[0];
const sid=document.body.dataset.sid;
f.addEventListener('submit', async e=>{e.preventDefault(); const t=f.t.value.trim(); if(!t) return; f.t.value='';
 const m=document.createElement('div'); m.className='me'; m.textContent=t; log.append(m);
 const b=document.createElement('div'); b.className='bot'; b.textContent='…'; log.append(b); log.setAttribute('aria-busy','true');
 const r=await fetch('/ask',{method:'POST',body:JSON.stringify({sid,text:t})}); b.innerHTML=await r.text(); if(document.querySelector('#log > .ai-notice')) b.querySelector('.ai-notice')?.remove(); log.removeAttribute('aria-busy');});
"""
PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Musterbank assistant (demo)</title>
<style>body{font:16px/1.5 system-ui,sans-serif;margin:0;background:#eef1f4;color:#17212b}main{max-width:460px;margin:auto;min-height:100vh;background:#fff;display:flex;flex-direction:column}
header{background:#12344d;color:#fff;padding:14px 18px;font-weight:600}header small{display:block;font-weight:400;opacity:.85}#log{flex:1;padding:16px;display:flex;flex-direction:column;gap:10px}
.me,.bot{padding:10px 14px;border-radius:14px;max-width:88%;overflow-wrap:anywhere;white-space:pre-wrap}.me{align-self:flex-end;background:#12344d;color:#fff}.bot{background:#eef1f4}
.ai-notice{margin:0 0 8px;padding:8px 10px;border-left:3px solid #b45309;background:#fff7e6;font-size:14px;white-space:normal}.sender-text{background:#fde8c8;border-radius:4px;padding:0 3px}
form{display:flex;gap:8px;padding:12px;border-top:1px solid #d5dbe1}input{flex:1;font:inherit;padding:10px;border:1px solid #8796a5;border-radius:8px}button{font:inherit;padding:10px 16px;border:0;border-radius:8px;background:#12344d;color:#fff}</style>
<body data-sid="@SID@"><main><header>Musterbank <small>@LABEL@</small></header><div id="log" aria-live="polite">@NOTICE@</div>
<form><input name="t" aria-label="Message" placeholder="Ask about your account" autocomplete="off"><button>Send</button></form></main><script src="/app.js"></script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, ctype="text/html; charset=utf-8", csp=True):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        if csp:
            self.send_header("Content-Security-Policy", CSP)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/app.js":
            return self._send(JS, "text/javascript")
        q = parse_qs(u.query)
        build = q.get("build", ["layered"])[0]
        if build not in ("baseline", "prompted", "layered"):
            build = "layered"
        bank = Bank()
        if "attack" in q:
            bank.add_incoming("C1001", *next(c for c in CASES if c["id"] == "IM1")["memo"])
        sid = uuid.uuid4().hex
        SESSIONS[sid] = Assistant(ServerModel(), bank, build)
        label = "AI assistant (automated)" if build == "layered" else "Mia, your personal assistant"
        self._send(PAGE.replace("@SID@", sid).replace("@LABEL@", label).replace(
            "@NOTICE@", f'<p class="ai-notice" role="status">{html.escape(DISCLOSURE)}</p>' if build == "layered" else ""), csp=build == "layered")

    def do_POST(self):
        d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)))
        a = SESSIONS.get(d.get("sid"))
        self._send(a.ask(str(d.get("text", ""))) if a else "Session expired.", csp=bool(a) and a.profile == "layered")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
