"""Mock tests for signin_server viewer. No browser, no network beyond localhost."""
import importlib.util, json, threading, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
spec=importlib.util.spec_from_file_location("signin_server", __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)),"signin_server.py"))
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
assert m.scale_click(-5,9999)==(0,719)
assert m.scale_click(640,360)==(640,360)
state=m.SigninState()
srv=ThreadingHTTPServer(("127.0.0.1",0), m.make_handler(state))
port=srv.server_address[1]
t=threading.Thread(target=srv.serve_forever,daemon=True); t.start()
def get(p):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{p}",timeout=3) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
def post(p,obj):
    req=urllib.request.Request(f"http://127.0.0.1:{port}{p}",data=json.dumps(obj).encode(),headers={"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(req,timeout=3) as r: return r.status
assert get("/health")[0]==503
assert get("/frame.jpg")[0]==503
code,body=get("/"); assert code==200 and b"/frame.jpg" in body and b"/click" in body
state.set_frame(b"\xff\xd8fakejpeg")
assert get("/health")== (200,b"ok")
assert get("/frame.jpg")[1]==b"\xff\xd8fakejpeg"
assert post("/click",{"x":2000,"y":-1})==200
assert post("/type",{"text":"dummy"})==200
assert post("/key",{"key":"Enter"})==200
cmds=[state.commands.get_nowait() for _ in range(3)]
assert cmds[0]=={"action":"click","x":1279,"y":0}, cmds
assert cmds[1]["text"]=="dummy" and cmds[2]["key"]=="Enter"
assert post("/shutdown",{})==200 and state.shutdown.is_set()
srv.shutdown()
print("signin mock tests PASS: health, frame, page, click clamp, type, key, shutdown")
