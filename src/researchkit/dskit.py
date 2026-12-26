"""The only integration boundary. Never import DataScienceKit or edit its state."""

import json
import os
import subprocess
from pathlib import Path


def call(folder: Path, *args: str, structured=False):
    command = [os.environ.get("RKIT_DSKIT", "dskit"), *args]
    if structured:
        command.append("--json")
    try:
        result = subprocess.run(command, cwd=folder, text=True, capture_output=True)
    except FileNotFoundError as exc:
        raise ValueError(
            "Install dskit 1.0.0rc1 or newer, or set RKIT_DSKIT to its executable."
        ) from exc
    if result.returncode:
        raise ValueError(
            f"dskit {' '.join(args)} failed: {result.stderr.strip() or result.stdout.strip()}"
        )
    if structured:
        data = json.loads(result.stdout)
        if not isinstance(data, dict):
            raise ValueError("Unexpected dskit JSON response")
        return data


def create(folder, title, kind):
    call(folder, "init")
    call(folder, "new", title, "--kind", kind)
    return inspect(folder, kind)["active_study"]


def inspect(folder, kind, study=None):
    status = call(folder, "status", structured=True)
    if (
        Path(status["project_root"]).resolve() != folder.resolve()
        or status["kind"] != kind
        or not status["active_study"]
        or (study and status["active_study"] != study)
    ):
        raise ValueError(
            "The active dskit project, study or kind differs from the experiment plan."
        )
    return status


def verify(folder, spec, trial=None):
    status = inspect(folder, spec["kind"], spec["study"])
    if call(folder, "validate", "--final", structured=True).get("valid") is not True:
        raise ValueError("DataScienceKit validation failed")
    if trial:
        # The CLI reports counts, not individual trial states. Read its public registry.
        registry = Path(status["continuity"]["experiment_registry"])
        for line in registry.read_text(encoding="utf-8").splitlines():
            cells = [part.strip() for part in line.strip("|").split("|")]
            if len(cells) > 1 and cells[0] == trial and cells[1].lower() == "completed":
                return
        raise ValueError(f"{trial} is not a completed DataScienceKit experiment")
