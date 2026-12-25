"""The records, the board and the page: nothing gets mixed up, dropped or guessed."""
import copy
import html
import json
import re
import tempfile
import unittest
from pathlib import Path

from tower import board, compare, page, readers, records


def run(agent="support", test="kept-aside customers", way="real", when="2026-01-01T00:00:00", right=45, total=50, **more):
    return {"agent": agent, "test": test, "way": way, "when": when, "version": "1", "source": "test", "cases": [{"id": str(n), "kind": "return", "right": n < right} for n in range(total)], **more}


def row(runs, name="support"):
    return next(r for r in board.rows(runs) if r["id"] == name)


class Records(unittest.TestCase):
    def test_bad_records_are_named_and_not_guessed(self):
        self.assertEqual(records.problems(run()), [])
        self.assertTrue(records.problems({**run(), "way": "maybe"}))
        self.assertTrue(records.problems({**run(), "counts": {"a": [1, 2]}}))
        self.assertTrue(records.problems({**run(), "cases": [{"id": "1", "kind": "a", "right": 1}]}))
        self.assertTrue(records.problems({k: v for k, v in run().items() if k != "cases"} | {"counts": {"a": [3, 2]}}))
        twice = run()
        twice["cases"].append(twice["cases"][0])
        self.assertIn("the same case is in it twice", records.problems(twice))

    def test_every_run_on_file_can_be_read(self):
        good, bad = records.load_all()
        self.assertEqual(bad, [])
        self.assertGreaterEqual(len(good), 42)

    def test_a_new_agent_only_has_to_write_the_shape(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "one.json").write_text(json.dumps(run(agent="ops", test="sealed days")), encoding="utf-8")
            got = readers.standard(folder)
        self.assertEqual(row(got, "ops")["real"][0]["right"], 45)


class Board(unittest.TestCase):
    def test_a_rehearsal_is_never_compared_with_a_real_run(self):
        r = row([run(way="rehearsal", right=50), run(when="2026-01-02T00:00:00", right=20)])
        self.assertEqual((r["light"], len(r["real"]), len(r["rehearsed"])), ("first", 1, 1))

    def test_two_different_tests_are_never_compared(self):
        r = row([run(right=50), run(test="another", when="2026-01-02T00:00:00", right=20)])
        self.assertEqual({t["light"] for t in r["real"]}, {"first"})

    def test_a_slip_in_any_test_shows_on_the_agent(self):
        r = row([run(right=48), run(when="2026-01-02T00:00:00", right=25), run(test="another", right=300, total=300)])
        self.assertEqual(r["light"], "slipping")
        self.assertIn("48 of 50 to 25 of 50", r["real"][1]["why"])

    def test_under_thirty_cases_is_called_a_sample(self):
        r = row([run(right=9, total=10)])
        self.assertEqual((r["light"], r["real"][0]["small"]), ("few", True))

    def test_no_runs_means_no_data(self):
        r = row([])
        self.assertEqual(r["light"], "none")
        self.assertTrue(r["no_data"])

    def test_the_weakest_is_judged_on_real_scores_with_enough_cases(self):
        rows = board.rows([run(right=9, total=10), run(agent="sop", test="lab", way="rehearsal", right=10), run(agent="triage", test="lab", right=40)])
        self.assertEqual(board.weakest(rows)[0]["id"], "triage")

    def test_likely_range(self):
        low, high = compare.likely_range(9, 10)
        self.assertAlmostEqual(low, 0.596, places=2)
        self.assertAlmostEqual(high, 0.982, places=2)


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.html = page.write(Path(folder) / "board.html").read_text(encoding="utf-8")

    def test_nothing_is_left_blank_and_every_agent_is_there(self):
        self.assertNotIn("{{", self.html)
        for agent in records.agents():
            self.assertIn(agent["name"], self.html)

    def test_no_dashes_and_nothing_personal(self):
        self.assertIsNone(re.search("[\u2013\u2014]", self.html))
        self.assertIsNone(re.search(r"@|gmail|c:\\|/home/|/mnt/", re.sub(r"@media|@import|@keyframes|wght@", "", self.html), re.I))

    def test_the_beacon_says_what_the_headline_says_and_never_more(self):
        lamps = lambda *lights: [{"name": f"Agent {n}", "light": light} for n, light in enumerate(lights)]
        self.assertEqual(page.beacon(lamps("steady", "slipping", "watch"))[0], "slipping")
        self.assertEqual(page.beacon(lamps("steady", "watch", "none"))[0], "watch")
        self.assertEqual(page.beacon(lamps("better", "first", "few", "none"))[0], "calm")
        rows = board.rows()
        self.assertEqual("slipping" in {r["light"] for r in rows}, '<header class="slipping">' in self.html)

    def test_every_run_is_in_its_table_with_its_version(self):
        for r in board.rows():
            for t in r["real"] + r["rehearsed"]:
                for h in t["history"]:
                    self.assertIn(f'<td class="name">{html.escape(h["version"])}</td><td>{h["right"]} of {h["total"]}</td>', self.html)

    def test_without_scripts_no_agent_is_hidden(self):
        found = re.findall(r"<article [^>]*>", self.html)
        self.assertEqual(len(found), len(records.agents()))
        self.assertFalse([a for a in found if "hidden" in a])

    def test_the_text_report_has_every_agent_and_keeps_rehearsals_apart(self):
        rows = board.rows()
        text = page.report(rows)
        for r in rows:
            self.assertIn(f"{r['name']}: ", text)
            for t in r["rehearsed"]:
                self.assertIn(f"Rehearsal: {t['right']} of {t['total']}", text)

    def test_every_score_on_the_page_is_the_score_on_file(self):
        for r in board.rows():
            for t in r["real"] + r["rehearsed"]:
                self.assertIn(f"<b>{t['right']} of {t['total']}</b>", self.html)



