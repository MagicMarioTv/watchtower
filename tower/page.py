"""Draws the board as one web page: board.html. The page is a picture of the files, so it changes only when it is drawn again."""
import json
from datetime import datetime
from html import escape as e
from pathlib import Path

from tower import board, records, status

HERE = Path(__file__).resolve().parent
RESULTS = records.ROOT / "trial" / "results"
WAY = {"real": "Real AI", "code": "Code only", "rehearsal": "Rehearsal"}
GLYPH = {"slipping": "&#8595;", "watch": "?", "steady": "&#10003;", "better": "&#8593;", "first": "1", "few": "&#8230;", "none": ""}
LOW = 40                      # the left end of the scale, in percent
RULES = ["watchtower", "a mark of its own", "same mark for all", "five points down"]
NAMES = {"watchtower": "The watchtower", "a mark of its own": "The smartest pass mark", "same mark for all": "The same 90% mark for all", "five points down": "Five points down"}
FALLS = [("5 points, all over", "5 points lower on everything"), ("10 points, all over", "10 points lower on everything"), ("20 points, all over", "20 points lower on everything"),
         ("one kind, half of it", "One kind of case, half of it goes wrong"), ("one kind, all of it", "One kind of case, all of it goes wrong")]
COUNT = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"]


def number(n):
    return COUNT[n] if n < len(COUNT) else str(n)


def at(share):
    return max(0.0, (share * 100 - LOW) / (100 - LOW) * 100)


def lamp(light, big=False):
    return f'<i class="lamp {light}{" big" if big else ""}" aria-hidden="true">{GLYPH[light]}</i>'


# ------------------------------------------------------------------ the top
def headline(rows):
    bad = [r["name"] for r in rows if r["light"] == "slipping"]
    again = [r["name"] for r in rows if r["light"] == "watch"]
    if bad:
        return f"{' and '.join(bad)} {'is' if len(bad) == 1 else 'are'} slipping"
    return f"{' and '.join(again)}: run the test again" if again else "No agent is slipping"


def under(rows):
    scored = [r for r in rows if not r["no_data"]]
    compared = [r for r in scored if r["light"] in ("steady", "better", "watch", "slipping")]
    silent = len(rows) - len(scored)
    return (f"{number(len(compared))} of the {len(scored)} agents with a score could be compared with an earlier run of their own. For the other {number(len(scored) - len(compared)).lower()} it's too early to say, "
            f"because there's one full run or only a sample. {number(silent)} lamps are dark: no test results yet.")


def lamps(rows):
    return "".join(f'<a href="#{r["id"]}">{lamp(r["light"], True)}<b>{e(r["name"])}</b><span>{status.LIGHTS[r["light"]]}</span></a>' for r in rows)


