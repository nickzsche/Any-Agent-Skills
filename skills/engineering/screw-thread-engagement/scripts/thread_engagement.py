#!/usr/bin/env python3
"""Thread engagement check: engaged threads and length-to-diameter ratio."""
import argparse
import json

# minimum engagement length as a multiple of the screw major diameter,
# keyed by the material of the INTERNAL (tapped) thread
MIN_RATIO = {"steel": 1.0, "stainless": 1.0, "titanium": 1.0, "brass": 1.5,
             "aluminum": 2.0, "plastic": 2.5}


def engagement(diameter, pitch, length, material):
    material = material.lower()
    if material not in MIN_RATIO:
        raise ValueError(f"material must be one of {', '.join(sorted(MIN_RATIO))}")
    if min(diameter, pitch, length) <= 0:
        raise ValueError("diameter, pitch and length must be > 0")
    ratio = length / diameter
    need = MIN_RATIO[material]
    threads = length / pitch
    warns = []
    if ratio < need:
        warns.append(f"engagement {ratio:.2f}xD < {need:g}xD for {material}")
    if threads < 6:
        warns.append(f"only {threads:.1f} engaged threads (6 is a practical minimum)")
    return {"ratio": ratio, "required_ratio": need, "threads": threads, "warnings": warns,
            "ok": not warns}


def report(d, p, l, m):
    r = engagement(d, p, l, m)
    print(f"M{d:g} x {p:g} screw, {l:g} mm engaged in {m.lower()}")
    print(f"engaged threads   {r['threads']:.1f}")
    print(f"engagement       {r['ratio']:.2f} x D  (min {r['required_ratio']:g} x D for {m.lower()})")
    print("; ".join(r["warnings"]) if r["warnings"] else "OK")
    return r


def self_test():
    r = engagement(6, 1.0, 12, "aluminum")
    assert r["ok"] and abs(r["threads"] - 12) < 1e-9, r
    r = engagement(6, 1.0, 6, "aluminum")
    assert any("2xD" in w for w in r["warnings"]), r
    assert engagement(6, 1.0, 6, "steel")["ok"], "steel needs only 1xD"
    assert any("threads" in w for w in engagement(6, 1.25, 5, "steel")["warnings"])
    try:
        engagement(6, 1.0, 6, "wood")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown material not rejected")
    print("self-test ok")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--diameter-mm", type=float, help="major diameter")
    ap.add_argument("--pitch-mm", type=float, help="thread pitch")
    ap.add_argument("--engaged-mm", type=float, help="length of thread engagement")
    ap.add_argument("--material", default="steel", help="internal thread material")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not all((a.diameter_mm, a.pitch_mm, a.engaged_mm)):
        ap.error("--diameter-mm, --pitch-mm and --engaged-mm are required")
    if a.json:
        print(json.dumps(engagement(a.diameter_mm, a.pitch_mm, a.engaged_mm, a.material), indent=2))
    else:
        report(a.diameter_mm, a.pitch_mm, a.engaged_mm, a.material)


if __name__ == "__main__":
    raise SystemExit(main())
