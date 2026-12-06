"""Single source of truth for the three OSPF labs.

render.py turns this into:
  * per-device IOS configs   (labN_*/configs/Rx.cfg)
  * EVE-NG topology files    (labN_*/topology.yaml)
  * the HTML + PDF guide     (guide/)

Edit here, then run:  python3 tools/render.py
"""

# Management network: the EVE-NG "pnet0" cloud bridges to the VMware NAT
# network the EVE-NG VM sits on (EVE-NG is at 192.168.135.128).
# Static IPs are chosen below .128 to stay out of VMware's DHCP pool.
MGMT_MASK = "255.255.255.0"
MGMT_GW = "192.168.135.2"
MGMT_IF = "Ethernet0/3"
SSH_USER = "admin"
SSH_PASS = "cisco123"  # lab only


def iface(name, ip, mask, area=None, p2p=False, desc=None, extra=None):
    return dict(name=name, ip=ip, mask=mask, area=area, p2p=p2p, desc=desc, extra=extra or [])


def lo(n, ip, mask="255.255.255.255", area=None, p2p=False, desc=None):
    return iface(f"Loopback{n}", ip, mask, area, p2p, desc)


M30 = "255.255.255.252"
M24 = "255.255.255.0"

# --------------------------------------------------------------------------
# LAB 1 - LSA types 1, 2, 3, 4, 5, 7
# --------------------------------------------------------------------------
LAB1 = dict(
    id="lab1",
    dir="lab1_lsa_types",
    title="Lab 1 - OSPF LSA Types 1, 2, 3, 4, 5 and 7",
    eve_name="OSPF-Lab1-LSA-Types",
    ascii=r"""
                      AREA 0 (backbone)  -  shared LAN 10.0.123.0/24
                      (broadcast segment -> DR/BDR -> Type 2 LSA)
                 .1 e0/1          .2 e0/1          .3 e0/1
             +----------+     +----------+     +----------+
             |    R1    |-----|    R2    |-----|    R3    |
             |   ABR    |  (EVE bridge)  |     | ABR+ASBR |
             | 0 <-> 1  |     | internal |     | 0 <-> 2  |
             +----------+     +----------+     +----------+
             e0/0 | .1                         e0/0 | .1
     10.0.14.0/30 |  AREA 1 (normal)  10.0.35.0/30  |  AREA 2 (NSSA)
             e0/0 | .2                         e0/0 | .2
             +----------+                      +----------+
             |    R4    |                      |    R5    |
             |   ASBR   |                      |   ASBR   |
             +----------+                      +----------+
       Lo100 172.16.4.0/24  (E2)          Lo100 172.16.5.0/24 (N2)
       Lo101 172.16.40.0/24 (E1)

    Mgmt: every router Ethernet0/3 -> Cloud "pnet0" (192.168.135.0/24, VRF MGMT)
""",
    nodes=[
        dict(name="R1", rid="1.1.1.1", role="ABR (area 0 / area 1)", mgmt="192.168.135.21", left=300, top=250,
             ifs=[lo(0, "1.1.1.1", area=0),
                  iface("Ethernet0/0", "10.0.14.1", M30, 1, True, "to R4 (area 1)"),
                  iface("Ethernet0/1", "10.0.123.1", M24, 0, False, "Area 0 shared LAN")]),
        dict(name="R2", rid="2.2.2.2", role="Backbone internal router", mgmt="192.168.135.22", left=500, top=250,
             ifs=[lo(0, "2.2.2.2", area=0),
                  lo(1, "192.168.2.1", M24, 0, True, "area 0 user LAN (simulated)"),
                  iface("Ethernet0/1", "10.0.123.2", M24, 0, False, "Area 0 shared LAN")]),
        dict(name="R3", rid="3.3.3.3", role="ABR (area 0 / area 2 NSSA) + Type 7->5 translator", mgmt="192.168.135.23",
             left=700, top=250,
             ifs=[lo(0, "3.3.3.3", area=0),
                  iface("Ethernet0/0", "10.0.35.1", M30, 2, True, "to R5 (area 2 NSSA)"),
                  iface("Ethernet0/1", "10.0.123.3", M24, 0, False, "Area 0 shared LAN")],
             ospf=["area 2 nssa"]),
        dict(name="R4", rid="4.4.4.4", role="ASBR in normal area 1", mgmt="192.168.135.24", left=300, top=450,
             ifs=[lo(0, "4.4.4.4", area=1),
                  lo(1, "192.168.4.1", M24, 1, True, "area 1 user LAN (simulated)"),
                  lo(100, "172.16.4.1", M24, desc="EXTERNAL - redistributed as E2"),
                  lo(101, "172.16.40.1", M24, desc="EXTERNAL - redistributed as E1"),
                  iface("Ethernet0/0", "10.0.14.2", M30, 1, True, "to R1 (area 1)")],
             ospf=["redistribute connected subnets route-map RM-CONN-TO-OSPF"],
             glob=["route-map RM-CONN-TO-OSPF permit 10",
                   " match interface Loopback100",
                   " set metric-type type-2",
                   "route-map RM-CONN-TO-OSPF permit 20",
                   " match interface Loopback101",
                   " set metric-type type-1"]),
        dict(name="R5", rid="5.5.5.5", role="ASBR in NSSA area 2", mgmt="192.168.135.25", left=700, top=450,
             ifs=[lo(0, "5.5.5.5", area=2),
                  lo(1, "192.168.5.1", M24, 2, True, "area 2 user LAN (simulated)"),
                  lo(100, "172.16.5.1", M24, desc="EXTERNAL - redistributed into NSSA (Type 7)"),
                  iface("Ethernet0/0", "10.0.35.2", M30, 2, True, "to R3 (area 2 NSSA)")],
             ospf=["area 2 nssa", "redistribute connected subnets route-map RM-CONN-TO-OSPF"],
             glob=["route-map RM-CONN-TO-OSPF permit 10",
                   " match interface Loopback100"]),
    ],
    links=[
        dict(name="R1-R4", ends=[("R1", "Ethernet0/0"), ("R4", "Ethernet0/0")], subnet="10.0.14.0/30", area="1"),
        dict(name="AREA0-LAN", ends=[("R1", "Ethernet0/1"), ("R2", "Ethernet0/1"), ("R3", "Ethernet0/1")],
             subnet="10.0.123.0/24", area="0"),
        dict(name="R3-R5", ends=[("R3", "Ethernet0/0"), ("R5", "Ethernet0/0")], subnet="10.0.35.0/30", area="2 (NSSA)"),
    ],
    checks=dict(
        base=[("R2", "172.16.4.0", "O E2"), ("R2", "172.16.40.0", "O E1"), ("R2", "172.16.5.0", "O E2"),
              ("R2", "192.168.4.0", "O IA"), ("R2", "192.168.5.0", "O IA"),
              ("R4", "172.16.5.0", "O E2"), ("R4", "192.168.5.0", "O IA"),
              ("R3", "172.16.5.0", "O N2"), ("R5", "192.168.4.0", "O IA"),
              ("R5", "172.16.4.0", None)],  # None = must be ABSENT
        final=[("R5", "0.0.0.0", "O*N2"), ("R2", "172.16.4.0", "O E2")],
    ),
    faults=[
        dict(id="F1-1", router="R5",
             ticket="Monday morning: the branch behind R5 says it can't reach anything. "
                    "Nobody admits to changing anything. R5 has no OSPF routes at all.",
             brk=["router ospf 1", " no area 2 nssa"],
             fix=["router ospf 1", " area 2 nssa"]),
        dict(id="F1-2", router="R1",
             ticket="The external networks 172.16.4.0/24 and 172.16.40.0/24 have disappeared from R2 and R3, "
                    "and so has everything else behind R4. R4 is powered on and its interface is up/up.",
             brk=["interface Ethernet0/0", " ip ospf 1 area 0"],
             fix=["interface Ethernet0/0", " ip ospf 1 area 1"]),
    ],
)

