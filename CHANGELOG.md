<!-- Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE. -->
# Changelog

## Unreleased (Sprint 7)

- `tools/compile_ontology.py`: compiles a LinkML schema into an ontology bundle (OWL, SHACL and `bundle.json`, format
  `suci-ontology-bundle/1`) that Sūci Server signs and publishes as an ontology Edition. Output is byte-identical on re-run.
  Adds the `linkml` and `rdflib` dependencies.

## 0.1.0.dev0 (Sprint 0, 2026-12-18)

- The skeleton: the pack manifest schema, three pack manifests (EU, US and Canadian banking), the checker and its tests.
