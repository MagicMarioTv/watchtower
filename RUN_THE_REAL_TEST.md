# Run the real test on the PC

For whoever runs it, a person or a Claude session on the PC. It asks 1,524 short questions through the signed-in Claude plan. No key, no web, nothing outside this folder is changed.

1. Unzip `watchtower.zip` into the folder "AI automation roadmap" and open a terminal in `watchtower`.
2. `uv run python -m unittest` should end with `OK`.
3. `uv run python -m trial.freeze check` should say "The rule is the one that was locked."
4. Look at the plan's limits first, and see that paid extra usage is off. Don't run it next to another long test.
5. `uv run python -m trial.real try` should end with "unchanged_1: 3 of 254 answered".
6. `uv run python -m trial.real go` does the rest. At a limit it stops by itself, and the same command goes on later.
7. It ends with one line per copy. Bring back those lines, the line "Answered by", and the file `trial/results/real.json`.

Rules: run each copy once. Don't change the check, the prompts or the list of copies to get a nicer result. Don't rerun a copy because its score looks odd.
