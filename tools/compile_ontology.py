#!/usr/bin/env python3
# Copyright (c) 2026 Ashutosh Sinha. All rights reserved. Sūci Packs. Proprietary: see LICENSE.
"""Compiles a LinkML schema into an ontology bundle (OWL, SHACL and bundle.json) that Sūci Server publishes as an ontology Edition.

The output is byte-identical on every run, because an R2 release gate is "bit-identical on re-run" and the server keys the
Edition on these bytes.

    uv run tools/compile_ontology.py <schema.yaml> --out <dir>
"""
import argparse
import hashlib
import json
import re
import sys
import warnings
from importlib.metadata import version as package_version
from pathlib import Path

import yaml
from rdflib import OWL, RDF, Graph, URIRef

FORMAT = "suci-ontology-bundle/1"
TOOL = "suci-packs compile_ontology"
# semver-like: 1.2.3, optionally with a pre-release or build suffix (1.2.3-rc.1, 1.2.3+b5)
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]+)?$")


class SchemaRefused(ValueError):
    """A schema the compiler will not turn into a bundle; the message is one plain sentence for the person who wrote it."""


def _check_header(text: str) -> dict:
    """Reads id, name, version and title before LinkML sees the schema, so a bad header is refused in plain words."""
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise SchemaRefused(f"The schema is not valid YAML ({e.__class__.__name__}).") from e
    if not isinstance(doc, dict):
        raise SchemaRefused("The schema is not a LinkML schema (expected a YAML mapping).")
    for key in ("id", "name", "version"):
        if not isinstance(doc.get(key), (str, int, float)) or not str(doc[key]).strip():
            raise SchemaRefused(f"The schema has no {key}; an ontology Edition needs an id, a name and a version.")
    ver = str(doc["version"])
    if not SEMVER.match(ver):
        raise SchemaRefused(f"The schema version {ver!r} is not semver-like (for example 1.2.3).")
    return {"id": str(doc["id"]).rstrip("/"), "name": str(doc["name"]), "version": ver, "title": str(doc.get("title") or doc["name"])}


def _canonical_turtle(graph: Graph) -> str:
    """Serialises a graph as Turtle with W3C RDFC-1.0 canonical blank-node labels and sorted triples.

    LinkML's own helper does this with pyoxigraph. When a graph is not standard RDF (an invalid IRI, say) the helper quietly falls
    back to rdflib, whose Turtle is a different shape; we turn that warning into an error, so a bundle is only ever made one way
    and the bytes do not depend on which path happened to run.
    """
    from linkml_runtime.utils.rdf_canonicalize import RDFCanonicalizationWarning, canonicalize_rdf_graph

    with warnings.catch_warnings():
        warnings.simplefilter("error", RDFCanonicalizationWarning)
        return canonicalize_rdf_graph(graph, output_format="turtle")


def _owl(path: Path, header: dict) -> str:
    from linkml.generators.owlgen import OwlSchemaGenerator

    gen = OwlSchemaGenerator(
        str(path),
        # Pinned rather than left to LinkML's defaults, which it says will change: the same schema must give the same OWL.
        skip_vacuous_min_zero_cardinality_axioms=True,
        skip_vacuous_local_range_axioms=True,
        consolidate_cardinality_axioms=True,
        # The default "#" makes enum values IRIs like ...test#Sector#BANK (two fragments: not a valid IRI) when the schema's
        # prefix already ends in "#", as ours do. "." gives ...test#Sector.BANK, a plain CURIE (suci:Sector.BANK); "/" would
        # need escaping in Turtle (suci:Sector\/BANK), which not every parser accepts.
        enum_iri_separator=".",
    )
    g = gen.as_graph()
    onto = URIRef(header["id"])
    if (onto, RDF.type, OWL.Ontology) not in g:
        raise SchemaRefused(f"The OWL generator did not declare {onto} as an owl:Ontology.")
    g.set((onto, OWL.versionIRI, URIRef(f"{header['id']}/{header['version']}")))
    return _canonical_turtle(g)


def _shacl(path: Path) -> str:
    from linkml.generators.shaclgen import ShaclGenerator

    return _canonical_turtle(ShaclGenerator(str(path)).as_graph())


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compile_ontology(path) -> dict:
    """Compiles one LinkML schema and returns the bundle (the dict written as bundle.json)."""
    path = Path(path)
    # bytes, then decode: read_text would translate line endings, and the bundle holds the source exactly as read
    linkml_text = path.read_bytes().decode("utf-8")
    header = _check_header(linkml_text)
    owl = _owl(path, header)
    shacl = _shacl(path)
    return {
        "format": FORMAT,
        "ontologyIri": header["id"],
        "versionIri": f"{header['id']}/{header['version']}",
        "version": header["version"],
        "title": header["title"],
        "linkml": linkml_text,
        "owl": owl,
        "shacl": shacl,
        "sha256": {"linkml": _sha256(linkml_text), "owl": _sha256(owl), "shacl": _sha256(shacl)},
        "compiler": {"tool": TOOL, "linkml": package_version("linkml")},
    }


def bundle_json(bundle: dict) -> str:
    """The bundle.json text: keys sorted, 2-space indent, UTF-8 (not \\u escapes), trailing newline."""
    return json.dumps(bundle, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def write_bundle(bundle: dict, out) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # write bytes, so no platform newline translation changes what the hashes cover
    (out / "ontology.ttl").write_bytes(bundle["owl"].encode("utf-8"))
    (out / "shapes.ttl").write_bytes(bundle["shacl"].encode("utf-8"))
    (out / "bundle.json").write_bytes(bundle_json(bundle).encode("utf-8"))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Compile a LinkML schema into a Sūci ontology bundle.")
    p.add_argument("schema", type=Path)
    p.add_argument("--out", type=Path, required=True, help="folder for ontology.ttl, shapes.ttl and bundle.json")
    args = p.parse_args(argv)
    try:
        bundle = compile_ontology(args.schema)
    except FileNotFoundError:
        print(f"refused: {args.schema} does not exist.", file=sys.stderr)
        return 2
    except SchemaRefused as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    write_bundle(bundle, args.out)
    print(f"{bundle['versionIri']} -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
