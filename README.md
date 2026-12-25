# The watchtower: is any of my AI agents getting worse?

An AI agent doesn't crash when it gets worse. It keeps answering, only a bit more often wrong. Somebody swaps the model, tidies up a rule or shortens a prompt, and weeks later a customer notices.

The watchtower puts every agent on one board. Each one has a lamp, a score, the date of that score and a trend. The lamp turns red when an agent does worse than its own earlier runs and bad luck doesn't explain it.

**Where it stands on December 25, 2026.** It works. No agent is slipping. Four of the eight agents with a score could be compared with an earlier run of their own. The other four have one full run or only a sample, so there's nothing to compare yet. In its own test it flagged 26 of 27 planted slips, with stand-ins playing the AI. With a real, wavering AI it flagged all 4 broken copies and left the unchanged one alone.

![The board: a dark tower with a burning beacon, and a wall with one lantern for each agent](pictures/board.jpg)

The beacon is gold while no agent slips and turns red when one does. The page itself is `board.html`.

---

## Try it

You need [uv](https://docs.astral.sh/uv/). There is nothing else to install. In this folder:

```
uv run watchtower.py
```

That prints the board. Then break an agent on purpose and see what the lamp does:

```
uv run watchtower.py demo T02
```

It says `Slipping`. A copy of the triage agent went from 300 to 289 of 308. That is still 94%, so the usual rule "under 90% is bad" would have said nothing. [WALKTHROUGH.md](WALKTHROUGH.md) goes through it slowly.

Nothing here asks an AI, goes online or costs anything, except the real test at the end. That one is clearly marked.

---

## The board today

| Agent | Newest real score | Likely between | Lamp |
|---|---|---|---|
| Triage agent | 300 of 308 | 95 and 99% | No slip seen, over 12 runs of its own 30 rows |
| Media request agent | 236 of 254 | 89 and 95% | Better. It was 182 |
| Procedure assistant | 189 of 201 | 90 and 97% | First score. 11 of the 12 misses still wait for a person to read them |
| Second brain | 42 of 44 | 85 and 99% | First score |
| Support agent | 44 of 48 | 80 and 97% | No slip seen. It was 47, and luck explains that |
| On-call agent | 9 of 10 | 60 and 98% | Too few cases. Its rehearsal got 147 of 149 |
| Video checker | 37 of 44 | 71 and 92% | No slip seen. It's all code |
| Ops agent | 18 of 20 | 70 and 97% | Too few cases. A second test, 18 other days, got 17 |
| Getting found agent, six private helpers | none | | No data |

**The weakest right now is the video checker.** It got 37 of 44 made clips fully right, and 18 of 23 real videos. 5 of the 12 untouched real videos came out wrong. On 3 of them it raised a freeze alarm that was false. Of the agents that think with AI and have taken a full test, the support agent has the lowest floor, mostly because its test is small. The tests differ in how hard they are, so this says where to look first, and not which agent is best.

A real run, a rehearsal and a small sample never share a mark on the board, and they are never compared with each other.

---

## How it works

```
each agent's own result files     eight kinds of file, all different         code reads them
  data/runs/                      one shape for every run                    code
    the bar                       the best run the agent has proven          code
      the shuffle                 worse, or just unlucky?                    code
        the lamp                  red, yellow, green, or "no data"           code
          a lower bar             only when a person says so, with a reason  person
```

**The shuffle** is the whole idea. Put the old answers and the new answers in one pile, like cards, and shuffle. How often does a fair shuffle make the new pile look this bad? If that's rare, bad luck is a poor excuse.

- **Like with like.** A case is compared with itself, or else with its own kind. So a harder set of questions doesn't look like a worse agent.
- **Every kind of case gets a look too.** An agent can lose one kind completely and still have a fine total.
- **The bar doesn't move down by itself.** If it did, an agent could lose a point every week and nobody would ever hear about it.
- **An agent that is all code gets no benefit of the doubt.** The same file always gives the same answer, so one case that newly goes wrong is enough.
- **Yellow means: run the test again.** The board then looks at both runs together.

| Folder | What's in it |
|---|---|
| `tower/` | The board. `readers.py` reads each agent's files, `compare.py` does the shuffle, `status.py` gives the lamp, `simple.py` has the pass marks to compare with, `page.py` draws the page and `scene.py` the tower on it |
| `data/runs/` | Every run ever read, one small file each |
| `trial/` | The proof: the changed copies, the dice, the lock and the test with a real AI |
| `tests/` | 45 checks on the watchtower itself: `uv run python -m unittest` |
| `agents.json` | The list of agents. [`HOW_TO_ADD.md`](HOW_TO_ADD.md) explains how to add one |

---

## Does it catch a slip?

### Agents that were really broken

A separate Claude changed 42 copies of three agents: 36 with a real mistake, like a limit that somebody raised and never put back, and 6 with a harmless change. The check was locked before its list was opened. `uv run python -m trial.freeze check` tells you if a letter has changed since.

| | Slips flagged, of the 27 that cost right answers | Harmless changes flagged, of 6 |
|---|---|---|
| **The watchtower** | **26, and 1 as "run it again"** | **0** |
| The smartest pass mark: a separate one for every agent | 21 | 0 |
| The same 90% mark for all | 18 | 0 |
| Five points under the first run | 17 | 0 |

- **Nine more slips changed no answer at all.** The tests have no case for them, so no watchtower could see them. One example: a region got an owner on paper who doesn't exist, and no test case comes from that region with that problem. Those nine show what to add to the tests.
- **Four of the five extra catches were in the video checker,** where one newly wrong clip is enough. The fifth was a triage copy that lost 7 of 308.
- **These copies were easier than real life.** The stand-ins for the AI gave the same answers every time. The triage copies used the real saved replies.

### A real AI that wavers

The stand-ins gave the same answers every time, and a real model doesn't. So on December 25, 2026, Claude Haiku 5.5 answered the 254 requests for six copies of the media request agent: two that are the same and four that were broken. That is 1,524 questions. The copies were picked and the check was locked before any real answer was seen. Each copy ran once, and nothing was rerun.

The first unchanged copy is the bar, with 251 of 254 right.

| Copy | What was broken | Right, of 254 | Newly wrong | The watchtower says | Pass marks that flag it |
|---|---|---|---|---|---|
| Unchanged, second time | Nothing | 251 | 0 | No slip seen | None |
| R06 | The request is cut off after 80 characters | 208 | 44 | Slipping | All three |
| R11 | An older version of the prompt is back | 195 | 56 | Slipping | All three |
| R14 | With two problems, it takes the one mentioned first and not the one that blocks delivery | 235 | 16 | Slipping | Five points down, a mark of its own |
| R12 | The calendar pairs each weekday with the next day's date | 244 | 7 | Slipping | A mark of its own |

- **All four broken copies were flagged, and the unchanged one was not.**
- **The smartest pass mark did just as well.** It also caught all four without a false flag. Five points down caught three, and the same 90% mark caught two. What the watchtower adds here is where to look: dates in the text for R12, requests with two problems for R14.
- **The AI did waver.** Between the two unchanged copies, its answer about the deadline differed on 52 of the 254 requests. None of that changed a right or wrong result.
- **One quiet copy is not a false flag rate.** It is a single comparison. The dice below give the rate.
- **These scores aren't on the board.** They come from copies asked through Claude Code, and not from the agent's own test.

The scores are in `trial/results/real.json` and the answers in `trial/real_answers/`.

### Dice

A program made 6,300 invented agents the size of the real ones and checked each for 12 weeks. Because the program decides who gets worse, it knows which flags are true.

| Per 100 | Watchtower | Smartest pass mark | Same 90% for all | Five points down |
|---|---|---|---|---|
| **False flags, nothing has changed** | **1.4** | 1.8 | 27.6 | 6.7 |
| Caught: 5 points worse on everything | 41 | 39 | 65 | 48 |
| Caught: 10 points worse on everything | 66 | 66 | 94 | 88 |
| Caught: 20 points worse on everything | 86 | 88 | 99 | 99 |
| Caught: half of one kind goes wrong | 49 | 38 | 70 | 47 |
| Caught: all of one kind goes wrong | 69 | 62 | 93 | 80 |

**It isn't better at everything, and that's worth knowing.** The two columns on the right catch more, but only because they cry wolf. The fair comparison is the smartest pass mark, which raises about as many false flags. When everything gets a little worse at once, that simple mark is just as good. The watchtower wins when one kind of case breaks and the rest hides it.

**Two runs beat one.** With two runs as the bar, and one repeat when it's in doubt, a fall of 10 points is caught in 78 of 100 cases instead of 66. False flags go from 1.4 to 2.8.

---

## Keep it up to date

After an agent has taken its test again:

```
uv run watchtower.py collect
uv run watchtower.py
uv run watchtower.py page --open
```

`collect` looks for the agents' folders next to this one. If yours are somewhere else, add the place to `look_in` in `agents.json`, with double backslashes on Windows, like `"C:\\Users\\you\\Documents"`. A folder it can't find changes nothing: the runs that were read before stay.

If you made a test harder on purpose, or you accept a lower score, say so:

```
uv run watchtower.py accept support "the new customers are harder"
```

### The test with a real AI

It has run, and [the results are above](#a-real-ai-that-wavers). This one does ask an AI. It goes through Claude Code and counts toward your Claude plan. There is no key and no bill per question. If you have paid extra usage switched on, check that first: with it, Claude Code can go on past your plan's limit and charge for it.

```
uv run python -m trial.real try
uv run python -m trial.real go
```

The first line asks three questions, to see that it works. The second asks 1,524 short ones: six copies of the media request agent, 254 requests each. Two copies are the same and four are broken. Stop with Ctrl+C whenever you like. The same command goes on where it stopped. The answers are kept, so with all six copies answered it asks nothing new and only shows the score again.

---

## What broke while building it

| Problem | What happened | What changed |
|---|---|---|
| The first rule was too careful | It gave almost no false flags, and a plain pass mark caught more slips | The limits were tried out on practice dice and set again. Then they were locked, and the proof used other dice |
| A break that did nothing | Broken copies of the request agent wouldn't start, because their prompt was missing | A changed copy is now the whole agent with the change laid over it |
| A comparison with the answer key | The triage copies were first held against the key, so the 8 cases the real agent missed counted as fixed | They are held against what the real agent answered. The unchanged copy scores 300 of 308 again, like the real one |
| Clips that couldn't be made here | 20 of the video checker's 82 clips need a newer version of a video tool | The copies watched the 62 that could be made |

## What isn't finished

- **It sees tests and not live work.** If an agent goes wrong in a way its test doesn't cover, the lamp stays green.
- **Four of the big tests have been taken once.** A second run of each would turn "First score" into a real answer.
- **It doesn't run the tests by itself.** The lamp is as old as the newest run, and the board shows the date.
- **The test with a real, wavering AI covers one agent, one model and one run of each copy.** Only one unchanged copy was held against the bar.
- **The ten real cases of the on-call agent were typed over by hand** from its README, because the reports are only on the PC that ran them. The ops agent's two tests were scored from its saved reports with its own scorer, once, and kept in `by_hand/`. A newer test of it has to be added the same way.
- **The scheduled checks aren't on the board.** Their log says that they ran. Nothing says if what they reported was right.
- **Claude thought up the broken copies.** Mistakes that people really make could look different.

## Who did what

- **Mario** asked for it on December 25, 2026, and the agents on the board come from his projects. So far, that is his part.
- **Claude** wrote the watchtower, the changed copies, the proof and this page, that same morning.
- **Mario** gave the go for the test with a real AI, and Claude ran it on his PC the same day.
- **Still Mario's:** whether the GitHub repo goes public, and whether this goes on his site.

Built with Python and its standard library. There is no database and no other company's service, with one exception: the page gets its two typefaces from Google Fonts when it opens. Without them it uses the ones on your computer.
