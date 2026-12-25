# ADR 0003: Step 4 starts with a local search and cites numbered sentences

Date: 2026-12-24
Status: accepted

## Context

Step 4 must justify each AWS service with a public source. The target is a Bedrock Knowledge Base with MongoDB Atlas, but that means creating resources before knowing if the prompts and the format work.

## Decision

- **Local search first.** `corpus/sources.json` lists 87 AWS documentation pages. `backend/retrieval.py` searches them with BM25, inside the service chosen by the plan. It can be replaced by a Knowledge Base without changing the prompts.
- **Closed catalogue.** Only the services in `sources.json` can be proposed. AWS App Runner was removed: it is closed to new customers.
- **Cite sentences by ID.** Copying quotes failed on several cases. The model now gives a sentence ID and the code adds the text and the link, as step 1 does with transcript lines.
- **Check the proof.** One call checks that each sentence supports the choice. A service left without proof stays in the design with a low confidence.
- **Diagram in code.** The Mermaid diagram is built from the components, so it always matches them.

## Consequences

- No AWS resource and no fixed cost for now.
- A service missing from the list cannot be proposed, even when it is the right one.
- The local search matches words, not meaning. Compare it with the Knowledge Base before choosing.
- The documentation text is not committed: run `python corpus/fetch.py` first.
