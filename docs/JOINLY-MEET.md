# Bobby in your own Google Meet (joinly)

Real join layer, built 24 Dec 2026. **Not live-tested yet**: it needs
Vishnu's own Meet link, Vishnu as host admitting the bot, Docker, and
the ~2.3 GB joinly image. Nobody has joined any meeting with this.

joinly (https://github.com/joinly-ai/joinly, MIT) runs a browser bot
with Whisper STT + Kokoro TTS in Docker and exposes MCP tools:
`join_meeting`, `speak_text`, `send_chat_message`, `get_transcript`,
`leave_meeting`. Our controller (`src/joinly_bot.py`) adds the consent
gate, AI announcement, wake word, leave word and transcript rules.

## Safety first

- Your own meeting only. You are host. Tell everyone Bobby is AI.
- joinly's MCP server has **no authentication**. Bind it to
  `127.0.0.1` only (commands below do). Never expose port 8000.
- No keys in chat/git. LLM key goes in your local `.env` only.
  Echo brain needs no key at all.
- Transcript is fetched/saved only with `--transcription-approved`.

## Exact run steps (Vishnu's laptop)

1. Install Docker Desktop, start it.
2. In this repo folder, create `.env` for joinly's client brain
   (skip values you do not use; echo brain in our controller needs
   none, but joinly's own client is not used in server mode):

   ```bash
   # .env  (local only, never commit)
   JOINLY_LLM_PROVIDER=openai
   JOINLY_LLM_MODEL=gpt-4o
   OPENAI_API_KEY=<your key, typed by you>
   ```

3. Pull and start the joinly server (localhost only):

   ```bash
   docker pull ghcr.io/joinly-ai/joinly:latest
   docker run --env-file .env -p 127.0.0.1:8000:8000 ghcr.io/joinly-ai/joinly:latest
   ```

4. In a second terminal, install our MCP client dependency:

   ```bash
   pip install -r requirements-joinly.txt
   ```

5. Create your own Google Meet, join it yourself as host, copy link.
6. Dry-run first (joins nothing):

   ```bash
   python3 -m src.run_meet https://meet.google.com/abc-defg-hij --dry-run
   ```

7. Real test join:

   ```bash
   python3 -m src.run_meet https://meet.google.com/abc-defg-hij \
     --host-approved --transcription-approved --brain echo
   ```

8. In Meet, admit **"Bobby (AI assistant)"** from the lobby.
   Bobby announces itself by voice and chat.
9. Say: "Bobby, check my work" — echo reply expected.
   Then say: **"Bobby leave"** — Bobby should say goodbye and leave.
   Ctrl+C in the terminal also leaves.
10. Optional real brain: `--brain openai` with `OPENAI_API_KEY` in
    your environment, or `--brain anthropic` likewise.
    Optional transcript: add `--save-transcript transcript.json`.

## If it fails

- Bot stuck in lobby: host must admit it; check Meet host controls.
- Connection refused on 8000: joinly container not running, or port
  bound differently. Check `docker ps`.
- No voice: check joinly container logs; TTS/STT models download on
  first start. Try `-v` verbose flag on the docker run.
- Google may challenge the browser bot login; joinly joins as guest
  with the participant name. If Meet blocks guests, allow guest join
  in host controls for this test meeting only.

## Honest limits

- Browser-bot joining is not an official Google API; Google can
  change Meet and break it. Own/invited meetings only.
- STT/TTS quality and latency unproven until the live test above.
- Zoom is not wired here; joinly supports it too, same controller
  shape, but Meet is first as agreed.
