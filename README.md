# Discovery-to-Architecture Copilot

Turns the transcript of a customer discovery call into a first presales draft: requirements, questions still to ask, a deployment model, then an AWS architecture with sources. Built on Amazon Bedrock.

**Status (24 December 2026):** work in progress. Steps 1 to 3 run and are measured. Step 4 has a first version that is not evaluated yet. Steps 5 to 7 are planned. Everything runs locally in Python and calls Amazon Bedrock. Nothing is deployed on AWS.

**Data:** synthetic transcripts and public documentation only. All companies are fictional.

**AI assistance:** most of the code and test data were written with an AI coding assistant.

## Why

After a discovery call, a presales engineer rereads notes, looks for missing information and drafts a first architecture from a blank page. Requirements get lost and important questions come too late.

This project drafts that work. The presales engineer reviews it and stays responsible for the final design. The copilot never talks to the customer.

## Where the project stands

| Step | Output | Status |
| --- | --- | --- |
| 1. Requirements | What the customer needs, each with the transcript lines that prove it | Built, measured |
| 2. Clarifying questions | What is missing or unclear, with an expected answer format and a working assumption | Built, measured |
| 3. Deployment model | Public cloud, hybrid or on-premises, or "needs clarification" | Built, measured |
| 4. Architecture | AWS services linked to requirements, with cited AWS documentation and a Mermaid diagram | First version, not evaluated |
| 5. Security review | Risks in the design and fixes | Planned |
| 6. Cost estimate | Monthly cost per component, with assumptions | Planned |
| 7. Opportunity record | CRM-style JSON | Planned |

## Results

All results use Amazon Nova Pro and synthetic calls. "Held-out" means that the calls were not used to tune that step.

| Step | Measure | Tuning calls | Held-out calls | Messy calls |
| --- | --- | --- | --- | --- |
| 1. Requirements | Expected requirements found | 90% | **90%** (47 of 52, three runs) | 87% (53 of 61) |
| 1. Requirements | Returned requirements that are correct | 97% | **100%** | 93% |
| 2. Questions, current version | Planted gaps covered by a question | 81% | **88%** (14 then 16 of 17, two runs) | not measured |
| 2. Questions, previous version | Planted gaps covered by a question | 85% | 82% (14 of 17, three runs) | 56% (15 of 27) |
| 3. Deployment model | Right model, right status, valid output | 14 to 15 of 16 | **7 of 8** (one run) | included in tuning |

The first version of step 3 got 1 of 8 on the tuning calls. Several prompt versions and a second call that checks the evidence brought it to the level above ([ADR 0002](docs/decisions/0002-check-evidence-for-on-site-systems.md)).

Step 4: 7 of 8 designs pass the automatic checks, which look at format and references, not at design quality. Reading the designs shows real mistakes, listed in [`eval/README.md`](eval/README.md). One example: Windows file servers sent to Amazon EFS, which does not fit Windows.

### Cost and time per call

| Step | Cost | Time |
| --- | --- | --- |
| 1 | about 0.016 USD | 22 s |
| 2 | about 0.02 USD | 20 s |
| 3 | about 0.01 USD | 5 to 8 s |
| 4 | about 0.03 USD | 30 s |

Costs are estimates: logged tokens at 0.80 USD (input) and 3.20 USD (output) per million, a list price still to be confirmed for the EU inference profile. The target is under 0.10 USD for the seven steps.

### Limits

- Small sets: 4 held-out calls for steps 1 and 2, and 8 for step 3. One missed fact moves the step 1 score by about 2 points.
- Synthetic calls only. No real customer call has been tested.
- Step 2 is weaker on messy calls, and its current version has not been measured on them. The held-out set has been used for several versions of step 2.
- Data leak found and fixed: calls 01 to 16 had a header line describing the type of call, visible to the model. The code now removes it. Step 3 was measured again without it on these calls (14 and 15 of 16), and its 8 held-out calls never had that line. Steps 1 and 2 have not been measured again.
- Known step 3 error: a system outside the project, but with a real reason to stay on site, can make the project hybrid.

## How it works

A fixed pipeline, not an agent. Each step has its own prompt, its own JSON schema and its own checks, so each one can be measured alone.

```mermaid
flowchart LR
    T[Transcript] --> S1[1. Requirements]
    S1 --> S2[2. Questions]
    S2 --> S3[3. Deployment model]
    S3 --> S4[4. Architecture<br/>first version]
    D[(87 AWS documentation pages<br/>local keyword search)] --> S4
    S1 & S2 & S3 & S4 <--> B[Amazon Bedrock<br/>Nova Pro, Converse API]
```

