# MISRA C++ 2023 Control System Agent Framework

An executable multi-agent pipeline for constructing safety-critical control system software following MISRA C++ 2023 guidelines, incorporating Test-Driven Development (TDD) and the NASA Swiss Cheese Model for defect escape prevention.

Nine verification agents are specified as prompts in this repository. The orchestration that runs them — layer sequencing, gate enforcement, rework regression to the root-cause layer, defect accounting, and the release decision — exists in two forms: [`orchestrator.md`](orchestrator.md) is the orchestrator's own system prompt, and [`pipeline.md`](pipeline.md) specifies the executable Claude Code workflow (`.claude/workflows/misra-pipeline.js`) that performs the same sequencing in code.

## Quick Start

Run a component through all nine layers from a Claude Code session:

```text
Run the misra-pipeline workflow for COMP-MOT-001 of the Motor Controller System.
Requirements: the motor controller shall respond to speed commands and handle
faults safely. FMEA: FMEA-MOT-001.xlsx, FTA: FTA-MOT-001.pdf
```

Claude invokes the workflow with those arguments. Watch live progress with `/workflows`.
Artifacts land under `artifacts/COMP-MOT-001/`, one file per layer, plus
`00-pipeline-report.md` and `00-certification-package.md`.

The pipeline is gated: a layer that cannot evidence its gate criteria blocks, and the
run regresses to the layer that *introduced* the defect rather than the one that found
it. See [`pipeline.md`](pipeline.md) for the gate table, the arguments, and the rework
semantics.

To read the specifications instead of running them:

```bash
cat orchestrator.md               # the orchestrator's system prompt
cat pipeline.md                   # how the executable pipeline runs
cat 01_requirements_agent.md      # one layer's agent specification
cat motor_controller_example.md   # worked example of the artifacts
```

## Swiss Cheese Model Architecture

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                          DEFECT INTRODUCTION                                │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 1: REQUIREMENTS AGENT         ○    ○                                 │
│  - Ambiguity detection               │    │                                 │
│  - Completeness checking             ○    │                                 │
│  - Safety requirement derivation          ○                                 │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 2: ARCHITECTURE AGENT              ○         ○                       │
│  - MISRA architectural patterns      ○    │         │                       │
│  - Fault containment regions              │    ○    │                       │
│  - Interface contracts                    ○         │                       │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 3: TDD TEST AUTHOR AGENT                ○              ○             │
│  - Test-first specification          ○         │              │             │
│  - Boundary condition tests                    │    ○         │             │
│  - Fault injection scenarios                   ○              │             │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 4: IMPLEMENTATION AGENT         ○                   ○                │
│  - MISRA C++ 2023 compliant code       │    ○              │                │
│  - Defensive programming               │    │              │                │
│  - Minimal complexity                  ○    │              ○                │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 5: STATIC ANALYSIS AGENT             ○         ○                     │
│  - MISRA rule verification             ○    │         │                     │
│  - Dataflow analysis                        │    ○    │                     │
│  - Complexity metrics                       ○         │                     │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 6: FORMAL VERIFICATION AGENT                   ○              ○      │
│  - Contract verification               ○              │              │      │
│  - Absence of runtime errors                ○         │              │      │
│  - State machine correctness                          ○              │      │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 7: INTEGRATION TEST AGENT        ○                        ○          │
│  - Component interaction tests          │    ○                   │          │
│  - Timing verification                  │    │         ○         │          │
│  - Resource exhaustion tests            ○    │                   ○          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 8: INDEPENDENT REVIEW AGENT              ○              ○            │
│  - Fresh-eyes inspection               ○        │              │            │
│  - Assumption challenging                  ○    │              │            │
│  - Historical defect patterns                   ○              │            │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  Layer 9: SAFETY ANALYSIS AGENT                      ○                      │
│  - FMEA/FTA correlation                ○             │         ○            │
│  - Hazard mitigation verification           ○        │         │            │
│  - Safety case evidence                              ○         │            │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           RELEASED SOFTWARE                                 │
└─────────────────────────────────────────────────────────────────────────────┘
```

Each layer has independent "holes" (weaknesses), but they are misaligned—defects must pass through all layers to escape.

## Agent Overview

| Agent               | Primary Function                                               | Catches Defects Related To              |
| ------------------- | -------------------------------------------------------------- | --------------------------------------- |
| Requirements        | Validate & formalize requirements                              | Ambiguity, incompleteness, conflicts    |
| Architecture        | Design safe structure                                          | Coupling, fault propagation, interfaces |
| TDD Test Author     | Write tests before code                                        | Specification gaps, edge cases          |
| Implementation      | Write MISRA-compliant code                                     | Coding errors, complexity               |
| Static Analysis     | Automated rule checking                                        | MISRA violations, dataflow issues       |
| Formal Verification | Mathematical proofs                                            | Runtime errors, contract violations     |
| Integration Test    | System-level testing                                           | Interaction bugs, timing issues         |
| Independent Review  | Fresh-eyes inspection, three independent reviewers in parallel | Subtle logic errors, assumptions        |
| Safety Analysis     | Hazard correlation                                             | Safety requirement gaps                 |

Each layer agent reads its own specification at run time and adopts the system prompt in
that file's system prompt block. Editing an agent specification changes the pipeline's
behaviour without touching the workflow script.

A run generates `artifacts/<component>/`: the per-layer artifacts, deviation requests,
pipeline report and certification package.

## Files

- `01_requirements_agent.md` ... `09_safety_analysis_agent.md` - One agent specification
  per layer, the source of truth for what each layer does, produces, and is expected to
  miss
- `orchestrator.md` - The orchestrator's own system prompt: layer sequence, gate
  criteria, pipeline state, release decision
- `pipeline.md` - The executable pipeline: arguments, gate criteria, rework semantics,
  metrics
- `templates.md` - Templates for work products (traceability matrix, deviation request,
  test report, safety case fragment, pipeline report)
- `motor_controller_example.md` - Example usage scenario, a worked example of the
  artifacts the layers produce
- `tools/check_docs.py` - Structural checks for the documents above
