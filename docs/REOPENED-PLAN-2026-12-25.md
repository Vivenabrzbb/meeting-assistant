# Meeting assistant reopened — research + build plan (25 Dec 2026)

Status: PLAN ONLY. Nothing here is claimed working live.
Vishnu ask: separate Bobby (AI) participant in his own 1:1 Google
Meet/Zoom, same avatar/emoji, speaks by voice like Muse voice chat,
sees his screen share and answers about it (startup work review,
mistakes), optionally acts on his own VM under his guidance, major
actions ask permission first.

## What exists today (checked in repo, 25 Dec 2026)

- `src/joinly_bot.py` controller: consent gate, Meet URL validation,
  voice-only announcement, wake word "Bobby", "Bobby leave",
  unmute-before-speak + interrupted-TTS retry, transcript segment
  parsing/dedupe, localhost-only MCP guard. Chat disabled.
- Brain adapters: echo (offline), OpenAI/Anthropic text via env key.
  This is NOT Muse and NOT Muse's voice. Kokoro TTS in joinly.
- `fix-joinly/` v4 guest retry + v5 dedicated-account persistent
  profile. Mock tests only.
- Live history: guest joins refused 4/4 on laptop; cloud guest joined
  but mic blocked; dedicated-account v5 joined ~02:20 GMT 25 Dec but
  did not speak (parser/wake-word/muted-TTS causes, see WHY-SILENT.md,
  fixes pushed after). Joined != voice success. No live voice proof yet.
- Tests re-run 25 Dec 2026 in Bobby workspace:
  `python3 -m unittest discover -s tests` -> 18 tests OK.
  These are MOCK tests. No container, no Meet, no real voice.

## Research findings (25 Dec 2026)

