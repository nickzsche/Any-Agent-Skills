# Any Agent Skills

**155 skills across 12 categories** · [Try an example](#try-an-example) · [Browse all skills](#browse-all-skills) · [Add a skill](#add-a-skill)

Give your agent a specific task and a way to check its work. Each skill is a folder with a `SKILL.md` guide, a worked example, failure cases, and verification steps. Many also include Python scripts and sample inputs.

You can use a single folder with Claude Code, Codex, Hermes, or another agent that can read local Markdown files. Scripts use the Python 3 standard library unless the skill says otherwise.

## Try an example

How much coal and wood do you need to craft **9 torches** when the recipe makes 4 at a time? The [crafting recipe tree](skills/games/crafting-recipe-tree/SKILL.md) follows each ingredient back to its raw materials and rounds up at every step.

```bash
git clone https://github.com/nickzsche/Any-Agent-Skills.git
cd Any-Agent-Skills
```

**With an agent**, open the cloned repository and give it this prompt.

> Read `skills/games/crafting-recipe-tree/SKILL.md`. Use the bundled `examples/recipes.json` in that folder to calculate the materials for 9 torches. Explain the batch rounding and run the self-test.

**From a terminal**, run the same example with Python 3.

```bash
cd skills/games/crafting-recipe-tree
python3 scripts/recipe_tree.py examples/recipes.json --item torch --count 9
python3 scripts/recipe_tree.py --self-test
```

```text
9 x torch needs:
  coal             3
  log              1
self-test ok
```

Three batches produce 12 torches and consume 3 coal and 3 sticks. One log yields 4 planks, and just one of those planks yields 4 sticks.

## Browse all skills

Choose a category to see its folders or a skill to open its instructions. To reuse a skill in another project, copy its **entire folder** so relative paths to scripts and examples still work. Run its commands from that folder unless the guide specifies another directory.

<!-- catalog:start -->
| Category | Count | Skills |
| --- | ---: | --- |
| [3D art](skills/3d-art/) | 7 | [filament print cost](skills/3d-art/filament-print-cost/SKILL.md) · [gltf primitive budget](skills/3d-art/gltf-primitive-budget/SKILL.md) · [obj mesh sanity](skills/3d-art/obj-mesh-sanity/SKILL.md) · [print time estimate](skills/3d-art/print-time-estimate/SKILL.md) · [stl watertight check](skills/3d-art/stl-watertight-check/SKILL.md) · [texture texel density](skills/3d-art/texture-texel-density/SKILL.md) · [texture vram budget](skills/3d-art/texture-vram-budget/SKILL.md) |
| [Business](skills/business/) | 13 | [break even calculator](skills/business/break-even-calculator/SKILL.md) · [cash runway projection](skills/business/cash-runway-projection/SKILL.md) · [customer lifetime value](skills/business/customer-lifetime-value/SKILL.md) · [depreciation schedule](skills/business/depreciation-schedule/SKILL.md) · [discount stack price](skills/business/discount-stack-price/SKILL.md) · [invoice aging buckets](skills/business/invoice-aging-buckets/SKILL.md) · [little law queue estimate](skills/business/little-law-queue-estimate/SKILL.md) · [meeting cost calculator](skills/business/meeting-cost-calculator/SKILL.md) · [pricing tier design](skills/business/pricing-tier-design/SKILL.md) · [proration refund calc](skills/business/proration-refund-calc/SKILL.md) · [sales commission split](skills/business/sales-commission-split/SKILL.md) · [unit economics sanity](skills/business/unit-economics-sanity/SKILL.md) · [weighted decision score](skills/business/weighted-decision-score/SKILL.md) |
| [Data](skills/data/) | 19 | [binomial confidence interval](skills/data/binomial-confidence-interval/SKILL.md) · [cohort retention table](skills/data/cohort-retention-table/SKILL.md) · [csv column profile](skills/data/csv-column-profile/SKILL.md) · [csv delimiter sniff](skills/data/csv-delimiter-sniff/SKILL.md) · [csv encoding doctor](skills/data/csv-encoding-doctor/SKILL.md) · [date coverage gaps](skills/data/date-coverage-gaps/SKILL.md) · [date range gap finder](skills/data/date-range-gap-finder/SKILL.md) · [duplicate row detector](skills/data/duplicate-row-detector/SKILL.md) · [histogram bucket builder](skills/data/histogram-bucket-builder/SKILL.md) · [json shape diff](skills/data/json-shape-diff/SKILL.md) · [jsonl validator](skills/data/jsonl-validator/SKILL.md) · [outlier iqr flag](skills/data/outlier-iqr-flag/SKILL.md) · [pivot table text](skills/data/pivot-table-text/SKILL.md) · [sql join cardinality](skills/data/sql-join-cardinality/SKILL.md) · [sqlite bloat report](skills/data/sqlite-bloat-report/SKILL.md) · [sqlite schema diff](skills/data/sqlite-schema-diff/SKILL.md) · [survey open text coding](skills/data/survey-open-text-coding/SKILL.md) · [survey sample size](skills/data/survey-sample-size/SKILL.md) · [timestamp offset audit](skills/data/timestamp-offset-audit/SKILL.md) |
| [Design](skills/design/) | 13 | [alt text audit](skills/design/alt-text-audit/SKILL.md) · [color contrast tokens](skills/design/color-contrast-tokens/SKILL.md) · [css spacing audit](skills/design/css-spacing-audit/SKILL.md) · [css unused selectors](skills/design/css-unused-selectors/SKILL.md) · [fluid type clamp](skills/design/fluid-type-clamp/SKILL.md) · [focus ring audit](skills/design/focus-ring-audit/SKILL.md) · [image size budget](skills/design/image-size-budget/SKILL.md) · [reduced motion audit](skills/design/reduced-motion-audit/SKILL.md) · [shadow elevation tokens](skills/design/shadow-elevation-tokens/SKILL.md) · [svg icon audit](skills/design/svg-icon-audit/SKILL.md) · [tap target size audit](skills/design/tap-target-size-audit/SKILL.md) · [theme contrast matrix](skills/design/theme-contrast-matrix/SKILL.md) · [type scale generator](skills/design/type-scale-generator/SKILL.md) |
| [DevOps](skills/devops/) | 11 | [backup retention math](skills/devops/backup-retention-math/SKILL.md) · [compose healthcheck audit](skills/devops/compose-healthcheck-audit/SKILL.md) · [cron window audit](skills/devops/cron-window-audit/SKILL.md) · [crontab schedule audit](skills/devops/crontab-schedule-audit/SKILL.md) · [dns mail audit](skills/devops/dns-mail-audit/SKILL.md) · [dns ttl rollover](skills/devops/dns-ttl-rollover/SKILL.md) · [dockerignore audit](skills/devops/dockerignore-audit/SKILL.md) · [log redaction scan](skills/devops/log-redaction-scan/SKILL.md) · [log volume forecast](skills/devops/log-volume-forecast/SKILL.md) · [ssh config audit](skills/devops/ssh-config-audit/SKILL.md) · [systemd unit lint](skills/devops/systemd-unit-lint/SKILL.md) |
| [Education](skills/education/) | 12 | [attendance threshold check](skills/education/attendance-threshold-check/SKILL.md) · [exam study plan](skills/education/exam-study-plan/SKILL.md) · [flashcard spacing schedule](skills/education/flashcard-spacing-schedule/SKILL.md) · [glossary from source](skills/education/glossary-from-source/SKILL.md) · [grade curve compare](skills/education/grade-curve-compare/SKILL.md) · [item difficulty discrimination](skills/education/item-difficulty-discrimination/SKILL.md) · [misconception quiz builder](skills/education/misconception-quiz-builder/SKILL.md) · [quiz shuffle copies](skills/education/quiz-shuffle-copies/SKILL.md) · [review schedule builder](skills/education/review-schedule-builder/SKILL.md) · [rubric grader reconcile](skills/education/rubric-grader-reconcile/SKILL.md) · [rubric score normalize](skills/education/rubric-score-normalize/SKILL.md) · [syllabus time budget](skills/education/syllabus-time-budget/SKILL.md) |
| [Engineering](skills/engineering/) | 13 | [battery runtime estimate](skills/engineering/battery-runtime-estimate/SKILL.md) · [beam deflection check](skills/engineering/beam-deflection-check/SKILL.md) · [cut list planner](skills/engineering/cut-list-planner/SKILL.md) · [gear ratio speed](skills/engineering/gear-ratio-speed/SKILL.md) · [heatsink thermal resistance](skills/engineering/heatsink-thermal-resistance/SKILL.md) · [led current resistor](skills/engineering/led-current-resistor/SKILL.md) · [pipe flow check](skills/engineering/pipe-flow-check/SKILL.md) · [pulley belt length](skills/engineering/pulley-belt-length/SKILL.md) · [solar array sizing](skills/engineering/solar-array-sizing/SKILL.md) · [spring rate calculator](skills/engineering/spring-rate-calculator/SKILL.md) · [subnet plan check](skills/engineering/subnet-plan-check/SKILL.md) · [tolerance stackup](skills/engineering/tolerance-stackup/SKILL.md) · [wire voltage drop](skills/engineering/wire-voltage-drop/SKILL.md) |
| [Everyday](skills/everyday/) | 16 | [bill dispute letter](skills/everyday/bill-dispute-letter/SKILL.md) · [coffee brew ratio](skills/everyday/coffee-brew-ratio/SKILL.md) · [fuel trip cost](skills/everyday/fuel-trip-cost/SKILL.md) · [home inventory ledger](skills/everyday/home-inventory-ledger/SKILL.md) · [moving box estimate](skills/everyday/moving-box-estimate/SKILL.md) · [paint coverage estimate](skills/everyday/paint-coverage-estimate/SKILL.md) · [plant watering schedule](skills/everyday/plant-watering-schedule/SKILL.md) · [recipe batch scaler](skills/everyday/recipe-batch-scaler/SKILL.md) · [recipe scale convert](skills/everyday/recipe-scale-convert/SKILL.md) · [recurring charge detector](skills/everyday/recurring-charge-detector/SKILL.md) · [restaurant bill split](skills/everyday/restaurant-bill-split/SKILL.md) · [timezone meeting window](skills/everyday/timezone-meeting-window/SKILL.md) · [tire pressure temperature](skills/everyday/tire-pressure-temperature/SKILL.md) · [unit price compare](skills/everyday/unit-price-compare/SKILL.md) · [utility bill compare](skills/everyday/utility-bill-compare/SKILL.md) · [warranty expiry tracker](skills/everyday/warranty-expiry-tracker/SKILL.md) |
| [Games](skills/games/) | 11 | [card draw probability](skills/games/card-draw-probability/SKILL.md) · [crafting recipe tree](skills/games/crafting-recipe-tree/SKILL.md) · [dice probability exact](skills/games/dice-probability-exact/SKILL.md) · [hex map distance](skills/games/hex-map-distance/SKILL.md) · [initiative order sort](skills/games/initiative-order-sort/SKILL.md) · [loot table odds](skills/games/loot-table-odds/SKILL.md) · [playtest feedback synthesis](skills/games/playtest-feedback-synthesis/SKILL.md) · [speedrun split delta](skills/games/speedrun-split-delta/SKILL.md) · [weighted encounter table](skills/games/weighted-encounter-table/SKILL.md) · [wordle elimination score](skills/games/wordle-elimination-score/SKILL.md) · [xp level curve](skills/games/xp-level-curve/SKILL.md) |
| [Security](skills/security/) | 10 | [cookie attribute check](skills/security/cookie-attribute-check/SKILL.md) · [email auth record check](skills/security/email-auth-record-check/SKILL.md) · [firewall rule shadow](skills/security/firewall-rule-shadow/SKILL.md) · [hash algorithm audit](skills/security/hash-algorithm-audit/SKILL.md) · [jwt inspect unverified](skills/security/jwt-inspect-unverified/SKILL.md) · [password policy score](skills/security/password-policy-score/SKILL.md) · [permission bit audit](skills/security/permission-bit-audit/SKILL.md) · [secret rotation runbook](skills/security/secret-rotation-runbook/SKILL.md) · [security header check](skills/security/security-header-check/SKILL.md) · [ssh key inventory](skills/security/ssh-key-inventory/SKILL.md) |
| [Software](skills/software/) | 17 | [api compatibility review](skills/software/api-compatibility-review/SKILL.md) · [commit message lint](skills/software/commit-message-lint/SKILL.md) · [dependency upgrade triage](skills/software/dependency-upgrade-triage/SKILL.md) · [env var audit](skills/software/env-var-audit/SKILL.md) · [feature flag inventory](skills/software/feature-flag-inventory/SKILL.md) · [import cycle detector](skills/software/import-cycle-detector/SKILL.md) · [junit flaky detector](skills/software/junit-flaky-detector/SKILL.md) · [license header audit](skills/software/license-header-audit/SKILL.md) · [lockfile drift check](skills/software/lockfile-drift-check/SKILL.md) · [migration rollback plan](skills/software/migration-rollback-plan/SKILL.md) · [regex backtracking check](skills/software/regex-backtracking-check/SKILL.md) · [retry backoff schedule](skills/software/retry-backoff-schedule/SKILL.md) · [semver bump suggest](skills/software/semver-bump-suggest/SKILL.md) · [stack trace fingerprint](skills/software/stack-trace-fingerprint/SKILL.md) · [string edit distance](skills/software/string-edit-distance/SKILL.md) · [todo age report](skills/software/todo-age-report/SKILL.md) · [webhook signature verify](skills/software/webhook-signature-verify/SKILL.md) |
| [Writing](skills/writing/) | 13 | [acronym first use](skills/writing/acronym-first-use/SKILL.md) · [changelog from commits](skills/writing/changelog-from-commits/SKILL.md) · [docs tone profile](skills/writing/docs-tone-profile/SKILL.md) · [headline length check](skills/writing/headline-length-check/SKILL.md) · [numeral style check](skills/writing/numeral-style-check/SKILL.md) · [passive voice scan](skills/writing/passive-voice-scan/SKILL.md) · [readability grade check](skills/writing/readability-grade-check/SKILL.md) · [reading time estimate](skills/writing/reading-time-estimate/SKILL.md) · [sentence clarity scan](skills/writing/sentence-clarity-scan/SKILL.md) · [sentence opener variety](skills/writing/sentence-opener-variety/SKILL.md) · [talk time budget](skills/writing/talk-time-budget/SKILL.md) · [weasel word scan](skills/writing/weasel-word-scan/SKILL.md) · [word budget per section](skills/writing/word-budget-per-section/SKILL.md) |
<!-- catalog:end -->

## Add a skill

1. Create `skills/<category>/<skill-name>/SKILL.md`. Pick a unique lowercase name with hyphens and use the same name in the frontmatter.
2. Start the description with `Use when` and describe the task in terms a user would recognize.
3. Include **When to use**, **Inputs**, **Steps**, **Expected output**, **Worked example**, **Failure cases**, and **Verify**. Show what a correct result looks like and how to spot a bad one.
4. Put helpers in `scripts/` and sample inputs in `examples/`. Run the example and verification steps before submitting.

From the repository root, run the [validator](tools/validate_skills.py).

```bash
python3 tools/validate_skills.py
```

Use `--json` for machine-readable results. The validator checks names, descriptions, required section markers, referenced script paths, and common secret patterns. Run each skill’s own verification steps separately to check its behavior.
