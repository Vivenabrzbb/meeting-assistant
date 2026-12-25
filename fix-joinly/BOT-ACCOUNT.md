# Dedicated Bobby account Meet voice — v5, 25 Dec 2026

Vishnu chose this route after guest refused 4/4 (CantJoinCall)
from laptop Docker Chromium, host Open. Cloud guest joined but
mic blocked there. Voice only, no chat.

## Why profile volume was missing
Upstream joinly `browser_session.py` creates a temporary
Chromium profile and deletes it on exit — sign-in can never
stick. v5 `browser_session_v5.py`: `BOBBY_PROFILE_DIR=/profile`
Docker volume `bobby-profile`, reused, never deleted, stale
locks cleared, `--lang=en-GB`. Volume survives container
removal/recreate. Delete volume only if Bobby account changes:
`docker volume rm bobby-profile` (sign-in lost, redo signin).

## One-time sign-in (Vishnu himself, no password in chat)
No noVNC (apt install silently failed 25 Dec, nothing listened
on 6080, 'fail to connect'). `signin_server.py` uses stdlib +
Playwright already in container: persistent Chromium on /profile,
screenshot viewer served only on laptop localhost
`http://127.0.0.1:6080/`. Vishnu clicks picture, types,
creates/signs in a **dedicated Bobby Google account himself**
— never his main Vishnu account, password never in chat/code/
logs. signin.ps1 waits for /health before opening page, shows
logs if viewer never starts. Press Enter after: clean shutdown,
joinly restarted, profile saved in volume.
Google may ask phone verification for new account, or later
lock a bot-like account — that risk stays.

## Signed-in join (google_meet_v5.py)
- Guest/sign-in page detected -> honest fail "profile NOT
  signed in, run signin.ps1", no guest knock, never host account.
- Signed-in page: no name box needed, mic+camera OFF pre-join,
  Join now/Ask to join, refusal retry x2 25s apart, admit in
  lobby if shown, then unmute virtual mic for TTS voice.
- Chat disabled in controller; announcement voice speak_text.

Mock tests `test_v5.py` ALL PASS: signed-in clean join AV-off
then voice unmute; not-signed-in honest fail; CantJoin once
then joined knock 2; CantJoin x2 fail; refusal text.
Not live-tested. Sign-in viewer path mock-tested only.

## Exact steps (paste, do not read aloud)
1. Extract new fix-joinly.zip, PowerShell in inner fix-joinly:

    powershell -ExecutionPolicy Bypass -File .\apply-v5.ps1
    powershell -ExecutionPolicy Bypass -File .\signin.ps1

2. Browser opens http://127.0.0.1:6080/ — click picture, type,
   create/sign in dedicated Bobby account yourself, then
   press Enter in PowerShell when done.
3. Fresh Meet, host in call, access Open. Invite Bobby account
   email if Meet asks. Then:

    cd C:\Users\vishn\Downloads\meeting-assistant\meeting-assistant-prototype
    python -m src.run_meet https://meet.google.com/ida-tzvr-qss --host-approved --transcription-approved --brain echo

   Replace link with fresh Meet link if different.
4. Admit Bobby if lobby shows. Listen voice announcement.
   Say "Bobby, check my work", then "Bobby leave".
5. Fail: paste `docker logs --tail 160 joinly-bobby`

## Honest chance
- Signed-in dedicated account, fresh Meet, host Open: ~75-85%
  voice join (vendors call signed-in dependable route).
- Risks: new-account phone verification, Google locking
  bot-like account, sign-in viewer failing (logs shown),
  Meet still refusing automation. No chat fallback.
