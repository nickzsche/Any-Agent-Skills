---
name: glossary-from-source
description: Use when a document, codebase or specification uses domain terms inconsistently and readers keep asking what a word means. Extracts every term that needs defining from the source itself, writes one-line definitions with the evidence location, and flags conflicts.
---

# Glossary From Source

A glossary written from the author's head drifts from the document. This one is extracted
from the source: every term, its first and most-used definition, the place it appears, and a
flag where two sections define the same word differently.

## When to use

- Onboarding documentation for a domain (insurance, billing, clinical, legal) where jargon
  is unavoidable.
- A spec or RFC that renames a concept halfway through.
- A codebase where the same idea has three names (`invoice`, `bill`, `charge`).
- Before translating docs: the glossary is the translation memory seed.

Not for: general dictionaries of the language, or definitions you cannot trace to the source.
If the source does not define a term, the glossary entry says so instead of inventing one.

## Inputs

- The source corpus (markdown, docs folder, spec text).
- Optional: an existing glossary to merge into (so the output is a diff, not a rewrite).
- Optional: audience level (newcomer to the domain vs practitioner).

## Steps

1. **Collect candidates mechanically.** Extract noun phrases that appear repeatedly and are
   not everyday words: acronyms, capitalised mid-sentence terms, italicised/bolded terms,
   and anything matching a domain vocabulary you list. Seeded by repetition, not by intuition.
2. **For each candidate, find its definition in the source.** Look for patterns: "X is",
   "X means", "X —", "X (…)"; or a heading named after the term. Record the file and line.
3. **Write one-sentence definitions in the audience's voice**, at the level of the source:
   - novice: plain-language gloss plus what it is *for*;
   - practitioner: precise, includes the distinguishing criterion.
   Use the source's own words wherever it already has a good definition — quote and cite
   rather than rewriting for style.
4. **Flag conflicts.** If two places define the term differently, that is a documentation
   bug: list both with locations, and state which one the rest of the corpus agrees with
   (count usages, not authority).
5. **Mark undefined terms.** A term used 10+ times and never defined is a gap; list it under
   "needs definition" with a request to the owner, rather than fabricating a meaning.
6. **Sort and cross-link.** Alphabetical, one line per term, related terms linked. For a
   code glossary, add the code identifiers that implement the concept.
7. **Merge, don't replace.** If an existing glossary exists, produce a diff: added, changed,
   removed — and keep entries whose definitions still hold.

## Expected output

```
| term | definition | source |
|---|---|---|
| endorsement | A policy change recorded on the contract, distinct from a new policy. | docs/policy.md:44 |
| endorsement (alt) | Any addition to a policy, including new policies. | docs/faq.md:118  CONFLICT — corpus agrees with policy.md (14 vs 2 usages) |
| insured sum | The maximum the insurer pays per event. | docs/terms.md:12 |
| progressive claim | (undefined, used 11×) → needs definition, owner: policy team |
| claim | A request for payment under a policy. Implements `Claim` in src/claims/model.py | docs/terms.md:7 |
```

## Worked example

A 40-page insurance docs set: 61 candidate terms → 48 defined in the source, 9 undefined but
frequent, 4 conflicts (two of them the "endorsement" split above). Merging into the existing
glossary added 17 entries, corrected 2, and produced a one-page list of definitions the
policy team still owes — a request that had been going round as chat questions for months.

## Failure cases

- **The source is the problem**: if a term is genuinely undefined and ambiguous, do not
  paper over it with a plausible definition. The glossary entry becomes a question to the
  owner; that is the correct output.
- **Alt-text and code identifiers** are not prose: identifiers like `claim_total_cents` in a
  code glossary get their meaning from the code, not from a comment that may be stale — cite
  the type/definition site, and say when the comment and the code disagree.
- **Legal wording is defined by statute** — do not paraphrasing away a term of art. Quote
  the source definition and cite it; flag where the doc's usage departs from the statutory
  one.
- **Too many candidates**: if the candidate list exceeds ~120 terms, the corpus probably has
  inconsistent naming. Fix the naming conflict first (one term per concept), then re-extract.
- **Translations**: one glossary per language, keyed by the source term, so translating does
  not fork definitions.

## Verify

- Every term in the output has a source citation (file:line) or an explicit "(undefined)".
- Count input: the number of candidate terms collected equals defined + conflict + undefined
  rows (no silent drops).
- Conflicts list both locations and names which usage the corpus supports, with counts.
- A newcomer can read the glossary alone and understand the doc's first page without asking
  a question — test it on one person.
