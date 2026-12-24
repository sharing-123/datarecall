import json
import time

import pytest

from datarecall import load_advisories, scan

ALL = load_advisories()


@pytest.fixture
def run(tmp_path):
    def go(text, name="a.py", level="medium"):
        file = tmp_path / name
        file.write_text(text, encoding="utf-8")
        return {f.advisory.name: f for f in scan(tmp_path, ALL, level).findings}
    return go


@pytest.mark.parametrize("code, name", [
    ("from datasets import load_dataset as ld\nld('gsm8k')", "GSM8K"),
    ("import datasets as d\nd.load_dataset(path='cais/mmlu')", "MMLU"),
    ("from datasets import load_dataset\nload_dataset('mozilla-foundation/common_voice_13_0', 'en')", "Common Voice on the Hub"),
    ("import sklearn.datasets as s\ns.load_boston()", "Boston housing prices"),
    ("import sklearn.datasets\nsklearn.datasets.load_boston()", "Boston housing prices"),
    ("from torchvision import datasets\ndatasets.CIFAR10('.')", "CIFAR-10"),
    ("import torchvision\ntorchvision.datasets.CIFAR100('.')", "CIFAR-100"),
    ("from tensorflow.keras.datasets import cifar10", "CIFAR-10"),
    ("import gym, d4rl", "D4RL"),
    ("p = 'https://huggingface.co/datasets/openai/gsm8k'", "GSM8K"),
])
def test_loaders_are_resolved_through_imports(run, code, name):
    assert run(code)[name].confidence == "high"


@pytest.mark.parametrize("code", [
    "",
    "x = 1",
    "def load_boston(): return 1\nload_boston()",
    "from mylib import load_dataset\nload_dataset('c4')",
    "from datasets import load_dataset\nload_dataset('allenai/c4')",
    "from datasets import load_dataset\nload_dataset('someone/gsm8k-in-klingon')",
    "from datasets import load_dataset\nname = 'c4'\nload_dataset(name)",
    "from torchvision import datasets\ndatasets.MNIST('.')",
    "from sklearn.datasets import fetch_california_housing",
    "c4 = 'explosive'\neli5 = 'brainwash'",
    "x = ['FB15k-237', 'WN18RR', 'Re-DocRED', 'MMLU-Pro', 'HumanEval+', 'Re-LAION-5B', 'ogbl-citation2', 'PCQM4Mv2', 'MultiWOZ_2.2']",
    "x = 'CIFAR-10-C and CIFAR-10.1'",
    "x = 'SCIFAR-100B'",
])
def test_quiet_when_there_is_nothing_to_say(run, code):
    assert run(code) == {}


def test_a_hub_derivative_counts_only_when_the_parent_was_withdrawn(run):
    load = "from datasets import load_dataset\nload_dataset('someone/{}')"
    assert run(load.format("cifar10-tiny")) == {}
    assert "DukeMTMC" in run(load.format("DukeMTMC-reID"))


def test_a_loader_class_named_after_the_dataset_counts(run):
    assert run("class BookCorpus(Dataset):\n    pass")["BookCorpus"].confidence == "medium"
    assert run("class Eli5Agent:\n    pass\nclass FB15k237(Dataset):\n    pass") == {}


def test_cifar10_is_not_mistaken_for_cifar100(run):
    assert set(run("x = 'CIFAR-100'")) == {"CIFAR-100"}


def test_prose_comments_and_docstrings_are_low_confidence(run):
    assert run("# we avoid DukeMTMC\n") == {}
    assert run('"""We avoid DukeMTMC."""\n') == {}
    assert run("We avoid DukeMTMC.\n", "README.md") == {}
    assert run("We avoid DukeMTMC.\n", "README.md", "low")["DukeMTMC"].line == 1


def test_a_download_link_in_prose_still_counts(run):
    assert run("data from http://vision.cs.duke.edu/DukeMTMC/data", "README.md")["DukeMTMC"].confidence == "high"


@pytest.mark.parametrize("name, text", [
    ("a.R", 'x <- read.csv("DukeMTMC-reID.csv")'), ("a.sql", "SELECT * FROM duke_mtmc_reid, dukemtmc_reid"),
    ("a.yaml", "name: DukeMTMC-reID"), ("a.toml", 'name = "dukemtmc"'), ("a.json", '{"d": "DukeMTMC"}'),
])
def test_other_languages_and_config(run, name, text):
    assert run(text, name)["DukeMTMC"].confidence == "medium"


def test_sql_and_r_comments_are_quiet(run):
    assert run("SELECT 1 -- DukeMTMC", "a.sql") == {}
    assert run("x <- 1 # DukeMTMC", "a.R") == {}


