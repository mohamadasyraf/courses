#!/usr/bin/env python3
"""Inject or repair the troubleshooting faults defined in a lab's topology.yaml.

    python3 eve/break_fix.py lab1_lsa_types list
    python3 eve/break_fix.py lab1_lsa_types break F1-1
    python3 eve/break_fix.py lab1_lsa_types fix F1-1

'break' prints only which router was touched, not what changed - troubleshoot it yourself.
"""
import argparse
import sys

from labinv import connect, load


def push(node, lines):
    with connect(node) as conn:
        conn.send_config_set(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lab")
    ap.add_argument("action", choices=["list", "break", "fix"])
    ap.add_argument("fault", nargs="?")
    a = ap.parse_args()
    topo = load(a.lab)
    faults = {f["id"]: f for f in topo["faults"]}
    nodes = {n["name"]: n for n in topo["nodes"]}

    if a.action == "list":
        for fid in faults:
            print(fid)
        return
    if a.fault not in faults:
        sys.exit(f"unknown fault {a.fault}; choose from {list(faults)}")
    f = faults[a.fault]
    if a.action == "break":
        push(nodes[f["node"]], f["break"])
        for other, lines in (f.get("also_break") or {}).items():
            push(nodes[other], lines)
        print(f"{a.fault} injected. Read the ticket in the guide and start troubleshooting.")
    else:
        push(nodes[f["node"]], f["fix"])
        print(f"{a.fault} repaired on {f['node']}. Re-run verify_lab.py to confirm.")


if __name__ == "__main__":
    main()
