# ResearchKit

ResearchKit helps an AI agent remember which papers it read, which ideas
it tested and what it learned. Ask a question in ordinary language and
continue the investigation in a later session.

**One research project can contain several studies. Each study can contain
many experiments.** [DataScienceKit](https://github.com/Soliman-Elhassanein/DataScienceKit)
manages the scientific work inside each study.

## Try it

In a new working directory, ask an agent with shell access:

> Read `rkit guide`. Use ResearchKit to compare the mean and median of delivery
> times 8, 9, 10, 11 and 92 minutes. Keep all five observations. Measure absolute
> error against a 10-minute reference. Run both experiments and save the evidence.

A later session can ask:

> What worked? Show me the evidence and explain what we'd need to check
> before using this for real deliveries.

The agent maintains the records and executes the code. For longer investigations,
set an attempt or time budget in the prompt. The agent manages that budget
during its session. ResearchKit does not run unattended jobs.

## Installation

Requires Git and Python 3.10 or newer. With [uv](https://docs.astral.sh/uv/):

```sh
uv tool install git+https://github.com/Soliman-Elhassanein/DataScienceKit.git
uv tool install git+https://github.com/Soliman-Elhassanein/ResearchKit.git
```

Use DataScienceKit 1.0.0rc2 or compatible. Set RKIT_DSKIT to its executable
if it is outside PATH. New projects receive the [agent skill](src/researchkit/skills/rkit-research/SKILL.md)
and an AGENTS.md if absent. Existing instructions are preserved.
Agents without skill discovery can read `rkit guide`.

## Trace an idea to its evidence

Ask the agent, “Which references support this idea, what might invalidate it,
and can we test it with the data we have?” New references live in the visible
`references/` directory of each research workspace. Each JSON record points
to a source. It does not download the source itself.

For example, suppose a local data dictionary documents a closure flag.

```sh
rkit reference "Shop data dictionary" --kind documentation --source docs/shop.md --locator "Calendar fields" --tag sales --tag coverage --note "The open flag describes March only."
rkit idea "Closures explain the decline" --from REF-001 --tag sales --why "REF-001 lets us distinguish closures from zero sales on open days." --feasibility "March has opening flags. Confirm February coverage before comparing matched days."
rkit refs --tag sales --tag coverage
rkit show IDEA-001
rkit show REF-001
```

Use `rkit reference --kind paper` for academic sources with `--read abstract|full|code`.
Repeat `--from` for multiple sources. Use `rkit tag PAPER-001 sales coverage`
to tag existing records. Tag filters match all requested tags, ignoring case.
Showing an idea expands its sources. Showing a reference lists the ideas
using it. A study snapshots the rationale, feasibility assessment and source IDs
when created. These are recorded judgments, not automated proof of feasibility.

Existing papers under `.researchkit/notes/` remain searchable in place. Use
`rkit guide` for updated agent instructions in older workspaces.

## How the tools work together

ResearchKit links papers, ideas, study plans and conclusions. DataScienceKit
owns the shared methodology, trial registry, evidence checks and handoff.
Both use the research workspace's Git repository.

```text
.researchkit/
  project.json
  notes/                  Hypotheses, rationale and feasibility
  outcomes/               Findings and next actions per study
references/               Source records, tags and precise citations
studies/
  STUDY-001/
    spec.json             Research idea and comparison protocol
    .dskit/               One shared study, including trial records
    experiments/
      EXP-001/            run.py, config.json, results.json
      EXP-002/            run.py, config.json, results.json
  STUDY-002/
    ...
```

Change a model, parameter or feature within the same study. Start a new
study for a distinct hypothesis requiring its own evaluation. Set --protocol on a study to override the optional project default.
Each scored study has its own metric and direction.

### Commands the agent uses

```sh
rkit init "Estimate typical delivery time"
rkit idea "The median is closer to the reference than the mean"
rkit study IDEA-001 --kind eda --preprocessing "Keep all observations in minutes" --protocol "Five fixed observations, reference 10 minutes" --metric absolute_error --direction min
rkit experiment STUDY-001 "Arithmetic mean"
rkit experiment STUDY-001 "Median"
```

DataScienceKit allocates each trial and creates run.py and config.json. The agent implements the analysis, runs it from the
trial directory and completes DataScienceKit's records. One evaluation covers
both attempts. Only after checking the evidence does the agent close the study.

```sh
rkit finish STUDY-001 --result EXP-002 --decision supported --finding "Absolute error 0 vs 16 minutes on this synthetic sample" --next "Check representative deliveries"
rkit status
```

Experiment IDs are local to a study. Use `rkit show STUDY-001` to inspect
its plan and outcome. Use `rkit compare STUDY-001 STUDY-002` for compatible
scored studies. Compare individual trials inside DataScienceKit's evaluation.

## Evidence and limits

Scored findings require a completed trial, a finite score and the planned
metric. The selected results.json also records actual preprocessing, dataset
fingerprint, split and environment. ResearchKit calls DataScienceKit's CLI
for final validation and requests the completed trial summary with
`dskit result EXP-001 --json`. A study
without a metric can close without selecting a trial. Failed studies keep
their findings without a score.

Comparison rechecks validation and the trial fingerprints returned by
DataScienceKit. Metric, direction, protocol, dataset and split must match. A delta is candidate minus
baseline. Review comparability and preserve input snapshots, shared code
and environment locks. Hashes cannot recover missing inputs or guarantee
numerical reproduction. Keep private data out of commits.

## Upgrading to 0.4

Upgrade DataScienceKit first. Use `rkit reference --kind paper` for papers.
Previous notes and findings stay readable. New scoring settings belong on
`rkit study`. Older scored studies lack a DataScienceKit scoring contract.
Keep those results as history and rerun in a new scored study for comparisons.
Review any custom instructions before refreshing local skills from `rkit guide`.

## Contributing

Install an editable checkout with `uv tool install --editable .`.
With dskit on PATH, run `PYTHONPATH=src python -m unittest discover -s tests -v`.
Tests use temporary Git workspaces and the real CLI. Include a reproducible
case for changes to study or experiment handling.

[MIT license](LICENSE)
