#!/usr/bin/env python3
"""Create an OSPF lab in EVE-NG through its REST API, from <lab_dir>/topology.yaml.

Usage:
    export EVE_HOST=192.168.135.128 EVE_USER=admin EVE_PASS=eve
    export EVE_IOL_IMAGE=i86bi_linux_l3-....bin     # optional, else first IOL image found
    python3 eve/build_lab.py lab1_lsa_types [--start] [--recreate]

Idempotent: if the lab already exists it is left untouched unless --recreate is given.
Written for the EVE-NG Community REST API (/api/...); EVE-NG Pro uses the same endpoints.
"""
import argparse
import os
import sys
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent


def iol_index(ifname):
    """EVE-NG numbers IOL interfaces as port*16 + slot: Ethernet0/0=0, 0/1=16, 0/2=32, 0/3=48."""
    slot, port = ifname.replace("Ethernet", "").split("/")
    return int(port) * 16 + int(slot)


class Eve:
    def __init__(self, host, user, password):
        self.base = f"http://{host}/api"
        self.s = requests.Session()
        self._call("post", "/auth/login", json={"username": user, "password": password, "html5": "-1"})

    def _call(self, method, path, ok=(200, 201), **kw):
        r = self.s.request(method, self.base + path, timeout=30, **kw)
        if r.status_code not in ok:
            raise RuntimeError(f"{method.upper()} {path} -> {r.status_code}: {r.text[:300]}")
        try:
            return r.json()
        except ValueError:
            return {}

    def exists(self, path):
        r = self.s.get(self.base + path, timeout=30)
        return r.status_code == 200

    def get(self, path):
        return self._call("get", path)

    def post(self, path, data):
        return self._call("post", path, json=data)

    def put(self, path, data):
        return self._call("put", path, json=data)

    def delete(self, path):
        return self._call("delete", path)


def pick_image(eve):
    wanted = os.environ.get("EVE_IOL_IMAGE")
    images = eve.get("/list/templates/iol")["data"]["options"]["image"]["list"]
    names = list(images.keys()) if isinstance(images, dict) else list(images)
    if wanted:
        if wanted not in names:
            sys.exit(f"EVE_IOL_IMAGE={wanted} not found. Available: {names}")
        return wanted
    l3 = [n for n in names if "l3" in n.lower()] or names
    if not l3:
        sys.exit("No IOL image found on EVE-NG (Add an object -> Node -> Cisco IOL).")
    print(f"  using IOL image {l3[0]} (set EVE_IOL_IMAGE to override)")
    return l3[0]


def new_id(resp):
    d = resp.get("data", {})
    if isinstance(d, dict):
        if "id" in d:
            return int(d["id"])
        if "ids" in d:
            return int(d["ids"][0])
    raise RuntimeError(f"no id in response: {resp}")


def build(lab_dir, start, recreate):
    topo = yaml.safe_load((lab_dir / "topology.yaml").read_text())
    lab, d = topo["lab"], topo["defaults"]
    folder, name = lab["folder"], lab["name"]
    lab_path = f"/labs/{folder}/{name}.unl"

    for var in ("EVE_HOST", "EVE_USER", "EVE_PASS"):
        if not os.environ.get(var):
            sys.exit(f"set {var} (see the docstring)")
    eve = Eve(os.environ["EVE_HOST"], os.environ["EVE_USER"], os.environ["EVE_PASS"])
    print(f"connected to EVE-NG {os.environ['EVE_HOST']}")

    if eve.exists(lab_path):
        if not recreate:
            print(f"lab {folder}/{name}.unl already exists - nothing to do (use --recreate to rebuild)")
            if start:
                eve.get(f"{lab_path}/nodes/start")
                print("  start requested for all nodes")
            return
        print(f"  --recreate: stopping and deleting {folder}/{name}.unl")
        try:
            eve.get(f"{lab_path}/nodes/stop")
        except RuntimeError:
            pass
        eve.delete(lab_path)

    if not eve.exists(f"/folders/{folder}"):
        eve.post("/folders", {"path": "/", "name": folder})
        print(f"  created folder /{folder}")

    eve.post("/labs", {"path": f"/{folder}", "name": name, "version": "1", "author": "OSPF labs",
                       "description": lab["title"], "body": "See guide/OSPF_Lab_Guide.html"})
    print(f"  created lab {folder}/{name}.unl")

    image = pick_image(eve)

    # networks: one bridge per link, one pnet0 cloud for management
    net_ids = {}
    for i, link in enumerate(topo["links"]):
        p2p = len(link["ends"]) == 2
        net_ids[link["name"]] = new_id(eve.post(f"{lab_path}/networks", {
            "type": "bridge", "name": link["name"], "left": 150 + 120 * i, "top": 60,
            "visibility": 0 if p2p else 1}))
    mgmt_net = new_id(eve.post(f"{lab_path}/networks", {
        "type": topo["mgmt"]["type"], "name": topo["mgmt"]["network"], "left": 60, "top": 60, "visibility": 1}))

    # nodes + startup configs
    node_ids = {}
    for n in topo["nodes"]:
        nid = new_id(eve.post(f"{lab_path}/nodes", {
            "type": d["type"], "template": d["template"], "image": image, "name": n["name"],
            "icon": "Router.png", "ram": d["ram"], "nvram": 1024, "ethernet": d["ethernet"],
            "serial": d["serial"], "left": n["left"], "top": n["top"], "config": "1", "delay": 0}))
        node_ids[n["name"]] = nid
        cfg = (lab_dir / n["config"]).read_text()
        eve.put(f"{lab_path}/configs/{nid}", {"id": nid, "data": cfg})
        print(f"  node {n['name']} (id {nid}) + startup-config")

    # wiring
    ports = {name: {} for name in node_ids}
    for link in topo["links"]:
        for end in link["ends"]:
            ports[end["node"]][str(iol_index(end["interface"]))] = str(net_ids[link["name"]])
    for name in node_ids:
        ports[name][str(iol_index(topo["mgmt"]["interface"]))] = str(mgmt_net)
        eve.put(f"{lab_path}/nodes/{node_ids[name]}/interfaces", ports[name])
    print(f"  wired {len(topo['links'])} links + management cloud")

    if start:
        eve.get(f"{lab_path}/nodes/start")
        print("  all nodes started - give IOL ~60 s to boot and generate RSA keys")
    print(f"done: http://{os.environ['EVE_HOST']}/  ->  {folder}/{name}.unl")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lab", help="lab folder, e.g. lab1_lsa_types")
    ap.add_argument("--start", action="store_true", help="start all nodes after building")
    ap.add_argument("--recreate", action="store_true", help="delete and rebuild if the lab exists")
    a = ap.parse_args()
    lab_dir = ROOT / a.lab
    if not (lab_dir / "topology.yaml").exists():
        sys.exit(f"{lab_dir}/topology.yaml not found")
    build(lab_dir, a.start, a.recreate)


if __name__ == "__main__":
    main()
