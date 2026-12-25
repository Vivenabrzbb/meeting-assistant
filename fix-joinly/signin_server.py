#!/usr/bin/env python3
"""Local sign-in viewer: replaces noVNC (which failed to connect).

Why noVNC failed: signin.ps1 apt-installed novnc/websockify inside the
container with output hidden; if that install failed, nothing listened
on 6080 and the page said "Failed to connect to server".

This route needs no apt and no VNC. It uses only Python stdlib +
Playwright/Chromium already in the joinly container:
- Worker thread owns Playwright persistent context on /profile,
  screenshots the Google sign-in page ~2x/second.
- Stdlib HTTP server on 6080 (host-mapped to 127.0.0.1 only) serves
  a page showing the latest screenshot; clicks/keys/paste are POSTed
  back and replayed into Chromium.
- POST /shutdown closes the browser cleanly so the profile flushes.

Vishnu signs in himself. Password goes only browser -> 127.0.0.1 ->
container, never chat/code/logs. Localhost only: do not expose 6080.
"""
import json
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

WIDTH, HEIGHT = 1280, 720
PORT = 6080
PROFILE = "/profile"
START_URL = "https://accounts.google.com/"

PAGE = """<!doctype html><html><head><meta charset=utf-8>
<title>Bobby sign-in</title></head>
<body style="margin:0;background:#111;color:#eee;font-family:sans-serif">
<p style="padding:8px">Click the picture, then type. Sign in the
DEDICATED Bobby Google account yourself. Not your main account.</p>
<img id=screen src="/frame.jpg" style="width:100%;max-width:1280px;display:block;cursor:pointer" tabindex=0>
<script>
const img=document.getElementById('screen');
setInterval(()=>{img.src='/frame.jpg?t='+Date.now()},500);
function post(p,b){fetch(p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)})}
img.addEventListener('click',e=>{const r=img.getBoundingClientRect();
 post('/click',{x:(e.clientX-r.left)/r.width*1280,y:(e.clientY-r.top)/r.height*720});img.focus()});
img.addEventListener('wheel',e=>{e.preventDefault();post('/wheel',{dy:e.deltaY})});
document.addEventListener('paste',e=>{e.preventDefault();
 post('/type',{text:(e.clipboardData||window.clipboardData).getData('text')})});
document.addEventListener('keydown',e=>{
 if(e.key.length===1&&!e.ctrlKey&&!e.metaKey){post('/type',{text:e.key})}
 else if(['Enter','Backspace','Tab','Escape','ArrowDown','ArrowUp','ArrowLeft','ArrowRight','Delete','Home','End'].includes(e.key)){
  e.preventDefault();post('/key',{key:e.key})}});
img.focus();
</script></body></html>"""


class SigninState:
    """Shared frame + command queue. Pure stdlib, unit-testable."""

    def __init__(self):
        self.frame = None
        self.commands = queue.Queue()
        self.shutdown = threading.Event()
        self.ready = threading.Event()

    def set_frame(self, data):
        self.frame = data
        self.ready.set()

    def enqueue(self, cmd):
        if cmd.get("action") == "shutdown":
            self.shutdown.set()
        self.commands.put(cmd)


def scale_click(x, y):
    return (max(0, min(WIDTH - 1, int(x))),
            max(0, min(HEIGHT - 1, int(y))))


def make_handler(state):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # never log input (passwords)

        def _send(self, code, body, ctype="text/plain"):
            if isinstance(body, str):
                body = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.startswith("/frame.jpg"):
                if state.frame:
                    self._send(200, state.frame, "image/jpeg")
                else:
                    self._send(503, "starting")
            elif self.path.startswith("/health"):
                self._send(200 if state.ready.is_set() else 503,
                           "ok" if state.ready.is_set() else "starting")
            else:
                self._send(200, PAGE, "text/html")

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length", 0))
                data = json.loads(self.rfile.read(length) or b"{}")
            except Exception:
                self._send(400, "bad json")
                return
            action = self.path.strip("/")
            if action == "click":
                x, y = scale_click(data.get("x", 0), data.get("y", 0))
                state.enqueue({"action": "click", "x": x, "y": y})
            elif action == "type":
                state.enqueue({"action": "type",
                               "text": str(data.get("text", ""))})
            elif action == "key":
                state.enqueue({"action": "key",
                               "key": str(data.get("key", ""))})
            elif action == "wheel":
                state.enqueue({"action": "wheel",
                               "dy": int(data.get("dy", 0))})
            elif action == "shutdown":
                state.enqueue({"action": "shutdown"})
            else:
                self._send(404, "nope")
                return
            self._send(200, "ok")

    return Handler


def worker(state):
    """Owns Playwright. Imported lazily so tests need no browser."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            PROFILE,
            headless=False,
            viewport={"width": WIDTH, "height": HEIGHT},
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-gpu", "--lang=en-GB",
                  "--use-fake-ui-for-media-stream"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(START_URL)
        print("[bobby-signin] browser open, viewer on 6080", flush=True)
        while not state.shutdown.is_set():
            try:
                cmd = state.commands.get(timeout=0.4)
                act = cmd["action"]
                if act == "click":
                    page.mouse.click(cmd["x"], cmd["y"])
                elif act == "type" and cmd["text"]:
                    page.keyboard.type(cmd["text"])
                elif act == "key" and cmd["key"]:
                    page.keyboard.press(cmd["key"])
                elif act == "wheel":
                    page.mouse.wheel(0, cmd["dy"])
            except queue.Empty:
                pass
            except Exception as exc:  # keep viewer alive, no input logged
                print("[bobby-signin] input error:", type(exc).__name__,
                      flush=True)
            try:
                state.set_frame(page.screenshot(type="jpeg", quality=70))
            except Exception:
                time.sleep(0.4)
        context.close()  # clean close flushes profile/cookies
        print("[bobby-signin] closed cleanly, profile saved", flush=True)


def main():
    state = SigninState()
    thread = threading.Thread(target=worker, args=(state,), daemon=True)
    thread.start()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), make_handler(state))
    print("[bobby-signin] open http://127.0.0.1:6080/ and sign in "
          "dedicated Bobby account", flush=True)
    try:
        while not state.shutdown.is_set():
            server.handle_request()
    finally:
        thread.join(timeout=15)
        server.server_close()


if __name__ == "__main__":
    main()
