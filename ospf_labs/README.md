# OSPF Labs for EVE-NG

Three hands-on OSPF labs on IOL routers, each with base configs, graded tasks, expected outputs and break/fix tickets.

| Lab | Folder | Covers | Nodes |
|-----|--------|--------|-------|
| 1 | `lab1_lsa_types/` | LSA types 1, 2, 3, 4, 5, 7 · DR/BDR · E1 vs E2 · NSSA 7→5 translation | 5 × IOL |
| 2 | `lab2_stub_areas/` | Normal → Stub → Totally Stubby → Totally NSSA · default-cost | 5 × IOL |
| 3 | `lab3_multi_area/` | Multi-area design · backbone rule · virtual link · `area range` · reference bandwidth | 6 × IOL |

**Guide:** `guide/OSPF_Lab_Guide.html` (interactive, with copy buttons and collapsible answers) and `guide/OSPF_Lab_Guide.pdf`.

## Quick start (on the laptop running EVE-NG)

```bash
pip install -r eve/requirements.txt
export EVE_HOST=192.168.135.128 EVE_USER=admin EVE_PASS='<your EVE password>'
python3 eve/build_lab.py lab1_lsa_types --start      # builds /OSPF-Labs/OSPF-Lab1-LSA-Types.unl
python3 eve/verify_lab.py lab1_lsa_types             # SSH checks over the mgmt network
python3 eve/break_fix.py lab1_lsa_types break F1-1   # inject a troubleshooting ticket
```

Management: every router's `Ethernet0/3` sits in `vrf MGMT` on the EVE-NG `pnet0` cloud
(192.168.135.0/24, gateway .2). SSH login is `admin / cisco123`.

## Layout

```
tools/labdata.py           single source of truth (nodes, IPs, areas, faults, checks)
tools/render.py            -> labN/configs/*.cfg, labN/topology.yaml, guide/*.html
tools/guide_template.html  guide text
tools/make_pdf.js          guide HTML -> PDF (Playwright)
eve/build_lab.py           build a lab in EVE-NG through its REST API (idempotent)
eve/verify_lab.py          Netmiko checks: neighbours + expected route codes
eve/break_fix.py           inject / repair the fault tickets
```

To change anything (for example, a different mgmt subnet), edit `tools/labdata.py`, then run
`python3 tools/render.py && node tools/make_pdf.js`.
