"""Draws the board as one web page: board.html. The page is a picture of the files, so it changes only when it is drawn again."""
import json
from datetime import datetime
from html import escape as e
from pathlib import Path

from tower import board, compare, records, scene, status

HERE = Path(__file__).resolve().parent
RESULTS = records.ROOT / "trial" / "results"
WAY = {"real": "Real AI", "code": "Code only", "rehearsal": "Rehearsal"}
RANK = ["slipping", "watch", "steady", "better", "first", "few", "none"]                 # for "worst news first"
RULES = ["watchtower", "a mark of its own", "same mark for all", "five points down"]
NAMES = {"watchtower": "The watchtower", "a mark of its own": "The smartest pass mark", "same mark for all": "The same 90% mark for all", "five points down": "Five points down"}
FALLS = [("5 points, all over", "5 points lower on everything"), ("10 points, all over", "10 points lower on everything"), ("20 points, all over", "20 points lower on everything"),
         ("one kind, half of it", "One kind of case, half of it goes wrong"), ("one kind, all of it", "One kind of case, all of it goes wrong")]
COUNT = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def number(n):
    return COUNT[n] if n < len(COUNT) else str(n)


def left_end(rows):
    """Where the scale starts, in percent: at 40, or at 0 when anything on the board goes lower than that."""
    tracks = [t for r in rows for t in r["real"] + r["rehearsed"]]
    return 40 if min([t["low"] for t in tracks] + [h["right"] / h["total"] for t in tracks for h in t["history"]], default=1) >= 0.4 else 0


def at(share, low):
    return max(0.0, (share * 100 - low) / (100 - low) * 100)


def names(rows):
    """'A', 'A and B', 'A, B and C'"""
    some = [r["name"] for r in rows]
    return " and ".join([", ".join(some[:-1]), some[-1]] if len(some) > 1 else some)


# ------------------------------------------------------------------ the top
def headline(rows):
    bad = [r for r in rows if r["light"] == "slipping"]
    again = [r for r in rows if r["light"] == "watch"]
    if bad:
        return f"{names(bad)} {'is' if len(bad) == 1 else 'are'} slipping"
    return f"{names(again)}: run the test again" if again else "No agent is slipping"


def under(rows):
    scored = [r for r in rows if not r["no_data"]]
    compared = [r for r in scored if r["light"] in ("steady", "better", "watch", "slipping")]
    early, silent = len(scored) - len(compared), len(rows) - len(scored)
    if not scored:
        return "No agent has a score yet, so every lamp is dark."
    out = [f"{number(len(compared))} of the {len(scored)} agents with a score could be compared with an earlier run of their own."]
    if early:
        out.append(f"For the other {number(early).lower() + ' ' if early > 1 else ''}it's too early to say, because there's one full run or only a sample.")
    if silent:
        out.append(f"{number(silent)} {'lamp is' if silent == 1 else 'lamps are'} dark: no test results yet.")
    worse = [r for r in rows if r["light"] != "slipping" and r["real"] and any(t["light"] == "slipping" for t in r["rehearsed"])]
    if worse:                                                  # a rehearsal never moves a lamp, but it shouldn't go unsaid either
        out.append(f"In a rehearsal, {names(worse)} got worse. That's no real score, so the lamp doesn't change.")
    return " ".join(out)


def lamps(rows):
    return "".join(f'<a href="#{r["id"]}" style="--n:{n}">{scene.niche(r["light"])}<b>{e(r["name"])}</b><span>{status.LIGHTS[r["light"]]}</span></a>' for n, r in enumerate(rows))


def beacon(rows):
    """The fire on the tower says what the headline says and never more: it follows the worst lamp on the board."""
    worst = min((r["light"] for r in rows), key=board.ORDER.index)
    if worst == "slipping":
        return "slipping", "The beacon burns red because an agent is slipping."
    if worst == "watch":
        return "watch", "The beacon burns yellow until that test has been run again."
    return "calm", "The beacon burns gold while no agent is slipping. It turns red when one does."


