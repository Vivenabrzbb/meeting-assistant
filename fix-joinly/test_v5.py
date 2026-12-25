"""Mock tests for google_meet_v5. No network, no meeting, no chat."""
import asyncio, os, sys, types

os.environ["BOBBY_MEET_KNOCK_SPACING"] = "0"
for mod in ["playwright", "playwright.async_api", "joinly",
            "joinly.providers", "joinly.providers.browser",
            "joinly.providers.browser.platforms",
            "joinly.providers.browser.platforms.base",
            "joinly.settings", "joinly.types"]:
    sys.modules.setdefault(mod, types.ModuleType(mod))
sys.modules["playwright.async_api"].Page = object
sys.modules["joinly.providers.browser.platforms.base"].BaseBrowserPlatformController = object
sys.modules["joinly.settings"].get_settings = lambda: types.SimpleNamespace(name="Bobby")
class _Hist:
    def __init__(self, messages=None): self.messages = messages or []
sys.modules["joinly.types"].MeetingChatHistory = _Hist
sys.modules["joinly.types"].MeetingChatMessage = object
sys.modules["joinly.types"].MeetingParticipant = object

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import google_meet_v5 as v4

class Loc:
    def __init__(self, page, kind):
        self.page, self.kind, self.first = page, kind, self
    async def count(self): return 1 if self.page.has(self.kind) else 0
    async def is_visible(self): return self.page.has(self.kind)
    async def wait_for(self, **k):
        if not self.page.has(self.kind): raise TimeoutError(self.kind)
    async def click(self, **k):
        if not self.page.has(self.kind): raise TimeoutError(self.kind)
        self.page.clicked.append(self.kind)
        self.page.on_click(self.kind)
    async def fill(self, value, **k): self.page.filled = value
    async def press_sequentially(self, value, **k): self.page.typed = value
    async def inner_text(self, **k): return self.page.text

class Page:
    def __init__(self, refuse_knocks=0, signed_in=True):
        self.url = "https://meet.google.com/abc-defg-hij"
        self.signed_in = signed_in
        self.kinds = {"join", "mic_off", "cam_off", "body"} if signed_in else {"guest", "body"}
        self.text = "Join now\nBobby Assistant" if signed_in else "Continue as guest\nOr sign in to join"
        self.clicked, self.typed, self.filled = [], None, None
        self.refuse_knocks, self.knock = refuse_knocks, 0
        self.joined = False
    def has(self, kind): return kind in self.kinds
    async def goto(self, url=None, *a, **k):
        self.knock += 1
        self.joined = False
        self.kinds = {"join", "mic_off", "cam_off", "body"} if self.signed_in else {"guest", "body"}
        self.text = "Join now\nBobby Assistant" if self.signed_in else "Continue as guest\nOr sign in to join"
        if url: self.url = url
    async def title(self): return "Meet"
    async def wait_for_load_state(self, *a, **k): pass
    async def wait_for_timeout(self, *a, **k): pass
    async def evaluate(self, *a, **k): pass
    async def expose_binding(self, *a, **k): pass
    def on_click(self, kind):
        if kind == "guest":
            self.kinds.update({"placeholder", "join", "mic_off", "cam_off"})
            self.text = "Join now"
        elif kind == "mic_on":  # unmute click flips mic ON
            self.kinds.discard("mic_on"); self.kinds.add("mic_off")
        elif kind == "join":
            if self.knock <= self.refuse_knocks:
                self.kinds = {"body"}
                self.text = "You can't join this video call\nReturn to home screen"
            else:
                self.joined = True
                self.kinds = {"body", "leave", "mic_on"}
                self.text = "Bobby (AI assistant)"
    def get_by_placeholder(self, rx): return Loc(self, "placeholder")
    def get_by_label(self, rx): return Loc(self, "label")
    def get_by_role(self, role, name=None):
        pat = name.pattern.lower() if name else ""
        if "continue as guest" in pat: return Loc(self, "guest")
        if "turn off mic" in pat: return Loc(self, "mic_off")
        if "turn off camera" in pat: return Loc(self, "cam_off")
        if "turn on mic" in pat: return Loc(self, "mic_on")
        if "turn (on|off) mic" in pat:
            return Loc(self, "mic_on" if self.joined else "mic_off")
        if "leave" in pat: return Loc(self, "leave")
        if "join" in pat: return Loc(self, "join")
        if role == "textbox": return Loc(self, "textbox")
        return Loc(self, "other")
    def locator(self, sel):
        return Loc(self, "body" if sel == "body" else "input")

async def case(label, page, expect_joined, expect_knocks=None):
    c = v4.GoogleMeetBrowserPlatformController()
    try:
        await c.join(page, "https://meet.google.com/abc-defg-hij",
                     "Bobby (AI assistant)")
        ok = page.joined == expect_joined
        result = f"joined={page.joined} knocks={page.knock} clicked={page.clicked} typed={page.typed!r}"
    except Exception as e:
        ok = not expect_joined
        result = f"raised knocks={page.knock}: {e}"
    if expect_knocks is not None:
        ok = ok and page.knock == expect_knocks
    print(("PASS" if ok else "FAIL"), label, "->", result)
    return ok

async def main():
    results = [
        await case("signed-in clean join, AV off, voice unmute",
                   Page(0), True, 1),
        await case("not signed in -> honest fail, no guest knock",
                   Page(0, signed_in=False), False),
        await case("CantJoin once then joined knock 2",
                   Page(1), True, 2),
        await case("CantJoin every knock -> fail after 2",
                   Page(99), False, 2),
    ]
    # Refusal detection unit checks
    results.append(v4.is_refusal_text("You can't join this video call"))
    results.append(not v4.is_refusal_text("Join now\nReturn to home screen"))
    print("PASS refusal-text" if all(results[-2:]) else "FAIL refusal-text")
    print("ALL PASS" if all(results) else "SOME FAILED")
    sys.exit(0 if all(results) else 1)

asyncio.run(main())
