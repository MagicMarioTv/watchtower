"""Run the checker over files: retries, the failed folder, the log and the cost.

    python -m vqc.run <file or folder>                    # free: explanations written by code
    python -m vqc.run <file or folder> --explain claude   # paid: explanations written by the model
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from . import captions, explain, measure, rules

LIMITS = json.loads((Path(__file__).parent / "limits.json").read_text(encoding="utf-8"))
VIDEO = {".mp4", ".mov", ".mkv", ".mxf", ".ts"}
WAITS = [2, 8]  # seconds to wait before the second and the third try


def with_retries(job, again, waits=WAITS, sleep=time.sleep):
    """Do a job. If it fails with an error in `again`, wait and try again.
    Any other error goes straight up. Gives back (result, tries used)."""
    for tries, wait in enumerate(waits + [None], start=1):
        try:
            return job(), tries
        except again as error:
            if wait is None:
                error.tries = tries
                raise
            sleep(wait)


def measure_and_decide(path):
    """Steps 1 and 2 for one file."""
    if path.stat().st_size == 0:
        raise measure.CannotRead("the file is empty")
    info = measure.probe(path)
    pic = measure.measure_picture(path, LIMITS)
    sound = measure.measure_sound(path, info["channels"]) if info["has_audio"] else None
    beside = path.with_suffix(".en.srt")
    return rules.decide(pic, sound, captions.read_srt(beside) if beside.exists() else None, LIMITS), pic["end"]


def check_file(path, ask=None, spending=None, sleep=time.sleep):
    """Everything for one file. Never raises: a failure is part of the record."""
    began = time.perf_counter()
    spending = spending if spending is not None else new_spending(0)
    before = dict(spending)
    spending["last_problems"], spending["rejected"] = None, []
    record = {"file": path.name, "status": "checked", "findings": [], "tries": 1, "error": None,
              "explained_by": "code", "explain_tries": 0, "explain_error": None}
    try:
        # A slow disk or a file still open in another program may clear up. Damage will not.
        (findings, length), record["tries"] = with_retries(
            lambda: measure_and_decide(path), (subprocess.TimeoutExpired, PermissionError), sleep=sleep)
        record["findings"], record["video_s"] = findings, round(length, 2)
    except Exception as error:
        record.update(status="failed", error=f"{type(error).__name__}: {error}", tries=getattr(error, "tries", 1))
    record["measure_s"] = round(time.perf_counter() - began, 2)

    words = {}
    for batch in explain.batches(record["findings"]) if ask else []:
        spending["last_problems"], spending["kept"] = None, {}
        stop = False
        try:
            _, tries = with_retries(lambda: explain.explain(batch, ask, spending), explain.TryAgain, sleep=sleep)
        except Exception as error:  # the measurements are still good, so keep them and use the plain words
            record["explain_error"] = f"{type(error).__name__}: {error}"
            tries, stop = getattr(error, "tries", 1), not isinstance(error, explain.TryAgain)
        words.update(spending["kept"])  # the entries that passed, even when others did not
        record["explain_tries"] = max(record["explain_tries"], tries)  # the most any one call needed
        if stop:
            break
    if words:
        record["explained_by"] = explain.MODEL
    for f in record["findings"]:
        f["words_by"] = "model" if f["id"] in words else "code"
        f.update(words.get(f["id"]) or explain.plain_words(f))

    record["rejected_answers"] = spending["rejected"]
    record["total_s"] = round(time.perf_counter() - began, 2)
    for key in ("tokens_in", "tokens_out", "dollars"):
        record[key] = round(spending[key] - before[key], 8)
    return record


def new_spending(cap):
    return {"cap": cap, "dollars": 0.0, "tokens_in": 0, "tokens_out": 0, "last_problems": None}


def result_line(record):
    if record["status"] == "failed":
        return "FAILED"
    verdicts = {f["verdict"] for f in record["findings"]}
    return "FAULTS FOUND" if "fault" in verdicts else "A PERSON DECIDES" if "person" in verdicts else "NOTHING FOUND"


def write_report(record, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{record['file']}.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    lines = [f"# {record['file']}: {result_line(record)}", ""]
    for verdict, title in (("fault", "Faults"), ("person", "A person decides"), ("note", "Noted, no action")):
        group = [f for f in record["findings"] if f["verdict"] == verdict]
        if group:
            lines += [f"## {title}", ""]
        for f in group:
            lines += [f"**{f['id']}, {explain.NAMES[f['type']]}.** {f['explanation']}", ""]
            if verdict != "note":
                lines += [f"Next step: {f['next_step']}", ""]
    by_code = sum(f["words_by"] == "code" for f in record["findings"])
    rest = f" ({by_code} of {len(record['findings'])} by code)" if record["explained_by"] != "code" and by_code else ""
    lines += [f"Explanations written by: {record['explained_by']}{rest}. Checked in {record['total_s']} seconds, cost ${record['dollars']:.6f}."]
    (folder / f"{record['file']}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def put_in_failed(path, record, folder, move):
    """A file that cannot be read goes here with the reason, and its captions with it."""
    folder.mkdir(parents=True, exist_ok=True)
    reason = {k: record[k] for k in ("file", "status", "error", "tries", "explain_error", "explain_tries")}
    reason["came_from"] = str(path)
    (folder / f"{path.name}.reason.json").write_text(json.dumps(reason, indent=1), encoding="utf-8")
    if move and record["status"] == "failed":
        for each in (path, path.with_suffix(".srt")):
            if each.exists() and not (folder / each.name).exists():
                shutil.move(each, folder / each.name)


def main():
    p = argparse.ArgumentParser(description="Check video files for picture, sound and caption faults.")
    p.add_argument("where", type=Path, nargs="+")
    p.add_argument("--out", type=Path, default=Path("work"))
    p.add_argument("--explain", choices=["code", "claude"], default="code", help="claude costs money")
    p.add_argument("--cap", type=float, default=0.05, help="most dollars one run may spend")
    p.add_argument("--leave", action="store_true", help="do not move files that fail")
    args = p.parse_args()
    paths = []
    for where in args.where:
        paths += [where] if where.is_file() else sorted(f for f in where.iterdir() if f.suffix.lower() in VIDEO)
    if not paths:
        sys.exit("no video files there")
    spending = new_spending(args.cap)
    ask = explain.ask_claude if args.explain == "claude" else None
    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "log.jsonl", "a", encoding="utf-8") as log:
        for path in paths:
            record = check_file(path, ask, spending)
            write_report(record, args.out / "reports")
            if record["status"] == "failed" or record["explain_error"]:
                put_in_failed(path, record, args.out / "failed", move=not args.leave)
            counts = {v: sum(f["verdict"] == v for f in record["findings"]) for v in ("fault", "person", "note")}
            entry = {"run": run_id, **{k: v for k, v in record.items() if k != "findings"}, **counts}
            log.write(json.dumps(entry) + "\n")
            log.flush()
            print(f"{path.name}: {result_line(record)}  ({record['total_s']}s, ${record['dollars']:.6f})", flush=True)
    print(f"{len(paths)} files, ${spending['dollars']:.6f} spent. Reports in {args.out / 'reports'}")


if __name__ == "__main__":
    main()
