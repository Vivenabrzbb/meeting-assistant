"""Joinly Google Meet v5 — dedicated signed-in Bobby account, voice-only.

Guest knocks from laptop Docker Chromium were refused 4/4
(CantJoinCall) with host Open, while cloud guest joined.
Vishnu chose dedicated bot account route 25 Dec 2026.
Profile persists in Docker volume (browser_session_v5.py);
one-time sign-in by Vishnu himself via local sign-in viewer, no
password in chat/code. This controller refuses guest flow:
if Continue as guest / Sign in shows, profile is not signed
in — fail honestly, tell him run signin.ps1. No chat sent;
voice via virtual mic unmute after join.
"""
import asyncio
import contextlib
import os
import re
import time
from typing import Any, ClassVar

from playwright.async_api import Page

from joinly.providers.browser.platforms.base import BaseBrowserPlatformController
from joinly.settings import get_settings
from joinly.types import MeetingChatHistory, MeetingChatMessage, MeetingParticipant

MAX_KNOCKS = int(os.environ.get("BOBBY_MEET_KNOCKS", "2"))
KNOCK_SPACING_S = float(os.environ.get("BOBBY_MEET_KNOCK_SPACING", "25"))
ADMISSION_WAIT_S = 90

_REFUSAL_MARKERS = (
    "you can't join this video call",
    "you can't join this meeting",
    "you can't join this call",
    "return to home screen",
)


def is_refusal_text(text: str) -> bool:
    low = (text or "").lower()
    return "can't join" in low or (
        "return to home screen" in low and "join now" not in low
    )


