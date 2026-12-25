"""Gives each agent its light, from the runs on file.

The bar an agent has to meet is its own best proven run, not last week's. If the bar moved along with the agent, one
percent lost every week would never be noticed. So:

  - the first run is the first bar
  - a run that is clearly better becomes the new bar, all by itself
  - the bar never moves down by itself. That takes a person: python watchtower.py accept AGENT
"""
from tower import compare, records

LAST = 3           # the slow look puts up to this many newest runs together

LIGHTS = {"slipping": "Slipping", "watch": "Run it again", "steady": "No slip seen", "better": "Better", "first": "First score", "few": "Too few cases", "none": "No data"}


def follow(track, same_every_time=False, accepted=()):
    """Walk through the runs of one test, oldest first, and give each one a light.

    accepted   the times of the runs a person chose as the bar. Two runs of an unchanged agent make a firmer bar than one
    """
    bar, since, out = [], [], []
    for run in track:
        if not bar or run["when"] in accepted:
            bar, since = (bar if bar and bar[-1]["when"] in accepted else []) + [run], []
            out.append(step(run, [], "first", [], []))
            continue
        since.append(run)
        here = judge(bar, since, same_every_time)
        out.append(here)
        if here["light"] == "better":
            bar, since = [run], []
    return out


def judge(bar, since, same_every_time=False):
    """Compare the newest run with the bar, and then the newest few runs together with the bar."""
    newest = since[-1]
    views = [("this run", compare.looks(bar, [newest]))]
    if len(since) > 1:
        views.append((f"the last {min(len(since), LAST)} runs together", compare.looks(bar, since[-LAST:])))
    if same_every_time:
        wrong, right = changed(bar[-1], newest)
        if wrong or right:
            return step(newest, bar, "slipping" if wrong else "better", views, [], wrong)
    for light, allowed in (("slipping", compare.SLIP), ("watch", compare.WATCH)):
        found = [{**hit, "view": name} for name, looks in views for hit in compare.alarms(looks, allowed / len(views))]
        if found:
            return step(newest, bar, light, views, found)
    if compare.alarms(views[0][1][:1], compare.SLIP, "better"):
        return step(newest, bar, "better", views, [])
    return step(newest, bar, "steady", views, [])


def changed(bar, newest):
    """For an agent that is all code: which cases come out differently now? With code there is no luck to rule out."""
    before = {c["id"]: c["right"] for c in bar.get("cases", [])}
    now = {c["id"]: c["right"] for c in newest.get("cases", [])}
    both = before.keys() & now.keys()
    return sorted(i for i in both if before[i] and not now[i]), sorted(i for i in both if now[i] and not before[i])


def step(run, bar, light, views, found, cases=()):
    return {"run": run, "bar": list(bar), "light": light, "views": views, "found": found, "cases": list(cases)}
