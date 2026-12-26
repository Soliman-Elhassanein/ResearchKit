import argparse
import json
import subprocess
import sys
from pathlib import Path

from .workspace import Lab, initialize, locate


def text(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Provide a nonempty value")
    return value.strip()


def parser():
    p = argparse.ArgumentParser(
        prog="rkit", description="Coordinate research across DataScienceKit studies."
    )
    p.add_argument("--version", action="version", version="rkit 0.2.0")
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "guide",
        help="Print the agent instructions for a natural-language research request",
    )
    init = commands.add_parser(
        "init", help="Define a research question and comparison protocol"
    )
    init.add_argument("objective", type=text)
    init.add_argument("--metric", type=text)
    init.add_argument("--direction", choices=["min", "max"])
    init.add_argument("--protocol", required=True, type=text)
    paper = commands.add_parser("paper", help="Record a source and its relevance")
    paper.add_argument("title", type=text)
    paper.add_argument("--source", required=True, type=text)
    paper.add_argument("--note", required=True, type=text)
    paper.add_argument(
        "--read", choices=["abstract", "full", "code"], default="abstract"
    )
    idea = commands.add_parser("idea", help="Propose a testable hypothesis")
    idea.add_argument("hypothesis", type=text)
    idea.add_argument(
        "--from",
        action="append",
        dest="sources",
        default=[],
        help="Paper, idea or study ID, repeat as needed",
    )
    study = commands.add_parser(
        "study", help="Create an isolated dskit study from an idea"
    )
    study.add_argument("idea")
    study.add_argument(
        "--kind", choices=["eda", "statistical", "predictive", "full"], required=True
    )
    study.add_argument("--preprocessing", type=text, required=True)
    study.add_argument("--baseline")
    experiment = commands.add_parser(
        "experiment", help="Start another DataScienceKit trial within an open study"
    )
    experiment.add_argument("study")
    experiment.add_argument("title", type=text)
    finish = commands.add_parser(
        "finish",
        help="Record a finding after dskit validation, or preserve a failed attempt",
    )
    finish.add_argument("study")
    finish.add_argument(
        "--result", help="Study-local EXP ID supplying the reported score"
    )
    finish.add_argument(
        "--decision",
        choices=["supported", "unsupported", "inconclusive", "failed"],
        required=True,
    )
    finish.add_argument("--finding", required=True, type=text)
    finish.add_argument("--next", required=True, type=text)
    compare = commands.add_parser(
        "compare", help="Recheck a baseline and candidate before comparing scores"
    )
    compare.add_argument("baseline")
    compare.add_argument("candidate")
    status = commands.add_parser(
        "status", help="Resume the research question, ideas and outcomes"
    )
    status.add_argument("--json", action="store_true")
    show = commands.add_parser("show", help="Inspect any paper, idea or study by ID")
    show.add_argument("id")
    return p


def dispatch(args):
    if args.command == "guide":
        return (Path(__file__).parent / "skills/rkit-research/SKILL.md").read_text(
            encoding="utf-8"
        )
    if args.command == "init":
        initialize(
            Path.cwd(), args.objective, args.metric, args.direction, args.protocol
        )
        return "Research workspace ready. Add an idea with rkit idea."
    lab = Lab(locate())
    if args.command == "paper":
        return lab.note(
            "PAPER",
            title=args.title,
            source=args.source,
            note=args.note,
            read=args.read,
        )
    if args.command == "idea":
        for source in args.sources:
            if source not in lab.notes and source not in lab.plans:
                raise ValueError(f"Unknown source {source}")
        return lab.note("IDEA", hypothesis=args.hypothesis, sources=args.sources)
    if args.command == "experiment":
        return str(lab.experiment(args.study, args.title))
    if args.command == "study":
        name = lab.study(args.idea, args.kind, args.preprocessing, args.baseline)
        return f"{name} ready. Run dskit context in {lab.root / 'studies' / name}"
    if args.command == "finish":
        return lab.finish(
            args.study, args.decision, args.finding, args.next, args.result
        )
    if args.command == "compare":
        base = lab.checked_score(args.baseline)
        score = lab.checked_score(args.candidate, lab.outcomes[args.baseline])
        delta = score - base
        return f"{lab.project['metric']} ({lab.project['direction']}) {args.baseline} {base:g} → {args.candidate} {score:g} | delta {delta:+g}"
    if args.command == "show":
        if args.id in lab.notes:
            return lab.notes[args.id]
        return dict(plan=lab.plans[args.id], outcome=lab.outcomes.get(args.id))
    if args.json:
        return dict(
            project=lab.project,
            notes=lab.notes,
            studies=lab.plans,
            outcomes=lab.outcomes,
        )
    project = lab.project
    lines = [
        project["objective"],
        (
            f"{project['metric']} ({project['direction']}) · "
            if project["metric"]
            else ""
        )
        + project["protocol"],
    ]
    for name, note in lab.notes.items():
        if "title" in note:
            lines.append(f"{name}  {note['title']}")
        else:
            attempts = [
                name_id for name_id, plan in lab.plans.items() if plan["idea"] == name
            ]
            state = "untested"
            if attempts:
                state = (
                    "in progress"
                    if any(i not in lab.outcomes for i in attempts)
                    else "attempted"
                )
            lines.append(f"{name}  {state}  {note['hypothesis']}")
    for name, plan in lab.plans.items():
        result = lab.outcomes.get(name, {})
        fields = [name, plan["idea"], result.get("decision", "open")]
        if result.get("score") is not None:
            fields.append(str(result["score"]))
        fields.append(result.get("finding", ""))
        lines.append("  ".join(fields).rstrip())
    if lab.outcomes:
        latest = max(lab.outcomes.values(), key=lambda o: o["created"])
        lines.append(f"Next ({latest['id']}): {latest['next']}")
    return "\n".join(lines)


def main(argv=None):
    try:
        result = dispatch(parser().parse_args(argv))
        print(
            json.dumps(result, indent=2, ensure_ascii=False)
            if isinstance(result, dict)
            else result
        )
        return 0
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"rkit: {exc}", file=sys.stderr)
        return 1
