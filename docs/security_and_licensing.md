# Security Audit, Dataset Licensing & Release Checklist

## 1. Security & Privacy Audit Findings (Academic Backup vs. Clean Repository)

During the audit of the original University of Toronto GGR381 academic folder (preserved untouched locally as a private backup), the following sensitive items were identified and **excluded** from `toronto-road-safety-analytics`:

| Finding | Location in Academic Backup | Risk | Remediation in Portfolio Repo |
| --- | --- | --- | --- |
| Supabase project identifier & pooler username format | `07 - Database Setup and Instructions/Previous Setup and Map/.../SUPABASE-CONNECTION-GUIDE.txt`, `Connect to GGR381 - Mac Guide.md`, `QGIS - Mac Quick Start.txt` | Exposes private cloud project ID and role conventions | Completely omitted; replaced with local Docker PostGIS + `.env.example` placeholders. |
| Neon database project ID, branch ID, direct host & owner role | `07 - Database Setup and Instructions/Previous Setup and Map/.../CONNECTION-GUIDE.txt` | Exposes cloud Postgres endpoint and owner role name | Completely omitted; blocked by automated secret scanner in `tests/test_security_audit.py`. |
| Oversized raw source archives (~180 MB total; `Centreline` ZIP is 117.7 MB) | `01 - Original Datasets/`, `06 - Final Submission/GGR381_Raw_Data.zip`, `GGR381_Submission_Package/GGR381_Raw_Data.zip` | Exceeds GitHub's 100 MB single-file hard limit and bloats Git history | Excluded via `.gitignore`; replaced with verifiable SHA-256 `data/manifest.json` + official portal URLs. |
| Local username metadata inside QGIS project XML | `03 - QGIS Projects/Toronto_Collision_Map.qgz`, `GGR381_Report_Assets/Toronto_Collision_Maps_Editable/` | Minor local workstation metadata | QGIS binary/XML files omitted from repo; web-ready GeoJSON and clean SVGs committed instead. |
| Coursework rubric & handoff artifacts | `START-HERE(1).txt`, `GGR381_Report_Handoff_Notes.txt`, `FINAL_RESEARCH_FINDINGS_AND_INTERPRETATION.docx`, `GGR381_Collision_Project_Proposal(1).pdf`, Quercus submission notes | Contains academic grading instructions, peer-evaluation notes, and group-coursework framing | Excluded from Git repository; preserved strictly in the local academic backup. |

Automated enforcement: `tests/test_security_audit.py` runs in CI on every push and fails the build if any legacy Supabase/Neon identifiers, private keys, `.env` files, university email addresses, or files larger than 10 MB appear in the repository.

---

## 2. Dataset Licensing & Attribution

All seven source datasets are publicly published open government datasets:

1. **City of Toronto Open Data** (Neighbourhoods, Toronto Centreline v2, Traffic Signals, Pedestrian Network, Neighbourhood Profiles, Midblock Traffic Volume Counts)
   - **Licence**: [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/)
   - **Permitted use**: Copying, modifying, publishing, translating, adapting, and distributing derived data and visualizations, including in public portfolios and commercial contexts, provided the required attribution statement is retained: *"Contains information licensed under the Open Government Licence – Toronto."*
2. **Toronto Police Service Public Safety Data Portal** (Traffic Collisions Open Data)
   - **Licence**: Published under the City of Toronto Open Data / Open Government Licence – Toronto framework via the TPS ArcGIS FeatureServer.
   - **Privacy & Methodological Requirement**: Public coordinates are privacy-offset to nearby intersections and must not be represented as exact crash coordinates.
3. **Statistics Canada (2021 Census Profiles via City of Toronto)**
   - **Licence**: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence)
   - **Attribution**: Source: Statistics Canada, 2021 Census of Population, compiled by the City of Toronto.

---

## 3. Group-Authored Material & Pre-Public Release Checklist

This repository is intentionally prepared as a **private GitHub repository initially**. Before switching visibility from **Private** to **Public**, review the ownership checklist below:

| Artifact | Origin / Authorship Status | Action Required Before Making Public |
| --- | --- | --- |
| `sql/`, `src/`, `tests/`, `docker-compose.yml`, `Dockerfile`, `.github/workflows/ci.yml`, `Makefile` | **100% newly authored** during independent portfolio transformation (building on the public Open Data schemas). | Safe to publish; no teammate assets included. |
| `docs/assets/architecture_diagram.svg`, `docs/assets/erd_diagram.svg`, `docs/assets/toronto_raw_vs_normalized_map.svg` | **100% newly generated** from public Open Data GeoJSON and the refactored schema. | Safe to publish. |
| `data/processed/*` | Derived exclusively from public Open Government Licence – Toronto / TPS datasets via `src/toronto_road_safety/offline_processor.py`. | Safe to publish with Open Government Licence – Toronto attribution (already included in `LICENSE` and `README.md`). |
| `docs/assets/qgis_injury_fatal_maps.png` | Exported from the GGR381 QGIS project (`saveUser="bradramnarinesingh"`). While saved under Brad's user account, it was prepared as a group report deliverable. | **Verify with GGR381 teammates** before making public, OR remove `docs/assets/qgis_injury_fatal_maps.png` from the README (keeping the newly generated `toronto_raw_vs_normalized_map.svg` instead). |
| Analytical framing & original SQL query concepts (`A1–A2`, `S1–S4`, `J1–J2`, `Q1–Q5`) | Originated as a University of Toronto GGR381 group project; refactored, debugged, normalized, containerized, and extended independently by Brad Ramnarinesingh. | Retain transparent attribution in `README.md` crediting the original U of T GGR381 group collaboration and clearly separating independent portfolio engineering. Confirm no U of T academic integrity or teammate objections exist before making public. |
| Legacy Supabase / Neon cloud projects | Created during GGR381 coursework. | **Recommended hygiene**: Rotate passwords or delete/pause the old Supabase and Neon coursework databases if no longer needed. |