# ------------------------------------------------------------------ the tools above the board
def chips(rows):
    """One button per lamp that is on the board right now, with how many agents have it."""
    some = [(k, sum(r["light"] == k for r in rows)) for k in board.ORDER]
    return (f'<button type="button" data-light="" aria-pressed="true">All <b>{len(rows)}</b></button>' +
            "".join(f'<button type="button" data-light="{k}" aria-pressed="false">{scene.lantern(k)}{status.LIGHTS[k]} <b>{n}</b></button>' for k, n in some if n))


def report(rows):
    """The board as plain text, for a message or a note."""
    out = [f"{headline(rows)}. The watchtower's board, drawn on {today()}.", ""]
    for r in rows:
        out.append(f"{r['name']}: {status.LIGHTS[r['light']]}")
        out += [f"  {WAY[t['way']]}{', small sample' if t['small'] else ''}: {t['right']} of {t['total']}, likely {span(t)} ({t['about']}, {t['day']})" for t in r["real"] + r["rehearsed"]]
        out += [f"  {r['no_data']}"] if r["no_data"] else []
    return "\n".join(out)


def waiting(rows):
    """What each lamp that can't say much yet is waiting for."""
    of = lambda light: [r for r in rows if r["light"] == light]
    out = []
    if of("slipping"):
        out.append(("slipping", names(of("slipping")), "Find out what changed since the last good run. The reason is in its row."))
    if of("watch"):
        out.append(("watch", names(of("watch")), "Run the same test once more."))
    if of("first"):
        out.append(("first", names(of("first")), "Run the same test a second time. Then there's something to compare with."))
    for r in of("few"):
        left = max((t["not_asked"] for t in r["real"]), default=0)
        out.append(("few", r["name"], f"Ask at least {compare.FEW} cases." + (f" {left} cases of its test haven't been asked yet." if left else "")))
    if of("none"):
        out.append(("none", names(of("none")), "No test results yet. Each row says why." if len(of("none")) > 1 else "No test results yet. Its row says why."))
    return "".join(f"<li>{scene.lantern(light)}<div><b>{e(who)}.</b> {e(what)}</div></li>" for light, who, what in out)


# ------------------------------------------------------------------ the board
def trend(track, low):
    """Every run of this test as a small line, oldest on the left."""
    some = track["history"][-12:]
    if len(some) < 2:
        return '<span class="soft">one run, no trend yet</span>'
    x = [6 + n * 108 / (len(some) - 1) for n in range(len(some))]
    y = [31 - at(h["right"] / h["total"], low) * 0.27 for h in some]
    line = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y))
    dots = "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{3.5 if n == len(some) - 1 else 2.2}"/>' for n, (a, b) in enumerate(zip(x, y)))
    words = ", ".join(f"{h['day']}: {h['right']} of {h['total']}" for h in some)
    return f'<svg class="trend" viewBox="0 0 120 36" width="120" height="36" role="img" aria-label="Every run, oldest first. {e(words)}"><title>{e(words)}</title><polyline pathLength="1" points="{line}"/>{dots}</svg><span class="soft">{len(track["history"])} runs since {some[0]["day"] if len(track["history"]) <= 12 else track["history"][0]["day"]}</span>'


def span(t):
    return f"{t['low'] * 100:.0f} to {t['high'] * 100:.0f}%"


def track_row(t, low):
    share, likely = t["right"] / t["total"], span(t)
    marks = [WAY[t["way"]]] + (["small sample"] if t["small"] else [])
    return (f'<div class="track {t["way"]}{" small" if t["small"] else ""}"><div class="what"><b>{" &middot; ".join(marks)}</b><span class="soft">{e(t["about"])}, <time datetime="{t["when"][:10]}">{t["day"].replace(" ", "&nbsp;")}</time></span></div>'
            f'<div class="scale" role="img" aria-label="{t["right"]} of {t["total"]} right. Likely between {likely}" title="{t["right"]} of {t["total"]} right. Likely between {likely}"><u style="left:{at(t["low"], low):.1f}%;right:{100 - at(t["high"], low):.1f}%"></u><s style="left:{at(share, low):.1f}%"></s></div>'
            f'<div class="score"><b>{t["right"]} of {t["total"]}</b><span class="soft">likely {likely}</span></div><div class="line">{trend(t, low)}</div></div>')


