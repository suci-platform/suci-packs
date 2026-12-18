#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE.
"""Checks every packs/*/pack.yaml against schema/pack.schema.json and that its folder is named after it. Exit 0 when all hold."""
import json
import sys
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[1]


def check() -> list[str]:
    schema = json.loads((ROOT / "schema/pack.schema.json").read_text())
    errors = []
    for manifest in sorted(ROOT.glob("packs/*/pack.yaml")):
        doc = yaml.safe_load(manifest.read_text())
        for e in jsonschema.Draft202012Validator(schema).iter_errors(doc):
            errors.append(f"{manifest.relative_to(ROOT)}: {e.message}")
        if isinstance(doc, dict) and doc.get("pack") != manifest.parent.name:
            errors.append(f"{manifest.relative_to(ROOT)}: pack is not named after its folder")
    return errors


if __name__ == "__main__":
    errs = check()
    print("\n".join(errs) or "packs ok")
    sys.exit(1 if errs else 0)
