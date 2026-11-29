"""
check_setup.py: run this before every lab. It proves the model answers.

    python3 check_setup.py          (macOS)
    py check_setup.py               (Windows PowerShell)

Prints SETUP: PASS, or the one thing to fix.
"""

import sys
import time

if sys.version_info < (3, 10):
    print(f"SETUP: FAIL  Python {sys.version.split()[0]} is too old. Install 3.10 or newer from python.org.")
    sys.exit(1)

try:
    from llm import ask, describe, load_config
except ImportError:
    print("SETUP: FAIL  llm.py is not in this folder. Your terminal is probably open in the wrong place.")
    print("             Use  cd  to move into the starter folder, then run this again.")
    sys.exit(1)

cfg = load_config()
print("Python  :", sys.version.split()[0])
print("Replies :", describe())

t0 = time.time()
try:
    reply = ask("Reply with the single word READY and nothing else.", tag="ready", max_tokens=10)
except RuntimeError as e:
    msg = str(e)
    print("SETUP: FAIL ", msg)
    if "Could not reach" in msg and cfg["mode"] == "ollama":
        print("  Fix: start Ollama (open the app, or run 'ollama serve' in another terminal), then retry.")
    elif "404" in msg and cfg["mode"] == "ollama":
        print(f"  Fix: the model is not downloaded. Run   ollama pull {cfg['model']}   then retry.")
    elif "401" in msg or "403" in msg:
        print("  Fix: the api_key line in llm_config.txt is wrong or expired.")
    elif "offline mode" in msg:
        print("  Fix: fixtures/responses.json is missing or lacks the 'ready' entry. Re-unzip the starter.")
    sys.exit(1)

dt = time.time() - t0
print(f"Reply   : {reply.strip()[:60]!r}  ({dt:.1f} s)")
if "READY" in reply.upper():
    print("SETUP: PASS")
else:
    print("SETUP: PASS (the model answered, though not with the exact word. That is normal for small models.)")
if cfg["mode"] == "ollama" and dt > 20:
    print("Note: that was slow. First call after startup loads the model; run again and it should be faster.")
