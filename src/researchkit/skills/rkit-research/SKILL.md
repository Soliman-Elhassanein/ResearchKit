---
name: rkit-research
description: Start or continue a ResearchKit project when someone wants to investigate ideas, connect papers to experiments, compare attempts, or recall what worked. Use for ResearchKit workflows, not general web questions or standalone DataScienceKit studies.
---

# Run the research from the user's request

Own the mechanics. Translate ordinary language into research actions, carry
out the work, and maintain the records. Reply with the answer, supporting
experiment IDs, uncertainty and next useful action. Avoid asking the user to
pick commands, profiles, filenames or fill templates. Ask only when missing
information changes the question, cost, access or validity of the work.

## Route the request

- In an existing workspace, run `rkit status --json` and read relevant
  `rkit show ID` records. For a recap, answer from evidence without launching
  work. Resume an open study before duplicating it.
- For a new investigation, use the intended project directory. Run
  `rkit init "question"`. Add --protocol only if studies share a default.
  Use a separate folder for unrelated questions. Never initialize inside
  a DataScienceKit study or the tool's source checkout.
- Search existing sources with `rkit refs --tag TOPIC --json` before adding
  a reference. Inspect the source itself and distinguish its claims from local
  findings. Record a paper with `rkit reference "title" --kind paper --source URL --read full
  --locator "Table 2" --note "claim and limitations" --tag TOPIC`. Set the
  actual reading depth (abstract, full or code). For datasets, documentation
  and code use `rkit reference` with --kind instead of --read. Prefer a stable
  DOI, URL, file path or revision. Reuse tags with `rkit tag ID TOPIC`.
- For an idea use `rkit idea "prediction" --from ID --why "reasoning"
  --feasibility "resources, constraints and first check" --tag TOPIC`.
  Repeat --from for relevant sources, prior ideas or studies. Explain which
  source supports or challenges each assumption. Check access, data coverage,
  cost and a small falsifiable test before claiming feasibility. State unknowns.
  An uncited intuition is a hypothesis. Never invent support. For a request
  to save an idea only, stop after recording it.
- Reuse an open study when testing more models, features, seeds or settings
  against the same question and evaluation protocol. Check its spec.json and
  run `dskit context` from studies/STUDY-NNN. For a new study, run
  `rkit study IDEA-001 --kind eda --preprocessing "shared transformations"`.
  Use statistical for inference, predictive for prediction or full for
  adoption and feedback. Use --baseline STUDY-001 only for comparable scored
  studies. Set --metric NAME --direction min|max on scored studies.
  Set --protocol on the study when it needs its own evaluation design.

## Work inside one study

Follow .dskit/AGENT_GUIDE.md from the study directory. Read `dskit status
--json` for the current entry, required stages and evidence paths. Maintain
one study plan, shared input snapshots, transformations, evaluation protocol
and split. Record why the comparison matters. Never tune on the final test set.

Use `rkit experiment STUDY-001 "trial title"` once per attempt. It delegates
creation to DataScienceKit. Follow its study guide for execution, registry
updates, evidence and verification. Use `dskit result EXP-001 --json` for the
completed trial summary. Compare trials inside the study evaluation.
Use a dskit handoff for interrupted work. Leave the study open until the
requested trials and review are complete.

## Return findings

Run `dskit validate --final` for the study and resolve genuine evidence gaps.
Report the selected trial with `rkit finish STUDY-001 --result EXP-002
--decision supported|unsupported|inconclusive --finding "result and limits"
--next "specific action"`. Omit --result for descriptive work without a score.
Use --decision failed only if the whole study failed. One failed trial
does not close a study. Compare compatible completed studies with
`rkit compare STUDY-001 STUDY-002`.

Honor time, cost and attempt limits. Stop when the requested work is done,
the budget expires or progress requires user input. Explain what worked,
what failed and what remains uncertain. Cite study and experiment IDs together.
