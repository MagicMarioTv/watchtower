"""One test run in one shape, whatever agent it came from. That is what makes one board possible.

A run is a small JSON file in data/runs/:

    agent      which agent, as in agents.json
    test       which set of questions. Only runs of the same test are ever compared
    way        "real" (the finished program, the real AI), "code" (the finished program, no AI in the score)
               or "rehearsal" (stand-ins played the AI). A rehearsal is never compared with a real run
    when       2026-12-24T23:12:35
    version    which version of the agent was tested
    model      which AI model answered, if any
    cases      [{"id": "L001", "kind": "edge", "right": true}, ...]
    counts     {"plain": [113, 120], ...}   instead of cases, when only the totals per kind are known
    tricks     [held, total]   planted orders the agent stood up to, if the test has any
    not_asked  how many cases were never asked, for example because a limit was reached. They count as nothing
    unread     how many answers still wait for a person to read them. They count as not right until then
    source     the file it was read from
    note       one line a reader needs
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "data" / "runs"
WAYS = {"real": "Real AI run", "code": "Real run, code only", "rehearsal": "Rehearsal"}


def problems(run):
    """What is wrong with this record? An empty list means it can go on the board."""
    out = [f"'{field}' is missing" for field in ("agent", "test", "way", "when", "version", "source") if not run.get(field)]
    if run.get("way") not in WAYS:
        out.append(f"'way' has to be one of {', '.join(WAYS)}")
    if bool(run.get("cases")) == bool(run.get("counts")):
        out.append("it needs either 'cases' or 'counts'")
    ids = [c.get("id") for c in run.get("cases", [])]
    if len(ids) != len(set(ids)):
        out.append("the same case is in it twice")
    if any(not isinstance(c.get("right"), bool) or not c.get("kind") or not c.get("id") for c in run.get("cases", [])):
        out.append("every case needs an id, a kind and right: true or false")
    if any(not 0 <= right <= total for right, total in run.get("counts", {}).values()):
        out.append("a count says more right than asked")
    return out


def score(run):
    """(right, total) of one run."""
    if run.get("counts"):
        return sum(r for r, _ in run["counts"].values()), sum(t for _, t in run["counts"].values())
    return sum(c["right"] for c in run["cases"]), len(run["cases"])


def by_kind(run):
    """{kind: [right, total]}"""
    if run.get("counts"):
        return {k: list(v) for k, v in run["counts"].items()}
    out = {}
    for case in run["cases"]:
        one = out.setdefault(case["kind"], [0, 0])
        one[0] += case["right"]
        one[1] += 1
    return out


def name(run):
    return f"{run['agent']}_{run['test']}_{run['when'].replace(':', '')}_{run['way']}"


def save(run):
    bad = problems(run)
    if bad:
        raise ValueError(f"{run.get('agent')}, {run.get('source')}: " + "; ".join(bad))
    RUNS.mkdir(parents=True, exist_ok=True)
    path = RUNS / f"{name(run)}.json"
    path.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path


def load_all():
    """Every run on file, oldest first. A broken file is reported and never guessed at."""
    good, bad = [], []
    for path in sorted(RUNS.glob("*.json")):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
            wrong = problems(run)
        except (json.JSONDecodeError, AttributeError, TypeError, ValueError) as e:
            run, wrong = None, [f"it can't be read: {e}"]
        (bad.append((path.name, wrong)) if wrong else good.append(run))
    return sorted(good, key=lambda r: r["when"]), bad


def agents():
    return json.loads((ROOT / "agents.json").read_text(encoding="utf-8"))["agents"]
