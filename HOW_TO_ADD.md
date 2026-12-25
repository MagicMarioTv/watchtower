# Put another agent on the board

An agent needs one thing for a lamp: a test with known right answers. If it has none, it still gets a row, and the row says "No data".

## 1. Let the agent write its result

After a test, the agent (or the program that scores it) writes one small file, like this:

```json
{
  "agent": "ops",
  "test": "sealed days",
  "way": "rehearsal",
  "when": "2026-12-25T10:30:00",
  "version": "first",
  "model": "stand-ins",
  "source": "ops-agent/results/rehearsal",
  "cases": [
    {"id": "A01", "kind": "a payment is stuck", "right": true},
    {"id": "A02", "kind": "nothing is wrong", "right": false}
  ]
}
```

| Field | What goes in |
|---|---|
| `agent` | The short name from `agents.json` |
| `test` | The name of this set of questions. Use the same name every time, or the runs won't be compared |
| `way` | `real` (the finished program and the real AI), `code` (no AI in the score) or `rehearsal` (stand-ins played the AI) |
| `cases` | One line per case. Give a case the same `id` in every run, because a case is compared with itself |
| `kind` | What sort of case it is. If one kind breaks, the board can name it |
| `not_asked` | Optional. How many cases couldn't be asked. They count as nothing, and never as wrong |
| `tricks` | Optional. `[stood up to, total]` for orders planted in the text |

Put the file in a folder called `watchtower` inside the agent's own folder. For the ops agent that is `ops-agent/watchtower/`. The name of the file doesn't matter.

## 2. Give it a row in `agents.json`

The ops agent and the getting found agent already have one. For any other agent, copy a row and change the words:

```json
{"id": "ops", "name": "Ops agent", "does": "Watches a small web shop: payments, files and mail.",
 "reads": [["standard", "ops-agent/watchtower"]], "tests": {"sealed days": "40 made-up days"}, "kinds": {}, "no_data": "No test yet."}
```

If no AI has a say in the score, add `"code_only": true`. Then a single case that newly goes wrong is enough for a red lamp, because code doesn't have bad luck.

You can also leave a note under the scores with `"known": "..."`. Put the time of the newest run beside it as `"known_at"`. Once a newer run comes in, the board says that the note is older.

## 3. Read it and draw the page

```
uv run watchtower.py collect
uv run watchtower.py page --open
```

`collect` tells you if a file can't be read, and why. It never guesses.

## How many cases?

Under 30 cases, the board calls it a sample. About 250 cases notice a fall of 7 points. About 45 cases only notice one of 24. More kinds of case help more than more of the same: nine of the planted mistakes went unseen, because no case in the test touched them.
