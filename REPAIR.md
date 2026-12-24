# Repair backlog

Tracked until every box is ticked; production pauses meanwhile. One commit per item.

- [x] 1. date-range-gap-finder month drift — `expected_dates()` anchors on first date's day; self-test 01-31/02-28/03-31/04-30 → 0 gaps; SKILL.md note corrected
- [x] 2. Missing `examples/` files: csv-delimiter-sniff, event-log-period-finder, fk-candidate-finder, numeric-column-type, primary-key-candidate, inter-rater-kappa, office-metadata-scrubber, dialogue-tag-ratio, passive-voice-scan — one realistic `examples/` file per skill, documented command now points at it, output block pasted from a real run. csv-delimiter-sniff: fixed encoding always reporting `utf-8-sig` and quote char detection (`'` on files that only use `"`), self-test extended. validate_skills.py now checks `examples/` references too.
- [x] 3. Missing-file handling: every `scripts/*.py` wraps its `__main__` in `try/except OSError` -> `error: <file>: <reason>` (exit 2) via a shared `_file_error()` helper; each self-test asserts the helper. Real bugs fixed on the way: hash-algorithm-audit and env-var-audit `--example` returned success on a missing file; css-specificity-score `--list` printed a selector instead of erroring; office-metadata-scrubber/pk_candidate exited 1 with a bare message; dns-mail-audit self-test did a live DNS lookup (40 s, hung offline) -> now injects an offline lookup (0.05 s). `validate_skills.py` now probes every script with a missing file (explicit SKIP list for scripts whose positional arg is not a path).
- [ ] 4. Real example output: obj-mesh-sanity, env-var-audit, ssh-key-inventory
- [ ] 5. tools/check_examples.py (explicit SKIP table, never silent)
- [ ] 6. Near-duplicate pairs: recipe-batch-scaler/recipe-scale-convert, cron-window-audit/crontab-schedule-audit, dns-mail-audit/email-auth-record-check, color-contrast-tokens/theme-contrast-matrix
- [ ] 7. MIT LICENSE + GitHub Actions (validate, catalog --check, self-tests, check_examples)
