# Executable Pipeline

The orchestration described in [`orchestrator.md`](orchestrator.md) also exists in
executable form, as a Claude Code workflow: layer sequencing, gate enforcement, rework
regression, defect accounting and the release decision are JavaScript, not prose for a
model to interpret.

The workflow script lives in the Claude Code workspace at
`.claude/workflows/misra-pipeline.js`. That directory holds local workspace artifacts and
is excluded by `.gitignore`, so the script is not tracked in this repository — this
document is the tracked specification of what it does, and the CI gates in
`.github/workflows/ci.yml` cover the tracked documents and tools rather than the
workspace script.

The nine agent specifications in this repository remain the source of truth for _what_
each layer does. The workflow reads them at run time — each layer agent is told to read
its own `NN_*_agent.md`, adopt the system prompt in that file's `## System Prompt` block,
write artifacts per its `## Output Format`, and hand off per its `## Handoff Protocol`.
Editing an agent specification changes the pipeline's behaviour without touching the
workflow.

## Running the pipeline

```text
Run the misra-pipeline workflow for COMP-MOT-001.
```

Claude invokes the workflow with arguments; watch live progress with `/workflows`.

| Argument           | Required | Meaning                                                                                            |
| ------------------ | -------- | -------------------------------------------------------------------------------------------------- |
| `component`        | yes      | Component identifier, e.g. `COMP-MOT-001`. Also names the output directory.                        |
| `project`          | yes      | Project name, recorded in the pipeline report.                                                     |
| `requirements`     | one of   | Requirements text, passed inline to Layer 1.                                                       |
| `requirementsFile` | one of   | Path to a requirements file for Layer 1 to read instead.                                           |
| `safetyArtifacts`  | no       | `{ fmea, fta }` references, consumed by Layers 1 and 9.                                            |
| `date`             | no       | Report date. Workflow scripts cannot call `Date.now()`, so timestamps are omitted unless supplied. |
| `maxReworkCycles`  | no       | Rework budget before the pipeline holds. Default 3.                                                |

Artifacts land under `artifacts/<component>/`: one file per layer, MISRA deviation
requests from Layer 5, the Layer 8 review record, plus `00-pipeline-report.md` and
`00-certification-package.md`.

A run that is interrupted or whose script is edited can be resumed — the unchanged prefix
of layers returns from cache and only the edited layer onward re-runs.

## Division of responsibility

| Concern                                      | Owner                                                                 |
| -------------------------------------------- | --------------------------------------------------------------------- |
| What a layer inspects, produces, and misses  | The nine `NN_*_agent.md` specifications                               |
| Artifact shapes shared across layers         | `templates.md`                                                        |
| Layer order, gate criteria, gate enforcement | The workflow script                                                   |
| Root-cause attribution and regression        | The workflow script, from each agent's reported `root_cause_layer`    |
| Defect counting and Swiss-cheese metrics     | The workflow script, computed in code                                 |
| Release decision                             | The workflow script, from gate results and the Layer 9 recommendation |

Deliberately in code rather than in a prompt: a gate a model can talk its way past is not
a gate. Each agent reports a per-criterion `pass`/`fail` with evidence, and the script
decides.

## Gates

Each layer is given its gate criteria in the prompt and must return one assessment per
criterion, in order, with the evidence that supports it. The script blocks the gate when
any criterion fails, when a blocking issue of severity `blocker` or `critical` is
reported, or when the layer reports fewer assessments than it was given criteria — an
under-reported gate is treated as a failed gate, because skipping a criterion is how a
layer passes itself without doing the work.

| Gate        | Name                         | Criteria                                                                                                                                                                                                                                                                           |
| ----------- | ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 → 2       | Requirements Approved        | Requirements formalized into shall-statements with pre/post-conditions and invariants; no unresolved ambiguity in a safety-critical requirement; safety requirements derived for every functional requirement; traceability identifiers and parent-child relationships established |
| 2 → 3       | Architecture Approved        | Decomposition complete with every requirement allocated; interfaces defined with contracts; fault containment regions with defined propagation boundaries; MISRA architectural patterns applied                                                                                    |
| 3 → 4       | Tests Ready                  | Every requirement covered by a test; test sources created under `test/`; mocks defined for every external dependency; TDD red phase honoured                                                                                                                                       |
| 4 → 5       | Implementation Complete      | All Layer 3 tests pass with the tests unmodified; compiles clean; MISRA self-check recorded; no test weakened or disabled to achieve a pass                                                                                                                                        |
| 5 → 6       | Static Analysis Pass         | No mandatory violations; no required violations without an approved deviation; complexity within limits; no critical dataflow issues                                                                                                                                               |
| 6 → 7       | Formal Verification Complete | Key safety properties proven or explicitly discharged; runtime-error freedom verified; every assumption documented with the layer that must validate it; verification report complete                                                                                              |
| 7 → 8       | Integration Tests Pass       | Integration tests pass; timing within budget including worst case; resource usage within declared limits; fault injection reaches the declared safe state                                                                                                                          |
| 8 → 9       | Independent Review Approved  | No critical findings open; majors addressed or formally accepted; traceability verified end to end; verdict `approve` or `conditional_approve`                                                                                                                                     |
| 9 → release | Safety Case Complete         | Every hazard has a verified mitigation; every safety requirement satisfied with traceable evidence; evidence sufficient for the claimed criticality; residual risk stated and accepted; recommendation `release` or `conditional_release`                                          |

