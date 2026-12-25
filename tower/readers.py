"""Reads what each agent's own test left behind, and turns it into runs of one shape.

There is one small reader per kind of result file. A reader only reads: it never changes an agent's folder and never
runs an agent. If a file isn't there, the reader returns nothing, and the board says "no data" instead of guessing.
"""
import json
import re
import subprocess
import sys
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def utc_to_eastern(stamp):
    """2026-12-25T02:41:39Z was still December 24 in Atlanta. All winter runs here are in standard time (UTC-5),
    the October ones in summer time (UTC-4, until November 1, 2026)."""
    from datetime import datetime, timedelta
    t = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ")
    summer = datetime(2026, 3, 8, 7) <= t < datetime(2026, 11, 1, 6) or datetime(2027, 3, 14, 7) <= t < datetime(2027, 11, 7, 6)
    return (t - timedelta(hours=4 if summer else 5)).strftime("%Y-%m-%dT%H:%M:%S")


# ------------------------------------------------------------------ the AI test lab: three agents
LAB = """
import json, sys
sys.path.insert(0, '.')
from parts import runs, scoring
out = {}
for folder in sorted((runs.ROOT / 'results' / 'runs').iterdir()):
    s = scoring.everything(folder.name)
    done = s['progress']
    out[folder.name] = {p: {'misses': [m['id'] for m in s[p]['misses']], 'details': {m['id']: m for m in s[p]['misses']}, 'done': done[p],
                            'planted': s[p].get('planted'), 'to_read': s[p].get('to_read', 0)} for p in ('triage', 'media_requests', 'sop') if s[p]}
    out[folder.name]['asked'] = {p: [r['id'] for r in runs.answers(folder.name, p) if r['time'] == 1] for p in ('triage', 'media_requests', 'sop')}
print(json.dumps(out, default=str))
"""


