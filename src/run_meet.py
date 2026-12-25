"""Run Bobby in Vishnu's own Google Meet via a local joinly server.

Exact steps: docs/JOINLY-MEET.md. This joins a real meeting only when
run with a Meet link AND --host-approved. --dry-run joins nothing.
"""
import argparse
import asyncio
import json
import sys

from src.adapters.base import AnthropicAdapter, EchoAdapter, OpenAIAdapter
from src.joinly_bot import ANNOUNCEMENT, BOT_NAME, BobbyJoinlyBot, McpHttpTransport, validate_meet_url

BRAINS = {"echo": EchoAdapter, "openai": OpenAIAdapter, "anthropic": AnthropicAdapter}


def main(argv=None):
    p = argparse.ArgumentParser(description="Bobby in your own Google Meet (joinly)")
    p.add_argument("meet_url", help="https://meet.google.com/abc-defg-hij (your own meeting)")
    p.add_argument("--host-approved", action="store_true",
                   help="You are the host and approve Bobby joining")
    p.add_argument("--transcription-approved", action="store_true",
                   help="Approve live transcription (needed for 'Bobby leave' / replies)")
    p.add_argument("--save-transcript", metavar="PATH",
                   help="Save transcript JSON here (requires --transcription-approved)")
    p.add_argument("--brain", choices=sorted(BRAINS), default="echo")
    p.add_argument("--snapshot-approved", action="store_true",
                   help="Approve one screen snapshot when you say 'Bobby, look' (not stored)")
    p.add_argument("--voice-test", action="store_true",
                   help="Any speech triggers voice reply (no wake word), log transcript")
    p.add_argument("--mcp-url", default="http://127.0.0.1:8000/mcp/")
    p.add_argument("--dry-run", action="store_true", help="Print the plan, join nothing")
    args = p.parse_args(argv)

    url = validate_meet_url(args.meet_url)
    if args.save_transcript and not args.transcription_approved:
        p.error("--save-transcript requires --transcription-approved")
    if args.dry_run:
        print(f"DRY RUN: would join {url} as {BOT_NAME!r} via {args.mcp_url}")
        print(f"Announcement: {ANNOUNCEMENT}")
        print(f"Brain: {args.brain}; transcription approved: {args.transcription_approved}; snapshot approved: {args.snapshot_approved}")
        print("Host must admit Bobby from the lobby. Nothing was joined.")
        return 0
    if not args.host_approved:
        p.error("Refusing to join without --host-approved (your own meeting only)")

    async def _run():
        async with McpHttpTransport(args.mcp_url) as transport:
            bot = BobbyJoinlyBot(
                transport=transport,
                adapter=BRAINS[args.brain](),
                host_approved=True,
                transcription_approved=args.transcription_approved,
                voice_test=args.voice_test,
                snapshot_approved=args.snapshot_approved,
            )
            print("Joining... admit 'Bobby (AI assistant)' from the lobby.")
            print("Voice-test ON: any speech -> Bobby voice reply. Talk normally."
                  if args.voice_test else "Say 'Bobby ...' for reply.")
            print("Say 'Bobby leave' to end, or Ctrl+C here.")
            try:
                await bot.run(url)
            except KeyboardInterrupt:
                await bot.leave()
            if args.save_transcript:
                with open(args.save_transcript, "w", encoding="utf-8") as fh:
                    json.dump(bot.saved_transcript, fh, indent=2)
                print(f"Transcript saved: {args.save_transcript}")
            print("Bobby has left.")

    asyncio.run(_run())
    return 0


if __name__ == "__main__":
    sys.exit(main())
