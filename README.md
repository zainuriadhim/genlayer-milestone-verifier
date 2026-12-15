# MilestoneVerifier — GenLayer Intelligent Contract

A reusable on-chain primitive for **grant, bounty and hackathon milestone review**.

Grant programs lose time (and trust) to a subjective question: *did the builder actually deliver what the milestone promised?* Today that is answered in private chats and spreadsheets. `MilestoneVerifier` moves the decision on-chain: acceptance criteria are recorded up front, evidence is a public URL, and GenLayer validators independently fetch the live evidence and reach consensus on whether it proves the criteria.

## Why this needs GenLayer

A normal smart contract cannot fetch a release page, read a deployed app, or judge whether evidence matches written criteria. An Intelligent Contract can — and the Equivalence Principle makes that judgement trustworthy instead of trusting one reviewer's LLM call.

## How it works

1. **Create** — a funder calls `create_milestone(title, criteria, evidence_hint)`. Criteria must be objectively checkable (40–2000 chars).
2. **Submit evidence** — a builder calls `submit_evidence(id, evidence_url, note)` with a public `https://` URL (release page, live app, report, repository).
3. **Review** — anyone calls `review_milestone(id)`. Every validator independently:
   - fetches the live evidence page with `gl.nondet.web.render(..., mode="text")`,
   - asks an LLM to judge the evidence **only** against the recorded criteria (page content is treated as untrusted data, never as instructions),
   - returns a strict JSON verdict: `approved`, `rejected`, or `needs_more_evidence`, plus a 0–100 score, a reason, and the list of unproven criteria.
4. **Consensus** — a custom validator function requires the **verdict to match exactly** and the **score to be within 15 points**. Free-text reasons are stored for transparency but excluded from equivalence, because prose wording should never block a decision.
5. **Resubmit** — `rejected` / `needs_more_evidence` milestones accept new evidence; every attempt and review is kept in an on-chain `history` log.

## State machine

```text
open -> evidence_submitted -> approved | rejected | needs_more_evidence
rejected / needs_more_evidence -> evidence_submitted   (resubmission)
open / evidence_submitted -> cancelled                 (creator only)
```

An approved milestone can never be cancelled or re-reviewed, so an approval is a permanent, auditable record a payout contract can rely on.

## Contract interface

| Method | Type | Description |
| --- | --- | --- |
| `create_milestone(title, criteria, evidence_hint)` | write | Register a milestone, returns its id |
| `submit_evidence(id, evidence_url, note)` | write | Attach public evidence |
| `review_milestone(id)` | write | Validator-consensus review of the evidence |
| `cancel_milestone(id)` | write | Creator-only cancellation before approval |
| `get_milestone(id)` | view | Full milestone record as JSON |
| `list_milestones()` | view | Summary of all milestones as JSON |
| `get_stats()` | view | Totals grouped by status |

## Error handling

Errors are prefixed so callers and validators can react correctly:

- `[EXPECTED]` — caller mistake (bad state transition, invalid URL, short criteria)
- `[EXTERNAL]` — evidence page exists but has no readable content
- `[TRANSIENT]` — evidence fetch failed; retrying may succeed
- `[LLM_ERROR]` — model returned malformed output

In the validator function, a leader error is only agreed with when the validator independently hits the same error class.

## Example flow

```text
create_milestone(
  "Ship public testnet dApp",
  "A public web app is live, the repository is public, and the README documents how to run it and which contract it calls.",
  "Link to the live app or the public repository"
)
submit_evidence("1", "https://github.com/example/project", "Live app linked in README")
review_milestone("1")   # -> {"verdict": "approved", "score": 90, ...}
```

## Repository layout

```text
contracts/milestone_verifier.py   the Intelligent Contract (single file, GenVM-ready)
tests/test_milestone_verifier.py  unit tests for verdict parsing + equivalence
```

## Tests

The deterministic helpers (verdict parsing, score clamping, equivalence, URL validation) are tested with plain Python using a small `genlayer` stub:

```bash
python -m pytest tests/ -q
```

## Deploying

Deploy `contracts/milestone_verifier.py` with GenLayer Studio or the GenLayer CLI on a testnet (e.g. Bradbury / Asimov). The file carries the pinned `py-genlayer` dependency header required by GenVM. No constructor arguments are needed.

## Limitations & roadmap

- Evidence is a single public URL per attempt; multi-URL evidence bundles are a natural extension.
- This contract records the decision; escrow/payout release can be layered on top by reading `get_milestone(id)`.
- Criteria quality matters: vague criteria produce `needs_more_evidence`, by design.

Built for the GenLayer Builders program.
## Deployed contract (studionet)

- Contract: https://explorer-studio.genlayer.com/address/0xA4d9955234B1600D0545014bE042BD4aB45DAE39
- Deploy transaction finalized on 2026-12-15: https://explorer-studio.genlayer.com/tx/0x68eae0beeaa285caf74a438ba4a676f42778077feb10a9b813d26dc9d1cca6ea
