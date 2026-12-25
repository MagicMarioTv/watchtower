"""One board over all the AI agents. It scores each one and says so when it starts to slip.

    uv run watchtower.py                 the board, in this window
    uv run watchtower.py explain support why an agent has its lamp, with every run it ever took
    uv run watchtower.py collect         read the newest results of every agent
    uv run watchtower.py page            draw the board as a web page: board.html
    uv run watchtower.py demo            break an agent on purpose and see what the board says
    uv run watchtower.py accept support "why"     let its newest run be the new bar, also if it's lower

Nothing here asks an AI, goes online or costs anything. It reads files and counts.
"""
import json
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from tower import board, compare, readers, records, status

ROOT = Path(__file__).resolve().parent
WAY = {"real": "real AI", "code": "code only", "rehearsal": "rehearsal"}


def show():
    rows = board.rows()
    print(f"\n{'':<24}{'':<15}{'score':<13}{'likely between':<17}{'what':<12}when")
    for row in rows:
        if row["no_data"]:
            print(f"{row['name']:<24}{status.LIGHTS['none']:<15}{row['no_data'][:70]}")
        for n, t in enumerate(row["real"] + row["rehearsed"]):
            score, span = f"{t['right']} of {t['total']}", f"{t['low'] * 100:.0f} and {t['high'] * 100:.0f}%"
            print(f"{row['name'] if n == 0 else '   ' + t['test']:<24}{status.LIGHTS[t['light']]:<15}{score:<13}{span:<17}{WAY[t['way']]:<12}{t['day']}")
    bad = [r["name"] for r in rows if r["light"] == "slipping"]
    print("\n" + (f"SLIPPING: {', '.join(bad)}. See why: uv run watchtower.py explain NAME" if bad else "No agent is slipping."))
    row, t = board.weakest(rows)
    print(f"Weakest right now: {row['name']}, {t['right']} of {t['total']} ({t['about']}).\n")
    return bool(bad)


def find(name):
    rows = {r["id"]: r for r in board.rows()}
    if name not in rows:
        sys.exit(f"I don't know '{name}'. Choose one of: {', '.join(rows)}")
    return rows[name]


def explain(name):
    row = find(name)
    print(f"\n{row['name']}. {row['does']}\n{status.LIGHTS[row['light']]}. {row['no_data'] or board.MEANS[row['light']]}")
    for t in row["real"] + row["rehearsed"]:
        print(f"\n  {t['about']}, {WAY[t['way']]}: {t['right']} of {t['total']} on {t['day']}\n  {t['why']}")
        for h in t["history"]:
            print(f"    {h['day']:<8}{h['right']:>4} of {h['total']:<5}{status.LIGHTS[h['light']]:<15}{h['version']}")
        weak = [k for k in t["kinds"] if k["right"] < k["total"]]
        print("    Not all right: " + ("; ".join(f"{k['name']} {k['right']} of {k['total']}" for k in weak) or "none"))
    print(f"\n  {row['known']}\n" if row["known"] else "")


def collect():
    """Read every agent's own results. A folder that isn't here keeps the runs that were read before."""
    setup = json.loads((ROOT / "agents.json").read_text(encoding="utf-8"))
    places = [(ROOT / p).resolve() for p in setup["look_in"]]
    for agent in setup["agents"]:
        for reader, folder in agent["reads"]:
            here = [p / folder for p in places if (p / folder).is_dir()]
            if not here:
                print(f"{agent['name']:<24}{folder}: not here, so nothing new")
            for where in here:
                try:
                    runs = [r for r in readers.READERS[reader](where) if r["agent"] == agent["id"]]
                    new = [r for r in runs if not (records.RUNS / f"{records.name(r)}.json").exists()]
                    for run in runs:
                        records.save(run)
                    print(f"{agent['name']:<24}{folder}: {len(runs)} runs, {len(new)} new")
                except Exception as wrong:                  # one agent's broken file must not hide the others
                    print(f"{agent['name']:<24}{folder}: COULD NOT BE READ. {type(wrong).__name__}: {wrong}")


def accept(name, reason):
    """Only a person may lower the bar, and has to say why."""
    row = find(name)
    if not row["real"]:
        sys.exit("There is no real run to accept.")
    if not reason:
        sys.exit(f'Say why, in quotes: uv run watchtower.py accept {name} "the new test is harder"')
    t = row["real"][0]
    notes = json.loads(board.ACCEPTED.read_text(encoding="utf-8")) if board.ACCEPTED.exists() else []
    notes.append({"track": f"{name}|{t['test']}|{t['way']}", "when": t["when"], "why": reason, "said_on": datetime.now().strftime("%Y-%m-%d")})
    board.ACCEPTED.write_text(json.dumps(notes, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"{row['name']}: {t['right']} of {t['total']} on {t['day']} is the bar from now on.")


def demo(which=""):
    """Put one planted fault into a copy of the triage agent and let the board judge it. No AI: the replies are saved ones."""
    from trial import broken
    choices = {b["id"]: b for b in broken.breaks_of("triage")}
    which = which.upper() or "T04"
    if which not in choices:
        sys.exit(f"Choose one of: {', '.join(choices)}")
    before, after = broken.triage(), broken.triage(which)
    after["when"] = "2099"                                  # any time later than the first
    agent = next(a for a in records.agents() if a["id"] == "triage")
    steps = status.follow([{**before, "when": "2026"}, after])
    a, b = records.score(before), records.score(after)
    print(f"\nChanged in a copy:        {choices[which]['what']}\nHow that happens:         {choices[which]['how_it_happens']}")
    print(f"\nBefore: {a[0]} of {a[1]}. After: {b[0]} of {b[1]}.\nThe board says:           {status.LIGHTS[steps[-1]['light']]}. {board.why(agent, steps[-1], 2)}")
    print(f"\nTry another one: {', '.join(choices)}\n")


def page():
    from tower import page as drawing
    path = drawing.write(ROOT / "board.html")
    print(f"Drawn: {path}")
    if "--open" in sys.argv:
        webbrowser.open(path.as_uri())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    words = [w for w in sys.argv[1:] if not w.startswith("--")] + ["", "", ""]
    command, name, reason = words[0], words[1], words[2]
    if command in ("", "check"):
        slipping = show()
        sys.exit(1 if slipping and command == "check" else 0)
    todo = {"explain": lambda: explain(name), "collect": collect, "accept": lambda: accept(name, reason), "demo": lambda: demo(name), "page": page}
    if command not in todo:
        sys.exit(__doc__)
    todo[command]()


if __name__ == "__main__":
    main()
