import asyncio
import unittest

from src.adapters.base import EchoAdapter
from src.joinly_bot import (BobbyJoinlyBot, McpHttpTransport,
                            _parse_mcp_body, parse_transcript,
                            validate_meet_url)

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
        self.assertEqual(t.names(), ["join_meeting", "unmute_yourself", "speak_text"])
        self.assertEqual(t.calls[0][1]["participant_name"], "Bobby (AI assistant)")
        self.assertIn("AI assistant", t.calls[2][1]["text"])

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


class TestSpeakRetry(unittest.TestCase):
    def test_interrupted_speak_retries_once(self):
        class T(FakeTransport):
            def __init__(self):
                super().__init__(); self.n=0
            async def call_tool(self, name, arguments):
                self.calls.append((name, arguments))
                if name=="speak_text":
                    self.n+=1
                    return "Interrupted by detected speech. Spoken until now: \"...\"" if self.n==1 else "Finished speaking."
                return "Unmuted yourself."
        t=T(); bot=make_bot(t); bot.joined=True
        import src.joinly_bot as jb
        orig=jb.asyncio.sleep
        async def nosleep(_): pass
        jb.asyncio.sleep=nosleep
        try:
            r=asyncio.run(bot.speak("hello bro"))
        finally:
            jb.asyncio.sleep=orig
        self.assertEqual(r, "Finished speaking.")
        self.assertEqual(t.names().count("speak_text"), 2)
        self.assertEqual(t.names().count("unmute_yourself"), 2)

    def test_compact_growth_no_duplicate_reply(self):
        t=FakeTransport()
        bot=make_bot(t, voice_test=True)
        asyncio.run(bot.join(MEET))
        t.transcript=[{"speaker":"Vishnu","text":"hello","start":1.0,"role":"participant"}]
        # FakeTransport wraps as {"transcript": [...]}
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        self.assertIsNone(asyncio.run(bot.poll_once()))
        t.transcript=[{"speaker":"Vishnu","text":"hello again bro","start":1.0,"role":"participant"}]
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")


class TestSnapshot(unittest.TestCase):
    def _bot(self, transcript_text, **kw):
        t = FakeTransport([{"speaker": "Vishnu", "text": transcript_text,
                            "timestamp": "1"}])
        orig = t.call_tool
        async def call(name, args):
            if name == "get_video_snapshot":
                t.calls.append((name, args)); return "DUMMY-BASE64"
            return await orig(name, args)
        t.call_tool = call
        bot = make_bot(t, **kw)
        asyncio.run(bot.join(MEET))
        return t, bot

    def test_look_approved_snapshots_announces_no_store(self):
        t, bot = self._bot("Bobby, look at this", snapshot_approved=True)
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        self.assertIn("get_video_snapshot", t.names())
        speaks = [a["text"] for n, a in t.calls if n == "speak_text"]
        self.assertIn("Looking at your screen now.", speaks)
        self.assertIn("demo brain cannot see", speaks[-1])
        # image never stored in transcript
        self.assertNotIn("DUMMY-BASE64", str(bot.saved_transcript))

    def test_look_without_approval_no_snapshot(self):
        t, bot = self._bot("Bobby, look at my screen")
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        self.assertNotIn("get_video_snapshot", t.names())
        speaks = [a["text"] for n, a in t.calls if n == "speak_text"]
        self.assertIn("snapshot approval", speaks[-1])

    def test_snapshot_failure_honest(self):
        t, bot = self._bot("Bobby, look", snapshot_approved=True)
        async def boom(name, args):
            t.calls.append((name, args))
            if name == "get_video_snapshot":
                raise RuntimeError("no share")
            if name == "get_transcript":
                return {"transcript": t.transcript}
            return {"status": "ok"}
        t.call_tool = boom
        self.assertEqual(asyncio.run(bot.poll_once()), "replied")
        speaks = [a["text"] for n, a in t.calls if n == "speak_text"]
        self.assertIn("could not take a screen snapshot", speaks[-1])


class TestMcpHttpTransport(unittest.TestCase):
    def test_mcp_url_keeps_trailing_slash(self):
        # joinly serves /mcp/ ; /mcp 307-redirects and urllib will
        # not follow a POST redirect (live failure 25 Dec 2026).
        self.assertEqual(McpHttpTransport("http://127.0.0.1:8000/mcp").url,
                         "http://127.0.0.1:8000/mcp/")
        self.assertEqual(McpHttpTransport("http://127.0.0.1:8000/mcp/").url,
                         "http://127.0.0.1:8000/mcp/")
        self.assertEqual(McpHttpTransport().url,
                         "http://127.0.0.1:8000/mcp/")
    def test_post_follows_307_redirect(self):
        import http.server, json, threading
        seen = []
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                seen.append((self.path, body))
                if self.path == "/old":
                    self.send_response(307)
                    self.send_header("Location", "/mcp/")
                    self.end_headers()
                else:
                    data = json.dumps(
                        {"jsonrpc": "2.0", "id": 1,
                         "result": {"ok": True}}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("mcp-session-id", "s1")
                    self.end_headers()
                    self.wfile.write(data)
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            t = McpHttpTransport(
                f"http://127.0.0.1:{srv.server_port}/old")
            out = t._post({"jsonrpc": "2.0", "id": 1,
                           "method": "initialize", "params": {}}, 5)
            self.assertIn('"ok": true', out)
            self.assertEqual([p for p, _ in seen], ["/old", "/mcp/"])
            self.assertEqual(seen[0][1], seen[1][1])  # body preserved
            self.assertTrue(t.url.endswith("/mcp/"))
            self.assertEqual(t._session_id, "s1")
        finally:
            srv.shutdown()
    def test_localhost_only(self):
        with self.assertRaises(ValueError):
            McpHttpTransport("http://example.com:8000/mcp")
    def test_parse_sse_body_picks_matching_id(self):
        body = ('data: {"jsonrpc":"2.0","id":1,"result":{}}\n\n'
                'data: {"jsonrpc":"2.0","id":2,"result":{"ok":true}}\n\n')
        self.assertEqual(_parse_mcp_body(body, 2)["result"], {"ok": True})
    def test_parse_json_body(self):
        self.assertEqual(_parse_mcp_body('{"jsonrpc":"2.0","id":1,"result":5}', 1)["result"], 5)
    def test_no_fastmcp_import_needed(self):
        import src.joinly_bot as jb
        src_text = open(jb.__file__).read()
        self.assertNotIn("from fastmcp", src_text)
        self.assertNotIn("import fastmcp", src_text)
