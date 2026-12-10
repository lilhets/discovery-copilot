# Gold files

Expected answers for each scenario: requirements, key missing information and planted issues.

One JSON file per scenario, same name as the transcript:

- `requirements`: expected step 1 output. Must validate against `schemas/requirements.schema.json`. When scoring, match by content, not by ID number.
- `missing_info`: information the transcript leaves out on purpose. Step 2 should ask about each item. `blocking` marks the ones the design can't move forward without.
- `should_not_extract`: things mentioned in the call that are not requirements (out of scope, future ideas). Extracting them counts against precision.

Every `evidence_quote` is copied verbatim from the transcript. Each requirement also has `evidence_lines`: the customer turn it comes from, counted as `backend/transcript.py` numbers them (L1 = first speaker turn).

## Criteria

Gold files change only to fix a mistake against these criteria, never because a model found something.

- **Requirement**: the customer said or confirmed it, and ignoring it would make the architecture, cost, security or plan wrong. Facts about existing data, systems and the team count when they constrain the design. A stated need that contradicts another one is still a requirement, with low confidence.
- **Missing info**: a solutions architect needs it and the call does not give it. Checklist: users, scale, latency, availability, data (volume, sensitivity, retention, backup), compliance, integrations, team skills, budget, timeline.
- **Should not extract**: mentioned but not a requirement: out of scope, a later idea, background with no effect on the design, or what the proposal must show rather than what the system must do.
- **Consistency**: the same kind of fact gets the same treatment in every gold file.
