"""python -m unittest        about ten seconds, nothing to install"""
import itertools
import random
import unittest

from tower import compare, simple, status


def run(rights, kinds=None, when="1", first=0):
    return {"agent": "x", "when": when, "cases": [{"id": f"{n + first}", "kind": kinds[n] if kinds else "a", "right": bool(r)} for n, r in enumerate(rights)]}


class Shuffle(unittest.TestCase):
    def by_hand(self, some):
        """Really do every possible shuffle and count. Slow, but nobody can argue with it."""
        ways = []
        for _, n_old, r_old, n_new, r_new in some:
            cards = [1] * (r_old + r_new) + [0] * (n_old + n_new - r_old - r_new)
            ways.append([sum(cards[i] for i in pick) for pick in itertools.combinations(range(len(cards)), n_new)])
        seen, totals = sum(g[4] for g in some), [sum(x) for x in itertools.product(*ways)]
        return sum(t < seen for t in totals) / len(totals) + sum(t == seen for t in totals) / len(totals) / 2

    def test_the_formula_matches_every_shuffle_done_by_hand(self):
        rng = random.Random(1)
        for _ in range(60):
            some = []
            for _ in range(rng.randint(1, 4)):
                n_old, n_new = rng.randint(1, 3), rng.randint(1, 3)
                some.append(("a", n_old, rng.randint(0, n_old), n_new, rng.randint(0, n_new)))
            self.assertAlmostEqual(compare.luck(some)[0], self.by_hand(some), places=9)

    def test_five_new_misses_and_no_repair(self):
        old, new = run([1] * 50), run([0] * 5 + [1] * 45)
        self.assertAlmostEqual(compare.luck(compare.groups([old], [new]))[0], 0.5 ** 5 / 2)

    def test_same_cases_are_compared_with_themselves(self):
        old, new = run([1, 1, 0, 0]), run([1, 0, 1, 0])
        self.assertEqual(sorted(compare.groups([old], [new])), sorted([("a", 1, 1, 1, 1), ("a", 1, 1, 1, 0), ("a", 1, 0, 1, 1), ("a", 1, 0, 1, 0)]))

    def test_other_cases_are_compared_within_their_kind(self):
        old, new = run([1, 1, 0], ["easy", "easy", "hard"]), run([1, 0, 0], ["easy", "hard", "hard"], first=10)
        self.assertEqual(sorted(compare.groups([old], [new])), [("easy", 2, 2, 1, 1), ("hard", 1, 0, 2, 0)])

    def test_a_harder_test_is_no_slip(self):
        old = run([1] * 90 + [0] * 10, ["easy"] * 90 + ["hard"] * 10)
        new = run([1] * 10 + [0] * 90, ["easy"] * 10 + ["hard"] * 90, first=1000)      # 90% became 10%, all by the mix
        self.assertEqual(status.judge([old], [new])["light"], "steady")
        self.assertTrue(simple.five_down(old, new))

    def test_a_tiny_kind_takes_no_share(self):
        looks = [{"could_show": 0.03, "worse": 0.5}, {"could_show": 1e-9, "worse": 0.5}, {"could_show": 1e-9, "worse": 0.5}]
        self.assertEqual(compare.how_many_count(looks, 0.025), 2)


class Lights(unittest.TestCase):
    def light(self, old, *new, **more):
        return status.judge([old], list(new), **more)["light"]

    def test_one_or_two_unlucky_cases_do_nothing(self):
        self.assertEqual(self.light(run([1] * 100), run([0] * 2 + [1] * 98)), "steady")

    def test_ten_new_misses_are_a_slip(self):
        self.assertEqual(self.light(run([1] * 100), run([0] * 10 + [1] * 90)), "slipping")

    def test_misses_that_trade_places_are_no_slip(self):
        self.assertEqual(self.light(run([0] * 10 + [1] * 90), run([1] * 90 + [0] * 10)), "steady")

    def test_one_kind_that_breaks_is_named(self):
        kinds = ["plain"] * 200 + ["planted"] * 16
        old, new = run([1] * 190 + [0] * 10 + [1] * 16, kinds), run([1] * 200 + [0] * 12 + [1] * 4, kinds)
        got = status.judge([old], [new])
        self.assertEqual(got["light"], "slipping")
        self.assertEqual([f["kind"] for f in got["found"]], ["planted"])

    def test_three_misses_that_keep_coming_back(self):
        old = run([1] * 300)
        weeks = [run([0] * 3 + [1] * 297, when=str(w)) for w in range(2, 5)]
        self.assertEqual([self.light(old, *weeks[:n]) for n in (1, 2, 3)], ["watch", "watch", "slipping"])

    def test_code_only_agents_have_no_luck(self):
        old, new = run([1] * 50), run([0] + [1] * 49)
        self.assertEqual(self.light(old, new), "steady")
        got = status.judge([old], [new], same_every_time=True)
        self.assertEqual((got["light"], got["cases"]), ("slipping", ["0"]))

    def test_the_bar_goes_up_by_itself_and_never_down(self):
        low, high = run([0] * 40 + [1] * 60, when="1"), run([0] * 5 + [1] * 95, when="2")
        again, worse = run([0] * 6 + [1] * 94, when="3"), run([0] * 30 + [1] * 70, when="4")
        steps = status.follow([low, high, again, worse])
        self.assertEqual([s["light"] for s in steps], ["first", "better", "steady", "slipping"])
        self.assertEqual(steps[3]["bar"][0]["when"], "2")

    def test_a_person_can_set_the_bar(self):
        runs = [run([1] * 100, when="1"), run([0] * 20 + [1] * 80, when="2"), run([0] * 21 + [1] * 79, when="3")]
        self.assertEqual([s["light"] for s in status.follow(runs)], ["first", "slipping", "slipping"])
        self.assertEqual([s["light"] for s in status.follow(runs, accepted=["2"])], ["first", "first", "steady"])


if __name__ == "__main__":
    unittest.main()
