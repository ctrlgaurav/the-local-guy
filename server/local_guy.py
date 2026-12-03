"""The Local Guy: a stdlib-only MCP server (stdio) that lets Claude use local Ollama models."""
import json
import os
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
            "Send a prompt to a local model via Ollama and return its reply. Use for cheap, private or "
            "offline work: summarising, drafting, classifying, boilerplate, second opinions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "The full prompt; the model sees nothing else."},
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


def call_tool(name, args):
    if name == "local_models":
        return "\n".join(local_model_names()) or "No local models. Pull one with local_pull."
    if name == "local_ask":
        model = args.get("model") or os.environ.get("LOCAL_GUY_MODEL") or next((n for n in local_model_names() if "embed" not in n), None)
        if not model:
            raise ValueError("No local model installed. Pull one with local_pull.")
        system = "\n\n".join(filter(None, [GUIDELINES, args.get("system")]))
        messages = [{"role": "system", "content": system}]
        messages.append({"role": "user", "content": args["prompt"]})
        body = {"model": model, "messages": messages, "stream": False, "think": False}
        if "temperature" in args:
            body["options"] = {"temperature": args["temperature"]}
        return f"[{model}]\n" + ollama("/api/chat", body)["message"]["content"].split("</think>")[-1].strip()  # some templates leak thinking even with think=False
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
            "serverInfo": {"name": "the-local-guy", "version": "0.1.0"},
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
    main()
