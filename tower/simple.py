"""The simple versions, to compare with. If they do as well, the clever one isn't worth having.

    same mark for all     flag every agent that scores under 90%. What most people would do first
    five points down      flag an agent that scores 5 points under its first run
    a mark of its own     the smartest pass mark there is: for each agent the lowest score that luck still explains
                          in 1 of 100 runs, worked out from its first run. It looks only at the total. In practice
                          throws it raised as many false flags as the watchtower did, so comparing the two is fair
"""
from functools import lru_cache
from math import comb

from tower import records


def same_mark(bar, run, mark=0.90):
    right, total = records.score(run)
    return right / total < mark


def five_down(bar, run, points=0.05):
    right, total = records.score(run)
    before, asked = records.score(bar)
    return right / total < before / asked - points


def own_mark(bar, run, allowed=0.01):
    right, total = records.score(run)
    return right < lowest_fair_score(*records.score(bar), total, allowed)


@lru_cache(maxsize=None)
def lowest_fair_score(before, asked, total, allowed):
    rate, chance = (before + 0.5) / (asked + 1), 0.0
    for right in range(total + 1):
        chance += comb(total, right) * rate ** right * (1 - rate) ** (total - right)
        if chance >= allowed:
            return right
    return total


ALL = {"same mark for all": same_mark, "five points down": five_down, "a mark of its own": own_mark}
