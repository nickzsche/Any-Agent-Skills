---
name: password-policy-score
description: Use when reviewing an organisation's password rules, not individual passwords, and you need a score plus the specific weaknesses such as short minimum length, no lockout or no MFA.
---

# Password Policy Score

Scores a password *policy* (minimum length, character classes, history, lockout, rotation, MFA)
out of 100 and lists the weaknesses. Also prints the worst-case entropy implied by the minimum
length and the allowed alphabet.

## When to use

- Reviewing an Active Directory or identity-provider password policy before an audit.
- Comparing a proposed policy against a baseline.
- Explaining to management why "90-day rotation, 8 characters" is weaker than it sounds.

Not for: judging individual passwords (use a breach-list check), passkeys or hardware keys,
or account recovery design.

## Inputs

- `--min-length`: minimum password length, default 8.
- `--require-upper`, `--require-digit`, `--require-symbol`: class requirements.
- `--history`: number of previous passwords that are blocked, default 0.
- `--lockout`: failed attempts before lockout, default 0.
- `--max-age`: forced rotation in days; omit for no rotation (preferred with breach checks).
- `--mfa`: set when MFA is enforced.

## Steps

1. **Read** the policy from the identity provider's admin console.
2. **Run**:

   ```bash
   python3 scripts/password_policy_score.py --min-length 12 --require-upper --require-digit --require-symbol --history 5 --lockout 5 --mfa
   ```

3. **Fix** the listed weaknesses in order; rerun until the score is at least 60, ideally 100.

## Expected output

```
Min-length worst-case entropy: 78.7 bits
Policy score: 100/100
  (no weaknesses found)
```

Exit status: 0 when the score is at least 60, 1 below, 2 on bad input.

## Worked example

```bash
$ python3 scripts/password_policy_score.py --min-length 8
Min-length worst-case entropy: 37.6 bits
Policy score: 32/100
  - min length 8 < 12
  - missing character-class requirement(s)
  - password history 0 < 5
  - lockout threshold 0 < 5 attempts
  - no MFA: a stolen password is fully usable
$ echo $?
1
```

A default 8-character policy with nothing else scores 32. Adding the three class requirements,
history 5, lockout 5 and MFA raises it to 84; raising `--min-length` to 12 adds the last 16
points for 100.

## Failure cases

- **Rotation note is informational**: `--max-age 90` prints a note but does not lower the score;
  the evidence against forced rotation is behavioural, not mathematical.
- **Length dominates**: a 20-character lowercase-only policy scores 40 on length alone but
  still misses class, history, lockout and MFA points.
- **Negative values**: `--lockout -1` → exit 2.
- **Worst-case entropy**: it assumes a uniformly random password; humans pick words, so real
  entropy is far lower and MFA carries the weight.

## Verify

```bash
python3 scripts/password_policy_score.py --self-test
```

Asserts a 100-point policy, the 8-character default with five weaknesses, that rotation does
not deduct, and the entropy figures.
