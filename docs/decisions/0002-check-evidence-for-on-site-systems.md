# ADR 0002: A second call checks the evidence for on-site systems

Date: 2026-12-24
Status: accepted

## Context

In step 3 the model cites the customer's lines and the code derives the status. The code checked that the words were copied from the line, not that they proved the claim. The model sometimes cited a real sentence that said something else, and the project wrongly became hybrid.

## Options

1. Make the prompt more precise (v6). Measured: at best 13, 14 and 13 out of 16, for a gate of 14 on each repeat.
2. Ask a second, short question for each claim: does this line say that the system must stay?

## Decision

Option 2 (`step3_deployment.v7` with `step3_verify.v1`). A rejected reason no longer forces the system to stay, and the model gets one retry to cite a better line.

## Consequences

- Gate passed (15, 15 and 14 out of 16), then 7/8 on a new exam.
- One extra short call per claim, only when the model says a system must stay.
- The check does not ask if the system is part of the project: this caused the one exam error.