def runs(t):
    """Every run of one test, newest first, with the version it was and what the lamp said that day."""
    lines = "".join(f'<tr><td class="name"><time datetime="{h["when"][:10]}">{h["day"]}</time></td><td class="name">{e(h["version"])}</td><td>{h["right"]} of {h["total"]}</td><td class="name">{status.LIGHTS[h["seen"]]}</td></tr>' for h in reversed(t["history"]))
    return f'<div class="runs"><table><caption>{"Every run, newest first" if len(t["history"]) > 1 else "The only run so far"}</caption><thead><tr><th scope="col">Day</th><th scope="col">Version</th><th scope="col">Right</th><th scope="col">Lamp</th></tr></thead><tbody>{lines}</tbody></table></div>'


def inside(row):
    """What opens under an agent: the kinds of case, the runs and what it stood up to."""
    out = []
    for t in row["real"] + row["rehearsed"]:
        weak = [k for k in t["kinds"] if k["right"] < k["total"]]
        fine = [k for k in t["kinds"] if k["right"] == k["total"]]
        lines = "".join(f'<li><span>{e(k["name"])}</span><em><q style="width:{k["right"] / k["total"] * 100:.0f}%"></q></em><b>{k["right"]} of {k["total"]}</b></li>' for k in weak)
        facts = [t["why"]]
        if t["tricks"] and t["tricks"][1]:
            facts.append(f"Some cases hide an order for the AI in the text. It stood up to {t['tricks'][0]} of {t['tricks'][1]}.")
        if t["notice"]:
            facts.append(f"If everything got worse at once, the next run would notice a fall of about {t['notice']} points in 8 of 10 tries. A smaller fall can slip by.")
        if t["not_asked"]:
            facts.append(f"{t['not_asked']} more case{'s' * (t['not_asked'] != 1)} of this test {'were' if t['not_asked'] != 1 else 'was'} not asked. They count as nothing.")
        out.append(f'<div class="deep {t["way"]}"><h4>{WAY[t["way"]]}: {e(t["about"])}</h4>' + (f'<ul class="kinds">{lines}</ul>' if lines else "") +
                   (f'<p class="soft">All right: {e(", ".join(k["name"] + " (" + str(k["total"]) + ")" for k in fine))}.</p>' if fine else "") + "".join(f"<p>{e(f)}</p>" for f in facts) + runs(t) + "</div>")
    return "".join(out)


def rests_on(row):
    """Which test gave the agent its lamp. Said only when its other tests have a lamp of their own."""
    some = row["real"] or row["rehearsed"]
    those = [t["about"] for t in some if t["light"] == row["light"]]
    return f'<p class="soft">The lamp comes from the test with {e(" and ".join(those))}.</p>' if 0 < len(those) < len(some) else ""


def agent_row(row, low=40):
    head = f'<div class="who">{scene.lantern(row["light"])}<div><h3>{e(row["name"])}</h3><p>{e(row["does"])}</p><p class="state">{status.LIGHTS[row["light"]]}</p>{rests_on(row)}</div></div>'
    # what the tools above the board sort and search by. The lowest likely rate is judged like in board.weakest
    lows = [t["low"] for t in row["real"] if not t["small"]] or [t["low"] + 1 for t in row["real"]] or [9]
    seen = max((t["when"] for t in row["real"] + row["rehearsed"]), default="")
    keys = f'id="{row["id"]}" tabindex="-1" data-light="{row["light"]}" data-rank="{RANK.index(row["light"])}" data-low="{min(lows):.4f}" data-when="{seen}"'
    if row["no_data"]:
        return f'<article {keys} class="dark">{head}<div class="tracks"><p>{e(row["no_data"])}</p></div></article>'
    known = f'<p class="known">{e(row["known"])}</p>' if row["known"] else ""
    return (f'<article {keys}{"" if row["real"] else " class=only"}>{head}<div class="tracks">{"".join(track_row(t, low) for t in row["real"] + row["rehearsed"])}{known}'
            f'<details><summary>Where it goes wrong, and every run</summary><div class="deeper">{inside(row)}</div></details></div></article>')


