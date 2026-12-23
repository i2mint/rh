"""What a generated page shows after its fields are edited. The page's scripts run in node."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from rh import MeshBuilder

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="needs node")

CURRENCIES = ({"eur": ["usd"], "usd": ["eur"]}, {"eur": "return usd / 2;", "usd": "return eur * 2;"})
CHAIN = ({"b": ["a"], "c": ["b"]}, {"b": "return a + 1;", "c": "return b * 10;"})


def _after(tmp_path, mesh_and_functions, initial_values, *edits):
    builder = MeshBuilder(*mesh_and_functions, initial_values, output_dir=str(tmp_path))
    command = [NODE, str(Path(__file__).with_name("run_page.js")), str(builder.build_app())]
    done = subprocess.run(
        [*command, json.dumps(edits)], capture_output=True, text=True, timeout=60, check=True
    )
    page = json.loads(done.stdout)
    assert page["errors"] == [] and page["draws"] <= 1 + len(edits)
    return page["formData"]


@pytest.mark.parametrize("field, value, expected", [("eur", 5, (5, 10)), ("usd", 8, (4, 8))])
def test_either_of_two_linked_fields_can_be_edited(tmp_path, field, value, expected):
    shown = _after(tmp_path, CURRENCIES, {"eur": 1, "usd": 2}, [field, value])
    assert (shown["eur"], shown["usd"]) == expected


def test_edits_of_one_field_after_the_other(tmp_path):
    edits = ["eur", 5], ["usd", 6], ["usd", 8]
    assert _after(tmp_path, CURRENCIES, {"eur": 1, "usd": 2}, *edits) == {"eur": 4, "usd": 8}


def test_a_chain_is_followed_to_its_end(tmp_path):
    start = {"a": 1, "b": 2, "c": 20}
    assert _after(tmp_path, CHAIN, start, ["a", 4]) == {"a": 4, "b": 5, "c": 50}


@pytest.mark.parametrize("field, expected", [("b", (1, 7, 70)), ("c", (1, 2, 7))])
def test_a_computed_field_that_is_edited_keeps_its_value(tmp_path, field, expected):
    shown = _after(tmp_path, CHAIN, {"a": 1, "b": 2, "c": 20}, [field, 7])
    assert (shown["a"], shown["b"], shown["c"]) == expected


def test_a_field_nothing_depends_on_shows_its_edit(tmp_path):
    shown = _after(tmp_path, CHAIN, {"a": 1, "b": 2, "c": 20, "note": "x"}, ["note", "y"])
    assert shown == {"a": 1, "b": 2, "c": 20, "note": "y"}


def test_a_field_can_be_emptied(tmp_path):
    assert _after(tmp_path, CURRENCIES, {"eur": 1, "usd": 2}, ["eur"]) == {"usd": 2}
