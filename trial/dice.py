"""Part 1 of the proof, with dice. No AI and no agent runs here.

An agent is a stack of cases, and each case has its own chance of coming out right. A program throws the dice for one
run after another. Because the program decides when the agent gets worse, it knows which flags are true and which are
false. The stacks have the size, the kinds and the score of the nine real tests on the board.

    python -m trial.dice            about a minute
"""
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tower import compare, records, simple, status        # noqa: E402

# How much does an unchanged agent waver? With "hardly", most cases always come out the same. With "a lot", every
# case of a kind is a fresh throw at the same chance, which is the worst it can be.
WAVER = {"hardly": 0.3, "some": 3.0, "a lot": None}
WEEKS = 12


def stacks():
    """The real tests, as stacks of cases: {name: [(kind, share right), ...]}"""
    runs, _ = records.load_all()
    main = {("triage", "lab", "real"), ("requests", "lab", "real"), ("sop", "lab", "real"), ("second-brain", "kept-aside questions", "real"),
            ("support", "kept-aside customers", "real"), ("on-call", "sealed outages", "rehearsal"), ("triage", "own rows", "real")}
    newest = {(r["agent"], r["test"], r["way"]): r for r in runs if (r["agent"], r["test"], r["way"]) in main}
    return {f"{agent}, {test}": [(kind, (right + 0.5) / (total + 1), total) for kind, (right, total) in records.by_kind(run).items()] for (agent, test, _), run in newest.items()}


def new_agent(stack, waver, rng):
    """Give every case its own chance of coming out right."""
    out = []
    for kind, share, total in stack:
        for n in range(total):
            chance = share if WAVER[waver] is None else rng.betavariate(share * WAVER[waver], (1 - share) * WAVER[waver])
            out.append([f"{kind}-{n}", kind, chance])
    return out


def throw(agent, rng):
    return {"cases": [{"id": i, "kind": kind, "right": rng.random() < chance} for i, kind, chance in agent]}


# ------------------------------------------------------------------ ways to get worse
def all_over(agent, points, rng):
    """Every case gets a little worse, as when a weaker model is put in."""
    level = sum(c for _, _, c in agent) / len(agent)
    return [[i, k, c * (1 - points / level)] for i, k, c in agent]


def one_kind(agent, left, rng):
    """One kind of case breaks and the rest stays as it was, as when a rule is forgotten. `left` still come out right."""
    sizes = {}
    for _, kind, _ in agent:
        sizes[kind] = sizes.get(kind, 0) + 1
    broken = rng.choice(sorted(sizes))
    return [[i, k, c * left if k == broken else c] for i, k, c in agent]


SLIPS = {"3 points, all over": lambda a, r: all_over(a, 0.03, r), "5 points, all over": lambda a, r: all_over(a, 0.05, r), "10 points, all over": lambda a, r: all_over(a, 0.10, r),
         "20 points, all over": lambda a, r: all_over(a, 0.20, r), "one kind, half of it": lambda a, r: one_kind(a, 0.5, r), "one kind, all of it": lambda a, r: one_kind(a, 0.0, r)}


def flags(bar, since):
    """What each version says about the newest run."""
    out = {"watchtower": status.judge([bar], since)["light"]}
    for name, rule in simple.ALL.items():
        out[name] = "slipping" if rule(bar, since[-1]) else ""
    return out


def with_a_repeat(bar, again, bad):
    """What a person would do with "run it again": run it again, once, and look at both runs together."""
    first = again(bad)
    light = status.judge(bar, [first])["light"]
    return status.judge(bar, [first, again(bad)])["light"] if light == "watch" else light


def one_life(job):
    """One agent: a first run, then twelve weeks unchanged, and next to that one week with each slip, and a slow leak."""
    name, stack, waver, seed = job
    rng = random.Random(f"proof {name} {waver} {seed}")       # other throws than the ones the limits were tried out on
    agent = new_agent(stack, waver, rng)
    bar = throw(agent, rng)
    out, since = [], []
    for week in range(1, WEEKS + 1):
        since.append(throw(agent, rng))
        out.append((name, waver, "unchanged", week, flags(bar, since)))
    second, again = throw(agent, rng), lambda some: throw(some, rng)
    for slip, how in {"unchanged": lambda a, r: a, **SLIPS}.items():
        bad = how(agent, rng)
        if slip != "unchanged":
            out.append((name, waver, slip, 1, flags(bar, [throw(bad, rng)])))
        out.append((name, waver, slip, 0, {"with one repeat": with_a_repeat([bar], again, bad), "with one repeat and a bar of two runs": with_a_repeat([bar, second], again, bad)}))
    since = []
    for week in range(1, WEEKS + 1):
        since.append(throw(all_over(agent, 0.01 * week, rng), rng))
        out.append((name, waver, "1 point every week", week, flags(bar, since)))
    return out


def notice(job):
    """How far would this agent have to fall before the next run says "slipping" in 8 of 10 tries?"""
    name, stack = job
    rng = random.Random(f"notice {name}")
    for points in range(1, 100):
        hits = 0
        for _ in range(200):
            agent = new_agent(stack, "some", rng)
            hits += status.judge([throw(agent, rng)], [throw(all_over(agent, min(points / 100, 0.999), rng), rng)])["light"] == "slipping"
        if hits >= 160:
            return name, points
    return name, None


def main(lives=150):
    jobs = [(name, stack, waver, seed) for name, stack in stacks().items() for waver in WAVER for seed in range(lives)]
    with ProcessPoolExecutor() as pool:
        rows = [row for life in pool.map(one_life, jobs, chunksize=10) for row in life]
    return rows


def table(rows):
    """{what: {version: share flagged}}, over all agents alike, plus the same for each stack."""
    out = {}
    for name, waver, what, week, said in rows:
        for version, light in said.items():
            for where in ("all", name, f"waver {waver}"):
                spot = out.setdefault(where, {}).setdefault(what if what != "1 point every week" else f"1 point every week, week {week}", {}).setdefault(version, [0, 0, 0])
                spot[0] += light == "slipping"
                spot[1] += light in ("slipping", "watch")
                spot[2] += 1
    return out


if __name__ == "__main__":
    lives = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    done = table(main(lives))
    with ProcessPoolExecutor() as pool:
        falls = dict(pool.map(notice, stacks().items()))
    (ROOT / "trial" / "results").mkdir(exist_ok=True)
    (ROOT / "trial" / "results" / "dice.json").write_text(json.dumps({"lives": lives, "weeks": WEEKS, "table": done, "notice": falls}, indent=1) + "\n", encoding="utf-8", newline="\n")
    for what, versions in done["all"].items():
        if "week" not in what or what.split()[-1] in ("3", "6", "9", "12"):
            print(f"{what:<30}" + "  ".join(f"{v}: {100 * a / n:.1f}%" + (f" (run it again too: {100 * b / n:.1f}%)" if v == "watchtower" else "") for v, (a, b, n) in versions.items()))
    print("\nThe fall in points that the next run would notice in 8 of 10 tries:", falls)