## Independent review as a panel

Layer 8 is the one layer that does not run as a single agent. Three reviewers run
concurrently with no shared context, each leading with a different lens — correctness and
subtle logic errors, assumption challenging, traceability and evidence sufficiency. One
reviewer reading the pipeline's own artifacts tends to confirm the pipeline's own
narrative, which is the specific hole this layer exists to cover.

The panel consolidates as a defect-detection step, not a vote: a critical finding from
any single reviewer blocks the gate. A `reject` verdict from any reviewer promotes that
reviewer's major findings to blocking.

## Rework and regression

When a gate blocks, the script reads the `root_cause_layer` on each blocking issue and
regresses to the earliest one:

- **Root cause upstream.** The pipeline returns to that layer with the blocking issues
  attached, instructing it to fix the cause rather than the symptom. Results for that
  layer and everything after it are discarded, so the intervening layers re-run against
  the corrected artifacts instead of being trusted.
- **Root cause at the blocking layer.** The layer retries in place with its blocking
  issues, and its own stale artifact is dropped from its input.
- **Budget exhausted.** After `maxReworkCycles` the pipeline stops and the certification
  package records a hold with the outstanding issues.

`root_cause_layer` is where a defect was _introduced_, not where it was caught. That
distinction is the whole mechanism — attribute a requirements ambiguity to the layer that
tripped over it and the pipeline reworks the wrong layer, forever.

## State and metrics

The script tracks, for the whole run: each layer's result and handoff, the gate history
including every blocked attempt, the defect log with both the finding layer and the
root-cause layer, every rework cycle, and the artifact paths produced.

From that it computes the Swiss-cheese measurements:

| Metric                        | Meaning                                                                                                                                                                                            |
| ----------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `defects_caught_by_layer`     | Which layer caught each defect — the layer's demonstrated coverage                                                                                                                                 |
| `defects_introduced_by_layer` | Which layer introduced each defect — where the holes are                                                                                                                                           |
| `layer_crossings_escaped`     | Layer boundaries each defect crossed before being caught. A defect caught several layers downstream of its origin means the holes in between were aligned, and that is the finding worth acting on |
| `first_pass_yield`            | Whether the component cleared all nine gates with no rework                                                                                                                                        |
| `rework_cycles`               | Every regression, with origin, target, and reason                                                                                                                                                  |

These are counted in code from reported defects rather than asked of a model, so the
numbers in the pipeline report are not an estimate.

## Tests

The orchestration has unit tests; the agents do not, because their behaviour is specified
in the `NN_*_agent.md` files rather than in code. From a workspace that has the workflow
script:

```bash
node --test .claude/workflows/misra-pipeline.test.mjs
```

The tests load the shipped script and run it with stubbed `agent`, `parallel`, `log` and
`phase` globals, so they exercise the real orchestration rather than a copy of it: gate
enforcement including the under-reporting rule, rework regression and in-place retry,
panel consolidation, the Swiss-cheese metrics, and the release decision. The stubs read
the prompt the orchestrator built and answer with the number of gate criteria it actually
asked for, so changing a gate in the script flows into the tests instead of being
hardcoded in both places.

Because the script must stay self-contained for the Workflow runtime, there is nothing to
import; the tests read `misra-pipeline.js`, drop the `export` keyword, and evaluate it.
Adding a top-level `import` to the script would break both the runtime and the tests.

## Swiss Cheese model enforcement

1. **No skipping layers.** The loop runs 1 through 9; there is no argument that disables
   a layer.
2. **Independent verification.** Each layer gets its own agent, its own context, and its
   own specification — including that specification's statement of what it is expected to
   miss.
3. **Gate enforcement in code.** Progression requires criterion-by-criterion evidence,
   judged outside the agent that produced it.
4. **Defect tracking.** Every defect is recorded with where it was caught and where it
   came from, whether or not it blocked.
5. **Rework to root cause.** A blocked gate returns the pipeline to the layer that
   introduced the defect, not the layer that found it.
