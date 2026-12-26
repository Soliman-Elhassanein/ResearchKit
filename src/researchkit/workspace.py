"""One research question per Git workspace. Each recorded decision gets a new file."""

import hashlib
import json
import math
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import dskit


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as file:
        file.write(content)


def read(path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def initialize(root, objective, metric, direction, protocol):
    if bool(metric) != bool(direction):
        raise ValueError("Specify both metric and direction or omit both")
    if any(
        (p / ".researchkit/project.json").exists()
        or (p / ".dskit/config.json").exists()
        for p in root.parents
    ):
        raise ValueError("Choose a directory outside existing projects")
    meta = root / ".researchkit"
    skill = root / ".agents/skills/rkit-research/SKILL.md"
    if meta.exists() or skill.exists() or (root / ".dskit").exists():
        raise ValueError("Use a fresh research root outside individual studies")
    if subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=root, capture_output=True
    ).returncode:
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=root, check=True)
    skill.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "skills/rkit-research/SKILL.md", skill)
    agents = root / "AGENTS.md"
    if not agents.exists():
        agents.write_text(
            "# Research workspace\n\nFor research requests follow .agents/skills/rkit-research/SKILL.md. Handle all commands and records for the user. Inside experiments follow each .dskit/AGENT_GUIDE.md.\n",
            encoding="utf-8",
        )
    write(
        meta / "project.json",
        dict(
            schema=1,
            objective=objective,
            metric=metric,
            direction=direction,
            protocol=protocol,
            created=now(),
        ),
    )
    ignore = root / ".gitignore"
    rules = ["/data/", "/experiments/*/outputs/", "/.venv/", "__pycache__/"]
    existing = ignore.read_text().splitlines() if ignore.exists() else []
    with ignore.open("a") as file:
        file.write("\n" + "\n".join(r for r in rules if r not in existing) + "\n")


def locate():
    current = Path.cwd()
    for root in (current, *current.parents):
        if (root / ".researchkit/project.json").is_file():
            return root
    raise ValueError("Run rkit init in a research workspace first")


def next_id(prefix, known):
    return f"{prefix}-{1 + max((int(i.split('-')[1]) for i in known if i.startswith(prefix + '-')), default=0):03d}"


def fingerprints(folder):
    files = ["spec.json", "run.py", "config.json", "results.json"]
    return {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in files
    }


class Lab:
    def __init__(self, root):
        self.root = root
        self.meta = root / ".researchkit"
        self.project = read(self.meta / "project.json")
        self.notes = {p.stem: read(p) for p in sorted(self.meta.glob("notes/*.json"))}
        self.plans = {
            p.parent.name: read(p)
            for p in sorted(root.glob("experiments/EXP-*/spec.json"))
        }
        self.outcomes = {
            p.stem: read(p) for p in sorted(self.meta.glob("outcomes/EXP-*.json"))
        }

    def note(self, prefix, **values):
        name = next_id(prefix, self.notes)
        write(
            self.meta / "notes" / f"{name}.json", dict(id=name, created=now(), **values)
        )
        return name

    def experiment(self, idea, kind, preprocessing, baseline):
        if idea not in self.notes or not idea.startswith("IDEA-"):
            raise ValueError("Choose a recorded IDEA ID")
        if baseline:
            self.checked_score(baseline)
        name = next_id("EXP", self.plans)
        parent = self.root / "experiments"
        parent.mkdir(exist_ok=True)
        destination = parent / name
        if destination.exists():
            raise ValueError(f"Existing directory {destination} must be reviewed first")
        hypothesis = self.notes[idea]["hypothesis"]
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            folder = Path(temp) / name
            folder.mkdir()
            study = dskit.create(folder, hypothesis, kind)
            write(
                folder / "spec.json",
                dict(
                    id=name,
                    created=now(),
                    idea=idea,
                    hypothesis=hypothesis,
                    kind=kind,
                    study=study,
                    baseline=baseline,
                    preprocessing=preprocessing,
                    project=self.project,
                ),
            )
            write(folder / "config.json", {"seed": 42})
            shutil.copyfile(Path(__file__).with_name("starter.py"), folder / "run.py")
            folder.rename(destination)
        return name

    def finish(self, name, decision, finding, next_action):
        if name not in self.plans or name in self.outcomes:
            raise ValueError("Choose an open experiment")
        folder = self.root / "experiments" / name
        spec = self.plans[name]
        outcome = dict(
            id=name, decision=decision, finding=finding, next=next_action, created=now()
        )
        if decision != "failed":
            if self.project != spec["project"]:
                raise ValueError("Research protocol changed since planning")
            dskit.verify(folder, spec)
            results = read(folder / "results.json")
            score = results.get("score")
            if self.project["metric"] and (
                type(score) not in (int, float)
                or not math.isfinite(score)
                or results["metric"] != self.project["metric"]
            ):
                raise ValueError("Expected a finite score for the planned metric")
            for key in ("preprocessing", "dataset", "split", "environment"):
                if not isinstance(results.get(key), str) or not results[key].strip():
                    raise ValueError(f"Missing result detail: {key}")
            outcome.update(
                score=score if self.project["metric"] else None,
                files=fingerprints(folder),
                dataset=results["dataset"],
                split=results["split"],
            )
            if spec["baseline"]:
                outcome["delta"] = score - self.checked_score(spec["baseline"], results)
        write(self.meta / "outcomes" / f"{name}.json", outcome)
        return name

    def checked_score(self, name, against=None):
        record = self.outcomes.get(name)
        if not record or record.get("score") is None:
            raise ValueError(f"{name} lacks a validated result")
        folder = self.root / "experiments" / name
        if (
            self.plans[name]["project"] != self.project
            or fingerprints(folder) != record["files"]
        ):
            raise ValueError(f"{name} files or protocol changed since recording")
        dskit.verify(folder, self.plans[name])
        if against and any(record[key] != against[key] for key in ("dataset", "split")):
            raise ValueError("Different dataset or split. Scores cannot be compared.")
        return record["score"]
