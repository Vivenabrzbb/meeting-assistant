"""Brain adapters. Keys come from environment only, never hardcoded."""
import json
import os
import urllib.request


class Adapter:
    name = "base"

    def reply(self, context, text):
        raise NotImplementedError


class EchoAdapter(Adapter):
    """Offline demo adapter. No network, no key."""

    name = "echo-demo"

    def reply(self, context, text):
        return f"I heard: {text}. (Demo adapter - plug in a real key for real replies.)"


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
