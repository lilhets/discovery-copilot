# Gold files

Expected answers for each scenario: requirements, key missing information and planted issues.

One JSON file per scenario, same name as the transcript:

- `requirements`: expected step 1 output. Must validate against `schemas/requirements.schema.json`. When scoring, match by content, not by ID number.
- `missing_info`: information the transcript leaves out on purpose. Step 2 should ask about each item. `blocking` marks the ones the design can't move forward without. Since 2026-12-13 the list is audited against the discovery checklist (`docs/discovery-checklist.md`, built on the AWS Well-Architected Framework): every topic that is relevant, design-changing, not answered and in scope is a gap. Items added by that audit carry `checklist` (the topic ID) and `added_by`.
- `should_not_extract`: things mentioned in the call that are not requirements (out of scope, future ideas). Extracting them counts against precision.
- `expected_deployment`: expected step 3 answer: `public_cloud`, `hybrid`, `on_premises` or `needs_clarification` (the model, or who may host the data, is still undecided).

Files 17 to 24 only hold `expected_deployment` and `notes`: they were written for the step 3 exam, not for steps 1 and 2.

Every `evidence_quote` is copied verbatim from the transcript. Each requirement also has `evidence_lines`: the customer turn it comes from, counted as `backend/transcript.py` numbers them (L1 = first speaker turn).

## Criteria

Gold files change only to fix a mistake against these criteria, never because a model found something.

- **Requirement**: the customer said or confirmed it, and ignoring it would make the architecture, cost, security or plan wrong. Facts about existing data, systems and the team count when they constrain the design. A stated need that contradicts another one is still a requirement, with low confidence.
- **Missing info**: a solutions architect needs it and the call does not give it. Checklist: users, scale, latency, availability, data (volume, sensitivity, retention, backup), compliance, integrations, team skills, budget, timeline.
- **Should not extract**: mentioned but not a requirement: out of scope, a later idea, background with no effect on the design, or what the proposal must show rather than what the system must do.
- **Consistency**: the same kind of fact gets the same treatment in every gold file.

### Missing information (`missing_info`)

- Apply the four conditions of `docs/discovery-checklist.md`: relevant, design-changing, not answered, in scope.
- One gap per item: one per existing system for interfaces, one per data store for RPO/RTO.
- Blocking when the answer can change the components, the deployment model or the migration approach (can a system move, how a system exposes its data, whether data may leave a site, a licence that decides the database engine). Not blocking when it only changes sizing or settings. A network link is blocking only when production traffic depends on it (for example plants printing labels from SAP), not for a nightly or near-real-time sync.
- The audit is done from the transcript alone, never from the model's questions.
