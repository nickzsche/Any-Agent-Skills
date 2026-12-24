---
name: misconception-quiz-builder
description: Use when you need a diagnostic quiz that reveals what a learner misunderstands, rather than a quiz that only checks recall. Builds multiple-choice items whose distractors come from predictable errors in the material.
---

# Misconception Quiz Builder

A quiz of true/false and simple recall tells you whether someone read the chapter. A quiz
built from *predictable errors* tells you which wrong mental model they are holding. This
skill turns a source document into a short diagnostic quiz with error-derived distractors
and an interpretation key.

## When to use

- Teaching a concept and you want a pre-test to find the class's starting point.
- Writing a self-check for documentation, onboarding or training material.
- A learner keeps getting the *same* thing wrong and you need to isolate the belief behind it.
- Reviewing someone else's quiz for the classic flaws (obvious distractors, "all of the
  above", negative phrasing, pattern-guessable answers).

Not for: high-stakes graded exams (psychometric validation needed), or open-ended
assessment of reasoning quality.

## Inputs

- The source text (lesson, doc section, spec, 300–2000 words).
- The audience level (novice / practitioner / expert).
- Optional: how many items (default 6) and the misconceptions you already suspect.

## Steps

1. **Extract 5–8 testable claims.** Write each as a single sentence the material asserts,
   and mark which are definitional (what a term means), procedural (what steps in what
   order), or causal (why X happens).
2. **Name the error for each claim.** For every claim, list the mistake a learner actually
   makes — swapped order, over-generalised rule, confused with a neighbouring concept,
   correct answer with a wrong reason, off-by-a-factor. Aim for two errors per claim.
3. **Write the item.** Put the *situation* in the stem, and the *discrimination* in the
   options. Rules:
   - One unambiguously correct option; distractors must be exactly what the error produces.
   - Distractors the same length and grammatical shape as the correct option; no "all of the
     above", no "none of the above", no obviously absurd wording.
   - Never teach the misconception in the stem ("Which is NOT true of…" invites double
     negatives — ask it directly).
4. **Add the interpretation key.** For each distractor, write the sentence "choosing B means
   the learner believes…" plus a one-line remediation (what to show, what to ask next).
5. **Review the set.** Check: no option order repeats (shuffle), no correct answer is the
   longest option more than chance would give, every item has exactly one defensible answer
   a domain expert would agree with. Delete any item that fails.

## Expected output

Six multiple-choice items, then a key table:

```
Item 4
  Stem:   A function runs twice on the same input and returns different results. What is
          the most likely cause?
  A) The function depends on hidden state that changed between calls      <-- correct
  B) The function has too many arguments
  C) The input type is wrong for the function
  D) The function throws an exception on the second call
  | A correct | B "confuses side effects with signature size" | C "blames the input
  | by default" | D "expects failure to be visible as an error"
```

Then a short summary table: student answers → likely misconception → suggested next lesson.

## Worked example

Source: a 400-word explainer on HTTP caching. Claim: "Cache-Control: no-store forbids
storing the response; no-cache means store it but revalidate before reuse."

- Distractor from the classic confusable: options where `no-cache` means "never cache".
- Second distractor: options where `no-store` means "store privately".
- Third distractor: "both headers do the same thing, one is deprecated".

Interpretation key:
- Choosing "no-cache means do not cache" → remediation: show that `no-cache` is a *reuse*
  restriction, walk the request/response pair, then re-ask the same item with new headers.
- Choosing "both do the same thing" → remediation: contrast `no-store` (memory and disk) with
  `no-cache` (conditional revalidation) on one diagram.

## Failure cases

- **Source is too vague to yield claims** — "use good naming" supports no discriminating
  item. Say so and ask for material with concrete assertions instead of inventing them.
- **A distractor is arguably also correct** under a different reading: an expert would dispute
  the item. Fix the stem to close the reading, or drop the item. Ambiguous items cost more
  than they measure.
- **Novice audience + jargon distractors**: options that are merely unfamiliar words test
  vocabulary, not the model. Keep distractors in the learner's language.
- **Legal/medical/financial material**: do not write diagnostic items that could be read as
  advice; keep the eval to conceptual claims and route clinical decision making to a qualified
  instructor.

## Verify

- Every item has one option a named domain expert would pick, and you can say why the other
  three are wrong in one sentence each.
- Every distractor maps to a named misconception; an unmapped distractor is filler — delete it.
- No two correct options have the same letter position across the set, and no stem is
  solvable by pattern matching (longest option, most qualified option).
- A learner who understands the material scores 100%; a learner holding the target
  misconception scores 0% on the items tagged for it.
