"""Is the agent worse than it was, or was it just unlucky?

The idea fits in one sentence. Take the old answers and the new answers, pretend they are cards, shuffle them, and
ask how often a fair shuffle would make the new pile look this bad. If that is rare, bad luck is a poor excuse and
the agent is flagged.

Two rules keep the shuffle fair.

  Like with like   A case that ran both times is only compared with itself. A case that ran once is only compared
                   with other cases of the same kind. So a harder set of questions doesn't look like a worse agent.
  Share the limit  Looking in ten places finds something odd ten times as often. So one limit is shared by every
                   look: half goes to the whole score, half to the separate kinds of case.

Nothing in here asks an AI. It is counting and multiplying, and the same files always give the same answer.
"""
from collections import Counter, defaultdict
from functools import lru_cache
from math import comb, sqrt

# On paper these are 1 in 20 and 1 in 5 for one check, with all its looks together. Cases come in whole numbers, so
# the real rate is a good deal lower. trial/dice.py measures it: about 1 in 100 and 1 in 17.
SLIP = 0.05       # "slipping"
WATCH = 0.20      # "run it again"
FEW = 30          # fewer cases than this is a sample, not a score


def likely_range(right, total):
    """If this many were right in the test, where could the true rate be? (Wilson's 95% interval.)"""
    if total == 0:
        return 0.0, 1.0
    z, p = 1.96, right / total
    middle = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, middle - half), min(1.0, middle + half)


# ------------------------------------------------------------------ like with like
def groups(old_runs, new_runs):
    """Sort the answers into small groups that may be shuffled among themselves.

    Returns [(kind, old answers, old right, new answers, new right), ...]. A case that both sides answered is a
    group of its own. What is left over is grouped by kind of case.
    """
    old, new = answers_by_case(old_runs), answers_by_case(new_runs)
    out, left = [], defaultdict(lambda: [0, 0, 0, 0])
    for key in old.keys() | new.keys():
        kind = key[0]
        before, after = old.get(key, []), new.get(key, [])
        if before and after:
            out.append((kind, len(before), sum(before), len(after), sum(after)))
        elif before:                       # ran only before: its newest answer stands for its kind
            left[kind][0] += 1
            left[kind][1] += before[-1]
        else:
            left[kind][2] += 1
            left[kind][3] += after[-1]
    for runs, at in ((old_runs, 0), (new_runs, 2)):      # results that only came as "18 of 20 of this kind"
        for run in runs:
            for kind, (right, total) in run.get("counts", {}).items():
                left[kind][at] += total
                left[kind][at + 1] += right
    out += [(kind, *four) for kind, four in left.items() if four[0] and four[2]]
    return out


def answers_by_case(runs):
    out = defaultdict(list)
    for run in runs:
        for case in run.get("cases", []):
            out[case["kind"], case["id"]].append(int(case["right"]))
    return out


# ------------------------------------------------------------------ the shuffle, worked out exactly
def luck(some_groups):
    """How often would a fair shuffle make the new answers this bad or worse? And this good or better?
    A shuffle that comes out exactly the same counts for half.

    Returns (worse, better, best_possible). The last one is the smallest chance these groups could ever show, even if
    every new answer were wrong. A handful of cases can never prove anything, and this number says so.
    """
    shapes, seen, always = Counter(), 0, 0
    for _, n_old, r_old, n_new, r_new in some_groups:
        right = r_old + r_new
        if right == 0 or right == n_old + n_new:       # all the same: a shuffle changes nothing
            continue
        shapes[n_old, n_new, right] += 1
        seen += r_new
    if not shapes:
        return 0.5, 0.5, 0.5
    chance, low = spread(tuple(sorted(shapes.items())))
    at = seen - low
    # The smallest chance possible if every new answer were wrong and the old ones stayed as they were.
    floor = Counter()
    for _, n_old, r_old, n_new, _ in some_groups:
        if r_old:
            floor[n_old, n_new, r_old] += 1
    same = chance[at] / 2
    return sum(chance[:at]) + same, sum(chance[at + 1:]) + same, smallest(tuple(sorted(floor.items())))


@lru_cache(maxsize=200_000)
def spread(shapes):
    """The chance of every possible number of right new answers after a shuffle: (chances, the lowest number)."""
    total, low = (1.0,), 0
    for (n_old, n_new, right), times in shapes:
        one, start = one_group(n_old, n_new, right)
        many = power(one, times)
        total, low = tuple(fold(total, many)), low + start * times
    return total, low


@lru_cache(maxsize=None)
def one_group(n_old, n_new, right):
    """Shuffle one group: `right` right answers over n_old + n_new places. How many land on the new side?"""
    low, high = max(0, right - n_old), min(right, n_new)
    every = comb(n_old + n_new, right)
    return tuple(comb(n_new, k) * comb(n_old, right - k) / every for k in range(low, high + 1)), low


@lru_cache(maxsize=50_000)
def power(one, times):
    """The same group many times over."""
    if times == 1:
        return one
    half = power(one, times // 2)
    whole = fold(half, half)
    return tuple(fold(whole, one) if times % 2 else whole)


def fold(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return out


@lru_cache(maxsize=200_000)
def smallest(shapes):
    out = 1.0
    for (n_old, n_new, right), times in shapes:
        ways = comb(n_old, right) / comb(n_old + n_new, right) if right <= n_old else 0.0
        out *= ways ** times
    return out / 2                                     # exactly this bad counts for half, here too


# ------------------------------------------------------------------ every look, sharing one limit
def looks(old_runs, new_runs):
    """The whole score, and every kind of case on its own."""
    every = groups(old_runs, new_runs)
    by_kind = defaultdict(list)
    for g in every:
        by_kind[g[0]].append(g)
    out = [look("all", every)]
    out += [look(kind, some) for kind, some in sorted(by_kind.items())] if len(by_kind) > 1 else []
    return out


def look(kind, some):
    worse, better, best = luck(some)
    n_old, r_old, n_new, r_new = (sum(g[i] for g in some) for i in (1, 2, 3, 4))
    return {"kind": kind, "worse": worse, "better": better, "could_show": best,
            "before": [r_old, n_old], "after": [r_new, n_new],
            "newly_wrong": sum(g[1] == g[3] == 1 and g[2] > g[4] for g in some),
            "newly_right": sum(g[1] == g[3] == 1 and g[2] < g[4] for g in some)}


def alarms(all_looks, allowed, side="worse"):
    """Which looks are too bad to be luck, when the limit `allowed` is shared by all of them?"""
    whole, kinds = all_looks[0], all_looks[1:]
    share = allowed / 2
    out = [whole] if whole[side] < share else []
    many = how_many_count(kinds, share)
    return out + [k for k in kinds if many and k[side] < share / many]


def how_many_count(kinds, share):
    """The kinds too small to ever show anything don't take a share (Tarone's rule).

    With 4 cases the chance can't get under 1 in 32, so that kind could never raise an alarm and needn't be paid for.
    """
    for many in range(1, len(kinds) + 1):
        if sum(k["could_show"] < share / many for k in kinds) <= many:
            return many
    return len(kinds)
