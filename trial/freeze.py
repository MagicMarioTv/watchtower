"""Locks the check before it sees a single broken agent.

    python -m trial.freeze          write down the fingerprint of the rule
    python -m trial.freeze check    has a letter changed since?
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULE = ["tower/compare.py", "tower/status.py", "tower/simple.py"]
LOCK = ROOT / "trial" / "frozen.json"


def fingerprint():
    return {name: hashlib.sha256((ROOT / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in RULE}


def main():
    if "check" in sys.argv:
        changed = [n for n, f in fingerprint().items() if json.loads(LOCK.read_text(encoding="utf-8"))["files"][n] != f]
        print("The rule is the one that was locked." if not changed else f"Changed since it was locked: {', '.join(changed)}")
        sys.exit(bool(changed))
    LOCK.write_text(json.dumps({"locked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "files": fingerprint()}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("Locked.")


if __name__ == "__main__":
    main()
