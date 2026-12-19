---
# Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE.
product: Sūci Packs
summary: Regulatory Readiness Packs for Sūci. Ontology, SHACL shapes, Regulation-as-Code rules and Exam Room screens for EU, US and Canadian banking.
status: Sprint 0 skeleton
licence: proprietary (LICENSE)
---

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="brand/suci_packs-logo.svg"><img src="brand/suci_packs-logo-light.svg" alt="Sūci Packs" width="330"></picture></p>

# Sūci Packs

A **Regulatory Readiness Pack** turns a set of regulations into data that [Sūci Server](https://github.com/suci-platform/suci-server) runs. Each pack holds:

- the ontology (LinkML);
- SHACL shapes that gate what enters the library;
- Regulation-as-Code obligations, held in a deontic graph;
- the Exam Room screens, as Rachana Sutras, where an examiner checks evidence.

A pack is versioned like an Edition, so an answer can name the pack version it was checked against.

| Pack | Scope | Regulations (first cut) |
|---|---|---|
| `eu-banking` | EU banking | DORA, EU AI Act (Art. 12, 19, 50), GDPR, BCBS 239 / ECB RDARR, EBA guidelines, eIDAS 2, MAR |
| `us-banking` | US banking | SEC 17a-4, FINRA 4511, SR 11-7, NYDFS Part 500, GLBA / Reg S-P, SOX, BSA/AML |
| `ca-banking` | Canadian banking | OSFI E-23, OSFI B-13, OSFI E-21, OSFI B-10, PIPEDA, Quebec Law 25, FINTRAC |

Each pack lives in `packs/<pack>/pack.yaml`. Its manifest is checked against `schema/pack.schema.json`. The regulation lists and their
dates are in the [product document](https://github.com/suci-platform/suci-docs/blob/main/product/Suci_Product_Document.md), section 6. Items marked *(verify)* there are confirmed before a pack is `reviewed`.

## Check

```bash
uv run --extra test pytest           # or: uv run tools/check_packs.py
```

## Compile an ontology

```bash
uv run tools/compile_ontology.py tests/fixtures/suci-test.yaml --out build/suci-test
```

This turns a LinkML schema into an **ontology bundle**: `ontology.ttl` (OWL), `shapes.ttl` (SHACL) and `bundle.json`, which holds
the LinkML source, both Turtle texts, their SHA-256 hashes, the ontology IRI and its version IRI (`<schema id>/<schema version>`).
Sūci Server checks the hashes, signs the bundle and publishes it as an immutable ontology Edition. The schema needs an `id`, a
`name` and a semver-like `version`, or the compiler refuses it. The output is byte-identical on every run (blank nodes are
labelled by W3C RDFC-1.0 canonicalisation and triples are sorted), so a re-run can be checked against a published Edition.

## Licence

Proprietary. All rights reserved. See [LICENSE](LICENSE).
