"""Puts every agent on one board: its lamp, its newest score, and the reason in plain words.

The page and the command line both print what this file says, so they can never disagree.
"""
import json
from datetime import datetime

from tower import compare, records, status

ACCEPTED = records.ROOT / "data" / "accepted.json"
FALLS = records.ROOT / "trial" / "results" / "dice.json"
ORDER = ["slipping", "watch", "better", "steady", "first", "few", "none"]          # the worst news wins
MEANS = {"slipping": "It got worse, and luck doesn't explain it.", "watch": "It looks a little worse. It may be luck, so run the test once more.",
         "better": "It got better, and luck doesn't explain it.", "steady": "Compared with its own earlier run, and there's no sign of a slip.",
         "first": "One full run so far, so there's nothing to compare it with yet.", "few": "Under 30 cases. That's a sample and not a score yet.", "none": "Nothing here says if its answers are right."}

SAMPLE = "One sample so far and no full run, so there's nothing to compare it with yet."


def day(when):
    t = datetime.fromisoformat(when)
    return f"{t:%b} {t.day}"


def accepted(key):
    """The runs a person chose as the bar for this test."""
    notes = json.loads(ACCEPTED.read_text(encoding="utf-8")) if ACCEPTED.exists() else []
    return [n["when"] for n in notes if n["track"] == "|".join(key)]


def tracks(runs, code_only=()):
    """Runs of the same agent, the same test and the same way belong together. Nothing else is ever compared."""
    out = {}
    for run in runs:
        out.setdefault((run["agent"], run["test"], run["way"]), []).append(run)
    return {key: status.follow(some, key[0] in code_only, accepted(key)) for key, some in out.items()}


def lamp(steps, code_only):
    """The light of one test, seen from today."""
    now = steps[-1]
    small = records.score(now["run"])[1] < compare.FEW
    if small and not code_only and now["light"] in ("first", "steady", "better"):
        return "few"
    if now["light"] == "first" and len(steps) > 1:           # a person just accepted a new bar
        return "first"
    return now["light"]


def one_track(agent, key, steps):
    now, code_only = steps[-1], agent.get("code_only", False)
    run = now["run"]
    right, total = records.score(run)
    low, high = compare.likely_range(right, total)
    names = agent["kinds"]
    kinds = sorted(({"name": names.get(k, k), "right": r, "total": t} for k, (r, t) in records.by_kind(run).items()), key=lambda k: (k["right"] / k["total"], -k["total"]))
    here = {"test": key[1], "about": agent["tests"].get(key[1], key[1]), "way": key[2], "light": lamp(steps, code_only), "right": right, "total": total, "low": low, "high": high,
            "when": run["when"], "day": day(run["when"]), "version": run["version"], "model": run.get("model", ""), "kinds": kinds, "tricks": run.get("tricks"), "unread": run.get("unread") or 0,
            "not_asked": run.get("not_asked") or 0, "source": run["source"], "note": run.get("note", ""), "small": total < compare.FEW,
            "history": [{"day": day(s["run"]["when"]), "when": s["run"]["when"], "right": records.score(s["run"])[0], "total": records.score(s["run"])[1], "light": s["light"], "seen": lamp(steps[:n + 1], code_only), "version": s["run"]["version"]} for n, s in enumerate(steps)]}
    here["why"] = why(agent, now, len(steps))
    here["notice"] = None if here["small"] else notice(key)         # it was worked out for the whole test, not for a sample of it
    if here["small"] and here["not_asked"] and len(steps) == 1:
        here["why"] = SAMPLE
    return here


def notice(key):
    if key[2] == "rehearsal" and key[0] != "on-call":        # worked out for the test that leads on the board
        return None
    falls = json.loads(FALLS.read_text(encoding="utf-8")).get("notice", {}) if FALLS.exists() else {}
    return falls.get(f"{key[0]}, {key[1]}")


