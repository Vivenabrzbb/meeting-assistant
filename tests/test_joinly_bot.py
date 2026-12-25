import asyncio
import unittest

from src.adapters.base import EchoAdapter
from src.joinly_bot import BobbyJoinlyBot, parse_transcript, validate_meet_url

MEET = "https://meet.google.com/abc-defg-hij"


class FakeTransport:
    def __init__(self, transcript=None):
        self.calls = []
        self.transcript = transcript or []

    async def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if name == "get_transcript":
            return {"transcript": self.transcript}
        return {"status": "ok"}

    def names(self):
        return [n for n, _ in self.calls]


def make_bot(transport, **kw):
    kw.setdefault("host_approved", True)
    kw.setdefault("transcription_approved", True)
    return BobbyJoinlyBot(transport=transport, adapter=EchoAdapter(),
                          poll_seconds=0, **kw)


class TestValidate(unittest.TestCase):
    def test_good_meet_url(self):
        self.assertEqual(validate_meet_url(MEET), MEET)

    def test_rejects_other_sites_and_http(self):
        for bad in ["https://zoom.us/j/123", "http://meet.google.com/abc-defg-hij",
                    "https://meet.google.com.evil.example/abc-defg-hij",
                    "https://meet.google.com/"]:
            with self.assertRaises(ValueError):
                validate_meet_url(bad)


class TestBot(unittest.TestCase):
    def test_no_join_without_host_consent(self):
        bot = make_bot(FakeTransport(), host_approved=False)
        with self.assertRaises(PermissionError):
            asyncio.run(bot.join(MEET))

    def test_join_announces_by_voice_only(self):
        t = FakeTransport()
        asyncio.run(make_bot(t).join(MEET))
        self.assertEqual(t.names(), ["join_meeting", "speak_text"])
        self.assertEqual(t.calls[0][1]["participant_name"], "Bobby (AI assistant)")
        self.assertIn("AI assistant", t.calls[1][1]["text"])

    def test_leave_word_leaves(self):
        t = FakeTransport([{"speaker": "Vishnu", "text": "Bobby leave", "timestamp": "1"}])
        bot = make_bot(t)
        asyncio.run(bot.run(MEET, max_polls=3))
        self.assertIn("leave_meeting", t.names())
        self.assertFalse(bot.joined)

    def test_wake_word_replies_and_ignores_own_speech(self):
        t = FakeTransport([
            {"speaker": "Bobby (AI assistant)", "text": "Bobby leave", "timestamp": "1"},
            {"speaker": "Vishnu", "text": "Bobby, check my work", "timestamp": "2"},
        ])
        bot = make_bot(t)
        asyncio.run(bot.join(MEET))
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        self.assertTrue(bot.joined)

    def test_no_transcript_fetch_without_approval(self):
        t = FakeTransport([{"speaker": "Vishnu", "text": "Bobby leave", "timestamp": "1"}])
        bot = make_bot(t, transcription_approved=False)
        asyncio.run(bot.join(MEET))
        self.assertIsNone(asyncio.run(bot.poll_once()))
        self.assertNotIn("get_transcript", t.names())
        self.assertEqual(bot.saved_transcript, [])


    def test_voice_test_any_speech_replies_real_segments(self):
        t = FakeTransport()
        t.transcript = [{"text": "hello there", "start": 1.2, "end": 2.0,
                         "speaker": "Vishnu Narravula", "role": "participant"}]
        # real joinly shape
        orig = t.call_tool
        async def call(name, args):
            if name == "get_transcript":
                t.calls.append((name, args)); return {"segments": t.transcript}
            return await orig(name, args)
        t.call_tool = call
        bot = make_bot(t, voice_test=True)
        asyncio.run(bot.join(MEET))
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        speaks = [a["text"] for n, a in t.calls if n == "speak_text"]
        self.assertIn("hello there", speaks[-1])


class TestParse(unittest.TestCase):
    def test_real_joinly_segments(self):
        out = parse_transcript({"segments": [
            {"text": "hi", "start": 0.5, "speaker": "Vishnu", "role": "participant"}]})
        self.assertEqual(out[0]["text"], "hi")
        self.assertEqual(out[0]["role"], "participant")

    def test_shapes(self):
        self.assertEqual(len(parse_transcript('[{"speaker":"A","text":"hi"}]')), 1)
        self.assertEqual(parse_transcript("not json"), [])
        self.assertEqual(parse_transcript({"utterances": [{"name": "A", "utterance": "yo"}]})[0]["text"], "yo")


if __name__ == "__main__":
    unittest.main()
