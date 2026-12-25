# Plan (research 24 Dec 2026)

## Reality check
- Zoom listen/transcribe: official RTMS (no bot participant), paid Developer Pack,
  ~$0.01-0.02/min reported, verify. Speaking participant: Meeting SDK OBF token,
  owner must be in meeting, app review/policy risk.
  https://developers.zoom.us/docs/meeting-sdk/auth/rtms/
  https://developers.zoom.us/docs/meeting-sdk/auth/obf/
- Google Meet: no GA official speaking-bot API. REST API = create/configure,
  auto recording/transcription/smart notes, fetch artifacts after.
  Media API deprecated 28 Oct 2026, off 15 Jan 2027 — do not build on it.
  https://developers.google.com/workspace/meet/release-notes
  https://developers.google.com/workspace/meet/api/guides/artifacts
- Fastest speaking prototype: MIT joinly (MCP, Meet/Zoom/Teams browser bot)
  or Apache-2.0 Vexa self-host. Avoid ELv2 Attendee/MeetingBaaS for hosted service.
  https://github.com/joinly-ai/joinly

## Architecture: body vs brain
MeetingTransport (Zoom RTMS/SDK, Meet REST/joinly, local capture)
 -> VoiceSession (VAD, STT, wake word "Bobby", barge-in)
 -> BrainAdapter (Muse via MCP custom connector; OpenAI Realtime/ChatGPT API;
    Claude/Gemini/local cascade) -> intents speak/chat/show/tool
 -> TTS/virtual mic. Tool gateway MCP, approval for sends/deletes/payments.

Muse personal agent: expose this as remote MCP server, Muse connects.
ChatGPT consumer app != API; use OpenAI API key (user's own).

## Phases
1. Local demo (done): consent gate, join/leave, transcript, echo adapter.
2. joinly local + Muse MCP, wake-word, own Meet test.
3. Zoom RTMS transcript -> summary/actions panel.
4. Meet REST auto-transcript fetch + summary.
5. OpenAI Realtime fast voice seat + Muse slow brain.
6. Only then GitHub publish (MIT), README, consent/privacy, no keys.

## Consent
Host invites, bot named "Bobby (AI assistant)", announces, recording notice,
leave word, no audio stored default, transcript opt-in, retention/delete,
meeting speech = untrusted (prompt injection), tools approval-gated.
