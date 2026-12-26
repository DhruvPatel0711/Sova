"""Same task in LangGraph and in plain Python + SQLite: extract, approve, move, report.
Workers are killed with os._exit, so nothing gets a chance to clean up."""
import json, os, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

STEPS = ["extract", "move", "report"]          # "move" needs approval

def effect(log, name, kill, verify):
    if kill == f"before_{name}": os._exit(9)
    done = log.exists() and name in log.read_text().split()
    if not (verify and done):
        with log.open("a") as f: f.write(name + "\n"); f.flush(); os.fsync(f.fileno())
    if kill == f"after_{name}": os._exit(9)    # effect happened, checkpoint did not

def plain(db, log, approve, kill, verify):
    c = sqlite3.connect(db, isolation_level=None)
    c.execute("create table if not exists step(name text primary key, state text)")
    if approve: c.execute("insert or replace into step values('approval','done')")
    state = dict(c.execute("select name, state from step"))
    for s in STEPS:
        if state.get(s) == "done": continue
        if s == "move" and state.get("approval") != "done": return "waiting"
        c.execute("insert or replace into step values(?, 'started')", (s,))
        effect(log, s, kill, verify)
        c.execute("insert or replace into step values(?, 'done')", (s,))
    return "finished"

def graph(db, log, approve, kill, verify, durability):
    from typing import TypedDict
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import Command, interrupt
    class S(TypedDict, total=False): ok: bool
    def node(name):
        def run(state): effect(log, name, kill, verify); return {}
        return run
    g = StateGraph(S)
    for s in STEPS: g.add_node(s, node(s))
    g.add_node("approval", lambda s: {"ok": interrupt("approve move?")})
    for a, b in [(START, "extract"), ("extract", "approval"), ("approval", "move"), ("move", "report"), ("report", END)]:
        g.add_edge(a, b)
    with SqliteSaver.from_conn_string(db) as saver:
        app = g.compile(checkpointer=saver); cfg = {"configurable": {"thread_id": "1"}}
        fresh = not app.get_state(cfg).created_at
        waiting = any(t.interrupts for t in app.get_state(cfg).tasks)
        if waiting and not approve: return "waiting"
        app.invoke(Command(resume=True) if approve else ({} if not fresh else {"ok": False}) if fresh else None, cfg, durability=durability)
        return "waiting" if app.get_state(cfg).next else "finished"

def worker(a):
    impl, db, log, approve, kill, verify = a
    args = (db, Path(log), approve == "1", kill, verify == "1")
    print(plain(*args) if impl == "plain" else graph(*args, durability=impl.split("-")[1]))

def call(*a):
    r = subprocess.run([sys.executable, __file__, "worker", *a], capture_output=True, text=True)
    if r.returncode not in (0, 9): raise RuntimeError(r.stderr[-1500:])
    return r.stdout.strip() if r.returncode == 0 else "killed"

def scenario(impl, kill, verify):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        db, log = str(Path(d, "s.db")), str(Path(d, "log"))
        trace = [call(impl, db, log, "0", "none", verify),       # stops at the approval
                 call(impl, db, log, "0", "none", verify)]       # restart without approval
        unapproved_ran = "move" in Path(log).read_text()
        trace += [call(impl, db, log, "1", kill, verify),        # approve, then die
                  call(impl, db, log, "0", "none", verify)]      # resume
        got = Path(log).read_text().split()
        return dict(impl=impl, kill=kill, verify=verify == "1", trace=trace, effects=got,
                    approval_held=not unapproved_ran, exactly_once=got == STEPS)

def import_cost(mod):
    code = f"import time,psutil,os;p=psutil.Process();m=p.memory_info().rss;t=time.perf_counter();import {mod};print(round(time.perf_counter()-t,2),round((p.memory_info().rss-m)/1e6,1))"
    s, mb = subprocess.check_output([sys.executable, "-c", code], text=True).split()
    return dict(seconds=float(s), mb=float(mb))

if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]: worker(sys.argv[2:]); sys.exit()
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(i, k, v) for i in ("plain", "graph-async", "graph-sync")
            for k in ("before_report", "after_move") for v in ("0", "1")]
    with ThreadPoolExecutor(3) as ex: rows = list(ex.map(lambda j: scenario(*j), jobs))
    costs = {m: import_cost(m) for m in ("sqlite3", "langgraph.graph,langgraph.checkpoint.sqlite")}
    print(json.dumps(dict(import_cost=costs, scenarios=rows), indent=1))