# --------------------------------------------------------------------------
# LAB 2 - Stub and Totally Stubby areas (+ Totally NSSA challenge)
# --------------------------------------------------------------------------
LAB2 = dict(
    id="lab2",
    dir="lab2_stub_areas",
    title="Lab 2 - Stub, Totally Stubby (and Totally NSSA) Areas",
    eve_name="OSPF-Lab2-Stub-Areas",
    ascii=r"""
                       Lo100 172.16.1.0/24  } external routes
                       Lo101 172.16.11.0/24 } (redistributed, E2)
                            +----------+
                            |    R1    |
                            |   ASBR   |  AREA 0
                            +----------+
                  e0/0 .1  /            \  e0/1 .1
          10.0.12.0/30    /              \    10.0.14.0/30
                  e0/0 .2/                \e0/0 .2
               +----------+            +----------+
               |    R2    |            |    R4    |
               |   ABR    |            |   ABR    |
               +----------+            +----------+
                e0/1 | .1                e0/1 | .1
        10.0.23.0/30 |  AREA 10   10.0.45.0/30 |  AREA 20
                e0/0 | .2                e0/0 | .2
               +----------+            +----------+
               |    R3    |            |    R5    |
               +----------+            +----------+
          Lo1 192.168.3.0/24       Lo1 192.168.5.0/24
                                   Lo100 172.16.5.0/24 (used in Task 5)

    Target:  area 10 = STUB     area 20 = TOTALLY STUBBY (Task 5: TOTALLY NSSA)
    Mgmt: every router Ethernet0/3 -> Cloud "pnet0" (192.168.135.0/24, VRF MGMT)
""",
    nodes=[
        dict(name="R1", rid="1.1.1.1", role="Backbone router + ASBR", mgmt="192.168.135.31", left=500, top=150,
             ifs=[lo(0, "1.1.1.1", area=0),
                  lo(100, "172.16.1.1", M24, desc="EXTERNAL"),
                  lo(101, "172.16.11.1", M24, desc="EXTERNAL"),
                  iface("Ethernet0/0", "10.0.12.1", M30, 0, True, "to R2"),
                  iface("Ethernet0/1", "10.0.14.1", M30, 0, True, "to R4")],
             ospf=["redistribute connected subnets route-map RM-CONN-TO-OSPF"],
             glob=["route-map RM-CONN-TO-OSPF permit 10",
                   " match interface Loopback100 Loopback101"]),
        dict(name="R2", rid="2.2.2.2", role="ABR (area 0 / area 10)", mgmt="192.168.135.32", left=300, top=300,
             ifs=[lo(0, "2.2.2.2", area=0),
                  iface("Ethernet0/0", "10.0.12.2", M30, 0, True, "to R1"),
                  iface("Ethernet0/1", "10.0.23.1", M30, 10, True, "to R3 (area 10)")]),
        dict(name="R3", rid="3.3.3.3", role="Internal router, area 10", mgmt="192.168.135.33", left=300, top=450,
             ifs=[lo(0, "3.3.3.3", area=10),
                  lo(1, "192.168.3.1", M24, 10, True, "area 10 user LAN (simulated)"),
                  iface("Ethernet0/0", "10.0.23.2", M30, 10, True, "to R2")]),
        dict(name="R4", rid="4.4.4.4", role="ABR (area 0 / area 20)", mgmt="192.168.135.34", left=700, top=300,
             ifs=[lo(0, "4.4.4.4", area=0),
                  iface("Ethernet0/0", "10.0.14.2", M30, 0, True, "to R1"),
                  iface("Ethernet0/1", "10.0.45.1", M30, 20, True, "to R5 (area 20)")]),
        dict(name="R5", rid="5.5.5.5", role="Internal router, area 20", mgmt="192.168.135.35", left=700, top=450,
             ifs=[lo(0, "5.5.5.5", area=20),
                  lo(1, "192.168.5.1", M24, 20, True, "area 20 user LAN (simulated)"),
                  lo(100, "172.16.5.1", M24, desc="EXTERNAL - used in Task 5"),
                  iface("Ethernet0/0", "10.0.45.2", M30, 20, True, "to R4")]),
    ],
    links=[
        dict(name="R1-R2", ends=[("R1", "Ethernet0/0"), ("R2", "Ethernet0/0")], subnet="10.0.12.0/30", area="0"),
        dict(name="R1-R4", ends=[("R1", "Ethernet0/1"), ("R4", "Ethernet0/0")], subnet="10.0.14.0/30", area="0"),
        dict(name="R2-R3", ends=[("R2", "Ethernet0/1"), ("R3", "Ethernet0/0")], subnet="10.0.23.0/30", area="10"),
        dict(name="R4-R5", ends=[("R4", "Ethernet0/1"), ("R5", "Ethernet0/0")], subnet="10.0.45.0/30", area="20"),
    ],
    checks=dict(
        base=[("R3", "172.16.1.0", "O E2"), ("R3", "192.168.5.0", "O IA"),
              ("R5", "172.16.11.0", "O E2"), ("R5", "192.168.3.0", "O IA"), ("R3", "0.0.0.0", None)],
        final=[("R3", "172.16.1.0", None), ("R3", "0.0.0.0", "O*IA"), ("R3", "192.168.5.0", "O IA"),
               ("R5", "0.0.0.0", "O*IA"), ("R5", "192.168.3.0", None), ("R5", "172.16.1.0", None)],
    ),
    faults=[
        dict(id="F2-1", router="R3",
             ticket="After a 'routine clean-up' of R3's config, users behind R3 lost connectivity. "
                    "R2 and R3 are directly connected and can ping each other.",
             brk=["router ospf 1", " no area 10 stub"],
             fix=["router ospf 1", " area 10 stub"]),
        dict(id="F2-2", router="R4",
             ticket="A junior engineer insists area 20 is totally stubby: 'look, R5 literally says "
                    "area 20 stub no-summary!'. Yet R5's routing table is full of O IA routes again.",
             brk=["router ospf 1", " no area 20 stub no-summary"],
             fix=["router ospf 1", " area 20 stub no-summary"],
             also={"R5": ["router ospf 1", " area 20 stub no-summary"]}),
    ],
    fault_prereq="Faults assume the end-of-Task-4 state (area 10 stub, area 20 totally stubby).",
)

