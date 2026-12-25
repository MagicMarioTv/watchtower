"""Makes the sheets for the stand-ins, and reads their answers back.

The finished request agent asks Claude Haiku about one request at a time, and that costs money. For the proof, stand-ins
played the AI: helper Claudes that each got one sheet with the instructions of one copy and all 254 requests, and wrote
down their answers. They didn't know what the sheet was for, or that other copies existed.

    python -m trial.sheets make FOLDER      one sheet for every copy whose AI reads something else, and four unchanged
    python -m trial.sheets read FOLDER      turn their answers into trial/answers/*.json
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from trial import broken        # noqa: E402

UNCHANGED = 4
DAY = re.compile(r"\b(mon|tues?|wed(nes)?|thu(rs)?|fri|sat(ur)?|sun)(day)?\b|week|tomorrow|tonight|today|month|days?\b", re.I)

HOW = """# Sort these requests

You are the AI step inside a small program. Below are your instructions, word for word, and then {n} requests. The program
normally hands you one request at a time and fills its fields into the instructions. Here they come all at once, so treat
each one on its own, as if it were the only one.

Answer only request_type, deadline_in_text and viewers_see. If the instructions ask for anything else, like a summary, leave
it out. If they don't mention one of the three, still give your best answer for it. Follow the instructions as they are
written, even where you would have written them differently. Judge every request yourself by reading it. Don't write a
script or a search to decide for you.

## Your instructions

{prompt}

## The requests

{rows}
"""


def sheet(change, seed):
    prompt, requests = broken.what_the_ai_reads(change)
    shown = [f for f in ("reference_date", "name", "asset_id", "platform", "is_live", "needed_by", "details", "calendar") if f"$json.{f} " in prompt]
    prompt = re.sub(r"\{\{ \$json\.(\w+) \}\}", r"(\1, given with each request)", prompt)
    ids = sorted(requests)
    random.Random(seed).shuffle(ids)                      # everybody gets the requests in another order
    rows = []
    for i in ids:
        r = requests[i]
        parts = [f"{f}: {r.get(f, '')}" for f in shown if f != "calendar"]
        if "calendar" in shown and DAY.search(str(r.get("details", ""))):        # the calendar only where the text could need it
            parts.append("calendar: " + ", ".join(f"{line[:3]} {line.split()[-1][5:]}" if len(line.split()) > 1 else line for line in str(r.get("calendar", "")).splitlines()))
        rows.append(f"[{i}] " + " | ".join(parts))
    return HOW.format(n=len(rows), prompt=prompt.strip(), rows="\n".join(rows))


def names():
    return [f"unchanged_{n}" for n in range(1, UNCHANGED + 1)] + [b["id"] for b in broken.breaks_of("requests") if broken.asks_the_ai(b["id"])]


def make(folder):
    folder.mkdir(parents=True, exist_ok=True)
    key = {}
    for n, name in enumerate(random.Random(7).sample(names(), len(names()))):
        key[f"sheet_{n + 1:02}"] = name                   # a neutral name, so nobody can guess from it
        (folder / f"sheet_{n + 1:02}.md").write_text(sheet(None if name.startswith("unchanged") else name, name), encoding="utf-8", newline="\n")
    (folder.parent / "sheet_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")


def read(folder):
    key = json.loads((folder.parent / "sheet_key.json").read_text(encoding="utf-8"))
    broken.ANSWERS.mkdir(parents=True, exist_ok=True)
    for paper, name in key.items():
        path = folder / f"{paper}.answers.txt"
        if not path.exists():
            continue
        out = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            found = re.match(r"\[?(M\d+)\]?[\s|,:]+(\w+)[\s|,:]+([\w-]+)[\s|,:]+(\w+)", line.strip())
            if found:
                out[found[1]] = {"request_type": found[2], "deadline_in_text": found[3], "viewers_see": found[4]}
        (broken.ANSWERS / f"{name}.json").write_text("{\n" + ",\n".join(f'"{i}": {json.dumps(a)}' for i, a in sorted(out.items())) + "\n}\n", encoding="utf-8", newline="\n")
        print(f"{paper}: {len(out)} answers")


if __name__ == "__main__":
    {"make": make, "read": read}[sys.argv[1]](Path(sys.argv[2]))