def test_python_that_does_not_parse_is_still_read(run):
    found = run("print 'old'\nds = load_dataset('gsm8k')\n")
    assert (found["GSM8K"].line, found["GSM8K"].confidence) == (2, "medium")


def notebook(*cells, **meta):
    return json.dumps({"cells": [{"cell_type": k, "source": s} for k, s in cells], "metadata": meta, "nbformat": 4})


def test_notebooks_resolve_imports_across_cells(run):
    book = notebook(("markdown", ["# hi"]), ("code", ["%pip install x\n", "from datasets import load_dataset"]),
                    ("code", "\nx = 1\nload_dataset('gsm8k')"))
    f = run(book, "n.ipynb")["GSM8K"]
    assert (f.cell, f.line, f.more) == (3, 3, [])


def test_notebook_shell_lines_do_not_break_parsing(run):
    assert "GSM8K" in run(notebook(("code", "from datasets import load_dataset\n!ls\nif 1:\n    !pwd\nload_dataset('gsm8k')")), "n.ipynb")


def test_repeats_collapse_into_one_finding(run):
    f = run("from sklearn.datasets import load_boston\nload_boston()\n\nload_boston()")["Boston housing prices"]
    assert (f.line, f.more) == (1, [2, 4])


def test_line_numbers_inside_a_multiline_string(run):
    assert run("x = '''\n\nDukeMTMC\n'''")["DukeMTMC"].line == 3


def test_odd_escapes_in_scanned_code_do_not_print_warnings(run, recwarn):
    run(notebook(("code", "import re\nre.compile('\\s')"), ("code", "x = '\\,'")), "n.ipynb")
    assert not recwarn.list


def test_suppression(run):
    line = "x = 'DukeMTMC'  # datarecall: ignore"
    assert run(line) == {}
    assert run(line + "[DR-0002]") == {}
    assert "DukeMTMC" in run(line + "[DR-0001]")


def test_hostile_files_are_reported_and_do_not_stop_the_scan(tmp_path):
    (tmp_path / "a.ipynb").write_text("[]")
    (tmp_path / "b.ipynb").write_text("{broken")
    (tmp_path / "c.py").write_bytes(b"\xff\xfe\x00bad")
    (tmp_path / "d.ipynb").write_text('{"cells": [3]}')
    (tmp_path / "e.py").write_text("x = " + "(" * 5000 + ")" * 5000)
    (tmp_path / "f.md").write_text("x" * 5_000_001)
    (tmp_path / "g.yaml").write_text("name: DukeMTMC")
    r = scan(tmp_path)
    assert [f.path for f in r.findings] == ["g.yaml"]
    assert [p for p, _ in r.skipped] == ["a.ipynb", "b.ipynb", "c.py", "d.ipynb", "f.md"]


def test_installed_packages_are_not_scanned_but_lookalike_folders_are(tmp_path):
    for folder in ("site-packages", ".venv", "my-site-packages"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "a.yaml").write_text("DukeMTMC")
    assert [f.path for f in scan(tmp_path).findings] == ["my-site-packages/a.yaml"]


def test_unicode_and_bom(run):
    assert run("\ufeffx = 'données DukeMTMC 数据'")["DukeMTMC"].line == 1


def test_missing_path():
    with pytest.raises(FileNotFoundError):
        scan("does/not/exist")


def test_scanning_never_changes_a_file(tmp_path):
    file = tmp_path / "a.py"
    file.write_text("raise SystemExit('this must never run')")
    before = file.stat().st_mtime_ns
    scan(tmp_path)
    assert file.stat().st_mtime_ns == before


@pytest.mark.parametrize("kind, text", [
    (".json", '{"dataset": "cifar10"}, ' * 30_000),
    (".yaml", "- cifar10 imagenet\n" * 30_000),
    (".yaml", "wn18rr, wn18, " * 30_000),
    (".py", 'x = """' + "cifar10\n" * 30_000 + '"""\n'),
])
def test_a_name_repeated_thirty_thousand_times_does_not_take_minutes(tmp_path, kind, text):
    file = tmp_path / f"big{kind}"
    file.write_text(text, encoding="utf8")
    start = time.perf_counter()
    assert scan(file).findings
    assert time.perf_counter() - start < 20


def test_a_long_notebook_that_repeats_its_imports_does_not_take_minutes(tmp_path):
    cells = [{"cell_type": "code", "source": f"import numpy as np\nfrom datasets import load_dataset\nx = {i}\n"} for i in range(1500)]
    cells.append({"cell_type": "code", "source": "load_dataset('gsm8k')"})
    file = tmp_path / "long.ipynb"
    file.write_text(json.dumps({"cells": cells, "metadata": {}, "nbformat": 4}), encoding="utf8")
    start = time.perf_counter()
    assert scan(file).findings[0].cell == 1501
    assert time.perf_counter() - start < 20
