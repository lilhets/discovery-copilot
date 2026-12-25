# Journal

One line per work session: date, what was done, next step, blockers.

- 2026-10-22: AWS account set up (IAM Identity Center, CLI SSO profile, Budgets alarm at 10 USD/month). Repo structure created. Next: unblock Bedrock quota and make a first model call.

### 2026-11-08: Bedrock unblocked

**Problem:** since Oct 17, every Bedrock call failed. First a ThrottlingException on the very first request (Nova Lite access granted, but all applied quotas were 0 while the AWS defaults were non-zero). Then, once the quotas were restored, an
AccessDeniedException saying the account was "currently being verified".

**What I did:**
- Checked Service Quotas in us-east-1 and eu-west-3, confirmed applied = 0 vs default > 0
- Opened a support case asking for the default values (not an increase). Got a refusal first ("not enough usage"), but the quotas ended up being restored anyway
- Found the real blocker with a CloudShell test: account verification stuck for weeks
- Replied in the same case, AWS removed the restriction on Nov 7

**Decision:** eu-west-3 (Paris) with the EU cross-region inference profile `eu.amazon.nova-lite-v1:0`. Paris has no on-demand quota for Nova Lite, only CRIS, and the EU profile keeps inference inside the EU.

**Lesson:** a ThrottlingException on a new account isn't always a usage problem. Check applied vs default quotas first, then account status.

First model call validated, let's start!

### Later sessions

- 2026-11-24: Got step 1 running locally against Bedrock (Nova Lite, eu-west-3). First runs failed: the model wrapped its JSON in a code fence, then rewrote some quotes (capital letters, stitched sentences, one quote taken from the presales side). Added fence handling, made the quote check ignore case and edge punctuation, and wrote prompt v2 with stricter quote rules. v2 run on Ludora is valid. Next: score it.
- 2026-11-25: First scored run, v2 on Ludora: recall 0.67, precision 1.0, 2230/833 tokens, 4.8 s. Nothing invented, but it misses 4 requirements (image volume, personal data, Stripe, managed services). My guess is the "background facts" rule in the prompt makes it drop facts about the existing setup and the team. Next: prompt v3 on that rule only, then score all 4 scenarios, not just Ludora.
- 2026-12-24: Step 3 finished and frozen. v5 scored 2/4 on stress, so v6 (clearer definitions, missed the gate) then v7 (a second call checks each reason to stay on site, 15, 15 and 14 out of 16). New exam of 8 unseen transcripts, run once: 7/8. Found that the `Type:` header line was sent to the model in all three steps: removed, step 3 re-measured at 14 and 15 out of 16. Steps 1 and 2 not re-measured. Next: step 4, starting with the AWS documents for the corpus.
- 2026-12-24: Step 4, first version running locally: 87 AWS pages, local search, sentence citations checked by a second call, diagram built in code, 10 offline tests. 7 of 8 dev designs pass the automatic checks, but reading them shows real design mistakes (see `eval/README.md`). Next: write the expected answers for step 4, then fix the plan.
