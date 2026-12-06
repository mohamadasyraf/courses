"""Shared helpers: load a lab's topology.yaml and open Netmiko sessions over the mgmt network."""
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load(lab):
    p = ROOT / lab / "topology.yaml"
    if not p.exists():
        sys.exit(f"{p} not found")
    return yaml.safe_load(p.read_text())


def connect(node):
    from netmiko import ConnectHandler  # imported here so --help works without netmiko
    return ConnectHandler(
        device_type="cisco_ios",
        host=node["mgmt_ip"],
        username=os.environ.get("LAB_USER", "admin"),
        password=os.environ.get("LAB_PASS", "cisco123"),
        fast_cli=False,
    )
