# Security Practices, Dataset Licensing & Attribution

## 1. Security & Secrets Hygiene

This repository is designed so that no credentials, cloud hostnames, personal identifiers, or oversized raw archives ever enter version control:

- **Environment-based configuration**: Database connection settings are read exclusively from environment variables (`DATABASE_URL` or `PGHOST`/`PGPORT`/`PGDATABASE`/`PGUSER`/`PGPASSWORD`). `.env.example` provides local placeholders while `.gitignore` blocks `.env` and `.env.*`.
- **Raw archive exclusion & integrity verification**: The seven source archives (~180 MB total, including the 117.7 MB Centreline shapefile) are excluded via `.gitignore` and verified locally against exact byte counts and SHA-256 checksums in [data/manifest.json](../data/manifest.json) (`python -m toronto_road_safety verify-raw`).
- **Automated CI security scan**: [tests/test_security_audit.py](../tests/test_security_audit.py) runs on every push in GitHub Actions to verify that no private keys, API tokens, `.env` files, personal email addresses, disallowed host identifiers, or binary files exceeding 10 MB exist in the repository.

---

## 2. Open-Data Licensing & Attribution

All seven source datasets are publicly published open government datasets:

1. **City of Toronto Open Data** (Neighbourhoods, Toronto Centreline v2, Traffic Signals, Pedestrian Network, Neighbourhood Profiles, Midblock Traffic Volume Counts)
   - **Licence**: [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/)
   - **Attribution**: *Contains information licensed under the Open Government Licence – Toronto.*
2. **Toronto Police Service Public Safety Data Portal** (Traffic Collisions Open Data)
   - **Licence**: Published under the City of Toronto Open Data / Open Government Licence – Toronto framework via the TPS ArcGIS FeatureServer.
   - **Privacy Notice**: Public coordinates are offset toward nearby intersections by TPS and are not represented as exact crash coordinates.
3. **Statistics Canada (2021 Census of Population via City of Toronto)**
   - **Licence**: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence)
   - **Attribution**: *Source: Statistics Canada, 2021 Census of Population, compiled by the City of Toronto.*

---

## 3. Code Licence & Project Attribution

- **Code**: Released under the MIT License ([LICENSE](../LICENSE)).
- **Acknowledgements**: Originally developed in collaboration with fellow University of Toronto students as part of the GGR381 Spatial Databases course. Further developed and maintained by Brad Ramnarinesingh.
