#!/usr/bin/env python3
"""Loan payoff with and without an extra monthly payment."""
import argparse
import json


def payment(principal, apr_pct, months):
    r = apr_pct / 100 / 12
    if r == 0:
        return principal / months
    return principal * r / (1 - (1 + r) ** -months)


def amortize(principal, apr_pct, pay, extra=0.0):
    r = apr_pct / 100 / 12
    bal, interest, months = principal, 0.0, 0
    while bal > 1e-9:
        interest += bal * r
        bal = bal * (1 + r) - (pay + extra)
        months += 1
        if months > 1000:
            raise ValueError("loan never paid off: payment too low")
    return {"months": months, "interest": interest, "total": principal + interest}


def compare(principal, apr_pct, months, extra):
    if min(principal, months) <= 0 or apr_pct < 0 or extra < 0:
        raise ValueError("principal and months must be > 0; apr and extra must be >= 0")
    base_pay = payment(principal, apr_pct, months)
    base = amortize(principal, apr_pct, base_pay)
    if extra >= base_pay * 0.99 and extra > 0 and base["months"] <= 1:
        raise ValueError("extra payment is not a valid scenario")
    with_extra = amortize(principal, apr_pct, base_pay, extra)
    return {"monthly_payment": base_pay, "base": base, "with_extra": with_extra,
            "months_saved": base["months"] - with_extra["months"],
            "interest_saved": base["interest"] - with_extra["interest"]}


def report(r, principal, apr, months, extra):
    print(f"loan {principal:,.0f} at {apr:g} % for {months} months, extra {extra:,.0f}/month")
    print(f"monthly payment   {r['monthly_payment']:,.2f}")
    print(f"base              {r['base']['months']} months, interest {r['base']['interest']:,.0f}")
    print(f"with extra        {r['with_extra']['months']} months "
          f"({r['with_extra']['months']/12:.1f} yrs), interest {r['with_extra']['interest']:,.0f}")
    print(f"saved             {r['months_saved']} months ({r['months_saved']/12:.1f} yrs), "
          f"{r['interest_saved']:,.0f} interest")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    assert abs(payment(200_000, 6, 360) - 1199.10) < 0.01
    r = compare(200_000, 6, 360, 200)
    assert r["base"]["months"] == 360, r["base"]
    assert r["with_extra"]["months"] == 252 and r["interest_saved"] > 70_000, r
    assert compare(200_000, 6, 360, 0)["months_saved"] == 0
    assert abs(payment(12_000, 0, 12) - 1000) < 1e-9
    try:
        compare(-1, 6, 360, 0)
    except ValueError:
        pass
    else:
        raise AssertionError("negative principal not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--principal", type=float)
    ap.add_argument("--apr", type=float, help="annual percent rate")
    ap.add_argument("--months", type=int, help="original term")
    ap.add_argument("--extra", type=float, default=0.0, help="extra paid every month")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.principal is None or a.apr is None or not a.months:
        ap.error("--principal, --apr and --months are required")
    r = compare(a.principal, a.apr, a.months, a.extra)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r, a.principal, a.apr, a.months, a.extra)


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