Main design choices:

- **The model points, the code copies.** The model cites line numbers and the code builds the quote, so a quote cannot be invented. The model can still misread a real line.
- **Ask, don't guess.** Missing information becomes a question with a working assumption.
- **Never trust the output as is.** Every answer is checked against a schema, repaired in code when the fix is clear, and logged, valid or not.
- **A second call checks the evidence** in steps 3 and 4: does this sentence really support the claim?
- **Local search first.** Step 4 uses keyword search (BM25), with no embeddings. It will be compared with a Bedrock Knowledge Base before choosing ([ADR 0003](docs/decisions/0003-step-4-local-search-and-sentence-citations.md)).

### AWS services

| Used today | Role |
| --- | --- |
| Amazon Bedrock (Converse API, Amazon Nova Pro) | Every model call, from `eu-west-3`, through an EU inference profile that keeps inference in the EU |
| IAM Identity Center | Sign-in with temporary credentials |
| AWS Budgets | Cost alarm |

| Planned | Role |
| --- | --- |
| AWS Lambda, API Gateway | Run each step behind an API |
| AWS Step Functions (option) | Chain the steps, with retries per step |
| Amazon S3 | Corpus, transcripts and outputs |
| Bedrock Knowledge Bases | Managed search with embeddings. Vector store not chosen yet |
| Bedrock Guardrails | Extra protection against ungrounded or injected content |
| Amazon CloudWatch | Logs, cost and latency |

## Security

- **Today:** temporary credentials, no secrets in the repository, synthetic data only. The prompts tell the model to treat the transcript as data, and one test call contains a hidden instruction.
- **Planned:** one least-privilege IAM role per Lambda, Guardrails, and automatic deletion of outputs.

## Run it

Needs Python 3.12, an AWS account with access to Amazon Nova Pro on Bedrock, and an AWS CLI profile.

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
export AWS_PROFILE=<your-profile> AWS_REGION=eu-west-3 LLM_MODEL=eu.amazon.nova-pro-v1:0

# Each step reads the file written by the step before
SAMPLES=3 RETRY=1 python backend/functions/step1_requirements/handler.py transcripts/scenarios/01_ludora.txt
python backend/functions/step2_questions/handler.py eval/runs/<step 1 file>
python backend/functions/step3_deployment/handler.py eval/runs/<step 2 file>

python corpus/fetch.py   # once, before step 4
python backend/functions/step4_architecture/handler.py eval/runs/<step 3 file>

# Offline tests, no AWS call
python -m unittest discover tests
```

## Find your way around

| Folder | Content |
| --- | --- |
| [`backend/`](backend/) | Python code: one folder per step in `functions/`, shared code next to it |
| [`prompts/`](prompts/) | Every version of every prompt |
| [`schemas/`](schemas/) | Expected JSON output of each step |
| [`transcripts/`](transcripts/) | 24 synthetic calls and their expected answers |
| [`eval/`](eval/) | Scoring scripts, results and every logged run |
| [`docs/decisions/`](docs/decisions/) | Architecture decision records (ADRs) |
| [`docs/journal.md`](docs/journal.md) | Work journal |
| [`corpus/`](corpus/) | List of the AWS pages used by step 4 |
| [`frontend/`](frontend/) | Placeholder, nothing built yet |

## Roadmap

- [x] Step 1: requirements
- [x] Step 2: clarifying questions
- [x] Step 3: deployment model
- [ ] Step 4: write the expected answers, measure, then fix the design errors
- [ ] Measure steps 1 and 2 again without the header line, and step 2 on messy calls
- [ ] Steps 5 to 7: security review, cost estimate, opportunity record
- [ ] Deployment: Lambda, API, Guardrails, monitoring, web front end
- [ ] Several meetings: update the draft after each new call

## Product vision (PR/FAQ)

This is a target, in the Amazon "working backwards" style. It does not describe what works today.

> **From first customer call to first architecture draft, in minutes instead of days.** The copilot takes a call transcript and returns the requirements, the questions to ask, a deployment model, a first architecture with a source for every choice, a security review, a cost estimate and a CRM record.

**Who is it for?** Presales engineers, solutions architects and cloud consultants.

**Does it replace the architect?** No. It produces a draft, and the architect validates, corrects and owns the design.

**What if the transcript is incomplete?** Missing information becomes a question, and uncertain parts are flagged.

**Can it recommend not using the public cloud?** Yes. Step 3 can recommend hybrid or on-premises when the customer gives a real reason.