# ------------------------------------------------------------------ the board
def trend(track):
    """Every run of this test as a small line, oldest on the left."""
    some = track["history"][-12:]
    if len(some) < 2:
        return '<span class="soft">one run, no trend yet</span>'
    x = [6 + n * 108 / (len(some) - 1) for n in range(len(some))]
    y = [31 - at(h["right"] / h["total"]) * 0.27 for h in some]
    line = " ".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y))
    dots = "".join(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="{3.5 if n == len(some) - 1 else 2.2}" fill="#5b8fbd"/>' for n, (a, b) in enumerate(zip(x, y)))
    words = ", ".join(f"{h['day']}: {h['right']} of {h['total']}" for h in some)
    return f'<svg class="trend" viewBox="0 0 120 36" width="120" height="36" role="img" aria-label="Every run, oldest first. {e(words)}"><title>{e(words)}</title><polyline points="{line}" fill="none" stroke="#5b8fbd"/>{dots}</svg><span class="soft">{len(track["history"])} runs since {some[0]["day"] if len(track["history"]) <= 12 else track["history"][0]["day"]}</span>'


def track_row(t):
    share = t["right"] / t["total"]
    span = f"{t['low'] * 100:.0f} to {t['high'] * 100:.0f}%"
    marks = [WAY[t["way"]]] + (["small sample"] if t["small"] else [])
    return (f'<div class="track {t["way"]}{" small" if t["small"] else ""}"><div class="what"><b>{" &middot; ".join(marks)}</b><span class="soft">{e(t["about"])}, {t["day"].replace(" ", "&nbsp;")}</span></div>'
            f'<div class="scale" role="img" aria-label="{t["right"]} of {t["total"]} right. Likely between {span}" title="{t["right"]} of {t["total"]} right. Likely between {span}"><u style="left:{at(t["low"]):.1f}%;right:{100 - at(t["high"]):.1f}%"></u><s style="left:{at(share):.1f}%"></s></div>'
            f'<div class="score"><b>{t["right"]} of {t["total"]}</b><span class="soft">likely {span}</span></div><div class="line">{trend(t)}</div></div>')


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
        if len(t["history"]) > 1:
            facts.append("Runs: " + ", ".join(f"{h['day']} {h['right']}/{h['total']}" for h in t["history"]) + ".")
        out.append(f'<div class="deep"><h4>{WAY[t["way"]]}: {e(t["about"])}</h4>' + (f'<ul class="kinds">{lines}</ul>' if lines else "") +
                   (f'<p class="soft">All right: {e(", ".join(k["name"] + " (" + str(k["total"]) + ")" for k in fine))}.</p>' if fine else "") + "".join(f"<p>{e(f)}</p>" for f in facts) + "</div>")
    return "".join(out)


def agent_row(row):
    head = f'<div class="who">{lamp(row["light"])}<div><h3>{e(row["name"])}</h3><p>{e(row["does"])}</p><p class="state">{status.LIGHTS[row["light"]]}</p></div></div>'
    if row["no_data"]:
        return f'<article id="{row["id"]}" class="dark">{head}<div class="tracks"><p>{e(row["no_data"])}</p></div></article>'
    known = f'<p class="known">{e(row["known"])}</p>' if row["known"] else ""
    return (f'<article id="{row["id"]}">{head}<div class="tracks">{"".join(track_row(t) for t in row["real"] + row["rehearsed"])}{known}'
            f'<details><summary>Where it goes wrong, and every run</summary><div class="deeper">{inside(row)}</div></details></div></article>')


def weakest(rows):
    row, t = board.weakest(rows)
    ai = [r for r in rows if not r["code_only"]]
    second, s = board.weakest(ai)
    others = [x for x in row["real"] if x is not t]
    also = f" In its other test it got {others[0]['right']} of {others[0]['total']}." if others else ""
    low = s["kinds"][0]
    more = "" if second is row else (f"<p>Of the agents that think with AI, the {e(second['name'][0].lower() + second['name'][1:])} has the lowest floor: {s['right']} of {s['total']}, so its true rate could be as low as {s['low'] * 100:.0f}%. "
                                     f"{'Its test is small, and that is most of the reason.' if s['total'] < 100 else ''} The weakest single kind of case with at least ten tries is {weakest_kind(ai)}.</p>")
    return (f"<h2>The weakest right now is the {e(row['name'][0].lower() + row['name'][1:])}</h2><p>It got {t['right']} of {t['total']} fully right ({e(t['about'])}), so its true rate is likely between {t['low'] * 100:.0f} and {t['high'] * 100:.0f}%.{also} "
            f"{e(row['known'])}</p>{more}<p>The tests differ in how hard they are. So this says where to look first, and not which agent is best.</p>")


def weakest_kind(rows):
    found = [(k["right"] / k["total"], k, r) for r in rows for t in r["real"] for k in t["kinds"] if k["total"] >= 10]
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
    bars = "".join(f'<button type="button" data-n="{n}" class="col{split(n)}" tabindex="-1" aria-label="Copy {n + 1}"><i style="height:{max(2, r["newly_wrong"] / r["after"][1] * 100):.0f}%"></i></button>' for n, r in enumerate(rows))
    lines = ""
    for rule in RULES:
        cells = "".join(f'<i class="{said(r, rule)}{split(n)}"></i>' for n, r in enumerate(rows))
        full, half = sum(said(r, rule) == "yes" for r in hurt), sum(said(r, rule) == "half" for r in hurt)
        lines += f'<div class="rule"><b>{NAMES[rule]}</b><span>flagged {full} of {len(hurt)}{f", and {half} as run it again" if half else ""}</span></div><div class="cells" style="--n:{len(rows)}">{cells}</div>'
    return f'<div class="cells tall" style="--n:{len(rows)}">{bars}</div><div class="under" style="grid-template-columns:{len(hurt)}fr {len(trace)}fr {len(calm)}fr"><span>{len(hurt)} slips that cost answers</span><span>{len(trace)} left no trace</span><span>{len(calm)} harmless</span></div>{lines}'


def each(rows):
    names = {"requests": "Media request agent", "triage": "Triage agent", "video": "Video checker"}
    word = {"slipping": "Slipping", "watch": "Run it again"}
    return [{"agent": names[r["agent"]], "slip": r["slip"], "what": r["what"], "before": r["before"], "after": r["after"], "wrong": r["newly_wrong"], "says": word.get(r["light"], "No slip seen")} for r in rows]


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


def write(path):
    rows, copies = board.rows(), planted()
    slips, hurt, trace, calm_copies = counts(copies)
    calm, falls, table = dice()
    got = sum(r["light"] == "slipping" for r in hurt)
    fill = {"HEADLINE": headline(rows), "UNDER": under(rows), "DAY": f"{datetime.now():%B} {datetime.now().day}, {datetime.now().year}", "LAMPS": lamps(rows), "ROWS": "".join(map(agent_row, rows)), "WEAKEST": weakest(rows),
            "MATRIX": matrix(copies), "COPIES": json.dumps(each(copies), ensure_ascii=False).replace("<", "\\u003c"), "ALL": str(len(copies)), "SLIPS": str(len(slips)), "HURT": str(len(hurt)), "GOT": str(got),
            "TRACE": str(len(trace)), "CALM_COPIES": str(len(calm_copies)), "OWN": str(sum(r["a mark of its own"] for r in hurt)), "CALM": calm, "FALLS": falls,
            "FALSE": f"{share(table['unchanged']['watchtower']):.1f}", "AGAIN": f"{share(table['unchanged']['watchtower'], True):.0f}",
            "TWICE": f"{share(table['10 points, all over']['with one repeat and a bar of two runs']):.0f}", "ONCE": f"{share(table['10 points, all over']['watchtower']):.0f}",
            "KEY": "".join(f"<li>{lamp(k)}<div><b>{status.LIGHTS[k]}.</b> {e(board.MEANS[k])}</div></li>" for k in board.ORDER),
            "LIST": "".join(f'<li><b>{e(c["agent"])}{"" if c["slip"] else ", harmless change"}.</b> {e(c["what"])} {c["before"][0]} right before, {c["after"][0]} of {c["after"][1]} after. {c["says"]}.</li>' for c in each(copies))}
    html = (HERE / "page.html").read_text(encoding="utf-8")
    for name, value in fill.items():
        html = html.replace("{{" + name + "}}", value)
    path.write_text(html, encoding="utf-8", newline="\n")
    return path
