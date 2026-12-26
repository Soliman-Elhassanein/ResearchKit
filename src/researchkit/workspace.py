"""One research question per Git workspace. Each recorded decision gets a new file."""

import hashlib
import json
import math
import re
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
    (root / "references").mkdir(exist_ok=True)
    skill.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).parent / "skills/rkit-research/SKILL.md", skill)
    agents = root / "AGENTS.md"
    if not agents.exists():
        agents.write_text(
            "# Research workspace\n\nFor research requests follow .agents/skills/rkit-research/SKILL.md. Handle all commands and records for the user. Inside studies follow each .dskit/AGENT_GUIDE.md.\n",
            encoding="utf-8",
        )
    write(
        meta / "project.json",
        dict(
            schema=2,
            objective=objective,
            metric=metric,
            direction=direction,
            protocol=protocol,
            created=now(),
        ),
    )
    ignore = root / ".gitignore"
    rules = ["/data/", "/studies/*/experiments/*/outputs/", "/.venv/", "__pycache__/"]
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


def fingerprints(folder, trial=None):
    prefix = f"experiments/{trial}/" if trial else ""
    files = [
        "spec.json",
        *(prefix + n for n in ("run.py", "config.json", "results.json")),
    ]
    return {
        name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in files
    }


class Lab:
    def __init__(self, root):
        self.root = root
        self.meta = root / ".researchkit"
        self.project = read(self.meta / "project.json")
        # Earlier releases stored papers beside ideas. Resolve both without migrating files.
        self.paths = {p.stem: p for p in sorted(self.meta.glob("notes/*.json"))}
        for path in sorted((root / "references").glob("*.json")):
            if not re.fullmatch(r"(REF|PAPER)-[0-9]+", path.stem):
                continue
            if path.stem in self.paths:
                raise ValueError(f"Duplicate reference ID {path.stem}")
            self.paths[path.stem] = path
        self.notes = {name: read(path) for name, path in self.paths.items()}
        self.plans = {
            p.parent.name: read(p)
            for p in sorted(root.glob("experiments/EXP-*/spec.json"))
        }
        self.plans.update(
            {
                p.parent.name: read(p)
                for p in sorted(root.glob("studies/STUDY-*/spec.json"))
            }
        )
        self.outcomes = {
            p.stem: read(p) for p in sorted(self.meta.glob("outcomes/*.json"))
        }

    def note(self, prefix, **values):
        name = next_id(prefix, self.notes)
        folder = self.meta / "notes" if prefix == "IDEA" else self.root / "references"
        write(folder / f"{name}.json", dict(id=name, created=now(), **values))
        return name

    def tag(self, name, tags):
        if name not in self.notes:
            raise ValueError(f"Unknown reference or idea {name}")
        path = self.paths[name]
        note = self.notes[name]
        note["tags"] = sorted(set(note.get("tags", [])) | set(tags))
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            replacement = Path(tmp) / path.name
            write(replacement, note)
            replacement.replace(path)
        return note

    def describe(self, name):
        if name not in self.notes:
            return {"plan": self.plans[name], "outcome": self.outcomes.get(name)}
        note = self.notes[name]
        linked = {
            key: self.notes.get(key)
            or self.outcomes.get(key)
            or self.plans.get(key)
            or {"missing": True}
            for key in note.get("sources", [])
        }
        used_by = [
            key for key, item in self.notes.items() if name in item.get("sources", [])
        ]
        used_by.extend(key for key, item in self.plans.items() if item["idea"] == name)
        return dict(
            note,
            path=str(self.paths[name].relative_to(self.root)),
            linked=linked,
            used_by=used_by,
        )

    def directory(self, name):
        if name not in self.plans:
            raise ValueError(f"Unknown study {name}")
        # Version 0.1 used a separate study for every top-level EXP.
        return (
            self.root
            / ("studies" if name.startswith("STUDY-") else "experiments")
            / name
        )

    def study(self, idea, kind, preprocessing, baseline):
        if idea not in self.notes or not idea.startswith("IDEA-"):
            raise ValueError("Choose a recorded IDEA ID")
        if baseline:
            self.checked_score(baseline)
        name = next_id("STUDY", self.plans)
        parent = self.root / "studies"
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
                    reasoning={
                        key: self.notes[idea].get(key)
                        for key in ("sources", "why", "feasibility")
                    },
                    kind=kind,
                    study=study,
                    baseline=baseline,
                    preprocessing=preprocessing,
                    project=self.project,
                ),
            )
            folder.rename(destination)
        return name

    def experiment(self, name, title):
        folder = self.directory(name)
        if name in self.outcomes or not name.startswith("STUDY-"):
            raise ValueError("Choose an open STUDY ID")
        spec = self.plans[name]
        dskit.inspect(folder, spec["kind"], spec["study"])
        dskit.call(folder, "experiment", title)
        status = dskit.inspect(folder, spec["kind"], spec["study"])
        trial = status["continuity"]["latest_experiment"]
        dest = folder / "experiments" / trial
        dest.mkdir(parents=True)
        write(dest / "config.json", {"seed": 42, "title": title})
        shutil.copyfile(Path(__file__).with_name("starter.py"), dest / "run.py")
        return dest

    def finish(self, name, decision, finding, next_action, trial=None):
        if name not in self.plans or name in self.outcomes:
            raise ValueError("Choose an open study")
        folder = self.directory(name)
        spec = self.plans[name]
        outcome = dict(
            id=name, decision=decision, finding=finding, next=next_action, created=now()
        )
        if decision != "failed":
            if self.project != spec["project"]:
                raise ValueError("Research protocol changed since planning")
            dskit.verify(folder, spec, trial)
            run = folder
            if name.startswith("STUDY-"):
                if not trial and not self.project["metric"]:
                    write(self.meta / "outcomes" / f"{name}.json", outcome)
                    return name
                if not trial or not trial.startswith("EXP-") or not trial[4:].isdigit():
                    raise ValueError("Select the study result with --result EXP-NNN")
                run = folder / "experiments" / trial
                outcome["result"] = trial
            elif trial:
                raise ValueError("Legacy experiments have their own result")
            results = read(run / "results.json")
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
                files=fingerprints(folder, trial),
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
        folder = self.directory(name)
        if (
            self.plans[name]["project"] != self.project
            or fingerprints(folder, record.get("result")) != record["files"]
        ):
            raise ValueError(f"{name} files or protocol changed since recording")
        dskit.verify(folder, self.plans[name], record.get("result"))
        if against and any(record[key] != against[key] for key in ("dataset", "split")):
            raise ValueError("Different dataset or split. Scores cannot be compared.")
        return record["score"]
