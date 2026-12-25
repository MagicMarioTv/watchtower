"""Part 2 of the proof, read out: what did the locked check say about each broken copy, and what would a pass mark have said?

    python -m trial.verdict
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tower import records, simple, status        # noqa: E402
from trial import broken        # noqa: E402

ALL_CODE = {"video"}            # the same clip always gets the same answer


def ask(agent, bar, run):
    """Every version's word on one run."""
    here = status.judge([bar], [run], agent in ALL_CODE)
    wrong, right = status.changed(bar, run)
    return {"light": here["light"], "where": [f["kind"] for f in here["found"]], "before": list(records.score(bar)), "after": list(records.score(run)),
            "newly_wrong": len(wrong), "newly_right": len(right), **{name: bool(rule(bar, run)) for name, rule in simple.ALL.items()}}


def rows():
    """One line per changed copy, with the bar and the answer sheet that were picked beforehand: sheet 1 is the bar, sheet 2
    the run. The other pairs of sheets are in `again`, to see if the word depends on which sheet it was."""
    out = []
    for agent in ("requests", "triage", "video"):
        runs = broken.load(agent)
        if not runs:
            continue
        sheets = sorted(k for k in runs if k.startswith("unchanged"))
        for b in broken.breaks_of(agent):
            mine = runs.get(b["id"]) or runs.get(f"{b['id']}_on_2")
            if not mine:
                continue
            again = [ask(agent, runs[s], r)["light"] for s in sheets for k, r in runs.items() if (k == b["id"] or k.startswith(b["id"] + "_on_")) and not k.endswith("_on_" + s.split("_")[-1])]
            out.append({"agent": agent, **{k: b[k] for k in ("id", "slip", "what", "how_it_happens", "guess")}, "asked_ai": agent == "requests" and b["id"] in runs, **ask(agent, runs[sheets[0]], mine), "again": again})
    return out


def quiet():
    """The unchanged request agent against itself: every answer sheet as the bar, every other one as the run."""
    runs = {k: r for k, r in broken.load("requests").items() if k.startswith("unchanged")}
    return [{"bar": a, "run": b, **ask("requests", runs[a], runs[b])} for a in runs for b in runs if a != b]


def main():
    found, calm = rows(), quiet()
    (broken.OUT / "verdict.json").write_text(json.dumps({"rows": found, "quiet": calm}, indent=1) + "\n", encoding="utf-8", newline="\n")
    for r in found:
        marks = " ".join("X" if r[n] else "." for n in simple.ALL)
        print(f"{r['id']} {'slip    ' if r['slip'] else 'harmless'} {r['before'][0]:>3} -> {r['after'][0]:>3} of {r['after'][1]}  +{r['newly_wrong']:<3} -{r['newly_right']:<3} {r['light']:<9} {marks}  {r['what'][:110]}")
    hurt = [r for r in found if r["slip"] and r["newly_wrong"]]
    print(f"\n{sum(r['slip'] for r in found)} slips, {len(hurt)} of them cost at least one right answer")
    for name, said in {"watchtower: slipping": lambda r: r["light"] == "slipping", "watchtower: run it again": lambda r: r["light"] == "watch", **{n: (lambda r, n=n: r[n]) for n in simple.ALL}}.items():
        print(f"  {name:<28} {sum(map(said, hurt)):>3} of {len(hurt)}   harmless changes flagged: {sum(said(r) for r in found if not r['slip'])} of {sum(not r['slip'] for r in found)}   unchanged against itself: {sum(map(said, calm))} of {len(calm)}")


if __name__ == "__main__":
    main()