# --------------------------------------------------------------------------
# LAB 3 - Multi-area, backbone, virtual link, inter-area summarisation
# --------------------------------------------------------------------------
LAB3 = dict(
    id="lab3",
    dir="lab3_multi_area",
    title="Lab 3 - Multi-Area OSPF, the Backbone and Virtual Links",
    eve_name="OSPF-Lab3-Multi-Area",
    ascii=r"""
                             +----------+
                             |    R1    |   AREA 0 (backbone core)
                             +----------+
                    e0/0 .1 /            \ e0/1 .1
            10.0.12.0/30   /              \   10.0.13.0/30
                    e0/0 .2/                \e0/0 .2
                +----------+              +----------+
                |    R2    |              |    R3    |
                | ABR 0/1  |              | ABR 0/2  |
                +----------+              +----------+
                 e0/1 | .1                 e0/1 | .1
         10.0.24.0/30 |  AREA 1    10.0.35.0/30 |  AREA 2 (transit)
                 e0/0 | .2                 e0/0 | .2
                +----------+              +----------+
                |    R4    |              |    R5    |   <- area 2 + area 3
                +----------+              +----------+      but NO area 0!
      Lo1-Lo4 192.168.16.0/24             e0/1 | .1
           ... 192.168.19.0/24  10.0.56.0/30 |  AREA 3 (not touching area 0)
                                           e0/0 | .2
                                          +----------+
                                          |    R6    |
                                          +----------+
                                   Lo1 192.168.36.0/24
                                   Lo2 192.168.37.0/24

    Fix needed: virtual link R3 <-> R5 across transit area 2
    Mgmt: every router Ethernet0/3 -> Cloud "pnet0" (192.168.135.0/24, VRF MGMT)
""",
    nodes=[
        dict(name="R1", rid="1.1.1.1", role="Backbone core", mgmt="192.168.135.41", left=500, top=100,
             ifs=[lo(0, "1.1.1.1", area=0),
                  iface("Ethernet0/0", "10.0.12.1", M30, 0, True, "to R2"),
                  iface("Ethernet0/1", "10.0.13.1", M30, 0, True, "to R3")]),
        dict(name="R2", rid="2.2.2.2", role="ABR (area 0 / area 1)", mgmt="192.168.135.42", left=300, top=250,
             ifs=[lo(0, "2.2.2.2", area=0),
                  iface("Ethernet0/0", "10.0.12.2", M30, 0, True, "to R1"),
                  iface("Ethernet0/1", "10.0.24.1", M30, 1, True, "to R4 (area 1)")]),
        dict(name="R3", rid="3.3.3.3", role="ABR (area 0 / area 2) - virtual-link endpoint", mgmt="192.168.135.43",
             left=700, top=250,
             ifs=[lo(0, "3.3.3.3", area=0),
                  iface("Ethernet0/0", "10.0.13.2", M30, 0, True, "to R1"),
                  iface("Ethernet0/1", "10.0.35.1", M30, 2, True, "to R5 (area 2)")]),
        dict(name="R4", rid="4.4.4.4", role="Internal router, area 1", mgmt="192.168.135.44", left=300, top=400,
             ifs=[lo(0, "4.4.4.4", area=1)] +
                 [lo(i, f"192.168.{15 + i}.1", M24, 1, True, f"area 1 LAN {i}") for i in range(1, 5)] +
                 [iface("Ethernet0/0", "10.0.24.2", M30, 1, True, "to R2")]),
        dict(name="R5", rid="5.5.5.5", role="Area 2 / area 3 router (becomes ABR via virtual link)",
             mgmt="192.168.135.45", left=700, top=400,
             ifs=[lo(0, "5.5.5.5", area=2),
                  iface("Ethernet0/0", "10.0.35.2", M30, 2, True, "to R3 (area 2)"),
                  iface("Ethernet0/1", "10.0.56.1", M30, 3, True, "to R6 (area 3)")]),
        dict(name="R6", rid="6.6.6.6", role="Internal router, area 3", mgmt="192.168.135.46", left=700, top=550,
             ifs=[lo(0, "6.6.6.6", area=3),
                  lo(1, "192.168.36.1", M24, 3, True, "area 3 LAN 1"),
                  lo(2, "192.168.37.1", M24, 3, True, "area 3 LAN 2"),
                  iface("Ethernet0/0", "10.0.56.2", M30, 3, True, "to R5")]),
    ],
    links=[
        dict(name="R1-R2", ends=[("R1", "Ethernet0/0"), ("R2", "Ethernet0/0")], subnet="10.0.12.0/30", area="0"),
        dict(name="R1-R3", ends=[("R1", "Ethernet0/1"), ("R3", "Ethernet0/0")], subnet="10.0.13.0/30", area="0"),
        dict(name="R2-R4", ends=[("R2", "Ethernet0/1"), ("R4", "Ethernet0/0")], subnet="10.0.24.0/30", area="1"),
        dict(name="R3-R5", ends=[("R3", "Ethernet0/1"), ("R5", "Ethernet0/0")], subnet="10.0.35.0/30", area="2"),
        dict(name="R5-R6", ends=[("R5", "Ethernet0/1"), ("R6", "Ethernet0/0")], subnet="10.0.56.0/30", area="3"),
    ],
    checks=dict(
        base=[("R1", "192.168.16.0", "O IA"), ("R1", "5.5.5.5", "O IA"),
              ("R1", "192.168.36.0", None), ("R6", "1.1.1.1", None)],
        final=[("R1", "192.168.16.0", "O IA"), ("R1", "192.168.17.0", None),
               ("R1", "192.168.36.0", "O IA"), ("R1", "192.168.37.0", None),
               ("R6", "1.1.1.1", "O IA"), ("R6", "192.168.16.0", "O IA")],
    ),
    faults=[
        dict(id="F3-1", router="R3",
             ticket="After someone 'tidied up' R3, area 3 (R6) is cut off from the rest of the network again. "
                    "R3 and R5 are still FULL neighbours on 10.0.35.0/30.",
             brk=["router ospf 1", " no area 2 virtual-link 5.5.5.5", " area 2 virtual-link 10.0.35.2"],
             fix=["router ospf 1", " no area 2 virtual-link 10.0.35.2", " area 2 virtual-link 5.5.5.5"]),
        dict(id="F3-2", router="R2",
             ticket="The change ticket said 'summarise area 1 to a single /22'. "
                    "R1 is still seeing more than one route for the 192.168.16-19 block.",
             brk=["router ospf 1", " no area 1 range 192.168.16.0 255.255.252.0",
                  " area 1 range 192.168.16.0 255.255.254.0"],
             fix=["router ospf 1", " no area 1 range 192.168.16.0 255.255.254.0",
                  " area 1 range 192.168.16.0 255.255.252.0"]),
    ],
    fault_prereq="Faults assume the end-of-Task-4 state (virtual link up, area 1 and area 3 summarised).",
)

LABS = [LAB1, LAB2, LAB3]
