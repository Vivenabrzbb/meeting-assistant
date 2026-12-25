"""Run Bobby in Vishnu's own Zoom via local joinly server.

joinly supports Zoom browser join (web client, name + optional
passcode, waiting room). Same consent/announcement/leave rules as
Meet. Joins only with --host-approved. --dry-run joins nothing.
"""
import argparse
import asyncio
import json
import re
import sys
from urllib.parse import urlparse

BOT_NAME = "Bobby (AI assistant)"
ANNOUNCEMENT = "Hi, I am Bobby, an AI assistant invited by the host. Say 'Bobby leave' anytime."
_ZOOM_HOST = re.compile(r"^([a-z0-9-]+\.)?zoom\.us$", re.I)
_ZOOM_PATH = re.compile(r"^/(j|wc/join|s)/\d+$")


def validate_zoom_url(url):
    p = urlparse(url.strip())
    if p.scheme != "https" or not _ZOOM_HOST.match(p.hostname or ""):
        raise ValueError("Only an https://*.zoom.us/ link is accepted")
    if not _ZOOM_PATH.match(p.path):
        raise ValueError("Zoom link must look like https://zoom.us/j/12345678901")
    # Keep pwd= query (embedded passcode) if present.
    return url.strip()


def parse_transcript(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return []
    items = payload.get("transcript") or payload.get("utterances") or [] if isinstance(payload, dict) else payload if isinstance(payload, list) else []
    out = []
    for i, item in enumerate(items):
        if isinstance(item, dict):
            text = str(item.get("text") or item.get("utterance") or "").strip()
            if text:
                out.append({"speaker": str(item.get("speaker") or item.get("name") or "unknown"),
                            "text": text, "key": f"{item.get('timestamp', i)}|{text}"})
    return out


async def _run(args, url):
    from fastmcp import Client
    async with Client(args.mcp_url) as client:
        async def call(name, arguments):
            r = await client.call_tool(name, arguments)
            data = getattr(r, "data", None)
            if data is not None:
                return data
            texts = [getattr(b, "text", "") for b in getattr(r, "content", []) or []]
            joined = "\n".join(t for t in texts if t)
            try:
                return json.loads(joined)
            except ValueError:
                return joined
        join_args = {"meeting_url": url, "participant_name": BOT_NAME}
        if args.passcode:
            join_args["passcode"] = args.passcode
        print("Joining Zoom... admit 'Bobby (AI assistant)' from waiting room.")
        await call("join_meeting", join_args)
        await call("speak_text", {"text": ANNOUNCEMENT})
        await call("send_chat_message", {"message": ANNOUNCEMENT})
        seen = set()
        try:
            while args.transcription_approved:
                for e in parse_transcript(await call("get_transcript", {})):
                    if e["key"] in seen or e["speaker"].lower().startswith("bobby"):
                        continue
                    seen.add(e["key"])
                    low = e["text"].lower()
                    if "bobby leave" in low:
                        await call("speak_text", {"text": "Leaving now. Thanks."})
                        return
                    if "bobby" in low:
                        await call("speak_text", {"text": f"I heard you say: {e['text']}"})
                await asyncio.sleep(2)
            print("Joined, no transcription approved. Ctrl+C to leave.")
            while True:
                await asyncio.sleep(3600)
        finally:
            await call("leave_meeting", {})


def main(argv=None):
    p = argparse.ArgumentParser(description="Bobby in your own Zoom (joinly)")
    p.add_argument("zoom_url", help="https://zoom.us/j/12345678901 (your own meeting)")
    p.add_argument("--passcode", default=None, help="Meeting passcode if not in link")
    p.add_argument("--host-approved", action="store_true")
    p.add_argument("--transcription-approved", action="store_true")
    p.add_argument("--mcp-url", default="http://127.0.0.1:8000/mcp/")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args(argv)
    if urlparse(args.mcp_url).hostname not in {"127.0.0.1", "localhost", "::1"}:
        p.error("joinly MCP URL must be localhost (server has no auth)")
    url = validate_zoom_url(args.zoom_url)
    if args.dry_run:
        print(f"DRY RUN: would join {url} as {BOT_NAME!r} via {args.mcp_url}")
        print(f"Announcement: {ANNOUNCEMENT}")
        print("Host must admit Bobby from waiting room. Nothing was joined.")
        return 0
    if not args.host_approved:
        p.error("Refusing to join without --host-approved (your own meeting only)")
    try:
        asyncio.run(_run(args, url))
    except KeyboardInterrupt:
        pass
    print("Bobby has left.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
