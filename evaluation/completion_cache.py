"""Persist exact live completions for paired evaluation runs."""

import hashlib
import json
from pathlib import Path


class CompletionCache:
    def __init__(self, path: Path):
        self.path = path
        self.entries = json.loads(path.read_text()) if path.exists() else {}

    @staticmethod
    def key(messages, model):
        request = {
            "messages": messages,
            "model": model,
            "temperature": 0.0,
            "seed": 42,
            "max_tokens": 1536,
            "response_format": {"type": "json_object"},
        }
        return hashlib.sha256(
            json.dumps(request, ensure_ascii=False, sort_keys=True).encode()
        ).hexdigest()

    def get(self, messages, model):
        return self.entries.get(self.key(messages, model))

    def put(self, messages, model, raw, tokens):
        self.entries[self.key(messages, model)] = {"raw": raw, "tokens": tokens}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.entries, ensure_ascii=False, indent=2) + "\n"
        )
        temporary.replace(self.path)
