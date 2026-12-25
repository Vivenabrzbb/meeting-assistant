import asyncio
import contextlib
import re
import pathlib
import time
from typing import Any, ClassVar

from playwright.async_api import Page

from joinly.providers.browser.platforms.base import BaseBrowserPlatformController
from joinly.settings import get_settings
from joinly.types import MeetingChatHistory, MeetingChatMessage, MeetingParticipant

_TIME_RX = re.compile(r"^\d{1,2}:\d{2}(?:[AP]M)?$", re.IGNORECASE)
_MAX_MESSAGE_LENGTH = 500


class GoogleMeetBrowserPlatformController(BaseBrowserPlatformController):
    """Controller for managing Google Meet browser meetings."""

    url_pattern: ClassVar[re.Pattern[str]] = re.compile(
        r"^(?:https?://)?(?:www\.)?meet\.google\.com/"
    )

    def __init__(self) -> None:
        """Initialize the Google Meet browser platform controller."""
        self._state: dict[str, Any] = {}

    @property
    def active_speaker(self) -> str | None:
        """Get the name of the active speaker in the Google Meet meeting."""
        return self._state.get("active_speaker")


    async def _log_state(self, page, step):
        title = ""
        with contextlib.suppress(Exception):
            title = await page.title()
        buttons = []
        with contextlib.suppress(Exception):
            buttons = await page.evaluate(
                "() => [...document.querySelectorAll('button')]"
                ".map(b => (b.innerText||b.getAttribute('aria-label')||'').trim())"
                ".filter(Boolean).slice(0,20)")
        print(f"[joinly-patch] step={step} url={page.url} title={title!r} buttons={buttons!r}", flush=True)

    async def _save_debug(self, page, tag):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        base = f"/tmp/joinly-meet-{tag}-{stamp}"
        with contextlib.suppress(Exception):
            await page.screenshot(path=base + ".png", full_page=True)
            print(f"[joinly-patch] screenshot saved {base}.png", flush=True)
        with contextlib.suppress(Exception):
            html = await page.content()
            pathlib.Path(base + ".html").write_text(html, encoding="utf-8", errors="ignore")
            print(f"[joinly-patch] html saved {base}.html", flush=True)

    def _redirected(self, page):
        return "meet.google.com" not in (page.url or "")

    async def join(self, page, url, name, passcode=None):
        # v3 2026-12-25: real run clicked Continue as guest then landed
        # on workspace.google.com/products/meet/ marketing page.
        # Log every step, save screenshot+html on failure, detect
        # redirect off meet.google.com and retry once with authuser=0.
        attempts = [url]
        if "?" not in url:
            attempts.append(url + "?authuser=0")
        last = None
        for i, attempt_url in enumerate(attempts, 1):
            print(f"[joinly-patch] attempt {i}/{len(attempts)} url={attempt_url}", flush=True)
            try:
                await self._join_once(page, attempt_url, name, passcode)
                return
            except Exception as exc:
                last = exc
                print(f"[joinly-patch] attempt {i} failed: {exc}", flush=True)
                await self._log_state(page, f"attempt{i}-failed")
                await self._save_debug(page, f"attempt{i}")
                if i < len(attempts) and self._redirected(page):
                    print("[joinly-patch] redirected off Meet, retrying authuser=0", flush=True)
                    continue
                raise
        raise last

    async def _join_once(
        self,
        page: Page,
        url: str,
        name: str,
        passcode: str | None = None,  # noqa: ARG002
    ) -> None:
        """Join the Google Meet meeting.

        Args:
            page: The Playwright page instance.
            url: The URL of the Google Meet meeting.
            name: The name of the participant.
            passcode: The passcode for the meeting (if required).
        """
        # Patched 2026-12-25: Meet UI no longer always shows a
        # placeholder="...name..." field to a signed-out guest browser.
        # Try every known name-field shape, detect a sign-in wall
        # honestly, log what the page actually shows, and give the
        # host up to 90s to admit from the lobby (was 10s).
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await self._log_state(page, "loaded")
        with contextlib.suppress(Exception):
            await page.wait_for_load_state("networkidle", timeout=10000)
        await self._dismiss_dialog(page, timeout=1000)
        # Cookie / consent buttons, if present.
        for label in ("Accept all", "I agree", "Got it", "Dismiss"):
            with contextlib.suppress(Exception):
                btn = page.get_by_role(
                    "button", name=re.compile(rf"^{label}$", re.IGNORECASE)
                )
                if await btn.count() and await btn.first.is_visible():
                    await btn.first.click(timeout=2000)
                    await page.wait_for_timeout(1000)
                    break

        # Real page 2026-12-25: "Continue as guest" / "Or sign in to
        # join" / "Sign in with Google", no name field yet. Click
        # Continue as guest first; name box appears after it.
        guest_btn = page.get_by_role(
            "button", name=re.compile(r"continue as guest", re.IGNORECASE)
        )
        guest_clicked = False
        try:
            if await guest_btn.count() and await guest_btn.first.is_visible():
                await guest_btn.first.click(timeout=5000)
                guest_clicked = True
                print("[joinly-patch] clicked Continue as guest", flush=True)
                await page.wait_for_timeout(3000)
                await self._log_state(page, "after-guest")
                if self._redirected(page):
                    raise RuntimeError(f"Redirected off Meet after Continue as guest: {page.url}")
                await page.wait_for_timeout(2000)
                await self._dismiss_dialog(page, timeout=1000)
        except RuntimeError:
            raise
        except Exception:
            pass
        if not guest_clicked:
            with contextlib.suppress(Exception):
                guest_text = page.get_by_text(
                    re.compile(r"^continue as guest$", re.IGNORECASE)
                )
                if await guest_text.count() and await guest_text.first.is_visible():
                    await guest_text.first.click(timeout=5000)
                    guest_clicked = True
                    print("[joinly-patch] clicked Continue as guest (text)", flush=True)
                    await page.wait_for_timeout(3000)
                    await self._log_state(page, "after-guest-text")
                    if self._redirected(page):
                        raise RuntimeError(f"Redirected off Meet after Continue as guest: {page.url}")
                    await page.wait_for_timeout(2000)

        filled = False
        candidates = [
            page.get_by_placeholder(re.compile(r"your name|name", re.IGNORECASE)),
            page.get_by_label(re.compile(r"your name|name", re.IGNORECASE)),
            page.get_by_role(
                "textbox", name=re.compile(r"your name|name", re.IGNORECASE)
            ),
            page.locator(
                "input[aria-label*='name' i], input[placeholder*='name' i], "
                "input[name*='name' i]"
            ),
        ]
        for poll in range(8):
            for cand in candidates:
                try:
                    if await cand.count() == 0:
                        continue
                    field = cand.first
                    await field.wait_for(state="visible", timeout=3000)
                    await field.click(timeout=2000)
                    await field.fill(name, timeout=5000)
                    filled = True
                    print(f"[joinly-patch] name filled poll={poll}", flush=True)
                    break
                except Exception:
                    continue
            if filled:
                break
            if self._redirected(page):
                raise RuntimeError(f"Redirected off Meet waiting for name field: {page.url}")
            await page.wait_for_timeout(2000)
        await self._log_state(page, f"name-filled={filled}")

        if not filled:
            # No guest name box: signed-in page (name prefilled, no
            # field) or a sign-in / blocked wall. Tell them apart
            # from the visible text and fail with the real reason.
            body = ""
            with contextlib.suppress(Exception):
                body = (await page.locator("body").inner_text(timeout=5000))[:2000]
            print(f"[joinly-patch] no name field. URL={page.url}")
            print(f"[joinly-patch] page text: {body!r}")
            low = body.lower()
            if any(
                s in low
                for s in (
                    "sign in",
                    "can't join",
                    "cannot join",
                    "you can't join",
                    "not allowed",
                    "ask your organizer",
                )
            ) and "join now" not in low and "ask to join" not in low \
                    and "continue as guest" not in low:
                msg = (
                    "Google Meet showed a sign-in/blocked page, no guest "
                    "name box. Guest join may be off for this meeting, or "
                    "Google is challenging the bot browser. Host: allow "
                    "anyone with the link to ask to join / quick access, "
                    "then retry. Page text logged above."
                )
                raise RuntimeError(msg)
            # Otherwise assume signed-in style page: try Join anyway.

        join_btn = page.get_by_role(
            "button",
            name=re.compile(
                r"^(ask to join|join now|join meeting|join)$", re.IGNORECASE
            ),
        )
        await join_btn.first.click(timeout=15000)
        print("[joinly-patch] clicked Ask to join/Join", flush=True)
        await page.wait_for_timeout(3000)
        await self._log_state(page, "after-join-click")
        if self._redirected(page):
            raise RuntimeError(f"Redirected off Meet after Join click: {page.url}")

        joined = False
        for chunk in range(18):
            if await self._check_joined(page, timeout=5):
                joined = True
                break
            if self._redirected(page):
                raise RuntimeError(f"Redirected off Meet while waiting admission: {page.url}")
            if chunk % 3 == 2:
                await self._log_state(page, f"waiting-admission-{(chunk+1)*5}s")
        if not joined:
            body = ""
            with contextlib.suppress(Exception):
                body = (await page.locator("body").inner_text(timeout=5000))[:2000]
            print(f"[joinly-patch] not joined after 90s. URL={page.url}")
            print(f"[joinly-patch] page text: {body!r}")
            msg = (
                "Join check failed after 90s: host may not have admitted "
                "the bot, or Meet blocked it. Page text logged above."
            )
            raise RuntimeError(msg)

        await self._setup_active_speaker_observer(page)

    async def leave(self, page: Page) -> None:
        """Leave the Google Meet meeting.

        Args:
            page: The Playwright page instance.
        """
        await self._dismiss_dialog(page)

        leave_btn = page.get_by_role("button", name=re.compile(r"leave", re.IGNORECASE))
        if not await leave_btn.is_visible():
            msg = "Leave button not found or not visible."
            raise RuntimeError(msg)
        await leave_btn.click(timeout=1000)
        await page.wait_for_timeout(500)

    async def send_chat_message(self, page: Page, message: str) -> None:
        """Send a chat message in the Google Meet meeting.

        Args:
            page: The Playwright page instance.
            message: The message to send.
        """
        if len(message) > _MAX_MESSAGE_LENGTH:
            msg = (
                f"Message exceeds the maximum length of {_MAX_MESSAGE_LENGTH} "
                f"characters, got {len(message)}."
            )
            raise ValueError(msg)

        await self._open_chat(page)

        chat_input = page.locator("textarea[placeholder*='Send a message']")
        if not await chat_input.is_visible():
            msg = "Chat input not found or not visible."
            raise RuntimeError(msg)
        await chat_input.fill(message)
        await page.wait_for_timeout(500)
        await page.keyboard.press("Enter")

    async def get_chat_history(self, page: Page) -> MeetingChatHistory:
        """Get the chat history from a Google Meet meeting."""
        await self._open_chat(page)

        messages: list[MeetingChatMessage] = []

        chat_panel = page.locator('aside[aria-label="Side panel"]')
        blobs = await chat_panel.locator("div:has(> div > div[data-message-id])").all()

        for blob in blobs:
            header = blob.locator(":scope > div").first
            inner_text = await header.inner_text()
            parts = [p.strip() for p in inner_text.splitlines() if p.strip()]

            sender: str | None = None
            ts: str | None = None
            for part in parts:
                clean = re.sub(r"[\u00A0\u202F]", "", part).strip()

                if _TIME_RX.fullmatch(clean):
                    ts = clean
                elif sender is None:
                    sender = clean or None

            bubbles = await blob.locator("div[data-message-id]").all()
            for bubble in bubbles:
                el = bubble.locator(
                    "div:not(:has(*:not(a)))", has_text=re.compile(r"\S")
                ).first
                text = (await el.inner_text()).strip() if await el.count() else None
                if text:
                    messages.append(
                        MeetingChatMessage(text=text, timestamp=ts, sender=sender)
                    )

        return MeetingChatHistory(messages=messages)

    async def get_participants(self, page: Page) -> list[MeetingParticipant]:
        """Get the list of participants in the Google Meet meeting.

        Args:
            page: The Playwright page instance.

        Returns:
            list[MeetingParticipant]: A list of participants in the meeting.
        """
        await self._dismiss_dialog(page)

        participants_list = page.locator('div[aria-label="Participants"][role="list"]')
        is_participant_list_visible = await participants_list.is_visible()

        if not is_participant_list_visible:
            participants_button = page.get_by_role(
                "button", name=re.compile(r"^people", re.IGNORECASE)
            )
            if not await participants_button.is_visible():
                msg = "Participants button not found or not visible."
                raise RuntimeError(msg)
            await participants_button.click()
            await page.wait_for_timeout(1000)
            if not await participants_list.is_visible():
                await page.wait_for_timeout(1000)

        participants: list[MeetingParticipant] = []
        for item in await participants_list.locator("div[role='listitem']").all():
            name = await item.get_attribute("aria-label")
            infos = []
            if await item.locator('span:has-text("(You)")').count() > 0:
                infos.append("You")
            if await item.locator('div:has-text("Meeting host")').count() > 0:
                infos.append("Meeting host")
            unmute_btn = item.get_by_role(
                "button", name=re.compile(r"unmute", re.IGNORECASE)
            )
            mute_btn = item.get_by_role(
                "button", name=re.compile(r"mute", re.IGNORECASE)
            )
            if await unmute_btn.count() > 0:
                infos.append("Muted")
            elif await mute_btn.count() > 0:
                infos.append("Unmuted")
            if name:
                participants.append(MeetingParticipant(name=name, infos=infos))

        return participants

    async def mute(self, page: Page) -> None:
        """Mute the participant in the Google Meet meeting.

        Args:
            page: The Playwright page instance.
        """
        await self._dismiss_dialog(page)

        mute_btn = page.get_by_role(
            "button", name=re.compile(r"^turn off mic", re.IGNORECASE)
        )
        if await mute_btn.is_visible():
            await mute_btn.click(timeout=1000)
        elif not await page.get_by_role(
            "button", name=re.compile(r"^turn on mic", re.IGNORECASE)
        ).is_visible():
            msg = "Mute button not found or not visible."
            raise RuntimeError(msg)

    async def unmute(self, page: Page) -> None:
        """Unmute the participant in the Google Meet meeting.

        Args:
            page: The Playwright page instance.
        """
        await self._dismiss_dialog(page)

        unmute_btn = page.get_by_role(
            "button", name=re.compile(r"^turn on mic", re.IGNORECASE)
        )
        if await unmute_btn.is_visible():
            await unmute_btn.click(timeout=1000)
        elif not await page.get_by_role(
            "button", name=re.compile(r"^turn off mic", re.IGNORECASE)
        ).is_visible():
            msg = "Unmute button not found or not visible."
            raise RuntimeError(msg)

    async def share_screen(self, page: Page) -> None:
        """Start sharing screen in the Google Meet meeting.

        Args:
            page: The Playwright page instance.
        """
        await self._dismiss_dialog(page)

        share_btn = page.get_by_role(
            "button",
            name=re.compile(r"present now|share screen", re.IGNORECASE),
        ).first
        if not await share_btn.is_visible():
            msg = "Share/Present button not found or not visible."
            raise RuntimeError(msg)
        await share_btn.click(timeout=5000)
        await page.wait_for_timeout(2000)

    async def stop_sharing(self, page: Page) -> None:
        """Stop sharing screen in the Google Meet meeting.

        Args:
            page: The Playwright page instance.
        """
        await self._dismiss_dialog(page)

        stop_btn = page.get_by_role(
            "button",
            name=re.compile(r"stop (sharing|present)", re.IGNORECASE),
        ).first
        if not await stop_btn.is_visible():
            msg = "Stop sharing button not found or not visible."
            raise RuntimeError(msg)
        await stop_btn.click(timeout=2000)
        await page.wait_for_timeout(500)

    async def _check_joined(self, page: Page, timeout: float = 10) -> bool:  # noqa: ASYNC109
        """Check if the Google Meet meeting has been joined successfully.

        Args:
            page: The Playwright page instance.
            timeout: The timeout in seconds for checking the join status.

        Returns:
            bool: True if joined, False otherwise.
        """
        locators = [
            page.locator("div >> text=/asking to be let in/i"),
            page.locator('[aria-label^="someone lets you in" i]'),
            page.get_by_role("button", name=re.compile(r"leave", re.IGNORECASE)),
        ]

        tasks = [
            asyncio.create_task(loc.wait_for(state="visible", timeout=0))
            for loc in locators
        ]
        dismiss_task = asyncio.create_task(self._dismiss_dialog(page, timeout=0))

        try:
            done, _ = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_COMPLETED, timeout=timeout
            )
            return any(not task.exception() for task in done)
        finally:
            dismiss_task.cancel()
            for task in tasks:
                if not task.done():
                    task.cancel()

    async def _dismiss_dialog(self, page: Page, timeout: int = 100) -> None:  # noqa: ASYNC109
        """Dismiss any popups that may appear."""
        action_btn = page.locator("div[role='dialog'] [data-mdc-dialog-action]")
        with contextlib.suppress(Exception):
            await action_btn.first.click(timeout=timeout)

    async def _open_chat(self, page: Page) -> None:
        """Open the chat in the Google Meet meeting."""
        await self._dismiss_dialog(page)

        chat_input = page.locator("textarea[placeholder*='Send a message']")
        is_chat_visible = await chat_input.is_visible()

        if not is_chat_visible:
            chat_button = page.get_by_role(
                "button", name=re.compile(r"^chat", re.IGNORECASE)
            )
            if not await chat_button.is_visible():
                msg = "Chat button not found or not visible."
                raise RuntimeError(msg)
            await chat_button.click()
            await page.wait_for_timeout(1000)
            if not await chat_input.is_visible():
                await page.wait_for_timeout(1000)

    async def _setup_active_speaker_observer(self, page: Page) -> None:
        """Setup the active speaker observer for Google Meet."""
        await page.expose_binding(
            "report",
            lambda _, name: self._state.update({"active_speaker": name}),
        )
        await page.evaluate(
            """
            (nameArg) => {
                const emit = n => window.report(n);
                const find = () => {
                    for (
                        const t of document.querySelectorAll('div[data-participant-id]')
                    ) {
                        if (![...t.querySelectorAll('div')].some(d =>
                                !d.children.length &&
                                getComputedStyle(d).display === 'none' &&
                                parseFloat(getComputedStyle(d).borderTopWidth) > 3
                            ))
                        {
                            const el = t.querySelector('span.notranslate')
                            const name = el?.textContent.trim();
                            if (name && name.length > 0 && name !== nameArg)
                                return name;
                        }
                    }
                    return null;
                };

                let last = null, cur;
                new MutationObserver(() => {
                    cur = find();
                    if (cur !== last) { last = cur; emit(cur); }
                }).observe(
                    document,
                    {
                        subtree: true,
                        childList: true,
                        attributes: true,
                        attributeFilter: ['style', 'class']
                    }
                );
                emit(find());
            }
            """,
            get_settings().name,
        )
