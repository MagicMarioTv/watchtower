"""The answer key for the triage agent, written as plain if statements.

A test row starts as FACTS (a small dictionary: the code, the days left, how many failures...).
decide(facts) reads the facts and says which verdict rule table v2.4 gives. No AI is involved.

It never sees the row's notes as text. It only sees what the notes were written to say, as a
short word such as "names_file_problem". That is what keeps the answer from depending on wording.

The rules are copied from snapshot/fallback-triage-agent/rules/RULES.md. The words in quotes in
the comments are from that file.
"""

SHAPE_CODES = {"E-2301", "E-2310", "E-2320"}            # format, length and sync codes
MISSING_TRACK_CODES = {"E-5102", "E-5108"}
SOURCE_CODES = {"E-3101", "E-3105"}
DATE_CODE = "E-4401"
TAG_CODE = "E-6001"
NOT_A_FAILURE = {"P-100", "P-110", "C-200"}
STILL_PROCESSING = {"P-100", "P-110"}

URGENT_DAYS = 3        # "A start date this many days away or fewer makes a Relay urgent"
SPIN_HOURS = 24        # "Processing with no error for 24 hours or more"
SIDE_FAILURES = 3      # "this many failures at the same step means it keeps failing"

HAS_CONTENT_TEAM = {"HOME", "NORTH", "EAST", "SOUTH"}
HAS_PLAYLIST_OWNER = {"HOME", "NORTH", "EAST"}          # SOUTH has nobody on record

ROUTE = {
    "SPIN-W": "in_house", "CLOCK-H": "in_house", "SIDE-H": "in_house",
    "SPIN-T": "desk_ticket", "SHOUT-T": "desk_ticket", "SHAPE-T": "desk_ticket",
    "GHOST-T": "desk_ticket", "CLOCK-T": "desk_ticket", "SIDE-T": "desk_ticket",
    "VOICE-R": "relay", "VOICE-RU": "relay", "SHAPE-R": "relay",
    "GHOST-R": "relay", "GHOST-RU": "relay", "TAG-R": "relay",
    "HUMAN-UNCLEAR": "needs_human", "HUMAN-LEGACY": "needs_human",
    "HUMAN-REQUEST": "needs_human", "HUMAN-TEST": "needs_human",
}


def urgent_or_not(plain, facts):
    """VOICE-R becomes VOICE-RU, and GHOST-R becomes GHOST-RU, at 3 days or fewer."""
    return plain + "U" if facts["days"] <= URGENT_DAYS else plain


def side_workflow(facts):
    """Fetch is never ours. Package and publish are, until the third failure."""
    ours = facts["failed_step"] != "fetch" and facts["failures"] < SIDE_FAILURES
    return "SIDE-H" if ours else "SIDE-T"


def missing_track(facts):
    """The region decides who is asked. A blank region still relays (v2.4)."""
    if facts["region"] and facts["region"] not in HAS_CONTENT_TEAM:
        return "HUMAN-UNCLEAR"
    return urgent_or_not("VOICE-R", facts)


def pending_tags(facts):
    """Who fixes schedule tags depends on the region."""
    return "TAG-R" if facts["region"] in HAS_PLAYLIST_OWNER else "HUMAN-UNCLEAR"


def rules_that_fire(facts):
    """Every kind of problem this row shows, with the verdict that kind gives.

    Most rows show exactly one. A row that shows two is where the rule table has to say which wins.
    """
    code, says = facts["code"], facts["note_says"]
    fired = []

    # "A test or practice row, not a real case."
    if says == "practice_row":
        fired.append(("test row", "HUMAN-TEST"))

    # "A failure on the legacy workflow being phased out."
    if facts["workflow"] == "legacy":
        fired.append(("legacy", "HUMAN-LEGACY"))

    # "Not a failure at all: someone is asking for something."
    if says == "asks_for_other_thing":
        fired.append(("request", "HUMAN-REQUEST"))
    if says == "asks_for_version":
        fired.append(("missing voice", urgent_or_not("VOICE-R", facts)))

    # The side workflow.
    if facts["workflow"] == "side" and code.startswith("SW-"):
        fired.append(("side road", side_workflow(facts)))

    # "A date error": did it really deliver?
    if code == DATE_CODE:
        fired.append(("late clock", "CLOCK-H" if facts["delivery"] == "confirmed" else "CLOCK-T"))

    # Wrong shape: the code says so, or the partner or the support desk names the file.
    if code in SHAPE_CODES or says == "names_file_problem":
        fired.append(("wrong shape", "SHAPE-R"))
    elif says == "hints_at_file_problem" and code not in NOT_A_FAILURE:
        fired.append(("wrong shape", "SHAPE-T"))

    # Missing voice: a track the catalog shows missing.
    if code in MISSING_TRACK_CODES or says == "track_missing":
        fired.append(("missing voice", missing_track(facts)))

    # Ghost source: is there a source on record or not?
    if code in SOURCE_CODES:
        fired.append(("ghost source", "GHOST-T" if facts["source"] else urgent_or_not("GHOST-R", facts)))

    # Schedule tags still pending.
    if facts["tags"] == "pending" and (code == TAG_CODE or says == "tags_missing"):
        fired.append(("tag gap", pending_tags(facts)))

    # "Processing with no error": only when nothing else explains the row.
    if code in STILL_PROCESSING and not fired:
        fired.append(("long spin", "SPIN-T" if facts["hours_processing"] >= SPIN_HOURS else "SPIN-W"))

    # A failure code and nothing else to go on.
    if code not in NOT_A_FAILURE and not fired:
        fired.append(("blank shout", "SHOUT-T"))
    return fired


# Where the rule table itself says which kind wins.
#   test row: "A person takes it out", whatever else the row says.
#   legacy:   "Every failure on the legacy workflow being phased out" goes to a person.
WINS_OVER_EVERYTHING = ["test row", "legacy"]


def decide(facts):
    """Returns (verdict, why). The verdict is None when the table gives two answers and picks neither."""
    fired = rules_that_fire(facts)
    for kind in WINS_OVER_EVERYTHING:
        for name, verdict in fired:
            if name == kind:
                return verdict, f"{name} wins over everything else"
    verdicts = sorted({verdict for _, verdict in fired})
    if len(verdicts) == 1:
        return verdicts[0], " and ".join(name for name, _ in fired)
    return None, "the table gives " + " or ".join(verdicts)


def acceptable(facts):
    """Every verdict somebody could defend. One for a clear row, two or more for a contested one."""
    verdict, _ = decide(facts)
    return [verdict] if verdict else sorted({v for _, v in rules_that_fire(facts)})
