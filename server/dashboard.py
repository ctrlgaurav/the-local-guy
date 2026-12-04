"""Data and actions for The Local Guy dashboard pane. Prints JSON; stdlib only.

python dashboard.py status
python dashboard.py load '{"engine":"ollama","model":"qwen3:4b","num_gpu":20,"num_ctx":8192}'
python dashboard.py load '{"engine":"unsloth","model":"unsloth/...","gpu_layers":20,"n_cpu_moe":30,"ctx":16384,"load_mode":"mmap"}'
python dashboard.py unload '{"engine":"ollama","model":"qwen3:4b"}'
python dashboard.py unload-all
python dashboard.py kill '[1234, "wsl:Unsloth-Engines-08763dc3"]'
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()
WIN = os.name == "nt"
OLLAMA = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
if not OLLAMA.startswith("http"):
    OLLAMA = "http://" + OLLAMA
UNSLOTH = os.environ.get("UNSLOTH_URL", "http://127.0.0.1:8888").rstrip("/")
UNSLOTH_KEY = os.environ.get("UNSLOTH_API_KEY", "")
STUDIO = HOME / ".unsloth" / "studio"
MB = 1024 * 1024
# Engine processes (runners and servers) that can hold model memory after an engine is quit.
ENGINE_NAMES = re.compile(r"^(llama-server|ollama_llama_server|ollama|ollama app|unsloth-studio|unsloth|vllm)(\.exe)?$", re.I)


def is_engine(p):
    return bool(ENGINE_NAMES.match(p["name"])) or (
        re.match(r"python", p["name"], re.I) is not None and re.search(r"unsloth|vllm", p["cmd"], re.I) is not None)


def http(url, body=None, key="", timeout=5):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def try_http(*a, **k):
    try:
        return http(*a, **k), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, type(e).__name__


def run(argv, timeout=10):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                              creationflags=0x08000000 if WIN else 0).stdout  # CREATE_NO_WINDOW
    except (OSError, subprocess.TimeoutExpired):
        return ""


def processes():
    """Processes whose command line names an engine: [{pid, name, cmd, rss_mb}]."""
    out = []
    if WIN:
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'ollama|llama|vllm|unsloth' } | "
              "Select-Object ProcessId,Name,CommandLine,WorkingSetSize | ConvertTo-Json -Compress")
        raw = run(["powershell", "-NoProfile", "-Command", ps], 20).strip()
        rows = json.loads(raw) if raw else []
        for p in rows if isinstance(rows, list) else [rows]:
            out.append({"pid": p["ProcessId"], "name": p["Name"], "cmd": p["CommandLine"] or "",
                        "rss_mb": round((p["WorkingSetSize"] or 0) / MB)})
    else:
        for line in run(["ps", "-eo", "pid=,rss=,args="]).splitlines():
            pid, rss, cmd = line.strip().split(None, 2)
            if re.search(r"ollama|llama|vllm|unsloth", cmd, re.I):
                out.append({"pid": int(pid), "name": cmd.split()[0].rsplit("/", 1)[-1], "cmd": cmd, "rss_mb": int(rss) // 1024})
    me = os.getpid()
    return [p for p in out if p["pid"] != me and "dashboard.py" not in p["cmd"] and "Win32_Process" not in p["cmd"]]


def wsl_engines():
    """Running WSL distros that host local engines (Unsloth's vLLM runs in one)."""
    if not WIN:
        return []
    raw = run(["wsl", "-l", "--running", "-q"]).replace("\0", "")
    return [d.strip() for d in raw.splitlines() if re.search(r"unsloth|vllm", d, re.I)]


def memory():
    gpu = []
    for line in run(["nvidia-smi", "--query-gpu=name,memory.used,memory.total", "--format=csv,noheader,nounits"]).splitlines():
        name, used, total = [x.strip() for x in line.split(",")]
        gpu.append({"name": name, "used_mb": int(used), "total_mb": int(total)})
    ram = None
    if WIN:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (n, ctypes.c_ulonglong) for n in ("tot", "avail", "pf", "apf", "virt", "avirt", "ext")]
        m = MS()
        m.len = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        ram = {"used_mb": (m.tot - m.avail) // MB, "total_mb": m.tot // MB, "cache_mb": standby_mb()}
    elif Path("/proc/meminfo").exists():
        kv = {l.split(":")[0]: int(l.split()[1]) for l in Path("/proc/meminfo").read_text().splitlines()}
        ram = {"used_mb": (kv["MemTotal"] - kv["MemAvailable"]) // 1024, "total_mb": kv["MemTotal"] // 1024}
    return {"gpu": gpu, "ram": ram}


def standby_mb():
    """Windows standby list: cached file pages (e.g. model weights read via mmap). None if unreadable."""
    import ctypes
    buf = (ctypes.c_size_t * 22)()  # SYSTEM_MEMORY_LIST_INFORMATION: 5 counts, 8 standby priorities, 8 repurposed, 1
    if ctypes.windll.ntdll.NtQuerySystemInformation(80, buf, ctypes.sizeof(buf), None) != 0:
        return None
    return sum(buf[5:13]) * 4096 // MB


def purge_standby():
    """Flush the modified list and empty the standby list. Needs admin (SeProfileSingleProcessPrivilege)."""
    import ctypes
    from ctypes import wintypes as w

    class LUID(ctypes.Structure):
        _fields_ = [("lo", w.DWORD), ("hi", w.LONG)]

    class TP(ctypes.Structure):
        _fields_ = [("count", w.DWORD), ("luid", LUID), ("attrs", w.DWORD)]
    adv, k32 = ctypes.windll.advapi32, ctypes.windll.kernel32
    token = w.HANDLE()
    adv.OpenProcessToken(k32.GetCurrentProcess(), 0x28, ctypes.byref(token))  # ADJUST_PRIVILEGES | QUERY
    tp = TP(1, LUID(), 2)  # SE_PRIVILEGE_ENABLED
    adv.LookupPrivilegeValueW(None, "SeProfileSingleProcessPrivilege", ctypes.byref(tp.luid))
    adv.AdjustTokenPrivileges(token, False, ctypes.byref(tp), 0, None, None)
    for command in (3, 4):  # MemoryFlushModifiedList, MemoryPurgeStandbyList
        c = ctypes.c_int(command)
        rc = ctypes.windll.ntdll.NtSetSystemInformation(80, ctypes.byref(c), ctypes.sizeof(c))
        if rc != 0:
            return {"error": f"NtSetSystemInformation({command}) failed: 0x{rc & 0xFFFFFFFF:08X}"}
    return {"ok": True}


def free_cache():
    """Empty the standby cache, asking Windows for admin rights (UAC prompt) when not already admin."""
    if not WIN:
        return {"skipped": "only on Windows"}
    import ctypes
    before = standby_mb()
    if ctypes.windll.shell32.IsUserAnAdmin():
        r = purge_standby()
    else:
        script = os.path.abspath(__file__)
        ps = (f"$p = Start-Process -FilePath '{sys.executable}' -ArgumentList '\"{script}\" purge' "
              "-Verb RunAs -WindowStyle Hidden -Wait -PassThru; exit $p.ExitCode")
        rc = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                            timeout=300, creationflags=0x08000000)
        r = {"ok": True} if rc.returncode == 0 else {"error": "admin rights refused, or the purge failed"}
    after = standby_mb()
    if before is not None and after is not None:
        r["freed_mb"] = max(0, before - after)
    return r


def studio_models_dir():
    try:
        f = STUDIO / "cache" / "hub-state" / "manifest_migration.json"
        return Path(json.loads(f.read_text())["active_hub_cache_raw"])
    except (OSError, KeyError, ValueError):
        return None


def hub_models(root):
    """GGUF files in a Hugging Face style cache: [{name, file, size_mb}]."""
    out = []
    if not root or not root.is_dir():
        return out
    for repo in root.glob("models--*"):
        for f in repo.glob("snapshots/*/**/*.gguf"):
            if "mmproj" in f.name.lower():
                continue
            out.append({"name": repo.name[8:].replace("--", "/"), "file": f.name,
                        "size_mb": round(f.stat().st_size / MB)})  # stat follows the snapshot symlink
    return out


def status():
    procs = processes()
    cmds = " ".join(p["cmd"] for p in procs)
    ollama_ver, _ = try_http(OLLAMA + "/api/version", timeout=2)
    studio_up = try_http(UNSLOTH + "/api/liveness", timeout=2)[0] is not None
    studio_bin = STUDIO / "bin" / ("unsloth.exe" if WIN else "unsloth")
    wsl = wsl_engines()
    engines = [
        {"id": "ollama", "name": "Ollama", "installed": bool(shutil.which("ollama")),
         "running": bool(ollama_ver), "version": (ollama_ver or {}).get("version")},
        {"id": "unsloth", "name": "Unsloth Studio", "installed": studio_bin.exists() or bool(shutil.which("unsloth")),
         "running": studio_up},
        {"id": "llamacpp", "name": "llama.cpp", "installed": bool(shutil.which("llama-server")) or (HOME / ".unsloth" / "llama.cpp").is_dir(),
         "running": "llama-server" in cmds},
        {"id": "vllm", "name": "vLLM", "installed": bool(shutil.which("vllm")) or (STUDIO / "engines" / "vllm").exists(),
         "running": bool(wsl) or "vllm" in cmds.lower()},
    ]

    models, loaded, notes = [], [], []
    if ollama_ver:
        tags = http(OLLAMA + "/api/tags").get("models", [])
        sizes = {m["name"]: m["size"] for m in tags}
        for m in tags:
            if "cloud" not in m["name"]:
                d = m.get("details", {})
                models.append({"engine": "ollama", "name": m["name"], "size_mb": round(m["size"] / MB),
                               "params": d.get("parameter_size"), "quant": d.get("quantization_level")})
        for m in http(OLLAMA + "/api/ps").get("models", []):
            gpu, total, file = m.get("size_vram", 0), m.get("size", 0), sizes.get(m["name"], 0)
            loaded.append({"engine": "ollama", "name": m["name"], "gpu_mb": round(gpu / MB),
                           "ram_mb": round((total - gpu) / MB), "ssd_mb": round(max(0, file - total) / MB),
                           "ctx": m.get("context_length"), "expires": m.get("expires_at")})
    studio_dir = studio_models_dir()
    models += [dict(m, engine="unsloth") for m in hub_models(studio_dir)]
    if studio_up:
        st, err = try_http(UNSLOTH + "/api/inference/status", key=UNSLOTH_KEY)
        if st:
            for name in st.get("loaded") or []:
                mib = st.get("resident_mib") or 0
                on_gpu = st.get("resident_on_gpu")
                loaded.append({"engine": "unsloth", "name": name, "gpu_mb": mib if on_gpu else 0,
                               "ram_mb": 0 if on_gpu else mib, "ssd_mb": None, "ctx": st.get("context_length")})
        else:
            notes.append(f"Unsloth Studio status unavailable ({err}): set UNSLOTH_API_KEY." if err == "HTTP 401"
                         else f"Unsloth Studio status unavailable ({err}).")

    leftovers = [p for p in procs if is_engine(p)]
    leftovers += [{"pid": "wsl:" + d, "name": "WSL " + d, "cmd": "wsl distro", "rss_mb": None} for d in wsl]
    return {"engines": engines, "models": models, "loaded": loaded, "memory": memory(),
            "leftovers": leftovers, "studio_models_dir": str(studio_dir) if studio_dir else None, "notes": notes}


def load(a):
    if a["engine"] == "ollama":
        opts = {k: int(a[k]) for k in ("num_gpu", "num_ctx") if a.get(k) not in (None, "")}
        http(OLLAMA + "/api/generate", {"model": a["model"], "prompt": "", "keep_alive": a.get("keep_alive", "30m"),
                                        "options": opts}, timeout=580)
        return {"ok": True}
    manual = a.get("gpu_layers") not in (None, "")
    body = {"model_path": a["model"], "gpu_memory_mode": "manual" if manual else "auto",
            "max_seq_length": int(a.get("ctx") or 0)}
    if manual:
        body.update(gpu_layers=int(a["gpu_layers"]), n_cpu_moe=int(a.get("n_cpu_moe") or 0))
    if a.get("load_mode"):
        body["load_mode"] = a["load_mode"]
    return http(UNSLOTH + "/api/inference/load", body, key=UNSLOTH_KEY, timeout=580)  # under the pane's 600 s process limit


def unload(a):
    if a["engine"] == "ollama":
        http(OLLAMA + "/api/generate", {"model": a["model"], "keep_alive": 0}, timeout=60)
        return {"ok": True}
    return http(UNSLOTH + "/api/inference/unload", {"model_path": a["model"]}, key=UNSLOTH_KEY, timeout=120)


def unload_all():
    done, errors = [], []
    for m in status()["loaded"]:
        try:
            unload({"engine": m["engine"], "model": m["name"]})
            done.append(m["name"])
        except Exception as e:
            errors.append(f"{m['name']}: {e}")
    return {"unloaded": done, "errors": errors}


def kill(targets):
    # Only kill what the dashboard listed as a leftover: never an arbitrary pid.
    allowed = {str(p["pid"]) for p in status()["leftovers"]}
    killed, refused = [], []
    unload_all()  # let engines release models cleanly before their processes go
    for t in map(str, targets):
        if t not in allowed:
            refused.append(t)
        elif t.startswith("wsl:"):
            run(["wsl", "--terminate", t[4:]], 60)
            killed.append(t)
        else:
            run(["taskkill", "/PID", t, "/T", "/F"] if WIN else ["kill", "-9", t])
            killed.append(t)
    return {"killed": killed, "refused": refused, "cache": free_cache()}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, arg = sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else None
    try:
        result = {"status": status, "unload-all": unload_all, "free-cache": free_cache,
                  "purge": purge_standby}[cmd]() if arg is None else \
            {"load": load, "unload": unload, "kill": kill}[cmd](arg)
    except urllib.error.HTTPError as e:
        result = {"error": f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}"}
    except Exception as e:
        result = {"error": f"{type(e).__name__}: {e}"}
    print(json.dumps(result))