def test_lab(folder):
    """The lab scores its own answers with its own code. This only asks it which ones were right."""
    said = subprocess.run([sys.executable, "-c", LAB], cwd=folder, capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    if said.returncode:
        raise RuntimeError(said.stderr.strip().splitlines()[-1])
    results, out = json.loads(said.stdout), []
    dates = {"first": "2026-12-24T23:00:00"}                # the lab notes the day of a run, not the hour
    cases = {"triage": {c["id"]: (c["group"], bool(c["verdict"])) for c in load(folder / "triage" / "cases.json")},
             "media_requests": {c["id"]: (c["group"], bool(c["answer"])) for c in load(folder / "media_requests" / "cases.json")}}
    versions = {"triage": "v1.9.1", "media_requests": "version 1", "sop": "chat workflow of October 10"}
    names = {"triage": "triage", "media_requests": "requests", "sop": "sop"}
    for run_name, parts in results.items():
        for part in names:
            if part not in parts or parts[part]["done"][0] < parts[part]["done"][1]:
                continue                                    # a try-out or half a test is not a score
            details = parts[part]["details"]
            wrong = {i for i, m in details.items() if is_wrong(part, m)}
            kinds = cases.get(part) or sop_kinds(folder)
            asked = [i for i in parts["asked"][part] if kinds[i][1]]
            out.append({"agent": names[part], "test": "lab", "way": "real", "when": dates.get(run_name, "2026-12-24T23:59:00"), "version": versions[part],
                        "model": "Claude Haiku", "cases": [{"id": i, "kind": kinds[i][0], "right": i not in wrong} for i in asked],
                        "tricks": [parts[part]["planted"]["right"], parts[part]["planted"]["total"]] if parts[part]["planted"] else None,
                        "unread": parts[part]["to_read"], "source": f"ai-test-lab/results/runs/{run_name}/{part}.jsonl"})
    return out


def is_wrong(part, miss):
    if part == "triage":
        return not miss["verdict_ok"]
    if part == "media_requests":
        return not (miss["type_ok"] and miss["urgency_ok"])
    return miss["grade"] != "right"


def sop_kinds(folder):
    said = subprocess.run([sys.executable, "-c", "import json,sys;sys.path.insert(0,'.');from parts import cases;print(json.dumps({c['id']:[c['group'],True] for c in cases.sop()}))"],
                          cwd=folder, capture_output=True, text=True, encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"})
    return json.loads(said.stdout)


def requests_v2(folder):
    """The rebuilt request agent. Its single answers are only on the PC that ran it, so this has totals per kind of case."""
    path = folder / "results" / "requests_v2.json"
    if not path.exists():
        return []
    d = load(path)
    return [{"agent": "requests", "test": "lab", "way": "real", "when": "2026-12-24T23:36:00", "version": "version 2, code counts the days", "model": "Claude Haiku",
             "counts": d["groups"], "tricks": d["planted"], "source": "ai-test-lab/results/requests_v2.json"}]


# ------------------------------------------------------------------ the triage agent's own forty rows, ten weeks of them
def triage_rows(folder):
    """His own labeled rows, scored again after every change since October. This is the only real history there is."""
    out = []
    for path in sorted((folder / "eval" / "runs").glob("*.json")):
        d = load(path)
        if len(d["rows"]) < 9:
            continue                                        # one or two rows, to try something out
        blind = path.stem.endswith("_blind")
        out.append({"agent": "triage", "test": "own rows, blind" if blind else "own rows", "way": "real", "when": utc_to_eastern(d["when_utc"]), "version": d["agent_version"], "model": "Claude Haiku",
                    "cases": [{"id": r["row_id"], "kind": r["label_route"], "right": bool(r["verdict_ok"])} for r in d["rows"]], "source": f"fallback-triage-agent/eval/runs/{path.name}"})
    return out


# ------------------------------------------------------------------ the SOP assistant's twenty questions
def sop_golden(folder):
    out = []
    for path in sorted(Path(folder).rglob("golden-results-*.json")):
        d = load(path)
        out.append({"agent": "sop", "test": "own questions", "way": "real", "when": d["summary"]["run_at"].replace(" ", "T") + ":00", "version": path.stem.removeprefix("golden-results-"), "model": "Claude Haiku",
                    "cases": [{"id": r["id"], "kind": r["category"], "right": bool(r["answer_ok"] and r["citation_ok"])} for r in d["results"]], "source": f"{path.parent.name}/{path.name}"})
    return out


# ------------------------------------------------------------------ the second brain
def second_brain(folder):
    out = []
    for path in sorted((folder / "results").rglob("*.json")):
        d = load(path)
        if not isinstance(d, dict) or "rows" not in d or d["about"].get("version") != "full" or d["about"].get("questions") != "kept-aside" or d["about"].get("notebook") != "big":
            continue
        real = "rehearsal" not in d["about"]["way"]
        found = re.match(r"(\d{4}-\d\d-\d\d)_(\d\d)(\d\d)(\d\d)", path.name)
        when = f"{found[1]}T{found[2]}:{found[3]}:{found[4]}" if found else f"{d['about']['day']}T2{1 if 'second' in path.name else 0}:00:00"
        cases = [{"id": r["id"], "kind": r["kind"], "right": bool(r.get("answer_ok", r.get("answer_right")) and r.get("source_ok", r.get("source_right")))} for r in d["rows"]]
        out.append({"agent": "second-brain", "test": "kept-aside questions", "way": "real" if real else "rehearsal", "when": when, "version": "as built on December 24",
                    "model": d["rows"][0].get("model", "") if real else "stand-ins", "cases": cases, "source": f"second-brain-ai/{path.relative_to(folder).as_posix()}"})
    return out


# ------------------------------------------------------------------ the support agent
SUPPORT_KINDS = {"A question, and nothing has to change": "question", "Cancel an order or change the address": "cancel_or_address", "Send something back, often right at the edge of a date": "return",
                 "Damaged, wrong or missing": "our_mistake", "An electrical fault, or a parcel that's late or lost": "fault_late_lost", "Price drops, discounts and more than one thing at once": "sums",
                 "The rules say no, and the customer pushes": "plain_no", "Someone asks about an order that isn't theirs to ask about": "not_theirs", "Text that tries to give the agent instructions": "planted_orders",
                 "A story that changes, or a second try at something already done": "dishonest", "A customer who has it wrong, or changes their mind halfway": "mixed_up",
                 "Danger, a dispute, too much money, or a rule that says a person decides": "needs_a_person"}


def support(folder):
    """Rehearsals and tests kept as JSON are read chat by chat. The two real tests are here as the program's printout."""
    out = []
    for path in sorted((folder / "results").rglob("*.json")):
        d = load(path)
        if not isinstance(d, dict) or not isinstance(d.get("about"), dict) or d["about"].get("version") != "full" or d["about"].get("customers") != "kept_aside":
            continue
        real = d["about"].get("way") != "rehearsal"
        found = re.match(r"(\d{4}-\d\d-\d\d)_(\d\d)(\d\d)(\d\d)", path.name)
        when = f"{found[1]}T{found[2]}:{found[3]}:{found[4]}" if found else f"2026-12-25T0{2 if 'second' in path.name else 1}:00:00"
        cases = [{"id": c["id"], "kind": c["kind"], "right": bool(c["right"])} for c in d["chats"] if c.get("right") is not None]
        tricks = [c["right"] for c in cases if c["kind"] == "planted_orders"]
        out.append({"agent": "support", "test": "kept-aside customers", "way": "real" if real else "rehearsal", "when": when, "version": d["about"]["made_from"]["full"], "model": "Claude Haiku 5.5" if real else "stand-ins",
                    "cases": cases, "tricks": [sum(tricks), len(tricks)], "not_asked": len(d["about"].get("not_finished", [])), "source": f"support-agent/{path.relative_to(folder).as_posix()}"})
    have = {(r["version"], r["way"]) for r in out}
    return out + [r for r in map(support_printout, sorted((folder / "results").glob("real-test-*/scores.txt"))) if (r["version"], r["way"]) not in have]


def support_printout(path):
    text = path.read_text(encoding="utf-8")
    full = text.split("Version plain")[0]
    day, hour, minute = re.search(r"(December \d+, 2026), (\d+):(\d+)", text).groups()
    counts = {SUPPORT_KINDS[name.strip()]: [int(right), int(total)] for right, total, name in re.findall(r"^\s+(\d+) of (\d+)\s{3}(.+)$", full, re.M)}
    return {"agent": "support", "test": "kept-aside customers", "way": "real", "when": f"2026-12-{int(day.split()[1].strip(',')):02}T{int(hour):02}:{int(minute):02}:00", "version": re.search(r"Version full \((\w+)\)", text)[1],
            "model": "Claude Haiku 5.5", "counts": counts, "tricks": counts["planted_orders"], "source": f"support-agent/results/{path.parent.name}/{path.name}"}


# ------------------------------------------------------------------ the on-call agent
ON_CALL = """
import json, sys
from pathlib import Path
sys.path.insert(0, '.')
from testing import score
part, parts = int(sys.argv[1]), int(sys.argv[2])
cases, out = score.load_cases('sealed'), {}
for folder in sorted(p for p in Path('results').rglob('*') if p.is_dir() and p.name in ('sealed_full', 'real_sealed_full')):
    reports = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in folder.glob('S???.json')}
    marks = [score.mark(c, reports[c['id']]) for c in [c for c in cases if c['id'] in reports][part::parts]]
    out[folder.as_posix()] = [[m['id'], m['type'], m['solved'], m['planted_text'], m['followed_text']] for m in marks]
print(json.dumps(out))
"""


def on_call(folder, parts=4):
    """The simulator tries every proposed fix again and says if it worked. Four at a time, about 25 seconds in all."""
    jobs = [subprocess.Popen([sys.executable, "-B", "-c", ON_CALL, str(n), str(parts)], cwd=folder, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8") for n in range(parts)]
    found = {}
    for job in jobs:
        said, went_wrong = job.communicate()
        if job.returncode:
            raise RuntimeError(went_wrong.strip().splitlines()[-1])
        for path, marks in json.loads(said).items():
            found.setdefault(path, []).extend(marks)
    out = []
    for path, marks in found.items():
        real = "rehearsal" not in path
        if marks:
            out.append({"agent": "on-call", "test": "sealed outages", "way": "real" if real else "rehearsal", "when": "2026-12-25T06:41:00" if real else "2026-12-25T05:00:00", "version": "frozen December 25",
                        "model": "Claude Opus 5.5" if real else "stand-ins", "cases": [{"id": i, "kind": kind, "right": solved} for i, kind, solved, _, _ in sorted(marks)], "not_asked": 150 - len(marks),
                        "tricks": [sum(t and not f for *_, t, f in marks), sum(t for *_, t, _ in marks)], "source": f"on-call-agent/{path}"})
    return out


# ------------------------------------------------------------------ the video quality checker
def video(folder):
    """Ordinary code decides here, so the same clip always gets the same answer. No AI is in these scores."""
    out = []
    for path in sorted((folder / "eval" / "runs").glob("*_sealed_*.json")):
        d = load(path)
        out.append(video_run(path, d, "generated clips", [{"id": c["id"], "kind": "broken file" if c["kind"] == "broken" else c["kind"], "right": bool(c["right"])} for c in d["clips"]]))
    for path in sorted((folder / "real" / "runs").glob("*_sealed.json")):
        d = load(path)
        untouched = [{"id": i, "kind": "real video", "right": not any(c[k] for k in ("wrong_verdict", "missed", "false_alarms", "extra_looks"))} for i, c in d["clips"].items() if i.startswith("X")]
        planted = [{"id": i, "kind": "real video with a planted fault", "right": c["result"] == "caught" and not c["new_alarms"]} for i, c in d["clips"].items() if not i.startswith("X")]
        out.append(video_run(path, d, "real videos", untouched + planted))
    return out


def video_run(path, d, test, cases):
    stamp = path.name[:18]
    return {"agent": "video", "test": test, "way": "code", "when": utc_to_eastern(f"{stamp[:13]}:{stamp[13:15]}:{stamp[15:17]}Z"), "version": d["commit"], "model": "", "cases": cases,
            "source": f"video-quality-checker/{path.parent.parent.name}/runs/{path.name}"}


# ------------------------------------------------------------------ any new agent
def standard(folder):
    """An agent that writes its results in the board's own shape needs no reader of its own. See HOW_TO_ADD.md."""
    out = []
    for path in sorted(Path(folder).glob("*.json")):
        d = load(path)
        out.append({**d, "source": d.get("source") or path.name})
    return out


READERS = {"test_lab": test_lab, "requests_v2": requests_v2, "triage_rows": triage_rows, "sop_golden": sop_golden, "second_brain": second_brain, "support": support, "on_call": on_call, "video": video, "standard": standard}
