"""Run: python server/test_local_guy.py  (no Ollama needed: the model call is faked)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import local_guy as lg

sent = []


def fake_ollama(path, body=None, timeout=600):
    if path == "/api/tags":
        return {"models": [{"name": "m"}]}
    sent.append(body)
    return {"message": {"content": "<think>x</think>Sure:\n```python\ndef add(a, b):\n    return a + b\n```\nDone."}}


lg.ollama = fake_ollama
d = tempfile.mkdtemp()
ctx = os.path.join(d, "spec.txt")
open(ctx, "w").write("add two numbers")
out = os.path.join(d, "sub", "add.py")

# New file: code is unfenced and written, reply is a short note, context file was sent.
r = lg.call_tool("local_ask", {"prompt": "write add", "files": [ctx], "write_to": out})
assert "Wrote new file" in r and "return a + b" not in r, r
assert open(out).read() == "def add(a, b):\n    return a + b\n"
assert "add two numbers" in sent[-1]["messages"][1]["content"]

# Existing CRLF file: reply is a diff, current contents were sent, CRLF kept.
open(out, "wb").write(b"def add(a, b):\r\n    return a - b\r\n")
r = lg.call_tool("local_ask", {"prompt": "fix", "write_to": out})
assert "-    return a - b" in r and "+    return a + b" in r, r
assert "return a - b" in sent[-1]["messages"][1]["content"]
assert open(out, "rb").read() == b"def add(a, b):\r\n    return a + b\r\n"

# Plain ask: reply comes back as text.
assert "return a + b" in lg.call_tool("local_ask", {"prompt": "hi"})
print("ok")
