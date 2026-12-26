"""Exercise the actual DataScienceKit CLI with isolated Git projects."""

import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from researchkit.cli import main


class ResearchWorkflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="lab with spaces ")
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        self.root = Path(temp.name).resolve()
        os.chdir(self.root)

    def run_cli(self, *args, error=False):
        with (
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            result = main(args)
        self.assertEqual(result, 1 if error else 0, err.getvalue())
        return (err if error else out).getvalue().strip()

    def start(self):
        self.run_cli(
            "init",
            "Compare errors",
            "--protocol",
            "Identical 3 rows",
        )
        self.run_cli(
            "reference",
            "--kind",
            "paper",
            "Synthetic source",
            "--source",
            "example.md",
            "--note",
            "Test fixture",
        )
        self.run_cli("idea", "Mean reduces error", "--from", "PAPER-001")

    def plan(self, *extra):
        self.run_cli(
            "study",
            "IDEA-001",
            "--kind",
            "eda",
            "--preprocessing",
            "none",
            "--metric",
            "error",
            "--direction",
            "min",
            *extra,
        )

    def finish(self, name, error=False, decision="inconclusive"):
        return self.run_cli(
            "finish",
            name,
            *(["--result", "EXP-001"] if decision != "failed" else []),
            "--decision",
            decision,
            "--finding",
            "Only three rows",
            "--next",
            "Test larger sample",
            error=error,
        )

    def complete(self, name, initial_score, split="all", second=None):
        folder = self.root / "studies" / name

        def ds(*args):
            return subprocess.check_output(["dskit", *args], cwd=folder, text=True)

        def fill(path, *answers):
            content = path.read_text()
            for answer in answers:
                content = content.replace("[TODO]", answer, 1)
            path.write_text(content)

        status = json.loads(ds("status", "--json"))
        study = folder / status["active_study"]
        self.assertFalse((folder / ".git").exists())
        fill(Path(status["current_step"]["path"]), "Estimate center", "Error below one")
        ds("step", "5", "--reason", "Inspect sample")
        fill(
            Path(json.loads(ds("status", "--json"))["current_step"]["path"]),
            "Three rows",
            "No missing rows",
        )
        trials = [("Mean", initial_score)]
        if second is not None:
            trials.append(("Median", second))
        for i, (title, score) in enumerate(trials, 1):
            trial = f"EXP-{i:03}"
            self.run_cli("experiment", name, title)
            run = folder / f"experiments/{trial}"
            (run / "run.py").write_text(
                'import json, pathlib\npathlib.Path("results.json").write_text(json.dumps(json.loads(pathlib.Path("config.json").read_text())))\n'
            )
            result = {
                "dataset": "fixture-1",
                "split": split,
                "metric": "error",
                "score": score,
                "preprocessing": "none",
                "environment": "Python stdlib",
            }
            (run / "config.json").write_text(json.dumps(result))
            subprocess.run([sys.executable, "run.py"], cwd=run, check=True)
            ds(
                "artifact",
                f"experiments/{trial}/results.json",
                "--kind",
                "result",
                "--source",
                "run.py",
            )
            registry = study / "experiments/registry.md"
            registry.write_text(
                registry.read_text()
                .replace("| Planned |", "| Completed |")
                .replace("[TODO]", "error")
                .replace("Not run", str(score))
            )
            (study / f"experiments/{trial}.md").write_text(
                f"{title}, error {score} on fixture-1. See ART-{i:03}."
            )
        ds("step", "8", "--reason", "Review score")
        fill(
            Path(json.loads(ds("status", "--json"))["current_step"]["path"]),
            "EXP-001 ART-001"
            if second is None
            else "EXP-001 ART-001 vs EXP-002 ART-002",
            "Tiny sample",
        )
        checks = study / "work/checks.md"
        checks.write_text(checks.read_text().replace("Pending", "Passed"))
        fill(checks, "Step 1", "ART-001", "Step 8")
        plan = study / "work/plan.md"
        plan.write_text(plan.read_text().replace("| Ready |", "| Done |"))
        fill(plan, "Estimate center", "ART-001")
        ds("handoff", "--summary", "Three rows", "--next", "Gather data")
        return run

    def test_memory_without_scoring(self):
        Path("AGENTS.md").write_text("Existing instructions")
        self.run_cli("init", "Explain pattern", "--protocol", "Review sources")
        self.assertEqual(Path("AGENTS.md").read_text(), "Existing instructions")
        self.assertTrue(Path(".agents/skills/rkit-research/SKILL.md").exists())
        self.run_cli("idea", "Guess", "--from", "PAPER-999", error=True)
        self.run_cli("init", "Other", "--protocol", "Other", error=True)
        self.assertIn("Explain pattern", self.run_cli("status"))

    def test_failed_setup_and_failed_attempt(self):
        self.start()
        with patch.dict(os.environ, RKIT_DSKIT="/missing/dskit"):
            self.assertIn(
                "Install dskit",
                self.run_cli(
                    "study",
                    "IDEA-001",
                    "--kind",
                    "eda",
                    "--preprocessing",
                    "none",
                    error=True,
                ),
            )
        self.assertFalse(any(Path("studies").iterdir()))
        self.plan()
        self.assertIn("validate", self.finish("STUDY-001", error=True))
        self.finish("STUDY-001", decision="failed")
        self.assertIn("open study", self.finish("STUDY-001", error=True))
        os.chdir("studies/STUDY-001")
        self.assertIn("failed", self.run_cli("status"))
        self.assertIn("attempted", self.run_cli("status"))
        self.assertEqual(
            ["PAPER-001"], json.loads(self.run_cli("show", "IDEA-001"))["sources"]
        )

    def test_compare_and_detect_changes(self):
        self.start()
        self.plan()
        folder = self.complete("STUDY-001", 2)
        self.finish("STUDY-001")
        self.plan("--baseline", "STUDY-001")
        self.complete("STUDY-002", 1)
        self.finish("STUDY-002")
        self.assertIn("delta -1", self.run_cli("compare", "STUDY-001", "STUDY-002"))
        self.plan()
        self.complete("STUDY-003", 0, split="other")
        self.finish("STUDY-003")
        self.assertIn(
            "split", self.run_cli("compare", "STUDY-001", "STUDY-003", error=True)
        )
        (folder / "run.py").write_text("changed")
        self.assertIn(
            "changed", self.run_cli("compare", "STUDY-001", "STUDY-002", error=True)
        )

    def test_trials_share_one_study(self):
        self.start()
        self.plan()
        folder = Path("studies/STUDY-001")
        self.complete("STUDY-001", 16, second=0)
        self.run_cli(
            "finish",
            "STUDY-001",
            "--result",
            "EXP-002",
            "--decision",
            "supported",
            "--finding",
            "Smaller error",
            "--next",
            "Verify",
        )
        outcome = json.loads(self.run_cli("show", "STUDY-001"))["outcome"]
        self.assertEqual(outcome["result"], "EXP-002")
        self.assertEqual(outcome["score"], 0)
        self.assertEqual(len(list(self.root.rglob("STATE.json"))), 1)
        records = list(folder.glob(".dskit/studies/*/experiments/EXP-*.md"))
        self.assertEqual(len(records), 2)
        for number in [1, 2]:
            run = folder / f"experiments/EXP-{number:03}"
            self.assertTrue((run / "run.py").exists())
            self.assertFalse((run / ".dskit").exists())
        self.assertEqual(
            list(json.loads(self.run_cli("status", "--json"))["studies"]), ["STUDY-001"]
        )

    def test_invalid_result_and_closed_study(self):
        self.start()
        self.plan()
        self.complete("STUDY-001", 1)
        msg = self.run_cli(
            "finish",
            "STUDY-001",
            "--result",
            "EXP-099",
            "--decision",
            "supported",
            "--finding",
            "test",
            "--next",
            "verify",
            error=True,
        )
        self.assertIn("not a completed", msg)
        self.finish("STUDY-001")
        self.run_cli("experiment", "STUDY-001", "Later", error=True)

    def test_evidence_and_feasibility(self):
        self.start()
        ref = self.run_cli(
            "reference",
            "Dictionary",
            "--kind",
            "documentation",
            "--source",
            "docs/data.md",
            "--locator",
            "Table 4",
            "--note",
            "Units are minutes",
            "--tag",
            "Delivery",
            "--tag",
            "units",
        )
        self.assertTrue(Path("references/REF-001.json").is_file())
        self.run_cli("tag", "PAPER-001", "delivery")
        hits = json.loads(
            self.run_cli("refs", "--tag", "#DELIVERY", "--tag", "units", "--json")
        )
        self.assertEqual(list(hits), [ref])
        idea = self.run_cli(
            "idea",
            "Compare medians",
            "--from",
            ref,
            "--from",
            "PAPER-001",
            "--why",
            "Same units",
            "--feasibility",
            "Need matched days",
            "--tag",
            "delivery",
        )
        detail = json.loads(self.run_cli("show", idea))
        self.assertEqual(detail["linked"][ref]["locator"], "Table 4")
        self.assertEqual(detail["tags"], ["delivery"])
        self.assertEqual(json.loads(self.run_cli("show", ref))["used_by"], [idea])
        self.run_cli("study", idea, "--kind", "eda", "--preprocessing", "none")
        plan = json.loads(self.run_cli("show", "STUDY-001"))["plan"]
        self.assertEqual(
            plan["reasoning"],
            {
                "sources": [ref, "PAPER-001"],
                "why": "Same units",
                "feasibility": "Need matched days",
            },
        )

    def test_legacy_papers_keep_links_and_numbers(self):
        self.start()
        legacy = Path(".researchkit/notes/PAPER-001.json")
        Path("references/PAPER-001.json").rename(legacy)
        data = json.loads(legacy.read_text())
        del data["tags"]
        legacy.write_text(json.dumps(data))
        self.run_cli("tag", "PAPER-001", "Cost", "cost")
        self.assertEqual(
            json.loads(self.run_cli("refs", "--tag", "COST", "--json"))["PAPER-001"][
                "used_by"
            ],
            ["IDEA-001"],
        )
        self.assertEqual(
            self.run_cli(
                "reference",
                "--kind",
                "paper",
                "Second",
                "--source",
                "second.md",
                "--note",
                "fixture",
            ),
            "PAPER-002",
        )
        self.assertTrue(legacy.exists())

    def test_study_scoped_metrics(self):
        self.run_cli("init", "Delivery times")
        self.run_cli("idea", "Estimate center")
        self.plan()
        self.complete("STUDY-001", 2)
        self.finish("STUDY-001")
        self.plan("--direction", "max")
        self.complete("STUDY-002", 1)
        self.finish("STUDY-002")
        self.assertIn(
            "direction", self.run_cli("compare", "STUDY-001", "STUDY-002", error=True)
        )
        study = ["study", "IDEA-001", "--kind", "eda", "--preprocessing", "none"]
        self.assertIn("together", self.run_cli(*study, "--metric", "mae", error=True))
        self.run_cli(*study, "--metric", "mae", "--direction", "min")
        self.run_cli(*study)
        state = json.loads(self.run_cli("status", "--json"))
        self.assertNotIn("metric", state["project"])
        self.assertIsNone(state["project"]["protocol"])
        self.assertEqual(state["studies"]["STUDY-003"]["metric"], "mae")
        self.assertIsNone(state["studies"]["STUDY-004"]["metric"])
        self.assertIn(
            "protocol",
            self.run_cli(
                *study,
                "--metric",
                "error",
                "--direction",
                "min",
                "--protocol",
                "different",
                "--baseline",
                "STUDY-001",
                error=True,
            ),
        )
