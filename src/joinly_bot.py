"""Google Meet join layer via the MIT-licensed joinly MCP server.

joinly runs the browser bot, Whisper STT and Kokoro TTS inside its own
Docker container and exposes MCP tools (join_meeting, speak_text,
get_transcript, leave_meeting, ...). This module is the consent-first
controller: it never joins without explicit host approval, announces
Bobby as an AI assistant, only polls/saves transcript with transcription
approval, answers only when addressed as "Bobby", and leaves on
"Bobby leave".

No meeting is joined by importing this module or running its tests.
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol
from urllib.parse import urlparse

BOT_NAME = "Bobby (AI assistant)"
ANNOUNCEMENT = (
    "Hi, I am Bobby, an AI assistant invited by the host. "
    "Say 'Bobby leave' anytime."
)
LEAVE_PHRASE = "bobby leave"
LOOK_PHRASES = ("bobby look", "look at this", "look at my screen",
                "see my screen", "check my screen", "what do you see")
SNAPSHOT_ANNOUNCE = "Looking at your screen now."
_MEET_RE = re.compile(r"^/[a-z]{3}-[a-z]{4}-[a-z]{3}$")


def validate_meet_url(url: str) -> str:
    """Accept only a real Google Meet link; reject everything else."""
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname != "meet.google.com":
        raise ValueError("Only an https://meet.google.com/ link is accepted")
    if not _MEET_RE.match(parsed.path):
        raise ValueError("Meet link must look like https://meet.google.com/abc-defg-hij")
    return f"https://meet.google.com{parsed.path}"


class Transport(Protocol):
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


def make_fastmcp_client(client_cls, url):
    """Client pinned to the legacy handshake joinly speaks.

    joinly's server is FastMCP 2.x (handshake era). FastMCP 4
    clients default to mode="auto" and probe server/discover
    first; against the older joinly server that probe closes the
    SSE stream (ConnectionClosedError: SSE stream ended without
    a response, seen live 25 Dec 2026) before join_meeting.
    mode="legacy" skips the probe. FastMCP 2.x clients have no
    mode argument, so fall back to the plain constructor.
    """
    try:
        return client_cls(url, mode="legacy")
    except TypeError:
        return client_cls(url)


class FastMCPTransport:
    """Thin wrapper over fastmcp's Client (optional dependency).

    Install with: pip install -r requirements-joinly.txt
    The joinly MCP server has NO authentication: keep it bound to
    127.0.0.1 only, never expose it to a network.
    """

    def __init__(self, url: str = "http://127.0.0.1:8000/mcp"):
        host = urlparse(url).hostname
        if host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("joinly MCP URL must be localhost (server has no auth)")
        # Canonical path: /mcp/ 307-redirects to /mcp and can drop
        # the MCP session on older joinly/FastMCP servers.
        self.url = url.rstrip("/")
        self._client = None

    async def __aenter__(self):
        try:
            from fastmcp import Client
        except ImportError as exc:
            raise RuntimeError(
                "fastmcp not installed. Run: pip install -r requirements-joinly.txt"
            ) from exc
        self._client = make_fastmcp_client(Client, self.url)
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *exc):
        if self._client is not None:
            await self._client.__aexit__(*exc)

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        result = await self._client.call_tool(name, arguments)
        # fastmcp returns content blocks; normalise to text/JSON when possible.
        data = getattr(result, "data", None)
        if data is not None:
            return data
        texts = [getattr(b, "text", "") for b in getattr(result, "content", []) or []]
        joined = "\n".join(t for t in texts if t)
        try:
            return json.loads(joined)
        except (ValueError, TypeError):
            return joined


def parse_transcript(payload: Any) -> list[dict[str, str]]:
    """Normalise joinly get_transcript output to [{speaker, text, key}]."""
    if hasattr(payload, "model_dump"):
        payload = payload.model_dump()
    elif hasattr(payload, "segments"):
        payload = {"segments": payload.segments}
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    if isinstance(payload, dict):
        # Real joinly Transcript = {"segments":[{text,start,end,speaker,role}]}
        items = (payload.get("segments") or payload.get("transcript")
                 or payload.get("utterances") or [])
        if isinstance(items, dict):
            items = items.get("segments") or []
    elif isinstance(payload, list):
        items = payload
    else:
        items = []
    out = []
    for i, item in enumerate(items):
        if hasattr(item, "model_dump"):
            item = item.model_dump()
        elif not isinstance(item, (str, dict)) and hasattr(item, "text"):
            item = {"text": item.text, "speaker": getattr(item, "speaker", None),
                    "role": getattr(item, "role", ""), "start": getattr(item, "start", i)}
        if isinstance(item, str):
            item = {"text": item}
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or item.get("utterance") or "").strip()
        if not text:
            continue
        speaker = str(item.get("speaker") or item.get("name") or "unknown")
        role = str(item.get("role") or "")
        stamp = str(item.get("start") or item.get("timestamp")
                    or item.get("time") or i)
        out.append({"speaker": speaker, "text": text, "role": role,
                    "key": f"{stamp}|{speaker}|{text}"})
    return out


@dataclass
class BobbyJoinlyBot:
    transport: Transport
    adapter: Any  # has .reply(context, text) -> str
    host_approved: bool = False
    transcription_approved: bool = False
    poll_seconds: float = 1.0
    voice_test: bool = False  # any speech -> voice reply, no wake word
    snapshot_approved: bool = False  # separate consent for screen snapshot
    debug: bool = True
    joined: bool = False
    saved_transcript: list[tuple[str, str]] = field(default_factory=list)
    _seen: dict[str, str] = field(default_factory=dict)

    async def join(self, meet_url: str) -> str:
        if not self.host_approved:
            raise PermissionError("Host consent needed before joining")
        url = validate_meet_url(meet_url)
        await self.transport.call_tool(
            "join_meeting", {"meeting_url": url, "participant_name": BOT_NAME}
        )
        self.joined = True
        # Voice only (Vishnu, 25 Dec 2026: no chat). Announce by
        # TTS voice in the meeting; never send a chat message.
        await self.speak(ANNOUNCEMENT)
        return ANNOUNCEMENT

    async def speak(self, text: str) -> str:
        """Unmute first, speak, retry once if VAD interrupted TTS.

        Upstream joinly: speak_text plays TTS into virtual mic but
        does NOT unmute Meet; prejoin mic-off (v5) = silent TTS.
        Speech controller also aborts if VAD hears speech
        (no_speech_event cleared) and server returns the
        interruption text instead of "Finished speaking." —
        controller used to ignore that result, so reply vanished.
        """
        result = ""
        for attempt in (1, 2):
            try:
                un = await self.transport.call_tool("unmute_yourself", {})
                if self.debug:
                    print(f"[bobby-voice] unmute_yourself -> {un!r}", flush=True)
            except Exception as exc:  # older server without tool
                if self.debug:
                    print(f"[bobby-voice] unmute_yourself failed: {exc}", flush=True)
            result = str(await self.transport.call_tool(
                "speak_text", {"text": text}))
            if self.debug:
                print(f"[bobby-voice] speak_text result={result!r}", flush=True)
            if "interrupted" not in result.lower() or attempt == 2:
                return result
            if self.debug:
                print("[bobby-voice] speak interrupted, retrying once", flush=True)
            await asyncio.sleep(1.5)
        return result

    async def leave(self, say_goodbye: bool = True) -> None:
        if not self.joined:
            return
        try:
            if say_goodbye:
                await self.speak("Leaving now. Thanks.")
        finally:
            await self.transport.call_tool("leave_meeting", {})
            self.joined = False

    async def look(self, text: str) -> str:
        """Take ONE screen snapshot on explicit ask; never store it.

        Announces before capture. Image is passed to the brain adapter
        in memory only (reply_with_image); nothing is written to disk
        or saved_transcript. Without snapshot consent, or if the brain
        cannot see images, says so honestly by voice.
        """
        if not self.snapshot_approved:
            msg = ("I need your snapshot approval first. Restart me "
                   "with snapshot approval, then ask again.")
            await self.speak(msg)
            return msg
        await self.speak(SNAPSHOT_ANNOUNCE)
        try:
            image = await self.transport.call_tool("get_video_snapshot", {})
        except Exception as exc:
            if self.debug:
                print(f"[bobby-voice] get_video_snapshot failed: {exc}", flush=True)
            msg = "I could not take a screen snapshot just now."
            await self.speak(msg)
            return msg
        reply_with_image = getattr(self.adapter, "reply_with_image", None)
        if reply_with_image is None:
            msg = ("I took the snapshot, but this brain cannot see "
                   "images yet, so I cannot answer from your screen.")
            await self.speak(msg)
            return msg
        reply = reply_with_image(list(self.saved_transcript), text, image)
        await self.speak(reply)
        return reply

    async def poll_once(self) -> str | None:
        """One transcript poll. Returns 'left', 'replied', or None.

        Transcript is only fetched when transcription was approved;
        without it there is no voice control (leave via Ctrl+C / host).
        """
        if not self.joined:
            raise RuntimeError("Not joined")
        if not self.transcription_approved:
            return None
        payload = await self.transport.call_tool("get_transcript", {})
        entries = parse_transcript(payload)
        if self.debug and entries:
            print(f"[bobby-voice] transcript entries={len(entries)} "
                  f"latest={entries[-1]['speaker']}: {entries[-1]['text']!r}",
                  flush=True)
        replied = False
        for entry in entries:
            # get_transcript compact() merges segments: same start,
            # text grows. Dedupe on start|speaker, process suffix.
            base = entry["key"].rsplit("|", 1)[0]
            prev = self._seen.get(base, "")
            if entry["text"] == prev:
                continue
            self._seen[base] = entry["text"]
            speaker = entry["speaker"]
            text = entry["text"][len(prev):].strip() if prev and entry["text"].startswith(prev) else entry["text"]
            if not text:
                continue
            if speaker.lower().startswith("bobby") or entry.get("role") == "assistant":
                continue  # never react to our own speech
            self.saved_transcript.append((speaker, text))
            if self.debug:
                print(f"[bobby-voice] heard {speaker}: {text!r}", flush=True)
            lowered = re.sub(r"[^a-z0-9 ]", " ", text.lower())
            lowered = re.sub(r"\s+", " ", lowered).strip()
            if LEAVE_PHRASE in lowered:
                await self.leave()
                return "left"
            if ("bobby" in lowered or self.voice_test) and any(
                    phrase in lowered for phrase in LOOK_PHRASES):
                await self.look(text)
                replied = True
            elif self.voice_test or "bobby" in lowered:
                reply = self.adapter.reply(list(self.saved_transcript), text)
                if self.debug:
                    print(f"[bobby-voice] speak_text: {reply!r}", flush=True)
                await self.speak(reply)
                replied = True
        return "replied" if replied else None

    async def run(self, meet_url: str, max_polls: int | None = None) -> None:
        await self.join(meet_url)
        polls = 0
        try:
            while self.joined and (max_polls is None or polls < max_polls):
                if await self.poll_once() == "left":
                    return
                polls += 1
                await asyncio.sleep(self.poll_seconds)
        finally:
            await self.leave(say_goodbye=False)
