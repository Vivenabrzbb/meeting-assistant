# Why Bobby joined but did not speak (25 Dec 2026, checked properly)

1. Timeline: Vishnu joined test 02:20 GMT was BEFORE segments-parser
   fix pushed 02:23, and without --voice-test (wake word "Bobby"
   required). Controller parsed transcript/utterances; real joinly
   get_transcript returns {"segments":[...]} compacted. Polling saw
   nothing -> never replied. Fixed + voice-test flag.
2. Muted TTS: upstream joinly speak_text only plays TTS into virtual
   mic (PULSE_SOURCE pipe-source); it does NOT unmute Meet.
   v5 turned mic OFF prejoin, unmute click was silent-suppressed
   (no verification, no dialog dismiss). If click missed, TTS played
   to virtual mic while Meet muted = nobody hears.
   Fix: controller calls unmute_yourself before every speak;
   v5 unmute dismisses dialogs, verifies mic ON, raises honestly.
3. Interrupted TTS swallowed: upstream speech controller aborts
   speak_text when VAD hears speech (no_speech_event cleared);
   server returns "Interrupted by detected speech..." not error;
   controller ignored result. Reply vanished if Vishnu still talking.
   Fix: log speak result, retry once after 1.5s.
4. compact() merges segments (same start, text grows): dedupe now
   start|speaker + suffix, no duplicate/missed replies.
Proof: 18 controller tests + v5 mock ALL PASS. Real voice proof
only on laptop (signed-in profile + container there); not claimed here.