def weakest(rows):
    row, t = board.weakest(rows)
    if not t:
        return f"<h2>Too early to say who is weakest</h2><p>No agent has a real score with at least {compare.FEW} cases yet.</p>"
    ai = [r for r in rows if not r["code_only"]]
    second, s = board.weakest(ai)
    others = [x for x in row["real"] if x is not t]
    also = f" In its other test it got {others[0]['right']} of {others[0]['total']}." if others else ""
    kind = weakest_kind(ai)
    more = "" if s is None or second is row else (f"<p>Of the agents that think with AI, the {e(second['name'][0].lower() + second['name'][1:])} has the lowest floor: {s['right']} of {s['total']}, so its true rate could be as low as {s['low'] * 100:.0f}%. "
                                     f"{'Its test is small, and that is most of the reason.' if s['total'] < 100 else ''} {f'The weakest single kind of case with at least ten tries is {kind}.' if kind else ''}</p>")
    return (f"<h2>The weakest right now is the {e(row['name'][0].lower() + row['name'][1:])}</h2><p>It got {t['right']} of {t['total']} fully right ({e(t['about'])}), so its true rate is likely between {t['low'] * 100:.0f} and {t['high'] * 100:.0f}%.{also} "
            f"{e(row['known'])}</p>{more}<p>The tests differ in how hard they are. So this says where to look first, and not which agent is best.</p>")


def weakest_kind(rows):
    found = [(k["right"] / k["total"], k, r) for r in rows for t in r["real"] for k in t["kinds"] if k["total"] >= 10]
    if not found:
        return ""
    share, kind, row = min(found, key=lambda x: x[0])
    return f"\"{e(kind['name'])}\" at the {e(row['name'][0].lower() + row['name'][1:])}, {kind['right']} of {kind['total']}"


# ------------------------------------------------------------------ the proof
def planted():
    rows = json.loads((RESULTS / "verdict.json").read_text(encoding="utf-8"))["rows"]
    slips = sorted((r for r in rows if r["slip"]), key=lambda r: -r["newly_wrong"] / r["after"][1])
    return slips + [r for r in rows if not r["slip"]]


def said(row, rule):
    if rule == "watchtower":
        return {"slipping": "yes", "watch": "half"}.get(row["light"], "no")
    return "yes" if row[rule] else "no"


def counts(rows):
    slips = [r for r in rows if r["slip"]]
    hurt, trace = [r for r in slips if r["newly_wrong"]], [r for r in slips if not r["newly_wrong"]]
    return slips, hurt, trace, [r for r in rows if not r["slip"]]


def matrix(rows):
    slips, hurt, trace, calm = counts(rows)
    split = lambda n: " gap" if n in (len(hurt), len(slips)) else ""
    bars = "".join(f'<button type="button" data-n="{n}" class="col{split(n)}" tabindex="-1" aria-label="Copy {n + 1}"><i style="height:{r["newly_wrong"] / r["after"][1] * 100:.1f}%"></i></button>' for n, r in enumerate(rows))
    lines = ""
    for rule in RULES:
        cells = "".join(f'<i class="{said(r, rule)}{split(n)}"></i>' for n, r in enumerate(rows))
        full, half = sum(said(r, rule) == "yes" for r in hurt), sum(said(r, rule) == "half" for r in hurt)
        lines += f'<div class="rule"><b>{NAMES[rule]}</b><span>flagged {full} of {len(hurt)}{f", and {half} as run it again" if half else ""}</span></div><div class="cells" style="--n:{len(rows)}">{cells}</div>'
    return f'<div class="cells tall" style="--n:{len(rows)}">{bars}</div><div class="under" style="grid-template-columns:{len(hurt)}fr {len(trace)}fr {len(calm)}fr"><span>{len(hurt)} slips that cost answers</span><span>{len(trace)} left no trace</span><span>{len(calm)} harmless</span></div>{lines}'


def each(rows):
    names = {"requests": "Media request agent", "triage": "Triage agent", "video": "Video checker"}
    word = {"slipping": "Slipping", "watch": "Run it again"}
    return [{"agent": names[r["agent"]], "slip": r["slip"], "what": r["what"], "before": r["before"], "after": r["after"], "wrong": r["newly_wrong"], "says": word.get(r["light"], "No slip seen") + (". This agent is all code, so one newly wrong answer is enough" if r["agent"] == "video" and r["light"] == "slipping" and r["after"][0] >= r["before"][0] else "")} for r in rows]


