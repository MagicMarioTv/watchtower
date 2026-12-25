"""Step 1, for captions: read a .srt file into a list of cues."""
import re

TIMES = re.compile(r"^(\d+):(\d\d):(\d\d)[,.](\d{1,3}) --> (\d+):(\d\d):(\d\d)[,.](\d{1,3})")


def seconds(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 100


def read_srt(path):
    """Give back (cues, broken). A cue has a number, a start, an end and its lines.
    broken lists the position of every block whose time line cannot be read."""
    text = path.read_text(encoding="utf-8-sig", errors="replace").replace("\r\n", "\n").strip()
    cues, broken = [], []
    for position, block in enumerate(re.split(r"\n\s*\n", text), start=1):
        lines = block.split("\n")
        if lines and lines[0].strip().isdigit():
            lines = lines[1:]
        found = TIMES.match(lines[0]) if lines else None
        if not found:
            broken.append(position)
            continue
        g = found.groups()
        words = [re.sub(r"<[^>]+>", "", line).strip() for line in lines[1:]]
        cues.append({"number": position, "start": seconds(*g[:4]), "end": seconds(*g[4:]),
                     "lines": [w for w in words if w]})
    return cues, broken
