# Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE.
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_packs", ROOT / "tools/check_packs.py")
check_packs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_packs)


def test_every_pack_is_valid():
    assert check_packs.check() == []


def test_one_pack_per_jurisdiction():
    import yaml
    jurisdictions = sorted(yaml.safe_load(p.read_text())["jurisdiction"] for p in ROOT.glob("packs/*/pack.yaml"))
    assert jurisdictions == ["CA", "EU", "US"]
