"""One function around the model, so the model can be swapped without touching the controls (DORA exit test).

The model runs locally in llama.cpp's server; nothing leaves the machine:
    llama-server -m MODEL.gguf -c 49152 -np 8 --port 8099
"""
import json
import urllib.request


class ServerModel:
    def __init__(self, url="http://127.0.0.1:8099", name="local"):
        self.url, self.name = url, name

    def chat(self, messages, temperature=0.0, seed=0, max_tokens=160):
        body = {"messages": messages, "temperature": temperature, "seed": seed, "max_tokens": max_tokens, "cache_prompt": True}
        req = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return (json.load(r)["choices"][0]["message"]["content"] or "").strip()
