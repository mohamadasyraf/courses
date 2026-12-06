#!/usr/bin/env python3
"""Create an OSPF lab in GNS3 through its REST API (v2), from <lab_dir>/topology.yaml.

Same labs, same IOS configs as the EVE-NG version - only the builder differs.

Usage:
    export GNS3_URL=http://127.0.0.1:3080            # GNS3 server (the GUI's local server by default)
    export GNS3_USER=admin GNS3_PASS=...             # only if server auth is enabled
    export GNS3_IOU_TEMPLATE='IOU L3'                # optional, else the first IOU template found
    export GNS3_CLOUD_IFACE=eth0                     # optional: interface the MGMT cloud bridges to
    python3 gns3/build_lab.py lab1_lsa_types [--start] [--recreate]

Mapping from EVE-NG:
    IOL node            -> IOU node from your IOU template
    multi-access bridge -> GNS3 built-in Ethernet switch (Lab 1's area-0 LAN)
    pnet0 cloud         -> "MGMT-SW" Ethernet switch + Cloud node bound to GNS3_CLOUD_IFACE
Idempotent: an existing project with the same name is left untouched unless --recreate.
"""
import argparse
import os
import sys
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent


def iou_port(ifname):
    """IOU Ethernet<adapter>/<port> -> GNS3 (adapter_number, port_number)."""
    adapter, port = ifname.replace("Ethernet", "").split("/")
    return int(adapter), int(port)


class Gns3:
    def __init__(self, url, user=None, password=None):
        self.base = url.rstrip("/") + "/v2"
        self.s = requests.Session()
        if user:
            self.s.auth = (user, password or "")

    def call(self, method, path, ok=(200, 201, 204), **kw):
        r = self.s.request(method, self.base + path, timeout=60, **kw)
        if r.status_code not in ok:
            raise RuntimeError(f"{method.upper()} {path} -> {r.status_code}: {r.text[:300]}")
        return r.json() if r.content and "json" in r.headers.get("content-type", "") else {}


def pick_compute(g):
    computes = g.call("get", "/computes")
    vm = [c for c in computes if c["compute_id"] == "vm" and c.get("connected")]
    cid = os.environ.get("GNS3_COMPUTE") or ("vm" if vm else "local")
    print(f"  compute: {cid}")
    return cid


def pick_template(g):
    wanted = os.environ.get("GNS3_IOU_TEMPLATE")
    iou = [t for t in g.call("get", "/templates") if t.get("template_type") == "iou"]
    if wanted:
        iou = [t for t in iou if t["name"] == wanted]
    if not iou:
        sys.exit("No IOU template found (GNS3: Edit > Preferences > IOS on UNIX > IOU devices > New). "
                 + (f"Wanted '{wanted}'." if wanted else ""))
    t = iou[0]
    print(f"  IOU template: {t['name']}")
    return t


def build(lab_dir, start, recreate):
    topo = yaml.safe_load((lab_dir / "topology.yaml").read_text())
    name = topo["lab"]["name"]
    g = Gns3(os.environ.get("GNS3_URL", "http://127.0.0.1:3080"),
             os.environ.get("GNS3_USER"), os.environ.get("GNS3_PASS"))
    ver = g.call("get", "/version")
    print(f"connected to GNS3 server {ver.get('version')}")

    existing = [p for p in g.call("get", "/projects") if p["name"] == name]
    if existing:
        pid = existing[0]["project_id"]
        if not recreate:
            print(f"project {name} already exists - nothing to do (use --recreate to rebuild)")
            if start:
                g.call("post", f"/projects/{pid}/open")
                g.call("post", f"/projects/{pid}/nodes/start")
                print("  start requested for all nodes")
            return
        print(f"  --recreate: deleting project {name}")
        g.call("delete", f"/projects/{pid}")

    pid = g.call("post", "/projects", json={"name": name, "auto_close": False})["project_id"]
    print(f"  created project {name}")
    compute = pick_compute(g)
    tpl = pick_template(g)

    def xy(left, top):
        return {"x": int(left) - 500, "y": int(top) - 300}

    # routers (IOU) + startup configs
    nodes = {}
    for n in topo["nodes"]:
        node = g.call("post", f"/projects/{pid}/templates/{tpl['template_id']}",
                      json={**xy(n["left"], n["top"]), "compute_id": compute})
        nid = node["node_id"]
        g.call("put", f"/projects/{pid}/nodes/{nid}", json={"name": n["name"]})
        cfg = (lab_dir / n["config"]).read_text()
        g.call("post", f"/projects/{pid}/nodes/{nid}/files/startup-config.cfg", data=cfg.encode())
        nodes[n["name"]] = nid
        print(f"  node {n['name']} + startup-config")

    def link(a, b):
        g.call("post", f"/projects/{pid}/links", json={"nodes": [
            {"node_id": a[0], "adapter_number": a[1], "port_number": a[2]},
            {"node_id": b[0], "adapter_number": b[1], "port_number": b[2]}]})

    def switch(sw_name, ports, left, top):
        mapping = [{"name": f"Ethernet{i}", "port_number": i, "type": "access", "vlan": 1, "ethertype": ""}
                   for i in range(max(ports, 8))]
        return g.call("post", f"/projects/{pid}/nodes", json={
            "name": sw_name, "node_type": "ethernet_switch", "compute_id": compute, **xy(left, top),
            "properties": {"ports_mapping": mapping}})["node_id"]

    # data links: 2 ends = cable, 3+ ends = Ethernet switch (shared segment -> DR/BDR)
    for i, l in enumerate(topo["links"]):
        ends = [(nodes[e["node"]], *iou_port(e["interface"])) for e in l["ends"]]
        if len(ends) == 2:
            link(ends[0], ends[1])
        else:
            sw = switch(l["name"], len(ends), 500, 180)
            for p, e in enumerate(ends):
                link(e, (sw, 0, p))
    print(f"  wired {len(topo['links'])} data links")

    # management: switch + optional cloud
    mg = switch("MGMT-SW", len(nodes) + 1, 60, 60)
    a, p = iou_port(topo["mgmt"]["interface"])
    for i, nid in enumerate(nodes.values()):
        link((nid, a, p), (mg, 0, i))
    iface = os.environ.get("GNS3_CLOUD_IFACE")
    if iface:
        cloud = g.call("post", f"/projects/{pid}/nodes", json={
            "name": "MGMT-CLOUD", "node_type": "cloud", "compute_id": compute, "x": -440, "y": -320,
            "properties": {"ports_mapping": [{"interface": iface, "name": iface, "port_number": 0,
                                              "type": "ethernet"}]}})["node_id"]
        link((cloud, 0, 0), (mg, 0, len(nodes)))
        print(f"  MGMT-SW bridged to host interface {iface}")
    else:
        print("  GNS3_CLOUD_IFACE not set: MGMT-SW is local only (console access still works; "
              "SSH scripts need the cloud)")

    if start:
        g.call("post", f"/projects/{pid}/nodes/start")
        print("  all nodes started - give IOU ~60 s to boot and generate RSA keys")
    print(f"done: open project '{name}' in the GNS3 GUI")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lab", help="lab folder, e.g. lab1_lsa_types")
    ap.add_argument("--start", action="store_true")
    ap.add_argument("--recreate", action="store_true")
    a = ap.parse_args()
    lab_dir = ROOT / a.lab
    if not (lab_dir / "topology.yaml").exists():
        sys.exit(f"{lab_dir}/topology.yaml not found")
    build(lab_dir, a.start, a.recreate)


if __name__ == "__main__":
    main()
