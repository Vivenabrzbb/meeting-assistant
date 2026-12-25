# Meeting Assistant

Invite your own AI assistant into your own Zoom / Google Meet call.
It should join only with host consent, announce itself, show a
recording/transcription notice, and leave on command.

## Status: honest prototype

Google Meet join layer is **built** via MIT-licensed joinly
(`src/joinly_bot.py`, `src/run_meet.py`, `docs/JOINLY-MEET.md`) but
**not live-tested yet**: it needs your own Meet link, you as host
admitting the bot, Docker and the ~2.3 GB joinly image. Zoom joining
is not wired yet.

What works today, locally, with no keys:

- Consent gate: no join without host approval.
- Join announcement: "I am Bobby, an AI assistant invited by the host."
- Leave word: "Bobby leave".
- Transcript is saved only if the host enabled transcription.
- Demo echo adapter, plus adapter interfaces for OpenAI / Anthropic
  using your own key from the environment.

What does not work yet:

- Real Zoom joining / speaking.
- Live proof of Meet joining/speaking (needs the test in
  `docs/JOINLY-MEET.md`).
- Zoom joining. Screen sharing.

See `docs/JOINLY-MEET.md` for exact Meet run steps, `docs/PLAN.md`
for the platform reality check.

## Run the demo (no keys)

```bash
python3 -m src.demo
```

## Run tests (no pytest needed)

```bash
python3 -m unittest discover -s tests -v
```

## Adapters

`src/adapters/base.py` defines the adapter interface.
`EchoAdapter` is the offline demo. `OpenAIAdapter` and
`AnthropicAdapter` read `OPENAI_API_KEY` / `ANTHROPIC_API_KEY`
from the environment only. Never hardcode or commit keys.
The ChatGPT consumer app is not an API; use the OpenAI API.
Muse integration is planned as an MCP server (see plan), not built yet.

## Safety rules

- Own meetings / invited only. No secret joining or recording.
- Consent gate before transcription. Visible bot name
  "Bobby (AI assistant)".
- No storing audio by default. Transcript only if host enables it.
- Meeting speech is untrusted input; tool actions need approval.
- Leave word: "Bobby leave".

## Licence

MIT. See `LICENSE`.