def times(chance):
    """0.18 -> 'in 18 of 100 shuffles'"""
    if chance < 0.001:
        return "in fewer than 1 of 1,000 shuffles"
    if chance < 0.01:
        return f"in {max(1, round(chance * 1000))} of 1,000 shuffles"
    return f"in {round(chance * 100)} of 100 shuffles"


def why(agent, now, how_many):
    """The reason for the light, in one or two sentences."""
    if now["light"] == "first":
        return MEANS["first"] if how_many == 1 else "A person accepted this run as the new bar. The next one is compared with it."
    here, kinds = now["views"][0][1][0], agent["kinds"]
    before, after = "{} of {}".format(*here["before"]), "{} of {}".format(*here["after"])
    if agent.get("code_only"):
        if now["cases"]:
            return f"It's all code, so luck plays no part, and {len(now['cases'])} case{'s' * (len(now['cases']) != 1)} that came out right before now come{'s' * (len(now['cases']) == 1)} out wrong: {', '.join(now['cases'][:6])}{' and more' * (len(now['cases']) > 6)}."
        return "It's all code, so luck plays no part. " + ("Every case came out as it did before." if now["light"] == "steady" else "No case got worse, and some that were wrong are right now.")
    if now["light"] in ("slipping", "watch"):
        parts = []
        for hit in now["found"][:3]:
            what = "The whole score" if hit["kind"] == "all" else f"\"{kinds.get(hit['kind'], hit['kind'])}\""
            seen = "" if hit["view"] == "this run" else f", {hit['view']}"
            parts.append(f"{what} went from {hit['before'][0]} of {hit['before'][1]} to {hit['after'][0]} of {hit['after'][1]}{seen}. Luck alone does that {times(hit['worse'])}.")
        more = len(now["found"]) - 3
        return " ".join(parts) + (f" And {more} more kinds of case fell too." if more > 0 else "")
    if now["light"] == "better":
        return f"{after} now, {before} before. Luck alone does that {times(here['better'])}."
    start = "" if here["after"][1] == records.score(now["run"])[1] else "Only cases with an older match can be compared: "
    if here["after"][0] / here["after"][1] >= here["before"][0] / here["before"][1]:
        return f"{start}{after} now, {before} before."
    return f"{start}{after} now, {before} before. Luck alone makes a dip like that {times(here['worse'])}, so it proves nothing."


def note(agent, mine):
    """What a person wrote about these scores. When a newer run came in since, it says so."""
    words, wrote = agent.get("known", ""), agent.get("known_at", "")
    if words and wrote and any(t["when"] > wrote for t in mine):
        return f"Written on {day(wrote)}, before the newest run: {words}"
    return words


def rows(runs=None):
    """One row per agent, in the order of agents.json."""
    agents = records.agents()
    runs = records.load_all()[0] if runs is None else runs
    found, out = tracks(runs, {a["id"] for a in agents if a.get("code_only")}), []
    for agent in agents:
        mine = [one_track(agent, key, steps) for key, steps in found.items() if key[0] == agent["id"]]
        real = sorted((t for t in mine if t["way"] != "rehearsal"), key=lambda t: (t["small"], -t["total"], t["test"]))
        rehearsed = [t for t in mine if t["way"] == "rehearsal"]
        light = min((t["light"] for t in real or rehearsed), key=ORDER.index, default="none")
        out.append({"id": agent["id"], "name": agent["name"], "does": agent["does"], "light": light, "real": real, "rehearsed": rehearsed, "known": note(agent, mine),
                    "no_data": agent.get("no_data", "No results found.") if not mine else "", "code_only": agent.get("code_only", False)})
    return out


def weakest(board):
    """The agent whose newest real score could be the lowest, luck counted in. Samples under 30 cases don't compete."""
    real = [(t["low"], row, t) for row in board for t in row["real"] if not t["small"]]
    return min(real, key=lambda x: x[0])[1:] if real else (None, None)
