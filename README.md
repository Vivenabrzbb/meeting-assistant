# Meeting Assistant (prototype, not published)

Invite your own AI assistant into your own Zoom / Google Meet call.
It joins only with host consent, announces itself, shows recording/transcription
notice, and can leave on command. Works with pluggable adapters
(Muse, ChatGPT/OpenAI, or any OpenAI-compatible model) — bring your own key.

## Status
Local prototype. No meeting platform credentials included. Zoom/Meet joining
requires official SDK/API approval for your app; see docs/PLAN.md.

## Run demo (no keys)
python3 -m src.demo

## Safety rules
- Own meetings / invited only. No secret joining or recording.
- Consent gate before transcription. Visible bot name "Bobby (AI assistant)".
- No storing audio by default. Transcript only if host enables.
- Leave word: "Bobby leave".
