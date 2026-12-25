# Voice-only Meet Bobby — v4, 25 Dec 2026

No chat. Bobby speaks by voice in Meet, hears by joinly STT
(Whisper), replies by TTS (Kokoro) into the virtual mic.

## Why laptop guest was blocked, cloud guest worked
Live facts: cloud Chrome guest joined dsq-odbq-opk, captions heard
Vishnu, mic permission blocked there. Laptop joinly typed the name,
clicked Join now, Google showed "You can't join this video call"
with host access Open.

That page is Google refusing the guest join itself
(CantJoinCall in bot-vendor docs), before any lobby. Host cannot
admit a knock Google already refused. Differences that matter:
- Cloud: real Chrome, existing profile/cookies, mic/camera off,
  UK-region session. Joined first try.
- Laptop joinly: Docker Chromium, fresh profile every run, no
  cookies, container timezone/locale likely UTC/en-US while IP is
  UK, virtual mic + virtual camera ON at pre-join, instant
  fill() typing, and v3 retried immediately with ?authuser=0
  (attempt 2 died instantly in the log).
- Repeated rapid knocks make refusal more likely, not less.

Vendor evidence (MeetStream, Meeting BaaS, Vexa docs, checked
25 Dec 2026): this refusal is often temporary; retrying up to
3 more times recovers most joins; matching browser timezone and
language to the join region helps; a signed-in dedicated bot
account is judged differently and is the dependable route.

## v4 fix (google_meet_v4.py + apply-v4.ps1)
1. Up to 4 knocks, 25s apart, same clean URL. No authuser retry.
2. Refusal page detected in seconds, not after 90s.
3. Mic + camera OFF pre-join (like cloud guest); unmute virtual
   mic only after joining, so TTS voice is heard.
4. Human-paced name typing.
5. Container env TZ=Europe/London, LANG/LANGUAGE=en_GB.
6. Chat disabled in controller and in src/joinly_bot.py
   announcement (voice speak_text only).

Mock tests: test_v4.py — clean join, refusal x2 then joined on
knock 3, honest failure after 4 knocks. All pass. Not live-tested.

## Exact steps tonight (paste, do not read aloud)
1. Wait 5 minutes with no join attempts (cooldown after refusals).
2. Fresh Meet, host in call, access Open. Send Bobby the link.
3. Extract new fix-joinly.zip, PowerShell in inner fix-joinly:

    powershell -ExecutionPolicy Bypass -File .\apply-v4.ps1

4. In prototype folder, join (replace link if fresh one differs):

    cd C:\Users\vishn\Downloads\meeting-assistant\meeting-assistant-prototype
    python -m src.run_meet https://meet.google.com/dsq-odbq-opk --host-approved --transcription-approved --brain echo

5. Bobby knocks up to 4 times over ~2 minutes. Admit if lobby
   shows. Listen for voice announcement. Say "Bobby, check my
   work", then "Bobby leave".
6. If all 4 knocks refused, paste: docker logs --tail 160 joinly-bobby

## Provider context patch (if v4 knocks still refused)
Browser context is created by joinly's browser provider, not this
controller. In that provider's new_context call, set:
locale="en-GB", timezone_id="Europe/London",
viewport={"width":1280,"height":720},
permissions=["microphone","camera"],
extra_http_headers={"Accept-Language":"en-GB,en;q=0.9"}.
Launch args: --use-fake-ui-for-media-stream (auto-grant mic),
--autoplay-policy=no-user-gesture-required, --lang=en-GB.
Do NOT add --use-fake-device-for-media-stream: that replaces the
PulseAudio virtual mic with a beep and kills TTS voice.
Persistent profile volume for cookies/consent also helps; do not
fake user-agent or mask automation signals.

## If guest still refused: signed-in bot account (best chance)
Dedicated Google account only for Bobby (never Vishnu's account),
signed in once in a persistent browser profile inside the
container, invited to the meeting. Google judges signed-in bots
differently; vendors call this the dependable route. Account
creation/sign-in is Vishnu's step; Bobby never asks password in
chat. Risk: Google may lock a bot-like account.

## Captions-to-TTS alternative (cloud guest already in)
Captions already hear Vishnu in the cloud guest; only its mic is
blocked. A getUserMedia shim (WebAudio MediaStreamDestination +
decoded TTS audio) injected before Meet loads could give that
guest a synthetic mic. The current cloud browser cannot inject
init scripts or grant mic permission, so this needs a laptop
Chrome extension/profile route — not tonight's fastest path.
Joinly v4 already has real STT/TTS/virtual mic; only the knock
is blocked, so v4 first.

## Honest chance tonight
- v4 guest, fresh Meet after cooldown: ~50-60% voice join.
- Same meeting immediately after many refusals: lower, ~30%.
- Dedicated signed-in bot account: ~75-85%, needs setup time.
- No chat-only fallback is offered, per Vishnu.
