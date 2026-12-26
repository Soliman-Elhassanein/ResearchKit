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
        result = subprocess.run(
            command, cwd=folder, text=True, capture_output=True, check=False
        )
    except FileNotFoundError as exc:
        raise ValueError(
            "Install dskit 1.0.0rc2 or newer, or set RKIT_DSKIT to its executable."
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


def create(folder, title, kind, metric, direction):
    call(folder, "init")
    options = ["--metric", metric, "--direction", direction] if metric else []
    call(folder, "new", title, "--kind", kind, *options)
    status = call(folder, "status", structured=True)
    if "direction" not in status:
        raise ValueError("Upgrade dskit to 1.0.0rc2 or newer")
    return status["active_study"]


def inspect(folder, spec):
    status = call(folder, "status", structured=True)
    if (
        Path(status["project_root"]).resolve() != folder.resolve()
        or status["kind"] != spec["kind"]
        or status["active_study"] != spec["study"]
        or any(status.get(key) != spec.get(key) for key in ("metric", "direction"))
    ):
        raise ValueError(
            "The active dskit study or scoring plan differs from the research plan."
        )


def experiment(folder, spec, title):
    inspect(folder, spec)
    return call(folder, "experiment", title, structured=True)["directory"]


def verify(folder, spec, trial):
    inspect(folder, spec)
    if call(folder, "validate", "--final", structured=True).get("valid") is not True:
        raise ValueError("DataScienceKit validation failed")
    if not trial:
        if spec.get("metric"):
            raise ValueError("Select the study result with --result EXP-NNN")
        return {}
    result = call(folder, "result", trial, structured=True)
    if result["id"] != trial or result["status"] != "completed":
        raise ValueError("DataScienceKit did not confirm the requested trial")
    return {
        key: result[key]
        for key in ("metric", "direction", "score", "files", "dataset", "split")
    }
