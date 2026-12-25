# Live voice + snapshot proof — commands (25 Dec 2026)

Status: NOT live-proven. Mock tests only (21 pass in Bobby workspace).
Success = announcement heard, Vishnu speaks, Bobby replies by voice,
"Bobby leave" works. Then snapshot: share a dummy screen with known
text, say "Bobby, look at this", Bobby reads it back by voice.
Echo brain cannot see: it only confirms snapshot received. Vision
brain (openai/anthropic key in your local environment only, never
chat/git) is needed for read-back; snapshot then leaves the laptop
to that provider. Snapshot is a still image, not continuous watching,
announced before capture, never stored by the controller.
Muse's own voice cannot be exported into Meet; Kokoro TTS voice.
No official Meet speaking-bot API; Google can refuse the browser bot.
Own 1:1 meeting only, AI announced, no chat.

## Commands (PowerShell on Vishnu laptop, paste — do not read aloud)

```powershell
cd C:\Users\vishn\Downloads\meeting-assistant-git
git pull
cd fix-joinly
powershell -ExecutionPolicy Bypass -File .\apply-v5.ps1
powershell -ExecutionPolicy Bypass -File .\signin.ps1
```

Sign in the dedicated Bobby account yourself in the local viewer
page that opens (http://127.0.0.1:6080/ - click picture, then type;
no noVNC any more), press Enter in PowerShell after. Never your
main account, password never in chat.

Fresh Meet, you host, access Open, stay in call. Then:

```powershell
cd C:\Users\vishn\Downloads\meeting-assistant-git
python -m src.run_meet https://meet.google.com/abc-defg-hij --host-approved --transcription-approved --snapshot-approved --brain echo --voice-test
```

Replace the link with your fresh Meet link. Admit Bobby if lobby
shows. Listen for announcement. Say: hello Bobby can you hear me.
Share dummy screen, say: Bobby, look at this. Then: Bobby leave.

If silent/fails, paste PowerShell output plus:

```powershell
docker logs --tail 80 joinly-bobby
```
