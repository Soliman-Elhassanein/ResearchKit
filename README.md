# ResearchKit

Ask an agent a research question in plain language. It keeps track of sources,
ideas, unsuccessful attempts, findings and the next decision across sessions.
Each investigation has a workspace. Each experiment inside it uses its own
[DataScienceKit](https://github.com/Soliman-Elhassanein/DataScienceKit) study.

## Try it with an agent

Open a new working folder with the ResearchKit skill available. Try asking:

> Use ResearchKit to compare the mean and median for delivery times of 8, 9,
> 10, 11 and 92 minutes. Use absolute error against a 10-minute reference.
> Keep all five observations. Run both experiments and save what you learned.

In a fresh session in that folder, ask:

> What did we try? Why did the winner do better? What would we need to
> verify before using it for real deliveries?

Or, when investigating a paper:

> Read this paper, record the claim and limitations, then propose a test
> that would distinguish it from our current explanation. Don't run it yet.

The agent chooses the commands, implements the experiment, captures actual
preprocessing, runs the analysis, validates evidence and explains the answer.
For an extended investigation give it a time or attempt budget. The session
agent manages the loop. ResearchKit does not start a background process.

## Install

Requires Python 3.10+ and Git. From this source checkout run
`uv tool install --editable .`. Make `dskit` 1.0.0rc1 or compatible available
on PATH for experiments, or set RKIT_DSKIT to its executable. For a sibling
checkout use `uv tool install --editable ../DataScienceKit`.

The [research skill](src/researchkit/skills/rkit-research/SKILL.md) can be
linked into your agent's skills directory for discovery before the first
project. For other agents, ask them to read `rkit guide` and follow it.
New workspaces receive the skill and an AGENTS.md if one does not exist.
Existing AGENTS.md files are preserved. Restart the agent if it caches skills.

## What gets saved

| Location | Owner and purpose |
| --- | --- |
| .researchkit/project.json | ResearchKit question, protocol and optional metric |
| .researchkit/notes/ | Papers and ideas linked by ID |
| .researchkit/outcomes/ | One decision, finding and next action per closed experiment |
| experiments/EXP-001/spec.json | Hypothesis, source idea, baseline and planned preprocessing |
| experiments/EXP-001/run.py | Agent-written executable analysis |
| experiments/EXP-001/config.json | Experiment settings and seeds |
| experiments/EXP-001/results.json | Actual preprocessing, data, split, environment and result |
| experiments/EXP-001/.dskit/ | DataScienceKit evidence, methodology, trials and handoff |

ResearchKit calls the public DataScienceKit CLI. Both share the research
workspace's Git repository. A trial ID inside a study is local to that
study. Use the outer EXP ID for cross-study links. Keep private data out
of Git and review generated files before committing.

## Evidence and limits

Use `rkit status` for an overview and `rkit show EXP-001` for the plan and
recorded outcome. Commands also work inside an experiment. `rkit --help`
lists the agent's operations.

A scored result requires the planned metric and a finite numeric score.
Every completed result requires nonempty preprocessing, dataset, split and
environment strings. The agent records input fingerprints and split identities.
ResearchKit checks the active study and requires `dskit validate --final`.
A failed attempt can be recorded without a score or successful validation.

Before comparing, ResearchKit rechecks validation and hashes of spec.json,
run.py, config.json and results.json. It rejects different declared dataset
or split identities. The delta is candidate minus baseline. Agents must check
the scientific meaning of the comparison, dependencies and external inputs.
Hashes detect changes. They cannot recover missing data or guarantee exact
numerical reproduction. Preserve immutable snapshots and lockfiles.

## Development

Run `PYTHONPATH=src python -m unittest discover -s tests -v` with dskit on
PATH. Tests use temporary Git folders and the installed CLI. Build with
`uv build --wheel`.
