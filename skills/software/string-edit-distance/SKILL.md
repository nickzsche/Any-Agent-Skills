---
name: string-edit-distance
description: Use when two strings, names, gene sequences or user inputs need a similarity score or the exact edit script (insertions, deletions, substitutions) between them, as in fuzzy matching, typo detection or diff explanation.
---

# String Edit Distance

Levenshtein distance counts the single-character edits that turn one string into another.
This also prints the actual script and a 0–100% similarity ratio, so you can explain why
two values matched or did not.

## When to use

- Fuzzy-matching a user-typed name against a list (customers, products, stations).
- Deciding whether two log lines or two function names are near-duplicates.
- Explaining a diff at character level for short strings.
- Building a typo-tolerant lookup and tuning its threshold.

Not for: long documents (use a line diff; this is O(n·m) in memory), or semantic
similarity ("car" vs "automobile" is a distance of 10 — use embeddings).

## Inputs

- Two positional strings. Quote them to protect spaces.
- `--show-script` to list the edits.

## Steps

1. **Normalise both sides** first: lowercase, strip, collapse whitespace; otherwise case
   differences inflate the distance.
2. **Run**:

   ```bash
   python3 scripts/edit_distance.py "kitten" "sitting" --show-script
   ```

3. **Pick a threshold** on the similarity ratio, not the raw distance: 0.85 and above is
   usually "same", below 0.7 "different". Tune on real pairs.
4. **For a list of candidates**, run the script per candidate in a shell loop and keep the
   highest similarity; the `--show-script` output tells you which characters differ.

## Expected output

```
Edit distance: 3
Similarity:    57.1%
Script:
  substitute 'k' -> 's' at 0
  substitute 'e' -> 'i' at 4
  insert 'g' at 6
```

Exit status: 0 on success, 2 on usage error (missing strings).

## Worked example

```bash
$ python3 scripts/edit_distance.py "kitten" "sitting" --show-script
Edit distance: 3
Similarity:    57.1%
Script:
  substitute 'k' -> 's' at 0
  substitute 'e' -> 'i' at 4
  insert 'g' at 6
```

Three edits out of a seven-character maximum gives 1 − 3/7 = 57.1%. Compare
`"Istanbul"` and `"Instanbul"`: distance 1, similarity 88.9% — a clear typo match.

## Failure cases

- **Case and whitespace**: `"Ankara"` vs `"ankara "` is distance 2 with a trailing space;
  normalise first.
- **Empty vs empty**: similarity is defined as 100%; empty vs anything is the length of
  the other string.
- **Long strings**: a 10,000-character pair allocates a 100M-cell table and will hang or
  run out of memory. Use a line diff for files.
- **Threshold too loose**: at 70% "smith" matches "smite"; check real pairs before
  trusting a fuzzy lookup.

## Verify

```bash
python3 scripts/edit_distance.py --self-test
```

Asserts distance 3 and the exact script for kitten → sitting, distance 2 for flaw → lawn,
3 for empty ↔ abc, similarity 57.1% and 100% for identical and empty pairs.
