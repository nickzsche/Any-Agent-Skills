#!/usr/bin/env python3
"""D&D 5e average damage per round: hit chance, crit chance, advantage."""
import argparse
import json
import re

DICE = re.compile(r"^(\d*)d(\d+)([+-]\d+)?$")


def parse_dice(s):
    s = s.replace(" ", "").lower()
    m = DICE.match(s)
    if not m:
        raise ValueError(f"cannot parse damage {s!r}; use NdM+K, e.g. 2d6+3")
    n = int(m.group(1) or 1)
    die = int(m.group(2))
    mod = int(m.group(3) or 0)
    if n < 1 or die < 2 or n > 100:
        raise ValueError("need 1-100 dice of at least d2")
    return n, die, mod


def avg_damage(n, die, mod, crit=False):
    per = (die + 1) / 2 * (2 if crit else 1)
    return n * per + mod


def hit_chance(bonus, ac, crit_lower=20, mode="normal"):
    p = (21 - (ac - bonus)) / 20.0
    p = min(max(p, 0.05), 0.95)
    c = (21 - crit_lower) / 20.0
    c = min(c, p)
    if mode == "advantage":
        p = 1 - (1 - p) ** 2
        c = 1 - (1 - c) ** 2
    elif mode == "disadvantage":
        p = p * p
        c = c * c
    elif mode != "normal":
        raise ValueError("mode must be normal, advantage or disadvantage")
    return p, min(c, p)


def dpr(bonus, ac, damage, mode="normal", crit_lower=20):
    n, die, mod = parse_dice(damage)
    p, c = hit_chance(bonus, ac, crit_lower, mode)
    normal = avg_damage(n, die, mod)
    crit = avg_damage(n, die, mod, crit=True)
    return {"hit_pct": p * 100, "crit_pct": c * 100, "avg_hit": normal,
            "avg_crit": crit, "dpr": (p - c) * normal + c * crit}


def report(r, args):
    print(f"attack +{args.bonus:g} vs AC {args.ac:g} ({args.mode}), damage {args.damage}")
    print(f"hit chance        {r['hit_pct']:.1f} %  (crit {r['crit_pct']:.1f} %)")
    print(f"avg damage        {r['avg_hit']:.2f} hit / {r['avg_crit']:.2f} crit")
    print(f"DPR               {r['dpr']:.2f}")


def self_test():
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    r = dpr(5, 15, "1d8+3")
    assert abs(r["hit_pct"] - 55) < 1e-9 and abs(r["crit_pct"] - 5) < 1e-9, r
    assert abs(r["dpr"] - 4.35) < 1e-9, r   # 0.50*7.5 + 0.05*12
    a = dpr(5, 15, "1d8+3", "advantage")["dpr"]
    d = dpr(5, 15, "1d8+3", "disadvantage")["dpr"]
    assert d < r["dpr"] < a, (a, r["dpr"], d)
    assert dpr(5, 15, "1d8+3", crit_lower=19)["crit_pct"] > r["crit_pct"]
    assert dpr(20, 1, "1d8")["hit_pct"] == 95 and dpr(-5, 40, "1d8")["hit_pct"] == 5
    assert parse_dice("2d6") == (2, 6, 0) and parse_dice("d4-1") == (1, 4, -1)
    for bad in ("1d8+3+1", "abc", "0d6"):
        try:
            parse_dice(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{bad} not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--bonus", type=float, help="attack bonus")
    ap.add_argument("--ac", type=float, help="target AC")
    ap.add_argument("--damage", help="NdM+K, e.g. 1d8+3 or 2d6")
    ap.add_argument("--mode", choices=["normal", "advantage", "disadvantage"], default="normal")
    ap.add_argument("--crit-lower", type=int, default=20, help="d20 result that counts as a crit")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.bonus is None or a.ac is None or not a.damage:
        ap.error("--bonus, --ac and --damage are required")
    r = dpr(a.bonus, a.ac, a.damage, a.mode, a.crit_lower)
    if a.json:
        print(json.dumps(r, indent=2))
    else:
        report(r, a)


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