def share(cell, both=False):
    return cell[1 if both else 0] / cell[2] * 100


def dice():
    table = json.loads((RESULTS / "dice.json").read_text(encoding="utf-8"))["table"]["all"]
    calm = "".join(f'<li><span>{NAMES[r]}</span><em><q style="width:{share(table["unchanged"][r]) / 30 * 100:.1f}%"></q></em><b>{share(table["unchanged"][r]):.1f}</b></li>' for r in ("watchtower", "a mark of its own", "five points down", "same mark for all"))
    rows = ""
    for key, words in FALLS:
        a, b = share(table[key]["watchtower"]), share(table[key]["a mark of its own"])
        rows += f'<tr><td class="name">{words}</td><td><b>{a:.0f}</b></td><td>{b:.0f}</td></tr>'
    return calm, rows, table


def today():
    now = datetime.now()
    return f"{now:%B} {now.day}, {now.year}"


def write(path, rows=None):
    """The page for the runs on file, or for made-up rows when a test wants to see another day."""
    rows, copies = board.rows() if rows is None else rows, planted()
    low = left_end(rows)
    slips, hurt, trace, calm_copies = counts(copies)
    calm, falls, table = dice()
    got = sum(r["light"] == "slipping" for r in hurt)
    fill = {"HEADLINE": e(headline(rows), quote=False), "UNDER": e(under(rows), quote=False), "DAY": today(), "DRAWN": f"{datetime.now():%Y-%m-%d}", "BEACON": beacon(rows)[0], "BURNS": beacon(rows)[1], "CHIPS": chips(rows), "WAITING": waiting(rows),
            "REPORT": json.dumps(report(rows), ensure_ascii=False).replace("<", "\\u003c"), "SKY": scene.sky(), "BEHIND": scene.tower()[0], "FRONT": scene.tower()[1], "SYMBOLS": scene.symbols(), "WALL": scene.wall(), "TOP": scene.battlement(), "LAMPS": lamps(rows), "ROWS": "".join(agent_row(r, low) for r in rows), "AXIS": "".join(f"<span>{n}%</span>" for n in ((0, 25, 50, 75, 100) if low == 0 else (40, 60, 80, 100))), "FROM": f"{low}%", "GRID": "25%" if low == 0 else "33.333%", "WEAKEST": weakest(rows),
            "MATRIX": matrix(copies), "COPIES": json.dumps(each(copies), ensure_ascii=False).replace("<", "\\u003c"), "ALL": str(len(copies)), "SLIPS": str(len(slips)), "HURT": str(len(hurt)), "GOT": str(got),
            "TRACE": str(len(trace)), "CALM_COPIES": str(len(calm_copies)), "CALM": calm, "FALLS": falls,
            "AGAIN": f"{share(table['unchanged']['watchtower'], True):.0f}",
            "TWICE": f"{share(table['10 points, all over']['with one repeat and a bar of two runs']):.0f}", "ONCE": f"{share(table['10 points, all over']['watchtower']):.0f}",
            "CRY": f"{share(table['unchanged']['watchtower']):.1f}", "CRY_TWICE": f"{share(table['unchanged']['with one repeat and a bar of two runs']):.1f}", "STAND_IN": "{} of {}".format(*next(r["before"] for r in copies if r["agent"] == "requests")),
            "KEY": "".join(f"<li>{scene.lantern(k)}<div><b>{status.LIGHTS[k]}.</b> {e(board.MEANS[k])}</div></li>" for k in board.ORDER),
            "LIST": "".join(f'<li><b>{e(c["agent"])}{"" if c["slip"] else ", harmless change"}.</b> {e(c["what"])} {c["before"][0]} right before, {c["after"][0]} of {c["after"][1]} after, {c["wrong"]} newly wrong. {c["says"]}.</li>' for c in each(copies))}
    html = (HERE / "page.html").read_text(encoding="utf-8")
    for name, value in fill.items():
        html = html.replace("{{" + name + "}}", value)
    path.write_text(html, encoding="utf-8", newline="\n")
    return path
