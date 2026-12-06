"""The Local Guy: a stdlib-only MCP server (stdio) that lets Claude use local Ollama models."""
import difflib
import json
import os
import re
import sys
import urllib.error
import urllib.request

OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
if not OLLAMA.startswith("http"):
    OLLAMA = "http://" + OLLAMA  # OLLAMA_HOST is often set as bare host:port
GUIDELINES = open(os.path.join(os.path.dirname(__file__), "..", "guidelines.md"), encoding="utf-8").read()

TOOLS = [
    {
        "name": "local_models",
        "description": "List models installed in the local Ollama server.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "local_ask",
        "description": (
            "Send a prompt to a local model via Ollama. Use it to write code instead of writing it yourself, "
            "to save usage: pass the files it needs in `files` (it reads them, you don't paste them) and the "
            "target file in `write_to` (it writes the file and you get back only a diff), then read the result, "
            "review it and fix mistakes with small edits. Also good for summaries, drafts, classifying, "
            "boilerplate and second opinions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "What to do. The model sees only this, the guidelines and `files`."},
                "files": {"type": "array", "items": {"type": "string"},
                          "description": "Paths of files to give the model as context (absolute, or relative to the working directory)."},
                "write_to": {"type": "string", "description": (
                    "Write the model's answer to this file: it must reply with the complete file contents. "
                    "Returns a diff (or the line count for a new file) instead of the code. Existing contents are "
                    "included as context automatically.")},
                "model": {"type": "string", "description": "Ollama model name. Defaults to $LOCAL_GUY_MODEL or the first local model."},
                "system": {"type": "string", "description": "Optional extra system prompt, added after the built-in coding guidelines."},
                "temperature": {"type": "number"},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "local_pull",
        "description": (
            "Download a model into Ollama. Unsloth GGUFs use the form "
            "hf.co/unsloth/<Repo>-GGUF:<quant>, e.g. hf.co/unsloth/Qwen3-4B-Instruct-2507-GGUF:Q4_K_M."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"model": {"type": "string"}},
            "required": ["model"],
        },
    },
]


def ollama(path, body=None, timeout=600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(OLLAMA + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def local_model_names():
    # Skip ":cloud" / "-cloud" entries: they run on Ollama's servers, not this machine.
    return [m["name"] for m in ollama("/api/tags")["models"] if "cloud" not in m["name"]]


def default_model():
    """A coder model if there is one, else the first chat model."""
    chat = [n for n in local_model_names() if "embed" not in n]
    return next((n for n in chat if "coder" in n.lower()), chat[0] if chat else None)


HINT = (
    "The Local Guy is installed and Ollama is running. To save usage, before you write or change code "
    "(anything longer than a few lines, tests included), follow the local-guy skill: have `local_ask` write it with "
    "`files` and `write_to`, then review the diff and fix mistakes. Write it yourself only for tiny edits, "
    "tricky or security-critical code, or after a second failed try."
)


def hint():
    """SessionStart: print HINT when a local model can take work (not when the session itself is local)."""
    if any(h in os.environ.get("ANTHROPIC_BASE_URL", "") for h in ("localhost", "127.0.0.1")):
        return
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=1) as r:
            names = [m["name"] for m in json.loads(r.read())["models"]]
    except Exception:
        return
    if any("cloud" not in n and "embed" not in n for n in names):
        print(HINT)


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def unfence(text):
    """The code inside the first ``` fence, if the model added one despite being asked not to."""
    m = re.search(r"```[^\n]*\n(.*?)\n?```", text, re.S)
    return (m.group(1) if m else text).rstrip("\n") + "\n"


def write_result(target, old, new):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    crlf = old is not None and b"\r\n" in open(target, "rb").read()
    with open(target, "w", encoding="utf-8", newline="\r\n" if crlf else "\n") as f:
        f.write(new)
    if old is None:
        return f"Wrote new file {target} ({new.count(chr(10))} lines). Read it to review."
    diff = "".join(difflib.unified_diff(old.splitlines(True), new.splitlines(True), target, target))
    return f"Wrote {target}. Diff:\n{diff}" if diff else f"{target} unchanged."


def call_tool(name, args):
    if name == "local_models":
        return "\n".join(local_model_names()) or "No local models. Pull one with local_pull."
    if name == "local_ask":
        model = args.get("model") or os.environ.get("LOCAL_GUY_MODEL") or default_model()
        if not model:
            raise ValueError("No local model installed. Pull one with local_pull.")
        target = os.path.abspath(args["write_to"]) if args.get("write_to") else None
        old = read_text(target) if target and os.path.exists(target) else None
        files = [os.path.abspath(f) for f in args.get("files") or []]
        context = "".join(f"\n\n--- {f} ---\n{read_text(f)}" for f in files if f != target)
        if old is not None:
            context += f"\n\n--- {target} (current contents) ---\n{old}"
        if target:
            context += f"\n\nReply with only the complete new contents of {target}: no explanation, no code fences."
        system = "\n\n".join(filter(None, [GUIDELINES, args.get("system")]))
        prompt = args["prompt"] + context
        body = {"model": model, "stream": False, "think": False,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        options = {"temperature": args["temperature"]} if "temperature" in args else {}
        need = (len(system) + len(prompt)) // 3 + 4096  # shortcut: ~3 chars/token estimate; Ollama cuts prompts past num_ctx silently
        if need > 4096 + 2048:
            options["num_ctx"] = -(-need // 4096) * 4096
        if options:
            body["options"] = options
        reply = ollama("/api/chat", body)["message"]["content"].split("</think>")[-1].strip()  # some templates leak thinking even with think=False
        if not target:
            return f"[{model}]\n" + reply
        return f"[{model}] " + write_result(target, old, unfence(reply))
    if name == "local_pull":
        r = ollama("/api/pull", {"model": args["model"], "stream": False}, timeout=7200)
        return f"{args['model']}: {r.get('status', r)}"
    raise ValueError(f"Unknown tool: {name}")


def handle(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # notification
    if method == "initialize":
        result = {
            "protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "the-local-guy", "version": "0.3.0"},
        }
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        p = msg["params"]
        try:
            text, err = call_tool(p["name"], p.get("arguments") or {}), False
        except urllib.error.HTTPError as e:
            text, err = f"Ollama error {e.code}: {e.read().decode(errors='replace')}", True
        except urllib.error.URLError as e:
            text, err = f"Cannot reach Ollama at {OLLAMA} ({e.reason}). Is `ollama serve` running?", True
        except Exception as e:
            text, err = f"{type(e).__name__}: {e}", True
        result = {"content": [{"type": "text", "text": text}], "isError": err}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        if line.strip():
            reply = handle(json.loads(line))
            if reply:
                sys.stdout.write(json.dumps(reply) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    hint() if sys.argv[1:] == ["--hint"] else main()
