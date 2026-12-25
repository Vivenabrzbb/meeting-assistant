# Joinly Google Meet join fix — 25 Dec 2026

## What failed
`google_meet.py:50 name_field.fill` timed out waiting for
`get_by_placeholder(name)`. Current upstream joinly (v0.5.4, HEAD
4ea1259) still has exactly that one selector — no upstream fix.

Meet no longer always shows a placeholder name box to a signed-out
guest browser. It may show an aria-label/label input, a signed-in
style Join page, or a sign-in/blocked wall. Original code also only
waited 10s for host admission.

## Patch (google_meet.py, join() only, rest unchanged)
1. Waits domcontentloaded + networkidle, dismisses dialogs/cookies.
2. Real page 25 Dec 2026 shows "Continue as guest" / "Or sign in
   to join" / "Sign in with Google" with NO name field yet.
   Patch clicks Continue as guest first (button role, text
   fallback), waits, then looks for name field.
3. Tries name field 5 ways: placeholder, label, textbox role,
   aria-label/placeholder/name input, any visible text input.
4. No name box: logs URL + page text, fails honestly if sign-in/
   blocked wall; tries Join anyway if Join/Ask to join is present.
5. Join button: Ask to join / Join now / Join meeting / Join,
   fallback old selector.
6. Host admission wait 10s -> 90s. Logs page text on failure.

## Apply (PowerShell, paste)
Download fix-joinly.zip, extract, open PowerShell in that folder:

    .\apply.ps1

If PowerShell blocks script:

    powershell -ExecutionPolicy Bypass -File .\apply.ps1

It copies patched file into running container + restarts it.
Patch survives restart, not container removal. Re-run after any
fresh `docker run`. Server stays `127.0.0.1:8000` only, no keys.

Permanent option: build own image:
Dockerfile in this folder, then
`docker build -t joinly-bobby .` and run that image instead.

## Then test
Stay in Meet as host. Host controls: quick access ON,
anyone with link can ask to join.

    python -m src.run_meet https://meet.google.com/nff-nkqo-esr --host-approved --transcription-approved --brain echo

Admit "Bobby (AI assistant)" within 90s. Say "Bobby, check my work",
then "Bobby leave".

If fails: `docker logs --tail 60 <container>` — patched code logs
`[joinly-patch] page text:` showing exactly what Meet showed.

## Honest limit
Guest join without Google account is still allowed by Google when
host permits it, but some meetings/orgs require sign-in, and Google
can challenge/block a bot browser with a sign-in wall no selector
patch can pass. If page text says sign in / can't join, patch will
report that clearly but cannot join. Next route then: signed-in bot
session (own Google account in browser profile) or Zoom test.
Not live-tested against Meet — mock tests only (test_patch.py, 6/6,
including Continue-as-guest flow).

## v3 — 25 Dec 2026 redirect to marketing page
Real run: clicked Continue as guest, then URL became
workspace.google.com/products/meet/ (marketing), not joined 90s.
v3: logs every step (url/title/buttons), screenshot+html saved to
/tmp/joinly-meet-*.png/.html in container on failure, detects
redirect off meet.google.com immediately, retries once with
?authuser=0, polls name field ~16s, exact Ask to join/Join only
(no broad join fallback), dropped any-visible-text input.
Mock tests 7/7 incl. redirect-retry. Chance tonight ~35-45%:
redirect may be Google blocking guest bot, then no selector fixes.
Get debug files: docker cp <cid>:/tmp .  (copies png/html out)
Zoom fallback: docs/ZOOM-FALLBACK.md, src/run_zoom.py, ~55-65%.
