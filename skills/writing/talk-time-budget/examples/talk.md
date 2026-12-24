# Deploying Safely on Fridays

## Why this talk

Friday deploys have a bad reputation because failures happen when the people
who can fix them have already left. This talk is about a checklist that makes
the risk visible and small enough to accept, not about banning deploys.

## The checklist

The checklist has four parts: a deploy window with a named owner, a rollback
command tested in staging, a canary step that watches error rate for ten
minutes, and a stop rule that says who calls the rollback and how.

## Demo

```bash
./deploy.sh --dry-run
```
