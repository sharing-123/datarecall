import json
from pathlib import Path

import pytest

from datarecall.cli import main

SHOP = str(Path(__file__).parents[1] / "examples" / "shop")


def test_the_example_reports_three_datasets(capsys):
    assert main(["scan", SHOP]) == 1
    out = capsys.readouterr().out
    assert all(name in out for name in ("DukeMTMC", "Books3", "Boston housing", "fetch_california_housing", "2019-04"))
    assert "2 files scanned, 3 datasets to act on, 0 notes, 0 files skipped" in out


def test_json(capsys):
    main(["scan", SHOP, "--json"])
    data = json.loads(capsys.readouterr().out)
    assert {f["id"] for f in data["findings"] if f["fails"]} == {"DR-0002", "DR-0007", "DR-0015"}
    assert all(f["source"].startswith("http") for f in data["findings"])


def test_sarif(capsys):
    main(["scan", SHOP, "--sarif"])
    run = json.loads(capsys.readouterr().out)["runs"][0]
    assert {r["ruleId"] for r in run["results"]} == {r["id"] for r in run["tool"]["driver"]["rules"]}
    assert run["results"][0]["locations"][0]["physicalLocation"]["region"]["startLine"] >= 1


def test_corrected_datasets_are_notes_unless_asked(tmp_path, capsys):
    (tmp_path / "a.yaml").write_text("MMLU")
    assert main(["scan", str(tmp_path)]) == 0
    assert "(note)" in capsys.readouterr().out
    assert main(["scan", str(tmp_path), "--fail-on", "corrected"]) == 1


def test_exit_codes(tmp_path, capsys):
    assert main(["scan", str(tmp_path)]) == 0
    assert main(["scan", str(tmp_path / "nope")]) == 2
    assert main(["scan", SHOP, "--fail-on", "none"]) == 0
    assert main(["show", "dr-0002"]) == 0
    assert main(["show", "DR-0000"]) == 2
    assert main(["list"]) == 0
    with pytest.raises(SystemExit) as stop:
        main(["scan", SHOP, "--fail-on", "typo"])
    assert stop.value.code == 2


def test_a_dataset_named_in_many_files_is_reported_once(tmp_path, capsys):
    for i in range(40):
        (tmp_path / f"{i:02}.yaml").write_text("task: mmlu")
    main(["scan", str(tmp_path)])
    out = capsys.readouterr().out
    assert out.count("DR-0037") == 1 and "and 35 more files" in out and len(out.splitlines()) < 20
