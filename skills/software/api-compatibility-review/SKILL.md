---
name: api-compatibility-review
description: Use when a public API, SDK, CLI or webhook contract is about to change and clients may break. Diffs the contract from specs or code and classifies every change as additive, breaking or ambiguous before release.
---

# API Compatibility Review

"A small change to the response" breaks somebody's integration every week. This skill
extracts the before/after contract and classifies each difference so the changelog tells
consumers what to fix, instead of hoping they notice.

## When to use

- Before releasing anything that touches a public endpoint, CLI flag, SDK signature or
  webhook payload.
- Reviewing someone's PR that renames a field, changes a type, or tightens validation.
- Preparing a version bump (v1 → v2) and needing the actual breaking-change list.
- After a support ticket: "did we break this?" — check the contract, not the memory.

Not for: internal-only helper APIs inside one deployable (compatibility there is a
refactor, not a contract), or performance changes with identical contracts.

## Inputs

- The contract in both versions: an OpenAPI/JSON Schema document, a GraphQL SDL, a published
  SDK's type definitions, or the actual response fixtures captured before and after.
- The consumer list (internal services, partner apps, mobile clients still on old versions).

## Steps

1. **Capture the "before" contract** from the released artifact, not from git history of
   the source (the branch may already contain unreleased changes).
2. **Diff mechanically**: run a schema diff (`openapi-diff`, `graphql-inspector diff`, or a
   JSON-Schema structural diff) — never a visual scan of a 2000-line spec.
3. **Classify each difference** against this table:

   | change | class |
   |---|---|
   | new optional request field / new optional response field | additive (safe) |
   | new endpoint / new enum member in a *request* | additive |
   | new enum member in a *response* (clients switch exhaustively) | breaking-ish → version or document |
   | field removed or renamed | breaking |
   | type widened on request (int → string) | breaking for typed clients |
   | type narrowed on response (nullable → non-null) | additive; the reverse is breaking |
   | required field added to request | breaking |
   | validation tightened (max length, pattern, enum shrink) | breaking |
   | error code or status change for an existing case | breaking |
   | default value change | breaking when unset means something |

4. **For each breaking item**, choose one: (a) version the endpoint (`/v2`), (b) support both
   shapes during a deprecation window, or (c) coordinate a migration with every consumer.
   Decide explicitly and write it down — "we'll tell them in Slack" is not a plan.
5. **Grep the consumers you own** for each breaking item (field name, flag, error code) and
   list the files. That list is the migration checklist.
6. **Write the consumer-facing note**: what changed, what breaks, what to do, deadline.
   One line per breaking item, no version-bump poetry.

## Expected output

```
contract: GET /v1/orders (OpenAPI 3.1)  before=2026-11-01  after=2026-12-20

ADDITIVE
  + response.orders[].currency (string, optional)
  + GET /v1/orders/{id}/events
AMBIGUOUS  (document, do not assume safe)
  ~ response.status enum gained "refunded" — clients with exhaustive switches break
BREAKING
  - response.orders[].total  renamed to total_cents (integer)
      plan: keep `total` deprecated for 90 days, emit both
  ~ request.limit  max 100 -> 50        (validation tightened — breaking)
      plan: 400 only above 50 with message, version bump announced
consumers to update: apps/web/lib/orders.ts (total), services/reporting (limit=100)
```

## Worked example

A PR renames `total` to `total_cents` and lowers `limit` max from 100 to 50. The review
finds two internal consumers, one mobile client on a frozen release, and an unchanged error
contract. Decision: emit both fields for 90 days, log `total` usage with the client version,
and defer the `limit` change to `/v2` because a mobile release cannot be forced.

## Failure cases

- **Nullable → non-null on a response field** is *additive* for clients (they already handle
  a value), while **non-null → nullable** is breaking. Getting this backwards under-calls or
  over-calls the release; check the direction explicitly.
- **Enum growth in responses** breaks Go (generated switch), not Python. Ask the consumer
  languages or treat it as breaking by default.
- **Fixtures as the contract**: if there is no spec, comparing two response captures can miss
  optional fields that simply did not appear. State that the diff is fixture-based and
  therefore a lower bound.
- **Untyped JSON passthrough clients** swallow renames silently and break later at the
  call site. Include them in the consumer grep by searching for the field string.
- **Webhooks/SDKs have separate contracts** from the REST spec: a payload rename is a
  breaking change even when the endpoint is untouched. Diff those too.

## Verify

- Every entry in the mechanical diff has a class in the output; no diff line is unexplained.
- Each BREAKING item has a named plan and at least one listed consumer (or an explicit "no
  known consumers — verified by grep").
- Re-running the diff after the mitigation (both fields emitted) shows the rename as additive,
  not breaking.
- The changelog note lists every breaking item and matches the review output exactly.
