# Repair backlog

Tracked until every box is ticked; production pauses meanwhile. One commit per item.

- [x] 1. date-range-gap-finder month drift — `expected_dates()` anchors on first date's day; self-test 01-31/02-28/03-31/04-30 → 0 gaps; SKILL.md note corrected
- [x] 2. Missing `examples/` files: csv-delimiter-sniff, event-log-period-finder, fk-candidate-finder, numeric-column-type, primary-key-candidate, inter-rater-kappa, office-metadata-scrubber, dialogue-tag-ratio, passive-voice-scan — one realistic `examples/` file per skill, documented command now points at it, output block pasted from a real run. csv-delimiter-sniff: fixed encoding always reporting `utf-8-sig` and quote char detection (`'` on files that only use `"`), self-test extended. validate_skills.py now checks `examples/` references too.
- [ ] 3. Missing-file handling: one-line error + exit 2, no traceback, every script
- [ ] 4. Real example output: obj-mesh-sanity, env-var-audit, ssh-key-inventory
- [ ] 5. tools/check_examples.py (explicit SKIP table, never silent)
- [ ] 6. Near-duplicate pairs: recipe-batch-scaler/recipe-scale-convert, cron-window-audit/crontab-schedule-audit, dns-mail-audit/email-auth-record-check, color-contrast-tokens/theme-contrast-matrix
- [ ] 7. MIT LICENSE + GitHub Actions (validate, catalog --check, self-tests, check_examples)
