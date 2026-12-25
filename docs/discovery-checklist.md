# Discovery checklist

The reference list of topics a solutions architect needs before a first architecture. It is used to audit the planted gaps (`missing_info`) of the gold files, so that the answer key is built from a published framework and not from intuition alone.

Sources: the six pillars of the AWS Well-Architected Framework (operational excellence, security, reliability, performance efficiency, cost optimization, sustainability) and the usual scope topics of a discovery call.

## When a topic is a planted gap for a given call

A topic becomes a gap only if all four conditions hold:

1. **Relevant**: the project needs it (no RPO question for a static website with no data).
2. **Design-changing**: the answer can change a component, the deployment model, the sizing or the cost.
3. **Not answered**: the call gives no usable value (nothing, a vague answer, an "I don't know", or two people who disagree).
4. **In scope**: the customer did not put it out of scope or "for later".

Blocking when the answer can change which components, which deployment model or which migration approach is chosen. Not blocking when it only changes sizing or settings and a reasonable assumption works for a first draft.

## Topics

| ID | Pillar | Topic | Typical question |
| --- | --- | --- | --- |
| SC1 | Scope | Business goal and success metric | How will you measure that the project worked? |
| SC2 | Scope | Systems in scope, and what stays | Which applications move, which stay where they are? |
| SC3 | Scope | Deadline and its driver | What is the date, and what happens if it slips? |
| OPS1 | Operational excellence | Who operates the solution, and their skills | Who will run it day to day? |
| OPS2 | Operational excellence | Deployment and change process | How are changes deployed today? |
| OPS3 | Operational excellence | Monitoring and support expectations | Who is alerted, at what hours? |
| SEC1 | Security | Identity and access (users, admins, SSO, MFA) | How do users and admins log in? |
| SEC2 | Security | Data classification (personal, health, card, sensitive) | What kinds of data, and how sensitive? |
| SEC3 | Security | Legal and contractual obligations, data location | Which rules apply, and where must data stay, why? |
| SEC4 | Security | Audit, logging and proof required | What must you be able to prove, to whom? |
| REL1 | Reliability | Availability target | What availability, and on which part? |
| REL2 | Reliability | RPO and RTO per data store | How much data can you lose, how long can you be down? |
| REL3 | Reliability | Backups and restore tests | How are backups made and tested today? |
| REL4 | Reliability | Network and connectivity (sites, links, partners) | How do sites and partners connect? |
| PERF1 | Performance efficiency | Users, load and peaks | How many users, when are the peaks? |
| PERF2 | Performance efficiency | Response time target, and where it applies | Which pages or APIs, what percentile? |
| PERF3 | Performance efficiency | Data volume and growth | How much data, how fast does it grow? |
| INT1 | Performance efficiency / Scope | Integrations: how each system exposes its data | API, files, database? Who owns it? |
| COST1 | Cost optimization | Budget and current cost | What budget, what do you pay today? |
| COST2 | Cost optimization | Commitment and licensing (existing licences, contracts) | Which licences or contracts must be kept? |
| SUS1 | Sustainability | Sustainability or efficiency goals | Any carbon or efficiency target? |
