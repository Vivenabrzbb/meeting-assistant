"""Mock test: patched join() vs fake Meet pages. No network, no meeting."""
import asyncio, sys, types

# Stub joinly/playwright imports so google_meet.py loads standalone.
for mod in ["playwright", "playwright.async_api",
            "joinly", "joinly.providers", "joinly.providers.browser",
            "joinly.providers.browser.platforms",
            "joinly.providers.browser.platforms.base",
            "joinly.settings", "joinly.types"]:
    sys.modules.setdefault(mod, types.ModuleType(mod))
sys.modules["playwright.async_api"].Page = object
class Base: pass
sys.modules["joinly.providers.browser.platforms.base"].BaseBrowserPlatformController = Base
sys.modules["joinly.settings"].get_settings = lambda: types.SimpleNamespace(name="Bobby")
sys.modules["joinly.types"].MeetingChatHistory = object
sys.modules["joinly.types"].MeetingChatMessage = object
sys.modules["joinly.types"].MeetingParticipant = object

sys.path.insert(0, ".")
from google_meet import GoogleMeetBrowserPlatformController

class Loc:
    def __init__(self, page, kind):
        self.page, self.kind = page, kind
        self.first = self
    async def count(self):
        return 1 if self.page.has(self.kind) else 0
    async def is_visible(self): return self.page.has(self.kind)
    async def wait_for(self, **k):
        if not self.page.has(self.kind): raise TimeoutError(self.kind)
    async def click(self, **k):
        if not self.page.has(self.kind): raise TimeoutError(self.kind)
        self.page.clicked.append(self.kind)
        if self.kind == "guest_btn":
            if getattr(self.page, "redirect_once", False):
                self.page.redirect_once=False
                self.page.url="https://workspace.google.com/products/meet/"
                return
            # Real flow: name field + join appear after Continue as guest.
            self.page.kinds.update({"placeholder", "join_btn"})
    async def fill(self, value, **k):
        if not self.page.has(self.kind): raise TimeoutError(self.kind)
        self.page.filled = value
    async def inner_text(self, **k): return self.page.text

class Page:
    url = "https://meet.google.com/abc-defg-hij"
    def __init__(self, kinds, text=""):
        self.kinds, self.text = set(kinds), text
        self.clicked, self.filled = [], None
    def has(self, kind): return kind in self.kinds
    async def goto(self, url=None, *a, **k):
        if url: self.url=url
    async def title(self): return "Meet"
    async def evaluate(self, *a, **k): return []
    async def screenshot(self, **k): pass
    async def content(self): return "<html>mock</html>"
    async def wait_for_load_state(self, *a, **k): pass
    async def wait_for_timeout(self, *a, **k): pass
    def get_by_placeholder(self, rx): return Loc(self, "placeholder")
    def get_by_label(self, rx): return Loc(self, "label")
    def get_by_role(self, role, name=None):
        pat = name.pattern if name else ""
        if "continue as guest" in pat: return Loc(self, "guest_btn")
        if "join" in pat: return Loc(self, "join_btn")
        if "textbox" in role: return Loc(self, "textbox")
        return Loc(self, "other_btn")
    def locator(self, sel):
        if sel == "body": return Loc(self, "body")
        if "input" in sel: return Loc(self, "input")
        return Loc(self, "other")
    def get_by_text(self, rx): return Loc(self, "guest_text")

async def run_case(label, page, expect):
    c = GoogleMeetBrowserPlatformController()
    async def joined(p, timeout=10): return True
    async def observer(p): pass
    async def dismiss(p, timeout=100): pass
    c._check_joined, c._setup_active_speaker_observer, c._dismiss_dialog = joined, observer, dismiss
    try:
        await c.join(page, "https://meet.google.com/abc-defg-hij", "Bobby (AI assistant)")
        result = f"joined filled={page.filled!r} clicked={page.clicked}"
    except Exception as e:
        result = f"raised: {e}"
    ok = expect in result
    print(("PASS" if ok else "FAIL"), label, "->", result)
    return ok

async def main():
    results = [
        # Old UI: placeholder name field still works.
        await run_case("old placeholder UI", Page({"placeholder", "join_btn", "body"}), "joined"),
        # New UI: no placeholder, aria-label input only.
        await run_case("aria-label input UI", Page({"input", "join_btn", "body"}), "joined"),
        # Label-only UI.
        await run_case("label UI", Page({"label", "join_btn", "body"}), "joined"),
        # Sign-in wall: honest failure, no fake join.
        await run_case("sign-in wall", Page({"body"}, "Sign in to join this meeting"), "sign-in/blocked"),
        # Signed-in style: no name box but Join now present -> tries join.
        await run_case("signed-in style", Page({"join_btn", "body"}, "Ready to join? Join now"), "joined"),
        # Real 2026-12-25 page: Continue as guest first, no name field yet.
        await run_case("continue as guest flow",
                       Page({"guest_btn", "body"},
                            "Continue as guest\nOr sign in to join\nSign in with Google"),
                       "guest_btn"),
    ]
    pg = Page({"guest_btn", "body"}, "Continue as guest")
    pg.redirect_once = True
    results.append(await run_case("redirect then authuser retry", pg, "joined"))
    print("ALL PASS" if all(results) else "SOME FAILED")
    sys.exit(0 if all(results) else 1)

asyncio.run(main())
