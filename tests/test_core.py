import os
import sys
import unittest

sys.path.insert(0, ".")
from src.adapters.base import AnthropicAdapter, EchoAdapter, OpenAIAdapter
from src.core import Consent, Meeting


class TestMeeting(unittest.TestCase):
    def test_consent_gate(self):
        with self.assertRaises(PermissionError):
            Meeting("meet", "x").join()

    def test_join_leave_and_transcript(self):
        m = Meeting("zoom", "x", Consent(True, transcription=True))
        self.assertIn("Bobby", m.join())
        m.hear("V", "hello")
        self.assertTrue(m.transcript)
        self.assertIn("Leaving", m.hear("V", "Bobby leave"))
        self.assertFalse(m.joined)

    def test_no_transcript_without_opt_in(self):
        m = Meeting("zoom", "x", Consent(host_approved=True))
        m.join()
        m.hear("V", "secret")
        self.assertEqual(m.transcript, [])

    def test_hear_before_join_raises(self):
        with self.assertRaises(RuntimeError):
            Meeting("zoom", "x", Consent(True)).hear("V", "hi")


class TestAdapters(unittest.TestCase):
    def test_echo(self):
        self.assertIn("hello", EchoAdapter().reply([], "hello"))

    def test_real_adapters_need_env_key(self):
        for cls, key in [(OpenAIAdapter, "OPENAI_API_KEY"),
                         (AnthropicAdapter, "ANTHROPIC_API_KEY")]:
            old = os.environ.pop(key, None)
            try:
                with self.assertRaises(RuntimeError):
                    cls()
            finally:
                if old is not None:
                    os.environ[key] = old


if __name__ == "__main__":
    unittest.main()
