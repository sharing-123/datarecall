import pytest
import yaml

from datarecall import load_advisories, scan
from datarecall.advisories_db import problems

ALL = load_advisories()
CASES = [(a, kind, value) for a in ALL for kind, values in a.match.items() for value in values]


def ids(result):
    return {f.advisory.id for f in result.findings}


def test_the_database_holds_at_least_forty_entries():
    assert len(ALL) >= 40


@pytest.mark.parametrize("advisory, kind, value", CASES, ids=lambda v: getattr(v, "id", str(v)))
def test_every_identifier_is_found_and_every_exception_is_silent(tmp_path, advisory, kind, value):
    if kind == "huggingface":
        code = f"import datasets\ndatasets.load_dataset({value.replace('*', '17_0')!r})\n"
    elif kind == "python":
        code = f"import {value}\n" if "." not in value else f"from {value.rpartition('.')[0]} import {value.rpartition('.')[2]}\n"
    else:
        code = f"x = {value!r}\n"
    (tmp_path / "a.py").write_text(code, encoding="utf-8")
    found = ids(scan(tmp_path, min_confidence="low"))
    assert (advisory.id in found) == (kind != "unless")


@pytest.mark.parametrize("advisory", [a for a in ALL if a.replacement], ids=lambda a: a.id)
def test_the_replacement_never_triggers_its_own_advisory(tmp_path, advisory):
    # MultiWOZ and similar entries name the version, so the replacement is plain text.
    (tmp_path / "a.yaml").write_text(f"name: {advisory.replacement}\n", encoding="utf-8")
    if advisory.replacement.startswith("the improved CICIDS2017"):
        pytest.skip("the corrected files kept the original name")
    assert advisory.id not in ids(scan(tmp_path))


GOOD = yaml.safe_load("""
id: DR-9999
name: n
aliases: []
status: withdrawn
date: null
scope: s
reason: r
source: {url: "https://example.org", publisher: p, kind: author, accessed: "2026-12-24"}
replacement: null
match: {names: [n]}
""")


def test_a_valid_record_passes():
    assert problems(GOOD) == []


@pytest.mark.parametrize("change", [
    {"id": "X"}, {"status": "bad"}, {"date": "June"}, {"reason": ""}, {"match": {}}, {"match": {"unless": ["n"]}},
    {"match": {"names": "n"}}, {"match": {"nmaes": ["n"]}}, {"source": {}}, {"extra": 1},
    {"source": GOOD["source"] | {"url": "ftp://x"}}, {"source": GOOD["source"] | {"kind": "blog"}},
])
def test_a_broken_record_is_refused(change):
    assert problems(GOOD | change)


def test_a_missing_source_is_refused():
    assert problems({k: v for k, v in GOOD.items() if k != "source"})


def test_duplicate_ids_are_refused(tmp_path):
    for name in "ab":
        (tmp_path / f"{name}.yaml").write_text(yaml.safe_dump(GOOD), encoding="utf-8")
    with pytest.raises(ValueError, match="reuses"):
        load_advisories(tmp_path)
