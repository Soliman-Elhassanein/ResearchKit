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
            "--metric",
            "error",
            "--direction",
            "min",
            "--protocol",
            "Identical 3 rows",
        )
        self.run_cli(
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
            "experiment", "IDEA-001", "--kind", "eda", "--preprocessing", "none", *extra
        )

    def finish(self, name, error=False, decision="inconclusive"):
        return self.run_cli(
            "finish",
            name,
            "--decision",
            decision,
            "--finding",
            "Only three rows",
            "--next",
            "Test larger sample",
            error=error,
        )

    def complete(self, name, score, split="all"):
        folder = self.root / "experiments" / name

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
        (folder / "run.py").write_text(
            'import json, pathlib\npathlib.Path("results.json").write_text(json.dumps(json.loads(pathlib.Path("config.json").read_text())))\n'
        )
        result = dict(
            dataset="fixture-1",
            split=split,
            metric="error",
            score=score,
            preprocessing="none",
            environment="Python stdlib",
        )
        (folder / "config.json").write_text(json.dumps(result))
        subprocess.run([sys.executable, "run.py"], cwd=folder, check=True)
        ds("artifact", "results.json", "--kind", "result", "--source", "run.py")
        ds("step", "8", "--reason", "Review score")
        fill(
            Path(json.loads(ds("status", "--json"))["current_step"]["path"]),
            "ART-001",
            "Tiny sample",
        )
        checks = study / "work/checks.md"
        checks.write_text(checks.read_text().replace("Pending", "Passed"))
        fill(checks, "Step 1", "ART-001", "Step 8")
        plan = study / "work/plan.md"
        plan.write_text(plan.read_text().replace("| Ready |", "| Done |"))
        fill(plan, "Estimate center", "ART-001")
        ds("handoff", "--summary", "Three rows", "--next", "Gather data")
        return folder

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
                    "experiment",
                    "IDEA-001",
                    "--kind",
                    "eda",
                    "--preprocessing",
                    "none",
                    error=True,
                ),
            )
        self.assertFalse(any(Path("experiments").iterdir()))
        self.plan()
        self.assertIn("validate", self.finish("EXP-001", error=True))
        self.finish("EXP-001", decision="failed")
        self.assertIn("open experiment", self.finish("EXP-001", error=True))
        os.chdir("experiments/EXP-001")
        self.assertIn("failed", self.run_cli("status"))
        self.assertIn("attempted", self.run_cli("status"))
        self.assertEqual(
            ["PAPER-001"], json.loads(self.run_cli("show", "IDEA-001"))["sources"]
        )

    def test_compare_and_detect_changes(self):
        self.start()
        self.plan()
        folder = self.complete("EXP-001", 2)
        self.finish("EXP-001")
        self.plan("--baseline", "EXP-001")
        self.complete("EXP-002", 1)
        self.finish("EXP-002")
        self.assertIn("delta -1", self.run_cli("compare", "EXP-001", "EXP-002"))
        self.plan()
        self.complete("EXP-003", 0, split="other")
        self.finish("EXP-003")
        self.assertIn(
            "split", self.run_cli("compare", "EXP-001", "EXP-003", error=True)
        )
        (folder / "run.py").write_text("changed")
        self.assertIn(
            "changed", self.run_cli("compare", "EXP-001", "EXP-002", error=True)
        )