class AnotherDay(unittest.TestCase):
    """The page on days that haven't come yet: an agent slips, a test should be run again, there are no scores at all."""

    def draw(self, **lights):
        rows = copy.deepcopy(board.rows())
        for r in rows:
            r["light"] = lights.get(r["id"].replace("-", "_"), r["light"])
        return rows, self.page(rows)

    def page(self, rows):
        with tempfile.TemporaryDirectory() as folder:
            return page.write(Path(folder) / "board.html", rows).read_text(encoding="utf-8")

    def says(self, text, light, headline):
        self.assertIn(f'<header class="{light}">', text)
        self.assertIn(f"<h1>{headline}</h1>", text)

    def test_headline_beacon_and_lanterns_tell_the_same_story(self):
        for lights, light, headline in (
                ({}, "calm", "No agent is slipping"),
                ({"support": "watch"}, "watch", "Support agent: run the test again"),
                ({"triage": "slipping", "support": "watch"}, "slipping", "Triage agent is slipping"),
                ({"triage": "slipping", "support": "slipping", "sop": "slipping"}, "slipping", "Triage agent, Procedure assistant and Support agent are slipping")):
            rows, text = self.draw(**lights)
            self.says(text, light, headline)
            wall = text[text.index('<nav class="lamps"'):text.index("</nav>")]
            self.assertEqual(re.findall(r'href="#([\w-]+)"[^>]*><svg class="lamp (\w+) big"', wall), [(r["id"], r["light"]) for r in rows])
            for r in rows:
                self.assertRegex(text, f'<article id="{r["id"]}"[^>]* data-light="{r["light"]}"')

    def test_a_slip_in_a_rehearsal_is_said_and_moves_no_lamp(self):
        rows = copy.deepcopy(board.rows())
        next(r for r in rows if r["id"] == "on-call")["rehearsed"][0]["light"] = "slipping"
        text = self.page(rows)
        self.says(text, "calm", "No agent is slipping")
        self.assertIn("In a rehearsal, On-call agent got worse.", text)

    def test_a_day_without_any_score_still_gives_a_page(self):
        text = self.page(board.rows([]))
        self.says(text, "calm", "No agent is slipping")
        self.assertIn("Too early to say who is weakest", text)

    def test_days_with_few_scores_still_give_a_page(self):
        only_code = [r for r in records.load_all()[0] if r["agent"] == "video"]
        self.assertIn("The weakest right now is the video checker", self.page(board.rows(only_code)))
        self.assertIn("No agent has a score yet", self.page(board.rows([])))
        self.page(board.rows([run(right=9, total=10)]))

    def test_a_score_below_forty_percent_is_drawn_where_it_is(self):
        text = self.page(board.rows([run(right=53, total=201)]))
        self.assertIn('<s style="left:26.4%"', text)
        self.assertIn("<span>0%</span><span>25%</span>", text)

    def test_a_note_older_than_the_newest_run_says_so(self):
        agent = {"known": "It was fine.", "known_at": "2026-01-02T00:00:00"}
        self.assertEqual(board.note(agent, [{"when": "2026-01-02T00:00:00"}]), "It was fine.")
        self.assertEqual(board.note(agent, [{"when": "2026-01-03T00:00:00"}]), "Written on Jan 2, before the newest run: It was fine.")

    def test_a_name_is_text_and_never_code(self):
        rows = copy.deepcopy(board.rows())
        rows[0].update(name="<b>Beta</b>", light="slipping")
        text = self.page(rows)
        self.assertNotIn("<b>Beta</b>", text)
        self.assertIn("&lt;b&gt;Beta&lt;/b&gt; is slipping", text)

    def test_every_dot_is_where_its_score_is(self):
        rows, text = self.draw()
        dots = [float(x) for x in re.findall(r'<s style="left:([\d.]+)%"', text)]
        true = [max(0, (t["right"] / t["total"] - 0.4) / 0.6 * 100) for r in rows for t in r["real"] + r["rehearsed"]]
        self.assertEqual(len(dots), len(true))
        for a, b in zip(dots, true):
            self.assertAlmostEqual(a, b, delta=0.06)

    def test_everything_the_script_looks_for_is_on_the_page(self):
        text = self.draw()[1]
        script = text[text.rindex("<script>"):]
        asked = set(re.findall(r"\$\('([\w-]+)'\)", script))
        self.assertGreaterEqual(len(asked), 12)
        for name in asked:
            self.assertEqual(text.count(f'id="{name}"'), 1, name)
        ids = re.findall(r' id="([^"]+)"', text[:text.rindex("<script>")])
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_beacon_has_its_class_names_to_itself(self):
        """Its states are classes on the header. A style for something else with the same name would reach the whole top."""
        used = [name for some in re.findall(r'class="([^"]*)"', self.draw()[1]) for name in some.split()]
        self.assertEqual(used.count("calm"), 1)

    def test_a_sample_promises_nothing(self):
        for r in board.rows():
            for t in r["real"] + r["rehearsed"]:
                if t["small"]:
                    self.assertIsNone(t["notice"], r["id"])


if __name__ == "__main__":
    unittest.main()
