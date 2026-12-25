# First real join test - what remains

Nothing here is done yet. This prototype cannot join or speak in a
real Zoom / Google Meet call today.

## Fastest path: Google Meet via joinly (own meeting only)

1. Vishnu creates his own Google Meet and is host.
2. Install/run MIT-licensed joinly locally (browser bot, MCP).
   Check its licence and current status first.
3. Connect this prototype's consent gate + adapter to joinly.
4. Bot joins with visible name "Bobby (AI assistant)", host admits it.
5. Bot announces itself. Host says the leave word; bot leaves.
6. Only then test wake word, speech-to-text and text-to-speech.
7. Record: join time, announcement heard, leave worked, no transcript
   saved unless host enabled it. Delete test data after.

Needs from Vishnu: a Meet link he hosts, permission to admit the bot,
and a local machine/browser for joinly. No customer or employer
meeting, no secret recording.

## Zoom path

- Listen/transcribe: Zoom RTMS, paid Developer Pack, app setup.
- Speaking participant: Meeting SDK with on-behalf-of token; the
  meeting owner must be in the call; app review/policy applies.
Needs: Zoom developer app, RTMS/SDK approval, paid pack decision.

## Google Meet official path

No official speaking-bot API. Official REST API can create/configure
meetings and fetch recording/transcript artifacts after the call.
That gives summaries, not a live speaking assistant.

## Brain

- Muse: expose this as an MCP server Muse can connect to (not built).
- ChatGPT: OpenAI API key adapter (interface built, untested live).
- Keys stay in local environment only, never in git or chat.
