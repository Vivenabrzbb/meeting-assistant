"""Brain adapters. Keys come from environment only, never hardcoded."""
import json
import os
import urllib.request


class Adapter:
    name = "base"

    def reply(self, context, text):
        raise NotImplementedError

    def reply_with_image(self, context, text, image):
        return ("I took the snapshot, but this brain cannot see "
                "images yet, so I cannot answer from your screen.")


class EchoAdapter(Adapter):
    """Offline demo adapter. No network, no key."""

    name = "echo-demo"

    def reply(self, context, text):
        return f"I heard: {text}. (Demo adapter - plug in a real key for real replies.)"

    def reply_with_image(self, context, text, image):
        # Honest: echo brain has no vision. Snapshot received in
        # memory only; size reported, content NOT understood.
        size = len(image) if isinstance(image, (str, bytes, list, dict)) else 0
        return (f"I received a screen snapshot ({size} units) but the "
                "demo brain cannot see it. Use a vision brain to "
                "answer from your screen.")


class _HttpAdapter(Adapter):
    env_key = ""
    url = ""
    model = ""

    def __init__(self, model=None):
        self.model = model or self.model
        if not os.environ.get(self.env_key):
            raise RuntimeError(f"Set {self.env_key} in your environment first")

    def _post(self, payload, headers):
        req = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", **headers},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read())


class OpenAIAdapter(_HttpAdapter):
    """OpenAI API adapter (not the ChatGPT consumer app)."""

    name = "openai"
    env_key = "OPENAI_API_KEY"
    url = "https://api.openai.com/v1/chat/completions"
    model = "gpt-4o-mini"

    def reply(self, context, text):
        data = self._post(
            {"model": self.model,
             "messages": [{"role": "user", "content": text}]},
            {"Authorization": f"Bearer {os.environ[self.env_key]}"},
        )
        return data["choices"][0]["message"]["content"]

    def reply_with_image(self, context, text, image):
        # image: base64 string or data URI from get_video_snapshot.
        url = image if isinstance(image, str) and image.startswith("data:") \
            else f"data:image/png;base64,{image}"
        data = self._post(
            {"model": self.model,
             "messages": [{"role": "user", "content": [
                 {"type": "text", "text": text},
                 {"type": "image_url", "image_url": {"url": url}}]}]},
            {"Authorization": f"Bearer {os.environ[self.env_key]}"},
        )
        return data["choices"][0]["message"]["content"]


class AnthropicAdapter(_HttpAdapter):
    name = "anthropic"
    env_key = "ANTHROPIC_API_KEY"
    url = "https://api.anthropic.com/v1/messages"
    model = "claude-sonnet-4-5"

    def reply(self, context, text):
        data = self._post(
            {"model": self.model, "max_tokens": 512,
             "messages": [{"role": "user", "content": text}]},
            {"x-api-key": os.environ[self.env_key],
             "anthropic-version": "2023-06-01"},
        )
        return data["content"][0]["text"]

    def reply_with_image(self, context, text, image):
        b64 = image.split(",", 1)[1] if isinstance(image, str) \
            and image.startswith("data:") else image
        data = self._post(
            {"model": self.model, "max_tokens": 512,
             "messages": [{"role": "user", "content": [
                 {"type": "image", "source": {"type": "base64",
                  "media_type": "image/png", "data": b64}},
                 {"type": "text", "text": text}]}]},
            {"x-api-key": os.environ[self.env_key],
             "anthropic-version": "2023-06-01"},
        )
        return data["content"][0]["text"]
