# Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE.
"""The ontology compiler: the bundle Sūci Server publishes must be complete, self-checking and byte-identical on every run."""
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from rdflib import OWL, RDF, Graph, Namespace, URIRef

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/suci-test.yaml"
TOOL = ROOT / "tools/compile_ontology.py"
SH = Namespace("http://www.w3.org/ns/shacl#")
SUCI = Namespace("https://ns.suci.example/test#")

spec = importlib.util.spec_from_file_location("compile_ontology", TOOL)
compile_ontology = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compile_ontology)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """One compile of the fixture, written to disk, shared by the tests that only read it (a compile takes seconds)."""
    out = tmp_path_factory.mktemp("bundle")
    bundle = compile_ontology.compile_ontology(FIXTURE)
    compile_ontology.write_bundle(bundle, out)
    return bundle, out


def _classes():
    return sorted(yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))["classes"])


def _files(out: Path) -> dict:
    return {name: (out / name).read_bytes() for name in ("bundle.json", "ontology.ttl", "shapes.ttl")}


def test_bundle_header(built):
    bundle, _ = built
    assert sorted(bundle) == sorted(["format", "ontologyIri", "versionIri", "version", "title", "linkml", "owl", "shacl", "sha256", "compiler"])
    assert bundle["format"] == "suci-ontology-bundle/1"
    assert bundle["ontologyIri"] == "https://ns.suci.example/test"
    assert bundle["versionIri"] == "https://ns.suci.example/test/0.1.0"
    assert bundle["version"] == "0.1.0"
    assert bundle["title"] == "Sūci test ontology"
    assert bundle["linkml"] == FIXTURE.read_bytes().decode("utf-8")
    assert bundle["compiler"]["tool"] == "suci-packs compile_ontology"
    assert bundle["compiler"]["linkml"]


def test_files_on_disk_are_the_bundle_texts(built):
    """The server checks bundle.json alone, so the .ttl files beside it must be the very same bytes."""
    bundle, out = built
    raw = (out / "bundle.json").read_bytes()
    assert raw.endswith(b"}\n") and b"\\u" not in raw  # UTF-8, not ASCII escapes
    assert raw.decode("utf-8") == json.dumps(json.loads(raw), sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    assert json.loads(raw) == bundle
    assert (out / "ontology.ttl").read_bytes() == bundle["owl"].encode("utf-8")
    assert (out / "shapes.ttl").read_bytes() == bundle["shacl"].encode("utf-8")


def test_sha256_matches_the_texts(built):
    bundle, _ = built
    for key in ("linkml", "owl", "shacl"):
        assert bundle["sha256"][key] == hashlib.sha256(bundle[key].encode("utf-8")).hexdigest()


def test_owl_declares_ontology_version_and_every_class(built):
    bundle, _ = built
    g = Graph().parse(data=bundle["owl"], format="turtle")
    onto = URIRef("https://ns.suci.example/test")
    assert (onto, RDF.type, OWL.Ontology) in g
    assert (onto, OWL.versionIRI, URIRef("https://ns.suci.example/test/0.1.0")) in g
    assert len(list(g.subjects(RDF.type, OWL.Ontology))) == 1
    for name in _classes():
        assert (SUCI[name], RDF.type, OWL.Class) in g, name


def test_shacl_has_a_node_shape_per_class(built):
    bundle, _ = built
    g = Graph().parse(data=bundle["shacl"], format="turtle")
    targets = {g.value(s, SH.targetClass) for s in g.subjects(RDF.type, SH.NodeShape)}
    assert {SUCI[name] for name in _classes()} <= targets


def test_no_dates_in_the_output(built):
    """A generator date or timestamp would break "bit-identical on re-run" the next day."""
    bundle, _ = built
    for key in ("owl", "shacl"):
        assert "2026-" not in bundle[key] and "generation_date" not in bundle[key]


def test_byte_identical_twice_in_one_process(built, tmp_path):
    _, first = built
    again = tmp_path / "again"
    compile_ontology.write_bundle(compile_ontology.compile_ontology(FIXTURE), again)
    assert _files(again) == _files(first)


def test_byte_identical_across_processes_and_folders(built, tmp_path):
    """Different hash seeds change set and dict order inside the generators; a different folder catches any path in the output."""
    _, first = built
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    schema = elsewhere / FIXTURE.name
    schema.write_bytes(FIXTURE.read_bytes())
    for seed in ("0", "12345"):
        out = tmp_path / f"seed{seed}"
        env = {**os.environ, "PYTHONHASHSEED": seed}
        r = subprocess.run([sys.executable, str(TOOL), str(schema), "--out", str(out)], env=env, capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        assert _files(out) == _files(first), f"PYTHONHASHSEED={seed}"


BAD = {
    "no id": "name: x\nversion: 1.0.0\n",
    "no name": "id: https://ns.suci.example/x\nversion: 1.0.0\n",
    "no version": "id: https://ns.suci.example/x\nname: x\n",
    "version not semver": "id: https://ns.suci.example/x\nname: x\nversion: v1\n",
    "two-part version": "id: https://ns.suci.example/x\nname: x\nversion: '1.0'\n",
    "not a mapping": "- just\n- a list\n",
}


@pytest.mark.parametrize("case", sorted(BAD))
def test_bad_schema_is_refused(case, tmp_path):
    schema = tmp_path / "bad.yaml"
    schema.write_text(BAD[case], encoding="utf-8")
    with pytest.raises(compile_ontology.SchemaRefused):
        compile_ontology.compile_ontology(schema)
    r = subprocess.run([sys.executable, str(TOOL), str(schema), "--out", str(tmp_path / "out")], capture_output=True, text=True)
    assert r.returncode != 0
    assert r.stderr.startswith("refused: ") and r.stderr.count("\n") == 1  # one plain sentence
    assert not (tmp_path / "out").exists()
