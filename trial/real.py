"""The same proof with a real AI, on your own computer and your Claude plan. There is no key and no bill per question.

In the first proof, stand-ins played the AI, and they gave the same answers every time. A real model wavers. So this asks
Claude Haiku about the 254 requests, one at a time, for six copies of the media request agent: two that are the same and
four that were broken. The locked check then has to tell them apart.

    uv run python -m trial.real                 what it would do, and how far it is. Asks nothing
    uv run python -m trial.real try             three questions, to see that it works
    uv run python -m trial.real go              all of it: 1,524 short questions. Stop with Ctrl+C whenever you like
    uv run python -m trial.real score           what the watchtower says about the answers so far

It counts toward your plan's limits. At the limit it stops by itself, and "go" carries on from there later. A question
that couldn't be asked is never counted as a wrong answer.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tower import records, status        # noqa: E402
from trial import broken, verdict        # noqa: E402

COPIES = ["unchanged_1", "unchanged_2", "R06", "R11", "R14", "R12"]        # picked before any real answer was seen
KEPT = ROOT / "trial" / "real_answers"
MODEL, AT_ONCE, LONGEST_WAIT = "haiku", 4, 120
FIELDS = ("request_type", "deadline_in_text", "viewers_see")
SYSTEM = ("You are one step inside a program. Follow the instructions you get and answer with one JSON object and nothing else, "
          'like {"request_type": "...", "deadline_in_text": "YYYY-MM-DD or none", "viewers_see": "...", "summary": "...", "reasoning": "..."}')


class Stopped(RuntimeError):
    """The AI couldn't be asked, for example at the plan's limit."""


def change_of(copy):
    return None if copy.startswith("unchanged") else copy


def done(copy):
    path = KEPT / f"{copy}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
    return {r["id"]: r["said"] for r in rows}


def fill(prompt, request):
    return re.sub(r"\{\{ \$json\.(\w+) \}\}", lambda m: str(request.get(m[1], "")), prompt)


def environment():
    """A key would send the bill to the API and not to the plan, so it stays out. So does whatever a Claude session around
    this one left behind."""
    keep = ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_GIT_BASH_PATH")
    return {k: v for k, v in os.environ.items() if k in keep or not k.upper().startswith(("CLAUDE", "ANTHROPIC"))}


def ask(text):
    """One question in a fresh conversation, without tools, files, web or your own settings. Returns the AI's words."""
    program = shutil.which("claude")
    if not program:
        raise Stopped("Claude Code isn't installed here, or this window can't find it. Try: claude --version")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        rules = Path(folder) / "rules.md"
        rules.write_text(SYSTEM, encoding="utf-8")
        command = [program, "--print", "--output-format", "json", "--no-session-persistence", "--system-prompt-file", str(rules), "--tools", "",
                   "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--model", MODEL]
        try:
            said = subprocess.run(command, input=text, capture_output=True, text=True, encoding="utf-8", env=environment(), cwd=folder, timeout=LONGEST_WAIT)
        except subprocess.TimeoutExpired:
            raise Stopped(f"no answer within {LONGEST_WAIT} seconds") from None
    return words(said.stdout, said.stderr), model_of(said.stdout)


def words(out, err=""):
    try:
        result = json.loads(out)
    except json.JSONDecodeError:
        raise Stopped((err or out or "no answer").strip()[:300]) from None
    last = result[-1] if isinstance(result, list) else result
    if last.get("is_error") is not False:
        raise Stopped(str(last.get("result") or err or "Claude Code reported an error")[:300])
    return str(last.get("result", ""))


def model_of(out):
    result = json.loads(out)
    return ", ".join(sorted((result[-1] if isinstance(result, list) else result).get("modelUsage") or {})) or MODEL


def models():
    """Which AI models really answered? "haiku" is a nickname, and it can point to a newer model one day."""
    return sorted({json.loads(line).get("model", "?") for p in KEPT.glob("*.jsonl") for line in p.read_text(encoding="utf-8").splitlines()})


def read(answer):
    """The three fields out of the AI's words. An answer that isn't JSON is the agent's own mistake, so it counts as one."""
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        fields = json.loads(found[0]) if found else {}
    except json.JSONDecodeError:
        fields = {}
    return {k: str(fields.get(k, "")) for k in FIELDS} if isinstance(fields, dict) else {}


def go(copies, limit=None):
    KEPT.mkdir(parents=True, exist_ok=True)
    lock, stop = threading.Lock(), threading.Event()
    for copy in copies:
        prompt, requests = broken.what_the_ai_reads(change_of(copy))
        have = done(copy)
        todo = [i for i in requests if i not in have][:limit]

        def one(i):
            if stop.is_set():
                return
            try:
                answer, model = ask(fill(prompt, requests[i]))
            except Stopped as why:
                with lock:
                    if not stop.is_set():
                        print(f"\nStopped: {why}\nNothing is lost. Run the same command again later and it carries on.")
                    stop.set()
                return
            with lock, (KEPT / f"{copy}.jsonl").open("a", encoding="utf-8", newline="\n") as file:
                file.write(json.dumps({"id": i, "model": model, "said": read(answer)}) + "\n")

        with ThreadPoolExecutor(AT_ONCE) as pool:
            try:
                list(pool.map(one, todo))
            except KeyboardInterrupt:
                stop.set()
                print("\nStopped by you. Run the same command again to carry on.")
        print(f"{copy}: {len(done(copy))} of {len(requests)} answered", flush=True)
        if stop.is_set():
            return False
    return True


def score():
    """Only whole copies are judged: all 254 answered."""
    runs = {c: broken.requests(change_of(c), said=done(c)) for c in COPIES if len(done(c)) == 254}
    if len(runs) < 2 or "unchanged_1" not in runs:
        sys.exit("I need unchanged_1 and one more whole copy first.")
    bar, out = runs["unchanged_1"], {}
    print(f"\nAnswered by: {'; '.join(models())}" + (". MORE THAN ONE MODEL, so a difference may come from that." if len(models()) > 1 else ""))
    print(f"The bar is the first unchanged copy: {records.score(bar)[0]} of 254.\n")
    for copy, run in runs.items():
        if copy != "unchanged_1":
            out[copy] = said = verdict.ask("requests", bar, run)
            marks = ", ".join(n for n in ("a mark of its own", "same mark for all", "five points down") if said[n]) or "none"
            print(f"{copy:<12} {said['after'][0]} of 254, {said['newly_wrong']} newly wrong, {said['newly_right']} newly right. "
                  f"The watchtower says: {status.LIGHTS[said['light']]}. Pass marks that flag it: {marks}")
    (ROOT / "trial" / "results" / "real.json").write_text(json.dumps({"models": models(), "bar": records.score(bar), "copies": out}, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    command = (sys.argv + [""])[1]
    if command == "try":
        go(["unchanged_1"], 3)
    elif command == "go":
        go(COPIES) and score()
    elif command == "score":
        score()
    else:
        print(__doc__)
        for copy in COPIES:
            print(f"  {copy:<12} {len(done(copy))} of 254 answered")
        print(f"  Answered by: {'; '.join(models()) or 'nobody yet'}")


if __name__ == "__main__":
    main()