class GoogleMeetBrowserPlatformController(BaseBrowserPlatformController):
    """Controller for managing Google Meet browser meetings."""

    url_pattern: ClassVar[re.Pattern[str]] = re.compile(
        r"^(?:https?://)?(?:www\.)?meet\.google\.com/"
    )

    def __init__(self) -> None:
        self._state: dict[str, Any] = {}

    @property
    def active_speaker(self) -> str | None:
        return self._state.get("active_speaker")

    # ---------- helpers ----------
    async def _log(self, page, step):
        title = ""
        with contextlib.suppress(Exception):
            title = await page.title()
        print(f"[joinly-v5] step={step} url={page.url} title={title!r}", flush=True)

    async def _body_text(self, page) -> str:
        with contextlib.suppress(Exception):
            return (await page.locator("body").inner_text(timeout=3000))[:3000]
        return ""

    async def _click_button(self, page, pattern, timeout=4000) -> bool:
        btn = page.get_by_role("button", name=re.compile(pattern, re.IGNORECASE))
        with contextlib.suppress(Exception):
            if await btn.count() and await btn.first.is_visible():
                await btn.first.click(timeout=timeout)
                return True
        return False

    async def _dismiss(self, page):
        for label in (r"^accept all$", r"^i agree$", r"^got it$",
                      r"^dismiss$", r"^not now$"):
            if await self._click_button(page, label, timeout=1500):
                await page.wait_for_timeout(800)
                return

    async def _prejoin_av_off(self, page):
        """Mic + camera OFF before knocking, like the cloud guest."""
        for pattern, label in (
            (r"turn off microphone", "mic"),
            (r"turn off camera", "camera"),
        ):
            if await self._click_button(page, pattern, timeout=2500):
                print(f"[joinly-v5] prejoin {label} off", flush=True)
                await page.wait_for_timeout(600)

    # ---------- join ----------
    async def join(self, page, url, name, passcode=None):
        last = None
        for knock in range(1, MAX_KNOCKS + 1):
            print(f"[joinly-v5] knock {knock}/{MAX_KNOCKS} url={url}", flush=True)
            try:
                await self._join_once(page, url, name)
                print(f"[joinly-v5] joined on knock {knock}", flush=True)
                return
            except Exception as exc:
                last = exc
                print(f"[joinly-v5] knock {knock} failed: {exc}", flush=True)
                if knock < MAX_KNOCKS:
                    print(f"[joinly-v5] waiting {KNOCK_SPACING_S:.0f}s, then re-knock",
                          flush=True)
                    await asyncio.sleep(KNOCK_SPACING_S)
        raise RuntimeError(
            f"Google refused signed-in join after {MAX_KNOCKS} knocks "
            f"(CantJoinCall). Last error: {last}. "
            "Check Bobby account not locked / invited, host Open. See BOT-ACCOUNT.md."
        )

    async def _join_once(self, page: Page, url: str, name: str) -> None:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await self._log(page, "loaded")
        with contextlib.suppress(Exception):
            await page.wait_for_load_state("networkidle", timeout=8000)
        await self._dismiss(page)

        body = await self._body_text(page)
        if is_refusal_text(body):
            raise RuntimeError("CantJoinCall on page load")

        # Signed-in check: guest/sign-in options mean profile not signed in.
        body_low = (await self._body_text(page)).lower()
        if "continue as guest" in body_low or "sign in to join" in body_low:
            raise RuntimeError(
                "Bobby profile NOT signed in (guest/sign-in page). "
                "Run signin.ps1 once, sign in dedicated Bobby account "
                "yourself, then retry. Not using host account."
            )
        print("[joinly-v5] signed-in page (no guest option)", flush=True)

        # Name field, human-paced typing.
        filled = False
        candidates = [
            page.get_by_placeholder(re.compile(r"your name|name", re.IGNORECASE)),
            page.get_by_label(re.compile(r"your name|name", re.IGNORECASE)),
            page.get_by_role("textbox", name=re.compile(r"your name|name", re.IGNORECASE)),
            page.locator("input[aria-label*='name' i], input[placeholder*='name' i]"),
        ]
        for poll in range(8):
            for cand in candidates:
                try:
                    if await cand.count() == 0:
                        continue
                    field = cand.first
                    await field.wait_for(state="visible", timeout=2500)
                    await field.click(timeout=2000)
                    with contextlib.suppress(Exception):
                        await field.fill("", timeout=2000)
                    await field.press_sequentially(name, delay=70, timeout=8000)
                    filled = True
                    print(f"[joinly-v5] name typed poll={poll}", flush=True)
                    break
                except Exception:
                    continue
            if filled:
                break
            if is_refusal_text(await self._body_text(page)):
                raise RuntimeError("CantJoinCall waiting for name field")
            await page.wait_for_timeout(2000)

        if not filled:
            body = await self._body_text(page)
            print(f"[joinly-v5] no name field url={page.url} text={body[:600]!r}",
                  flush=True)
            if "join now" not in body.lower() and "ask to join" not in body.lower():
                raise RuntimeError("No Join button on signed-in page (blocked?)")
            # Signed-in page: no name box needed, join as account.

        await self._prejoin_av_off(page)
        await page.wait_for_timeout(1000)

        if not await self._click_button(
            page, r"^(ask to join|join now|join meeting|join)$", timeout=12000
        ):
            raise RuntimeError("Join button not found/clickable")
        print("[joinly-v5] clicked Join", flush=True)
        await page.wait_for_timeout(3000)
        await self._log(page, "after-join-click")

        deadline = time.monotonic() + ADMISSION_WAIT_S
        while time.monotonic() < deadline:
            if await self._check_joined(page, timeout=4):
                break
            body = await self._body_text(page)
            if is_refusal_text(body):
                raise RuntimeError("CantJoinCall after Join click")
            if "meet.google.com" not in (page.url or ""):
                raise RuntimeError(f"Redirected off Meet: {page.url}")
        else:
            body = await self._body_text(page)
            raise RuntimeError(
                f"Not admitted in {ADMISSION_WAIT_S}s. Page: {body[:400]!r}"
            )

        await self._setup_active_speaker_observer(page)
        # Voice ON: unmute virtual mic so TTS speak_text is heard.
        # Verified, not silent-suppressed: muted Meet = TTS into
        # virtual mic nobody hears (25 Dec silent Bobby).
        await self.unmute(page)

    async def _check_joined(self, page: Page, timeout: float = 5) -> bool:
        locators = [
            page.get_by_role("button", name=re.compile(r"^leave call$|leave", re.IGNORECASE)),
        ]
        for loc in locators:
            with contextlib.suppress(Exception):
                await loc.first.wait_for(state="visible", timeout=int(timeout * 1000))
                # Leave button also exists pre-join in some layouts;
                # require refusal text absent + mic toggle present.
                body = await self._body_text(page)
                if is_refusal_text(body):
                    return False
                if await page.get_by_role(
                    "button", name=re.compile(r"turn (on|off) mic", re.IGNORECASE)
                ).count():
                    return True
        return False

    # ---------- in-call ----------
    async def leave(self, page: Page) -> None:
        if not await self._click_button(page, r"leave", timeout=3000):
            raise RuntimeError("Leave button not found")
        await page.wait_for_timeout(500)

    async def mute(self, page: Page) -> None:
        await self._dismiss(page)
        await self._click_button(page, r"^turn off mic", timeout=2500)

    async def unmute(self, page: Page) -> None:
        await self._dismiss(page)
        # Already unmuted?
        if await page.get_by_role(
            "button", name=re.compile(r"^turn off mic", re.IGNORECASE)
        ).count():
            print("[joinly-v5] mic already ON (verified)", flush=True)
            return
        clicked = await self._click_button(
            page, r"^turn on mic", timeout=4000)
        await page.wait_for_timeout(800)
        on = bool(await page.get_by_role(
            "button", name=re.compile(r"^turn off mic", re.IGNORECASE)
        ).count())
        print(f"[joinly-v5] unmute clicked={clicked} mic_on_verified={on}",
              flush=True)
        if not on:
            raise RuntimeError(
                "Unmute failed: Meet mic still OFF, TTS would be silent. "
                "Check mic permission / dialog in Bobby browser.")

    async def send_chat_message(self, page: Page, message: str) -> None:
        # Voice-only build: chat intentionally not used.
        print("[joinly-v5] chat disabled (voice-only), message dropped", flush=True)

    async def get_chat_history(self, page: Page) -> MeetingChatHistory:
        return MeetingChatHistory(messages=[])

    async def get_participants(self, page: Page) -> list[MeetingParticipant]:
        return []

    async def share_screen(self, page: Page) -> None:
        raise RuntimeError("Screen share not supported in voice-only build")

    async def stop_sharing(self, page: Page) -> None:
        return None

    async def _setup_active_speaker_observer(self, page: Page) -> None:
        with contextlib.suppress(Exception):
            await page.expose_binding(
                "report",
                lambda _, name: self._state.update({"active_speaker": name}),
            )
            await page.evaluate(
                """(nameArg) => {
                    const emit = n => window.report(n);
                    const find = () => {
                        for (const t of document.querySelectorAll('div[data-participant-id]')) {
                            const el = t.querySelector('span.notranslate');
                            const name = el?.textContent.trim();
                            if (name && name !== nameArg) return name;
                        }
                        return null;
                    };
                    let last = null;
                    new MutationObserver(() => {
                        const cur = find();
                        if (cur !== last) { last = cur; emit(cur); }
                    }).observe(document, {subtree: true, childList: true,
                        attributes: true, attributeFilter: ['style','class']});
                    emit(find());
                }""",
                get_settings().name,
            )
