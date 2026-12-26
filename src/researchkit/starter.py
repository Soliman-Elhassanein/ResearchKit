"""Implement the analysis here. Run from this folder with a pinned Python environment."""

import json
from pathlib import Path


def evaluate(config):
    # Return score, preprocessing, dataset, split and environment.
    # Record actual transformations, input and split fingerprints, and lockfile revision.
    raise NotImplementedError("Implement the study described in spec.json")


if __name__ == "__main__":
    spec = json.loads(Path("../../spec.json").read_text())
    result = evaluate(json.loads(Path("config.json").read_text()))
    result["metric"] = spec["project"]["metric"]
    Path("results.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
