# Walk through it, one lamp at a time

Read this with the folder open next to it. There are eight short stops, and each one ends with something you ran yourself. You can stop after any of them.

At every stop: **guess first, then run it, then compare.** A wrong guess is the useful kind.

The first seven stops use no AI, cost nothing and give the same result every time. Stop 8 goes through Claude Code and counts toward your Claude plan.

---

## Before you start

1. Unzip the folder somewhere you can find it, like your Documents.
2. Open a terminal in that folder. On Windows: open the folder in File Explorer, click the address bar, type `powershell` and press Enter.
3. Run this:

```
uv run watchtower.py
```

**You should see** a table that starts with "Triage agent", and near the end the line "No agent is slipping."

Some words you'll meet:

| Word | What it means here |
|---|---|
| case | One question of a test, with a known right answer |
| run | One time that an agent took its whole test |
| rehearsal | A run where stand-ins played the AI. Good for the design, and not a score of the finished program |
| slip | The agent got worse, and it isn't just bad luck |
| false flag | The board says "slipping" and nothing is wrong |
| the bar | The earlier run that a new run is compared with |

---

## Stop 1. Which score do you trust more?

Look at two lines in the table: the on-call agent has 9 of 10, and the support agent has 44 of 48.

**Guess:** nine of ten is 90%, and 44 of 48 is 92%. Are they about equally good?

Now read the column "likely between". For the on-call agent it says 60 and 98%. For the support agent it says 80 and 97%. Ten cases leave a lot open. If you throw a coin ten times and get seven heads, you don't call the coin broken.

**In the code:** `likely_range` in `tower/compare.py`. It is five lines of arithmetic with a famous name, Wilson's interval.

---

## Stop 2. A drop that isn't a slip

```
uv run watchtower.py explain support
```

**You should see** that the support agent had 47 of 48 right, and then 44 of 48.

**Guess:** that's three more mistakes. Would you raise the alarm?

The board says "No slip seen". It took both piles of answers, shuffled them, and counted: luck alone makes a dip like that in 11 of 100 shuffles. That's too often to blame the agent. A rule like "five points down is bad" would have raised the alarm here.

**In the code:** `luck` in `tower/compare.py`. The program doesn't really shuffle. It works out exactly what every possible shuffle would give.

---

## Stop 3. A mistake that a pass mark misses

Now break something:

```
uv run watchtower.py demo T02
```

Somebody raised a limit in a noisy week and never put it back. So a step may now fail five times before anyone hears of it, instead of three.

**Guess before you read on:** the agent still gets 289 of 308. Is that a problem?

It's 94%, and most people's rule would be "over 90% is fine". The board says "Slipping", because this agent had 300, and luck makes a fall like that in fewer than 1 of 1,000 shuffles.

**In the code:** `trial/breaks/triage/T02` holds the changed file, and `about.json` next to it says how it happens in real life.

---

## Stop 4. When the board isn't sure

```
uv run watchtower.py demo T08
```

An old copy of the rules came back. The agent loses three cases.

**You should see** "Run it again". Three cases is too little to be sure and too much to ignore. In real life you'd let the agent take its test once more, and the board would look at both runs together.

---

## Stop 5. The slip nobody can see

```
uv run watchtower.py demo T09
```

Two lists were merged, and now a region has an owner on paper who doesn't exist.

**Guess:** what will the score do?

Nothing. It stays at 300 of 308, and the lamp stays green. No case in the test comes from that region with that problem. This is the most important stop of all: **a watchtower only sees what the tests look at.** Nine of the 36 planted mistakes went by like this.

Try `demo T06` too. That one is a harmless tidy up, and the lamp should stay green.

---

## Stop 6. Look at the page

```
uv run watchtower.py page --open
```

It opens the board in your browser: a tower at night, with one lantern per agent on the wall below it. The fire follows the worst lamp on the board. It burns gold while no agent is slipping, yellow when a test should be run again, and red when an agent is slipping.

Above the rows you can show only one kind of lamp, search, change the order, hide the rehearsals and copy the whole board as text. "Stop the motion" holds the fire and everything else still.

Click "Where it goes wrong, and every run" under the media request agent.

**Guess:** which kind of request does it get wrong most often?

It's requests with two problems at once, 10 of 16. That is what I'd look at first if I wanted a better request agent.

Then scroll down to the squares. Each column is one broken copy, and each row is one way of watching. The arrows go through them one by one.

---

## Stop 7. Change the rule and see what it costs

Open `tower/compare.py` and find the line `SLIP = 0.05`. It says how rare bad luck has to be before the lamp goes red. Change it to `0.50`, save, and run:

```
uv run python -m trial.dice 20
```

That takes about ten seconds. **You should see** many more false flags on the line that starts with "unchanged".

Then put `0.05` back and check that you did:

```
uv run python -m trial.freeze check
```

It should say "The rule is the one that was locked." That check is there because it's tempting to turn the knob until the result looks nice.

One more thing: that run wrote its smaller result over the big one in `trial/results/dice.json`. Run `uv run python -m trial.dice` to get the full one back. It takes a minute or two.

---

## Stop 8. Ask a real AI

This one counts toward your Claude plan.

```
uv run python -m trial.real try
```

**You should see** "unchanged_1: 3 of 254 answered". If it says that Claude Code isn't installed or that you hit a limit, nothing is lost.

The whole test is `uv run python -m trial.real go`. It asks 1,524 short questions and then says what the watchtower made of them.

**Guess before it finishes:** two of the six copies are exactly the same. Will the board think that one of them slipped?

---

## How to talk about it

If somebody asks about this project, these are the honest short answers:

- **What is it?** A board that tells me when one of my AI agents is getting worse.
- **What's the hard part?** Telling a worse agent from an unlucky one. A pass mark can't.
- **How do you know it works?** Another AI broke 36 copies on purpose. Of the 27 mistakes that cost right answers, it flagged 26, and it raised no alarm on the harmless changes.
- **Where doesn't it help?** When everything gets a little worse at once, a good pass mark does just as well. And it can't see what the tests don't cover.
- **Who wrote it?** Claude wrote the code. I asked for it, ran it and can explain it.
