"""The Power BI files must only refer to tables, columns and measures that exist."""

import json
import re

import pytest

from promolens.config import PROJECT_ROOT

MODEL = PROJECT_ROOT / "powerbi" / "PromoLens.SemanticModel" / "definition"
REPORT = PROJECT_ROOT / "powerbi" / "PromoLens.Report" / "definition"


@pytest.fixture(scope="module")
def model():
    columns, measures, dax = set(), set(), []
    for path in (MODEL / "tables").glob("*.tmdl"):
        body = path.read_text(encoding="utf-8")
        columns |= {(path.stem, c) for c in re.findall(r"^\tcolumn (\S+)", body, re.M)}
        measures |= {m[0] or m[1] for m in re.findall(r"^\tmeasure (?:'([^']+)'|([^\s=]+))", body, re.M)}
        if path.stem == "_Measures":
            dax.append(body.split("\tcolumn placeholder")[0])
    return columns, measures, "\n".join(dax)


def test_dax_references_exist(model):
    columns, measures, dax = model
    code = re.sub(r"^\s*///.*$", "", dax, flags=re.M)
    for table, column in re.findall(r"\b([a-z_]+)\[([^\]]+)\]", code):
        assert (table, column) in columns, f"{table}[{column}]"
    for name in re.findall(r"(?<![\w\]])\[([^\]]+)\]", code):
        assert name in measures, name


def test_visual_fields_exist(model):
    columns, measures, _ = model
    found = 0
    for path in REPORT.rglob("*.json"):
        for kind, entity, name in _fields(json.loads(path.read_text(encoding="utf-8"))):
            found += 1
            assert (name in measures) if kind == "Measure" else ((entity, name) in columns), name
    assert found > 60


def test_visuals_stay_on_the_page():
    for path in REPORT.rglob("visual.json"):
        box = json.loads(path.read_text(encoding="utf-8"))["position"]
        assert box["x"] + box["width"] <= 1280 and box["y"] + box["height"] <= 720, path


def _fields(node):
    if isinstance(node, dict):
        for kind in ("Measure", "Column"):
            if kind in node and "Property" in node[kind]:
                yield kind, node[kind]["Expression"]["SourceRef"]["Entity"], node[kind]["Property"]
        for value in node.values():
            yield from _fields(value)
    elif isinstance(node, list):
        for value in node:
            yield from _fields(value)
