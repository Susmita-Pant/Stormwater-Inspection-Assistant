"""
llm.py: the one file in this lab that talks to a language model.

You do not need to edit this file. Your scripts do:

    from llm import ask, embed
    reply = ask("Summarize this in one sentence: ...")

Where the reply comes from is decided by llm_config.txt, which sits next to
this file. By default it points at Ollama on your own laptop (free, installed
in Lab 1). If you already pay for OpenAI, Anthropic, Gemini or Groq, three
lines in that file switch the whole lab over to your key. Nothing else changes.

Standard library only, so there is nothing to pip install.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG_PATH = HERE / "llm_config.txt"
FIXTURE_PATH = HERE / "fixtures" / "responses.json"

DEFAULTS = {
    "mode": "ollama",           # ollama | api | offline
    "base_url": "http://localhost:11434/v1",
    "api_key": "ollama",        # Ollama ignores it but the endpoint wants a value
    "model": "llama3.2:3b",
    "embed_model": "nomic-embed-text",
    "timeout": "120",
}


def load_config():
    """Read llm_config.txt as key=value lines. Missing keys fall back to DEFAULTS.
    A command-line flag --offline beats the file, so a script can always be run
    without a model for testing."""
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        for line in CONFIG_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip()
    if "--offline" in sys.argv or os.environ.get("LLM_MODE") == "offline":
        cfg["mode"] = "offline"
    return cfg


def _fixture(tag, kind):
    """Offline mode: return the canned reply recorded under this tag."""
    if not FIXTURE_PATH.exists():
        raise RuntimeError(f"offline mode needs {FIXTURE_PATH}, and it is missing")
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    key = tag or "default"
    if key not in data:
        raise RuntimeError(
            f"offline mode has no fixture named '{key}' in {FIXTURE_PATH.name}. "
            f"Available: {', '.join(sorted(data))}"
        )
    return data[key]


def _post(cfg, path, payload):
    url = cfg["base_url"].rstrip("/") + path
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(cfg["timeout"])) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"The model server answered HTTP {e.code} for {url}: {body}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"Could not reach {url} ({e.reason}). "
            "If you are using Ollama, open the Ollama app or run 'ollama serve' in another terminal."
        ) from None


def ask(prompt, system=None, tag=None, json_mode=False, temperature=0.0, max_tokens=800):
    """Send one prompt, get one string back.

    tag       names the fixture used in offline mode. Give every distinct call
              site its own tag so the lab can run with no model.
    json_mode asks the server to return valid JSON. Ollama and OpenAI honor it;
              other providers may ignore it, so scripts still validate the result.
    """
    cfg = load_config()
    if cfg["mode"] == "offline":
        return _fixture(tag, "ask")

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    data = _post(cfg, "/chat/completions", payload)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        raise RuntimeError(f"Unexpected reply shape from the model server: {str(data)[:300]}")


def embed(texts, tag=None):
    """Turn a list of strings into a list of vectors (lists of floats)."""
    cfg = load_config()
    if cfg["mode"] == "offline":
        return _fixture(tag, "embed")
    data = _post(cfg, "/embeddings", {"model": cfg["embed_model"], "input": list(texts)})
    try:
        return [item["embedding"] for item in data["data"]]
    except (KeyError, TypeError):
        raise RuntimeError(f"Unexpected embeddings reply: {str(data)[:300]}")


def describe():
    """One line saying where replies come from. check_setup.py prints it."""
    cfg = load_config()
    if cfg["mode"] == "offline":
        return "mode=offline (canned replies from fixtures/responses.json, no model running)"
    return f"mode={cfg['mode']}  model={cfg['model']}  server={cfg['base_url']}"


if __name__ == "__main__":
    print(describe())
    print(ask("Reply with the single word READY.", tag="ready"))
