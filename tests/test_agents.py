"""The copies of the three agents in trial/agents do what the originals do. Needs node for the first test, and skips it without."""
import json
import random
import shutil
import subprocess
import unittest

from tower import records
from trial import broken

JS = broken.AGENTS / "requests" / "set_urgency.js"
RUN = """
const fs = require('fs'), code = fs.readFileSync(process.argv[1], 'utf8');
const rows = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = rows.map(([said, form]) => {
  const $input = { item: { json: { ...said, output: said } } }, $ = () => ({ item: { json: form }, first: () => ({ json: form }) });
  return new Function('$input', '$', '$json', code)($input, $, $input.item.json);
});
console.log(JSON.stringify(out));
"""


class SameAsTheOriginal(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node") and JS.exists(), "node isn't here")
    def test_python_and_the_javascript_of_the_live_workflow_agree_on_every_request(self):
        agent = broken.load_module(broken.AGENTS / "requests" / "agent.py", "agent")
        rng, rows = random.Random(3), []
        for case in json.loads((broken.AGENTS / "requests" / "cases.json").read_text(encoding="utf-8")):
            for sees in ("broken_or_wrong", "cosmetic", "nothing"):
                rows.append(({"request_type": "x", "viewers_see": sees, "deadline_in_text": rng.choice(["none", "2026-02-31", "2026-08-01", case["request"]["reference_date"], "tomorrow"])}, case["request"]))
        said = subprocess.run(["node", "-e", RUN, str(JS)], input=json.dumps(rows), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(said.returncode, 0, said.stderr[-800:])
        for (answer, form), theirs in zip(rows, json.loads(said.stdout)):
            self.assertEqual(theirs["json"]["output"]["urgency"], agent.set_urgency(answer, form), (answer, form))

    def test_the_unchanged_triage_copy_scores_what_the_real_test_scored(self):
        self.assertEqual(records.score(broken.triage()), (300, 308))

    def test_every_break_changes_a_file_and_says_what_it_is(self):
        for agent in ("requests", "triage", "video"):
            for b in broken.breaks_of(agent):
                self.assertTrue(b["what"] and b["how_it_happens"])
                self.assertIsInstance(b["slip"], bool)
                files = [p for p in (broken.BREAKS / agent / b["id"]).rglob("*") if p.is_file() and p.name != "about.json"]
                self.assertTrue(files, b["id"])


if __name__ == "__main__":
    unittest.main()
