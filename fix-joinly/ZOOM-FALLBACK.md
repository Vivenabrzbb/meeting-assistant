# Bobby in your own Zoom (joinly fallback) — 25 Dec 2026

joinly supports Zoom: browser web-client join, name field, optional
passcode, waiting room. Same local server, no keys for echo.
Some joinly features (chat history/participants) may be limited on
Zoom; join/speak/transcript/leave are the test.

## Steps (Vishnu)
1. joinly container running localhost:
   docker run --rm -p 127.0.0.1:8000:8000 ghcr.io/joinly-ai/joinly:latest
2. Create own Zoom meeting, start as host. Waiting room ON is fine.
   Copy invite link (keep pwd= part if present).
3. In meeting-assistant-prototype folder, dry-run:
   python -m src.run_zoom "PASTE_ZOOM_LINK" --dry-run
4. Real join:
   python -m src.run_zoom "PASTE_ZOOM_LINK" --host-approved --transcription-approved
   Passcode separate? add: --passcode YOURPASSCODE
5. Admit "Bobby (AI assistant)" from waiting room.
6. Say "Bobby, check my work" (echo reply), then "Bobby leave".
   Ctrl+C also leaves.

Honest chance tonight: ~55-65%. Zoom web guest join is usually
easier than Meet guest, but Zoom can show captcha/sign-in or block
browser bot; host must admit. Not live-tested yet.
