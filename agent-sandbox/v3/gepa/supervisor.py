"""Unattended runner for the full v3 GEPA queue (v3/GEPA_PLAN.md §6). Launched by the Windows scheduled task
"china-kg GEPA supervisor" (see install_task.ps1), so it does not depend on any terminal or Claude session.

Queue (each stage is skipped once done, so the supervisor can be restarted at any point):
  baseline_seed2  seed prompt × 3 models × train/val/test (finalised seed prompt, rebalanced split)
  gepa_qwen, gepa_gemma, gepa_ministral   run_gepa.py --model <m> (budget 500, resumes from out/<m>/run)
  final           seed + each finished model's best prompt × 3 models × test (the 3×3 cross-table)

Robustness:
- A stage that exits non-zero is restarted with backoff. GEPA resumes from its saved state, and student answers come
  from the disk cache, so a restart only repeats the teacher call of the interrupted iteration.
- Hang watchdog: a stage whose log has not grown for HANG_MINUTES is killed (whole process tree) and restarted.
- Ollama watchdog: /api/tags is checked every minute. If the server is unreachable twice in a row, every ollama.exe is
  killed and `ollama serve` is restarted with the settings in OLLAMA_ENV (models always run one at a time).
- The PC is kept from idle sleep while the supervisor runs (SetThreadExecutionState).
- Single instance: a lock file holds the PID; a second launch exits at once. The task relaunches a dead supervisor.
- A stage that fails MAX_FAILS times in a row without progress is given up (recorded in given_up.json, so a relaunch
  skips it), and the queue moves on.
- When the queue is done, the scheduled task is removed.

Status: out/supervisor/status.json and supervisor.log; the progress chart out/progress.html is rewritten every 2 min.
"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
SUP = OUT / "supervisor"
LOGS = SUP / "logs"
PY = str(Path(sys.executable).with_name("python.exe"))  # console python for children, even if we run under pythonw
TASK_NAME = "china-kg GEPA supervisor"
MODELS = ["qwen", "gemma", "ministral"]
HANG_MINUTES = 30      # longest normal silence: one teacher call (~1-4 min); client timeout is 30 min
MAX_FAILS = 8          # consecutive failures of one stage without progress before giving up on it
BACKOFF = [30, 60, 120, 300, 600, 900, 900, 900]
OLLAMA_ENV = {
    "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0", "OLLAMA_CONTEXT_LENGTH": "32768",
    "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_NUM_PARALLEL": "1", "OLLAMA_KEEP_ALIVE": "2h",
}
NO_WINDOW = 0x08000000
SUP.mkdir(parents=True, exist_ok=True)
LOGS.mkdir(parents=True, exist_ok=True)
_status = {}
_lock = threading.Lock()


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    with _lock:
        with open(SUP / "supervisor.log", "a", encoding="utf-8") as f:
            f.write(line + "\n")


def set_status(**kw):
    with _lock:
        _status.update(kw, updated=time.strftime("%Y-%m-%d %H:%M:%S"))
        tmp = SUP / "status.json.tmp"
        tmp.write_text(json.dumps(_status, indent=1), encoding="utf-8")
        os.replace(tmp, SUP / "status.json")


# ---------- single instance ----------
def pid_alive(pid):
    out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, encoding="oem", errors="replace",
                         creationflags=NO_WINDOW).stdout
    return str(pid) in out


def acquire_lock():
    lock = SUP / "supervisor.lock"
    if lock.exists():
        try:
            pid = int(lock.read_text().strip())
            if pid != os.getpid() and pid_alive(pid):
                return False
        except ValueError:
            pass
    lock.write_text(str(os.getpid()))
    return True


# ---------- machine state ----------
def keep_awake():
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def mem_stats():
    class MS(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ave", ctypes.c_ulonglong)]
    m = MS()
    m.len = ctypes.sizeof(MS)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    s = {"ram_free_gb": round(m.avail / 2**30, 1), "ram_total_gb": round(m.total / 2**30, 1)}
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, encoding="oem", errors="replace", timeout=20, creationflags=NO_WINDOW).stdout.split(",")
        s["vram_used_gb"], s["vram_total_gb"] = round(int(q[0]) / 1024, 1), round(int(q[1]) / 1024, 1)
    except Exception:
        pass
    return s


# ---------- Ollama ----------
def ollama_up(timeout=20):
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def ollama_exe():
    return shutil.which("ollama") or str(Path.home() / "AppData/Local/Programs/Ollama/ollama.exe")


def ollama_pids():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq ollama.exe", "/FO", "CSV", "/NH"], capture_output=True,
                         text=True, encoding="oem", errors="replace", creationflags=NO_WINDOW).stdout
    return [int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"ollama.exe"')]


def restart_ollama(reason):
    """Kill every ollama.exe, make sure port 11434 is free, start `ollama serve` with OLLAMA_ENV, and check that the
    server answering is ours (a surviving old server would otherwise answer the health check)."""
    log(f"OLLAMA restart ({reason})")
    for attempt in range(5):
        pids = ollama_pids()
        if not pids and not ollama_up(3):
            break
        for pid in pids:
            r = subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, text=True, encoding="oem", errors="replace",
                               creationflags=NO_WINDOW)
            if r.returncode:
                log(f"OLLAMA taskkill {pid} failed: {(r.stdout + r.stderr).strip()}")
        time.sleep(3)
    else:
        log(f"OLLAMA ERROR: could not stop the running server (pids {ollama_pids()}); port 11434 still in use")
        return False
    env = {**os.environ, **OLLAMA_ENV}
    out = open(SUP / "ollama_serve.log", "a", encoding="utf-8")
    p = subprocess.Popen([ollama_exe(), "serve"], env=env, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         creationflags=NO_WINDOW | 0x00000200)  # CREATE_NEW_PROCESS_GROUP
    (SUP / "ollama.pid").write_text(str(p.pid))
    for _ in range(60):
        if p.poll() is not None:
            log(f"OLLAMA ERROR: ollama serve exited with {p.returncode}; see ollama_serve.log")
            return False
        if ollama_up(5):
            log(f"OLLAMA up (pid {p.pid}, env {OLLAMA_ENV})")
            set_status(ollama_pid=p.pid, ollama_env=OLLAMA_ENV, ollama_restarts=_status.get("ollama_restarts", 0) + 1)
            return True
        time.sleep(2)
    log("OLLAMA failed to come up within 2 min")
    return False


def ensure_own_ollama():
    """Run on a server we started with OLLAMA_ENV (a server of unknown settings is replaced once at startup)."""
    pidf = SUP / "ollama.pid"
    ours = int(pidf.read_text().strip()) if pidf.exists() else None
    if ours and ours in ollama_pids() and ollama_up():  # ours alive => it holds the port (else bind fails, it exits)
        log(f"OLLAMA reusing supervisor-started server (pid {ours})")
        set_status(ollama_pid=ours, ollama_env=OLLAMA_ENV)
        return
    while not restart_ollama("startup: server not started by the supervisor"):
        time.sleep(60)


def watchdog(stop):
    misses, last_plot = 0, 0
    while not stop.is_set():
        try:
            keep_awake()
            if ollama_up():
                misses = 0
            else:
                misses += 1
                log(f"OLLAMA health check failed ({misses})")
                if misses >= 2:
                    restart_ollama("unreachable for 2 checks")
                    misses = 0
            set_status(**mem_stats())
            if _status.get("ram_free_gb", 99) < 2:
                log(f"WARNING low RAM: {_status['ram_free_gb']} GB free")
            if time.time() - last_plot > 120:
                write_plot()
                last_plot = time.time()
        except Exception:
            log("watchdog error: " + traceback.format_exc().replace("\n", " | "))
        stop.wait(60)


def write_plot():
    try:
        import plot_progress
        runs = plot_progress.load_runs([m for m in MODELS if (OUT / m / "progress.jsonl").exists()])
        if runs:
            (OUT / "progress.html").write_text(plot_progress.render(runs, 120), encoding="utf-8")
    except Exception:
        log("plot error: " + traceback.format_exc().replace("\n", " | "))


# ---------- stages ----------
def gepa_done(m):
    man = OUT / m / "manifest.json"
    return man.exists() and "finished" in json.loads(man.read_text(encoding="utf-8")) and (OUT / m / "best_prompt.txt").exists()


def stages():
    st = [("baseline_seed2", [PY, "-u", "-X", "utf8", "evaluate.py", "--name", "baseline_seed2", "--prompts", "seed",
                              "--models", ",".join(MODELS), "--splits", "train,val,test"],
           lambda: (OUT / "eval" / "baseline_seed2" / "summary.json").exists())]
    for m in MODELS:
        st.append((f"gepa_{m}", [PY, "-u", "-X", "utf8", "run_gepa.py", "--model", m], lambda m=m: gepa_done(m)))

    def final_cmd():
        prompts = ["seed"] + [m for m in MODELS if gepa_done(m)]
        return [PY, "-u", "-X", "utf8", "evaluate.py", "--name", "final", "--prompts", ",".join(prompts),
                "--models", ",".join(MODELS), "--splits", "test"]
    st.append(("final", final_cmd, lambda: (OUT / "eval" / "final" / "summary.json").exists()))
    return st


def progress_marker(name):
    """Something that grows while a stage makes progress (used to reset the failure count)."""
    m = name.removeprefix("gepa_")
    f = OUT / m / "progress.jsonl" if name.startswith("gepa_") else None
    return f.stat().st_size if f and f.exists() else 0


def run_stage(name, cmd):
    logf = LOGS / f"{name}.log"
    with open(logf, "a", encoding="utf-8") as out:
        out.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} start: {' '.join(cmd)}\n")
        out.flush()
        p = subprocess.Popen(cmd, cwd=HERE, stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=NO_WINDOW)
        set_status(stage=name, stage_pid=p.pid, stage_started=time.strftime("%Y-%m-%d %H:%M:%S"))
        while True:
            try:
                return p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                idle = (time.time() - logf.stat().st_mtime) / 60
                if idle > HANG_MINUTES:
                    log(f"{name}: no output for {idle:.0f} min, killing pid {p.pid}")
                    subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=NO_WINDOW)
                    p.wait()
                    return "hang"


def main():
    if not acquire_lock():
        return 0
    log(f"supervisor start (pid {os.getpid()})")
    set_status(supervisor_pid=os.getpid(), supervisor_started=time.strftime("%Y-%m-%d %H:%M:%S"), stage=None,
               given_up=[], done=[])
    keep_awake()
    ensure_own_ollama()
    stop = threading.Event()
    threading.Thread(target=watchdog, args=(stop,), daemon=True).start()
    gfile = SUP / "given_up.json"  # persists across relaunches; delete it to retry those stages
    given_up = json.loads(gfile.read_text()) if gfile.exists() else []
    for name, cmd, done in stages():
        if name in given_up:
            log(f"{name}: skipped (given up earlier; delete {gfile.name} to retry)")
            continue
        fails, marker = 0, progress_marker(name)
        while not done():
            c = cmd() if callable(cmd) else cmd
            log(f"{name}: start (attempt {fails + 1})")
            rc = run_stage(name, c)
            if rc == 0 and done():
                break
            new_marker = progress_marker(name)
            fails = 0 if new_marker > marker else fails + 1
            marker = new_marker
            log(f"{name}: exited with {rc}; consecutive failures without progress: {fails}")
            set_status(last_failure={"stage": name, "rc": str(rc), "time": time.strftime("%Y-%m-%d %H:%M:%S")})
            if fails >= MAX_FAILS:
                log(f"{name}: GIVING UP after {fails} failures; see logs/{name}.log")
                given_up.append(name)
                gfile.write_text(json.dumps(given_up))
                break
            if not ollama_up():
                restart_ollama(f"{name} failed and Ollama is down")
            delay = BACKOFF[min(fails, len(BACKOFF) - 1)]
            log(f"{name}: retrying in {delay}s")
            time.sleep(delay)
        if done():
            log(f"{name}: done")
            set_status(done=_status.get("done", []) + [name])
        set_status(given_up=given_up)
    write_plot()
    stop.set()
    set_status(stage="ALL DONE" if not given_up else "DONE WITH FAILURES", stage_pid=None)
    log(f"queue finished; given up: {given_up or 'none'}")
    if not given_up:
        subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True, creationflags=NO_WINDOW)
        log("scheduled task removed")
    (SUP / "supervisor.lock").unlink(missing_ok=True)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        log("SUPERVISOR CRASH: " + traceback.format_exc().replace("\n", " | "))
        sys.exit(1)
