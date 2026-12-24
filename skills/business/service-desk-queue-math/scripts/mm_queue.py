#!/usr/bin/env python3
"""Expected wait and queue length for an M/M/c queue (call center, help desk, checkout).

Usage: python3 mm_queue.py --servers 2 --arrival 12 --service 6 [--json]

--arrival and --service are mean rates per hour (Poisson arrivals, exponential
service time, one queue). Outputs utilisation, expected wait in queue, expected
time in system and expected queue length. Does not model priority queues,
 abandonment or non-exponential service times.
"""
from __future__ import annotations

import argparse
import json
import math


def erlang_c(c: int, a: float) -> float:
    """Probability an arriving customer must wait (Erlang-C formula)."""
    rho = a / c
    if rho >= 1:
        raise ValueError("offered load exceeds capacity; queue never drains")
    s = sum(a ** k / math.factorial(k) for k in range(c))
    top = a ** c / (math.factorial(c) * (1 - rho))
    return top / (s + top)


def mm_queue(servers: int, arrival: float, service: float) -> dict:
    if servers < 1:
        raise ValueError("servers must be >= 1")
    if arrival <= 0 or service <= 0:
        raise ValueError("arrival and service rates must be positive")
    a = arrival / service
    rho = servers and a / servers
    pc = erlang_c(servers, a)
    wq = pc / (servers * service - arrival)  # hours in queue
    ws = wq + 1 / service
    return {
        "servers": servers,
        "utilization": rho,
        "offered_load_erlangs": a,
        "p_wait": pc,
        "w_queue_min": wq * 60,
        "w_system_min": ws * 60,
        "l_queue": arrival * wq,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--servers", type=int, required=True)
    ap.add_argument("--arrival", type=float, required=True, help="customers per hour")
    ap.add_argument("--service", type=float, required=True, help="customers one server handles per hour")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = mm_queue(a.servers, a.arrival, a.service)
    if a.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"M/M/{r['servers']} queue (rates per hour)")
    print(f"utilization        {r['utilization']:.1%}")
    print(f"P(wait)            {r['p_wait']:.1%}")
    print(f"wait in queue      {r['w_queue_min']:.1f} min")
    print(f"time in system     {r['w_system_min']:.1f} min")
    print(f"queue length       {r['l_queue']:.2f} customers")
    return 0


def _self_test() -> None:
    assert _file_error(FileNotFoundError(2, "No such file or directory", "missing.csv"), out=__import__("io").StringIO()) == 2
    # M/M/1 closed form: Wq = rho / (mu - lambda)
    r = mm_queue(1, 12, 20)
    assert abs(r["w_queue_min"] - (0.6 / 8) * 60) < 1e-9, r
    assert abs(r["p_wait"] - 0.6) < 1e-9
    r = mm_queue(2, 12, 20)
    assert abs(r["utilization"] - 0.3) < 1e-12
    assert 0 < r["w_queue_min"] < (0.6 / 8) * 60  # 2 servers beat 1
    try:
        mm_queue(1, 12, 6)
    except ValueError:
        pass
    else:
        raise AssertionError("overload must raise")
    print("mm_queue self-test ok")


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    import sys
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        import sys

        if "--self-test" in sys.argv:
            _self_test()
        else:
            raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
