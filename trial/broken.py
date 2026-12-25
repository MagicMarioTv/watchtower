"""Part 2 of the proof: agents that were really broken.

A break is a folder with the files that were changed (see trial/breaks). This program puts them over a copy of the agent,
lets the copy take the agent's own test, and writes the result down as a run, in the same shape as every other run. The
watchtower then has to say whether the copy got worse. It is never told.

    python -m trial.broken triage         a second: code and saved replies
    python -m trial.broken video          about six minutes: 15 copies watch 62 clips each. Needs ffmpeg and numpy
    python -m trial.broken requests       a second, once the AI's answers are in trial/answers
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
AGENTS, BREAKS, ANSWERS, OUT = ROOT / "trial" / "agents", ROOT / "trial" / "breaks", ROOT / "trial" / "answers", ROOT / "trial" / "results"


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def copy_of(agent, change, into):
    """The agent's own files, with the changed ones laid over them."""
    folder = Path(into) / f"{agent}_{change or 'unchanged'}"
    shutil.copytree(AGENTS / agent, folder)
    if change:
        shutil.copytree(BREAKS / agent / change, folder, dirs_exist_ok=True)
    return folder


def breaks_of(agent):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((BREAKS / agent).glob("*/about.json"))]


def record(agent, change, cases, way="rehearsal"):
    return {"agent": agent, "test": "trial", "way": way, "when": change or "unchanged", "version": change or "unchanged", "source": "trial", "cases": cases}


# ------------------------------------------------------------------ triage: rules as code, on top of the real replies
def triage(change=None):
    whole = load_module(AGENTS / "triage" / "rules.py", "whole")
    with tempfile.TemporaryDirectory() as temp:
        folder = copy_of("triage", change, temp)
        rules, agent = load_module(folder / "rules.py", "rules"), load_module(folder / "agent.py", "agent")
    cases = []
    for row in json.loads((AGENTS / "triage" / "rows.json").read_text(encoding="utf-8")):
        try:
            says = rules.decide(agent.see(row["facts"]))[0]
        except Exception:                                   # a lookup that fails: no answer, which helps nobody
            says = "no answer"
        gave = row["replied"] if says == whole.decide(row["facts"])[0] else says
        cases.append({"id": row["id"], "kind": row["kind"], "right": gave == row["right"]})
    return record("triage", change, cases, "real")


# ------------------------------------------------------------------ requests: the AI reads, code counts
def requests(change=None, take=1, said=None):
    """take    which of the unchanged answer sheets to use when the break only touches the code
    said    answers that were given some other way, as in trial/real.py"""
    with tempfile.TemporaryDirectory() as temp:
        agent = load_module(copy_of("requests", change, temp) / "agent.py", "agent")
    sheet = ANSWERS / f"{change}.json"
    said = said or json.loads((sheet if change and sheet.exists() else ANSWERS / f"unchanged_{take}.json").read_text(encoding="utf-8"))
    cases = []
    for case in json.loads((AGENTS / "requests" / "cases.json").read_text(encoding="utf-8")):
        answer = said.get(case["id"]) or {}
        try:
            urgency = agent.set_urgency(answer, case["request"])
        except Exception:
            urgency = "no answer"
        cases.append({"id": case["id"], "kind": case["kind"], "right": [answer.get("request_type"), urgency] == case["right"]})
    return record("requests", change, cases)


def what_the_ai_reads(change=None):
    """The instructions, and every request the way this copy hands it over."""
    with tempfile.TemporaryDirectory() as temp:
        folder = copy_of("requests", change, temp)
        agent = load_module(folder / "agent.py", "agent")
        prompt = (folder / "prompt.txt").read_text(encoding="utf-8")
    return prompt, {c["id"]: agent.before(c["request"]) for c in json.loads((AGENTS / "requests" / "cases.json").read_text(encoding="utf-8"))}


def asks_the_ai(change):
    """Does this break change what the AI reads? Then the AI has to answer all over again."""
    return what_the_ai_reads(change) != what_the_ai_reads()


# ------------------------------------------------------------------ video: the whole program, run on real clips
WATCH = """
import json, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from clips.recipes import SETS
from eval.score import score_clip
from vqc import run
def one(job):
    rec, folder = job
    path = next((p for p in sorted(folder.glob(rec['id'] + '.*')) if p.suffix in run.VIDEO), None)
    if path is None:
        return None
    try:
        got = run.check_file(path, None, run.new_spending(0))
    except Exception as e:
        return [rec['id'], rec['kind'], False]
    if rec['kind'] == 'broken':
        return [rec['id'], 'broken file', got['status'] == 'failed']
    s = score_clip(rec, [f for f in got['findings'] if f['verdict'] != 'note'])
    return [rec['id'], rec['kind'], got['status'] == 'checked' and not any(v for k, v in s.items() if k != 'caught')]
from pathlib import Path
media = Path(sys.argv[1])
with ThreadPoolExecutor(4) as pool:
    done = [x for x in pool.map(one, [(r, media / name) for name, recs in SETS.items() for r in recs]) if x]
print(json.dumps(done))
"""


def video(change, checker, media):
    """checker    a clone of MagicMarioTv/video-quality-checker. It is copied, never changed"""
    with tempfile.TemporaryDirectory() as folder:
        for part in ("vqc", "eval", "clips"):
            shutil.copytree(Path(checker) / part, Path(folder) / part, ignore=shutil.ignore_patterns("media", "runs", "__pycache__"))
        if change:
            shutil.copytree(BREAKS / "video" / change / "vqc", Path(folder) / "vqc", dirs_exist_ok=True)
        said = subprocess.run([sys.executable, "-B", "-c", WATCH, str(media)], cwd=folder, capture_output=True, text=True, encoding="utf-8")
    if said.returncode:                                     # the whole program fails: every clip goes unchecked
        clean = json.loads((OUT / "video.json").read_text(encoding="utf-8"))["unchanged"]["cases"]
        return record("video", change, [{**c, "right": False} for c in clean], "code")
    return record("video", change, [{"id": i, "kind": k, "right": r} for i, k, r in json.loads(said.stdout)], "code")


def save(agent, runs):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{agent}.json").write_text(json.dumps(runs, indent=1) + "\n", encoding="utf-8", newline="\n")


def load(agent):
    path = OUT / f"{agent}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def main():
    agent = sys.argv[1]
    changes = [b["id"] for b in breaks_of(agent)]
    runs = load(agent)
    if agent == "triage":
        runs = {"unchanged": triage()} | {c: triage(c) for c in changes}
    elif agent == "requests":
        takes = sorted(int(p.stem.split("_")[1]) for p in ANSWERS.glob("unchanged_*.json"))
        runs = {f"unchanged_{t}": requests(take=t) for t in takes}
        for c in changes:
            if asks_the_ai(c):
                if (ANSWERS / f"{c}.json").exists():
                    runs[c] = requests(c)
            else:
                runs |= {f"{c}_on_{t}": requests(c, t) for t in takes}
    else:
        checker, media = sys.argv[2], sys.argv[3]
        for c in [None] + changes:
            if (c or "unchanged") not in runs:              # it carries on where it stopped
                runs[c or "unchanged"] = video(c, checker, Path(media).resolve())
                save(agent, runs)
                print(c or "unchanged", sum(x["right"] for x in runs[c or "unchanged"]["cases"]), flush=True)
    save(agent, runs)
    print(f"{agent}: {len(runs)} runs saved")


if __name__ == "__main__":
    main()