1. Screen seeing: joinly MCP already exposes `get_video_snapshot`
   ("get an image from current meeting, e.g. view a current
   screenshare"), plus join/leave/speak/chat/transcript/participants.
   Camera + bot screen-share are roadmap, not shipped.
   Source: joinly README (raw.githubusercontent.com/joinly-ai/joinly).
   => Our controller just never calls it. Snapshot is a still image,
   not continuous video. Design: snapshot on question ("Bobby, look")
   + optional slow poll (e.g. every 10-20s while sharing) sent to a
   vision-capable brain. Must tell Vishnu snapshots leave the laptop
   if a cloud vision model is used; local vision model = private but
   weaker/slower on his laptop.
2. Google Meet official: no GA speaking-bot API. Meet Media API
   deprecated 28 Oct 2026, endpoints off 15 Jan 2027. REST API =
   post-meeting artifacts only. => Browser bot (joinly/Vexa) is the
   only practical live Meet route; Google can refuse/break it.
3. Zoom official: RTMS streams audio/video/transcript/chat/screen
   share to your server, NO bot participant, receive-only (cannot
   speak back), paid Developer Pack credits, host/admin enable.
   Speaking participant = Meeting SDK bot, OBF token, owner in
   meeting, app-review/policy risk. => Zoom speaking Bobby still
   means a bot (joinly Zoom web join or Meeting SDK), RTMS only if
   listen+see without speaking is ever acceptable. It is not, per ask.
4. Vexa (Apache-2.0, self-host): speak/chat/share-screen/avatar API.
   Their own issue #120: virtual camera/avatar only partially works
   in Meet (replaceTrack success, Meet does not reliably display).
   Heavier stack (compose/Helm, transcription token or GPU).
   => Backup body if joinly voice join keeps failing; not first move.
5. Avatar/emoji tile: simplest reliable route = dedicated Bobby
   Google account profile picture set to Bobby avatar/emoji, camera
   OFF in Meet -> tile shows avatar + name "Bobby (AI assistant)".
   Animated/virtual camera is unreliable (Vexa evidence) and joinly
   camera is roadmap. Do not promise animated avatar.
6. Voice "like now": Muse voice itself is not exportable to a Meet
   bot. Options, honest tradeoff:
   a. Text brain (Claude/OpenAI API) + Kokoro TTS: keeps reasoning,
      voice is robotic, latency = STT + LLM + TTS (seconds).
   b. Realtime speech model (OpenAI Realtime / Gemini Live): natural
      fast voice + vision snapshots, but it is not Muse, no Muse
      memory/goQuid context unless we inject it, per-minute cost,
      key/account needed. Brain swap must be labelled honestly.
   c. Hybrid: realtime voice front-end for talk, Muse (via MCP
      connector, if/when available) as slow tool brain. Most complex.
   Recommendation: prove (a) end-to-end first (already built), then
   Vishnu chooses (b) voice quality vs Muse identity. Never claim
   realtime model "is Bobby/Muse" without that disclosure.

## Architecture (target)

Meet/Zoom <- joinly container on Vishnu laptop (dedicated Bobby
account profile, avatar pic, camera off, virtual mic TTS, Whisper STT)
  -> controller (this repo): consent, wake/leave, snapshot trigger,
     permission gate, audit log
  -> BrainAdapter: text+vision model (snapshot image + transcript)
  -> optional VM gateway (separate, on Vishnu VM only, see below)

Screen flow: Vishnu shares screen -> says "Bobby, look at this" ->
controller calls get_video_snapshot -> image + question to vision
brain -> spoken answer. No snapshot stored by default; save only on
explicit ask. Announce in meeting when snapshot taken.

## VM access + permission tiers (design, not built)

- Gateway runs on Vishnu's VM, localhost/Tailscale only, token auth,
  never public. Meeting speech is untrusted input (prompt injection):
  anyone in call could say "Bobby delete..."; 1:1 own meeting only,
  plus speaker check where possible.
- Tier 0 read-only (list files, read logs, git status/diff): allowed
  in session after Vishnu enables VM mode by voice + tap.
- Tier 1 write in sandbox folder / git branch (edit, test, commit to
  branch): ask each time, show diff summary by voice, tap to approve
  (voice "yes" alone is spoofable by recording/other speaker).
- Tier 2 major (delete, send email/message, push to main, deploy,
  install software, admin/sudo, payments, credentials): explicit
  approval card/tap on phone, exact command shown, audit log entry.
  Never passwords/OTP/secrets by voice or chat.
- Kill switch: "Bobby stop" + phone button; session auto-expires;
  full audit log Vishnu can read/delete.

## Build order (each step real proof before next claim)

1. Voice proof first (blocks everything): fresh Meet, dedicated
   account signed in (profile check first), controller --voice-test,
   success = announcement heard, Vishnu speaks, Bobby replies by
   voice, "Bobby leave" works. Record result honestly either way.
   Commands in document/plain chat, never read aloud. GitHub pull
   only, no zip reinstall.
2. Snapshot wiring: controller `look` intent -> get_video_snapshot
   -> vision adapter; mock tests + then live: Vishnu shares a dummy
   screen with known text, Bobby reads it back by voice. That read-
   back is the proof; no claim before it.
3. Avatar tile: set dedicated account profile picture; verify tile
   in live test screenshot (Vishnu confirms).
4. Brain choice: Vishnu picks Kokoro text brain vs realtime voice
   (cost/identity tradeoff above). Only then wire it.
5. VM gateway read-only tier, then tier 1/2 approvals. Separate
   security review before any write access.
6. Zoom: same joinly body test after Meet voice proof; RTMS only if
   listen-only mode ever wanted.

## Limits to state every time

- No official Meet speaking API; browser bot can be refused/locked.
- Snapshot seeing, not continuous watching; small text may be unread.
- Voice latency/quality unproven until step 1 passes live.
- Cloud brain/vision = screen+speech leave laptop; local = private,
  weaker. Vishnu chooses knowingly.
- Own/invited 1:1 meetings only, AI announced, no secret recording,
  transcript/snapshots opt-in, delete on ask.
