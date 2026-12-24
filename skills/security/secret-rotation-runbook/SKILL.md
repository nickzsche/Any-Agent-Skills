---
name: secret-rotation-runbook
description: Use when a credential is exposed, an employee leaves, or a key hits its rotation date and you must swap it without an outage. Builds an ordered rotation plan with dependency checks, verification commands and a rollback point per step.
---

# Secret Rotation Runbook

Rotation fails for organisational reasons, not cryptographic ones: a forgotten consumer,
a service that reads the key only at boot, a test that breaks the day after. This skill
turns "rotate the key" into an ordered sequence with verification between steps.

## When to use

- A key/token was committed, leaked or pasted into a chat and must be replaced now.
- Someone left the team and shared credentials must be revoked.
- A certificate or API key is near expiry and the rotation window is planned.
- An incident review asked "how fast could we rotate X?" — write the answer down once.

Not for: designing a secrets management system, or rotating credentials you do not own
(third-party consoles you cannot access). Not a substitute for the provider's own docs.

## Inputs

- The secret's identity: which provider, which account, which scope, where it is stored.
- The consumers: services, CI jobs, developer machines, config files that read it.
- Whether the provider supports **overlapping** credentials (two valid keys at once).

## Steps

1. **Enumerate consumers before touching anything.** Grep the codebase, list CI secrets,
   check deploy manifests, check cron/worker config, ask the two people who might have it
   locally. Write the list; an unlisted consumer is an outage.
2. **Note the provider's rotation model**:
   - *Overlapping keys* (AWS access keys, Stripe restricted keys, most cloud providers):
     create the new one, deploy, verify, then revoke the old.
   - *Single-value secrets* (a database password, a shared HMAC secret): rotation means
     downtime or a dual-accept window. Plan which one, and for how long.
3. **Decide the order**: new secret created → stored in the secret manager → consumers
   updated one at a time → each consumer restarted/redeployed (and *verified*) → old secret
   revoked → verified again that nothing uses it.
4. **Verification per step** — concrete, not "check it works": the exact health endpoint,
   the exact log line, one real request. Restart order matters: a service that caches the
   secret at boot will fail until restarted, so restart immediately after updating.
5. **Rollback point per step.** Note the previous value's location (or confirm the old key
   is still valid until the revoke step). If the provider revokes instantly, the rollback
   is "restore the old secret from the backup and reissue".
6. **Revoke the old secret last, and prove it is dead**: attempt one call with the old
   credential and record the 401/403. If it still works, you have found a second valid
   credential and the rotation is incomplete.
7. **After incident-driven rotation**, widen the check: search git history, CI logs,
   container images and chat for the old value; rotating without removing the exposure
   means doing it again next week.

## Expected output

```
secret: STRIPE_RESTRICTED_KEY (live mode, read+write charges)
consumers: api (Fly secret), billing-worker (Fly secret), CI deploy job, agartha laptop (.env)

1. [overlap available] create junior key K2, scope read+write charges ONLY
2. store K2 in secret manager (path recorded), never in git
3. api: set secret, redeploy, verify GET /health + one test charge in test mode
4. billing-worker: same
5. CI: update repo secret, run deploy job, verify log "stripe: 200"
6. laptop: replace in ~/.env (permanent, no copy in shell history)
7. revoke K1, then prove: curl with K1 -> 401  (recorded)
8. history sweep: git log -S 'sk_live' -> 0 hits after force-removal / rotate again
rollback: K1 stays valid until step 7; if step 4 fails, revert api secret to K1 and stop.
```

## Worked example

A restricted Stripe key leaked in a public support ticket. Overlapping keys exist, so: new
junior key with the same narrow scope, three consumers updated and verified, old key revoked
seven minutes after the report, then a history sweep confirming the key appears only in the
closed ticket. Total exposure window: 34 minutes, no customer impact.

## Failure cases

- **Provider has no overlap** (single API secret, HMAC shared with a partner): you need a
  dual-accept window in your own code, or an agreed maintenance slot with the partner. Do
  not improvise this mid-incident — write the procedure now.
- **Secrets baked into container images.** Revoking the old key is not enough; the image
  still contains it and anyone with the image can read it. Rebuild and prune the registry
  tags, then rotate again.
- **Cached at startup**: a hot-reloading secret loader may only reload on SIGHUP or restart.
  Always verify with a real request after restart; a green health check proves nothing about
  a stale cached credential.
- **Partial scope rotation** leaves the leaked *value* valid elsewhere (e.g. you rotated the
  key but not the webhook signing secret it was paired with). Enumerate every value the
  provider issued at the same time.
- **"Rotate later"** in an incident: if the exposure is public, rotation is the containment.
  Log it, do it, then write the retro.

## Verify

- Old credential tested and rejected (recorded response code) after revocation.
- Each consumer's verification command output is captured in the ticket, not paraphrased.
- No copy of the old value remains in the repo (`git log -S`), CI config, or images.
- The consumer list in the ticket matches the list actually updated (count them).
