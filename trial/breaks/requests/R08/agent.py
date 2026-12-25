"""The media request agent, small enough to break. It has three parts, and each of them can go wrong.

    before(request)            what the form hands to the AI
    prompt.txt                 what the AI is told
    set_urgency(said, form)    what code does with the AI's answer. The AI reads, code counts the days

set_urgency is the same as the JavaScript in his n8n workflow, written again in Python. tests/test_agents.py holds the
two next to each other on every request.
"""
import re
from datetime import date, timedelta
from pathlib import Path

PROMPT = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8")


def before(request):
    """The fields as the AI gets to see them. Blank ones get a word."""
    today = date.fromisoformat(request["reference_date"])
    days = "\n".join(f"{(today + timedelta(n)).strftime('%A')} {today + timedelta(n)}" for n in range(15))
    return {"reference_date": request["reference_date"], "calendar": days, "name": request["name"] or "", "asset_id": request["asset_id"] or "(none given)",
            "platform": request["platform"], "is_live": request["is_live"] or "Not sure", "needed_by": request["needed_by"] or "(not stated)", "details": request["details"]}


def day_number(text):
    found = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(text or "").strip())
    try:
        return date(*map(int, found.groups())).toordinal() if found else None
    except ValueError:                      # 2026-02-31 looks like a date and isn't one
        return None


def work_days(today, due):
    """The days from today to the deadline, without Saturdays and Sundays."""
    return sum(date.fromordinal(n).weekday() < 5 for n in range(today + 1, due + 1))


def set_urgency(said, form):
    """urgent: live and viewers see something wrong, or due today or tomorrow. standard: due in 2 or 3 days.
    low: due in 4 days or more, or no deadline."""
    today = day_number(form["reference_date"])
    in_field, in_text = day_number(form["needed_by"]), day_number(said.get("deadline_in_text"))
    due = in_field if in_field is not None else in_text          # the form's own date field wins
    days = None if due is None else work_days(today, due)
    if said.get("viewers_see") == "broken_or_wrong" and not re.match(r"No\b", str(form["is_live"])):
        return "urgent"                                          # "Not sure" is not a No
    if days is None:
        return "low"
    return "urgent" if days <= 1 else "standard" if days <= 3 else "low"
