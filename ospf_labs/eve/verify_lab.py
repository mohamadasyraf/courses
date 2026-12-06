#!/usr/bin/env python3
"""Verify an OSPF lab over SSH: neighbour states + expected route codes per stage.

    python3 eve/verify_lab.py lab1_lsa_types                 # checks for the base config
    python3 eve/verify_lab.py lab2_stub_areas --stage final  # checks after the main tasks

Credentials default to admin / cisco123 (override with LAB_USER / LAB_PASS).
"""
import argparse
import re
import sys

from labinv import connect, load

ROUTE_RE = re.compile(r"^(O\*?\s?(?:IA|E1|E2|N1|N2)?)\s+(\d+(?:\.\d+){3})")


def parse_ospf_routes(text):
    """Return {prefix: code} from 'show ip route ospf' (code normalised without spaces, e.g. 'OIA', 'O*N2')."""
    routes = {}
    for line in text.splitlines():
        m = ROUTE_RE.match(line)
        if m:
            routes[m.group(2)] = m.group(1).replace(" ", "")
    return routes


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lab")
    ap.add_argument("--stage", default="base", choices=["base", "final"])
    a = ap.parse_args()
    topo = load(a.lab)
    checks = topo["checks"][a.stage]
    nodes = {n["name"]: n for n in topo["nodes"]}

    passed = total = 0
    for name, node in nodes.items():
        try:
            conn = connect(node)
        except Exception as e:  # noqa: BLE001 - report and continue with the next router
            print(f"[{name}] cannot connect to {node['mgmt_ip']}: {e}")
            total += 1
            continue
        with conn:
            nbr = conn.send_command("show ip ospf neighbor")
            full = re.findall(r"^(\d+\.\d+\.\d+\.\d+)\s+\d+\s+FULL", nbr, re.M)
            print(f"[{name}] neighbours FULL: {len(full)}   ({', '.join(full) or 'none'})")
            routes = parse_ospf_routes(conn.send_command("show ip route ospf"))
        for c in [c for c in checks if c["node"] == name]:
            total += 1
            got = routes.get(c["prefix"])
            want = c["code"].replace(" ", "") if c["code"] else None
            ok = got == want
            passed += ok
            print(f"  {'PASS' if ok else 'FAIL'}  {c['prefix']:<15} expected {c['code'] or 'ABSENT':<7} "
                  f"got {got or 'ABSENT'}")
    print(f"\nRESULT: {passed}/{total} checks passed")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
