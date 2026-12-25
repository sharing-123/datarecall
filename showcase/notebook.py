"""Builds examples/datarecall.ipynb and runs every cell of it, so the saved outputs are real.

    python showcase/notebook.py

Needs nbclient, ipykernel, pandas, matplotlib and an installed datarecall in the same environment.
"""

import os
import sys
import sysconfig
import tempfile
from pathlib import Path

import nbformat as nf
from nbclient import NotebookClient

ROOT = Path(__file__).parents[1]
REPO = "https://github.com/sharing-123/datarecall"
SITE = "https://sharing-123.github.io/datarecall/"
RAW = "https://raw.githubusercontent.com/sharing-123/datarecall/main/assets/"
CELLS = []


def md(text):
    CELLS.append(nf.v4.new_markdown_cell(text.strip()))


def code(text, **meta):
    CELLS.append(nf.v4.new_code_cell(text.strip(), metadata=meta))


def pic(name, alt):
    return f'<p align="center"><img src="{RAW}{name}" width="100%" alt="{alt}"></p>'


md(f'''
{pic("banner.webp", "A curved wall of glass slabs, the withdrawn ones cracked and sealed with red wax")}

<p align="center"><a href="{SITE}"><b>Open the live 3D site</b></a> · <a href="{REPO}"><b>GitHub</b></a> · <a href="{REPO}#where-it-falls-short"><b>Where it falls short</b></a></p>

# datarecall, from a first scan to a guarded repository

Some datasets are taken back after people have built on them. datarecall reads your code and tells you which of yours are on that list. This notebook builds a small project that uses three of them, finds them, repairs the project, and then shows how to run the same check on your own work.

Choose **Runtime → Run all**. Nothing needs uploading and no dataset is downloaded.

| | Section | What you will be able to do |
|---|---|---|
| 1 | Install | get the command and the Python package |
| 2 | A first scan | read a report line by line |
| 3 | Repair | replace, remove or knowingly keep a dataset |
| 4 | Notebooks and notes | tell a finding that fails from one that informs |
| 5 | Quiet mentions | see what is hidden by default |
| 6 | The list | look up one entry and its source |
| 7 | From Python | get the findings as a table |
| 8 | Every commit | wire it into pre-commit or GitHub Actions |
| 9 | Your own project | scan a public repository or a folder |
''')
md("## The live 3D archive\n\nScroll inside the frame to walk through it. Run the cell below if the frame is empty.")
code(f'''
from IPython.display import IFrame

IFrame("{SITE}", width="100%", height=720)
''', cellView="form")
md("## 1. Install\n\nPython 3.11 or later. The only dependency is PyYAML.")
code(f"%pip install -q git+{REPO}")
code("!datarecall --version")
md('''
## 2. A first scan

Here is a project of two files, a training script and a config. They look ordinary, and nothing in them hints at a problem. The files are only written to disk and never run.
''')
code('''
from pathlib import Path

shop = Path("shop")
shop.mkdir(exist_ok=True)

(shop / "train.py").write_text("""\\
from datasets import load_dataset
from sklearn.datasets import load_boston

corpus = load_dataset("the_pile_books3", split="train")
X, y = load_boston(return_X_y=True)
""")

(shop / "reid.yaml").write_text("""\\
dataset:
  name: DukeMTMC-reID
  root: data/DukeMTMC-reID
""");
''')
code('''
!datarecall scan shop
print("exit code", _exit_code)
''')
md(f'''
**How to read one block**

| Part | Meaning |
|---|---|
| `WITHDRAWN` | what happened to the dataset |
| `[DR-0007]` | the entry in the list, which section 6 looks up |
| `train.py:4` | the file and line that name it |
| `high confidence` | an exact id, a known loader or a known address. A name in a string or a config is `medium` |
| `applies to` | which copy or version is meant. Read this before you act |
| `use instead` | a replacement, if the source or its maintainers name one |
| `source` | the page that says so. Open it and judge for yourself |

The exit code is 1 when there is something to act on, 0 when there is not, and 2 when the scan itself could not finish.

{pic("reading.webp", "A blade of light passes over two code files and leaves a wax seal on each line that names a withdrawn dataset")}
''')
md('''
## 3. Repair

There are three honest ways to deal with a finding.

1. **Replace it.** The entry for Boston housing names `fetch_california_housing`.
2. **Remove it.** Books3 has no replacement on record, so the line goes.
3. **Keep it on purpose.** Suppose the DukeMTMC config only reproduces an old table. Add a comment with the entry's id and the reason, and the next reader will know that somebody thought about it.

The comment goes on the line it excuses and covers that line only.
''')
code('''
(shop / "train.py").write_text("""\\
from sklearn.datasets import fetch_california_housing

X, y = fetch_california_housing(return_X_y=True)
""")

(shop / "reid.yaml").write_text("""\\
# Kept to reproduce table 2 of the 2018 report. No new model is trained on it.
dataset:
  name: DukeMTMC-reID  # datarecall: ignore[DR-0002]
  root: data/DukeMTMC-reID  # datarecall: ignore[DR-0002]
""");
''')
code('''
!datarecall scan shop
print("exit code", _exit_code)
''')
md('''
## 4. Notebooks and notes

Notebooks are read cell by cell, and the report gives the cell as well as the line. This one uses CIFAR-10, which nobody has withdrawn. It has a published correction, so it is printed as a note and the exit code stays at 0.
''')
code('''
import nbformat

cells = [
    nbformat.v4.new_markdown_cell("# Baseline"),
    nbformat.v4.new_code_cell("from torchvision.datasets import CIFAR10\\ntrain = CIFAR10(root='data', download=True)"),
]
nbformat.write(nbformat.v4.new_notebook(cells=cells), shop / "baseline.ipynb")
''')
code('''
!datarecall scan shop
print("exit code", _exit_code)
''')
md("Where the line falls is up to you. `--fail-on` takes the statuses that should give exit code 1, or `none` to report without ever failing.")
code('''
!datarecall scan shop --fail-on withdrawn,superseded,corrected
print("exit code", _exit_code)
''')
md('''
## 5. Quiet mentions

A README that warns people away from a dataset should not fail a build. Names in prose, comments and docstrings count as `low` confidence and stay hidden until you ask for them.
''')
code('''
(shop / "README.md").write_text("We no longer train on MS-Celeb-1M.\\n");
''')
code("!datarecall scan shop/README.md")
code("!datarecall scan shop/README.md --min-confidence low")
md(f'''
## 6. The list

{pic("vault.webp", "One slab for each entry")}

`list` prints every entry and `show` prints one in full, with who published the source and when it was last read.
''')
code("!datarecall list")
code("!datarecall show DR-0002")
md('''
## 7. From Python

`scan` takes a path and returns the findings as objects, which is handy for a table or a check inside your own tests. Here is a second project with more to find.
''')
code('''
import pandas as pd
from datarecall import load_advisories, scan

lab = Path("lab")
lab.mkdir(exist_ok=True)
(lab / "vision.py").write_text("""\\
from torchvision.datasets import CIFAR10
faces = "data/ms-celeb-1m/images"
train = CIFAR10("data")
""")
(lab / "text.py").write_text("""\\
from datasets import load_dataset
books = load_dataset("the_pile_books3")
maths = load_dataset("competition_math")
""")

result = scan(lab)
table = pd.DataFrame([f.as_dict() for f in result.findings])
table[["status", "name", "path", "line", "confidence", "replacement"]]
''')
md("Every entry is available in the same way. This counts them by status.")
code('''
import matplotlib.pyplot as plt

counts = pd.Series([a.status for a in load_advisories()]).value_counts().sort_values()
colours = {"withdrawn": "#b3202a", "superseded": "#c98d5b", "corrected": "#8f7a66", "disputed": "#4a4039"}
fig, ax = plt.subplots(figsize=(8, 2.8), dpi=130)
bars = ax.barh(counts.index, counts.to_numpy(), color=[colours.get(s, "#999999") for s in counts.index], height=0.62)
ax.bar_label(bars, padding=4)
ax.set_title(f"{counts.sum()} entries by status", loc="left")
ax.spines[["top", "right", "bottom"]].set_visible(False)
ax.set_xticks([])
plt.show()
''')
md("In a test suite, one assertion keeps withdrawn data out.")
code('''
def test_no_withdrawn_data(folder="shop"):
    withdrawn = [f for f in scan(folder).findings if f.advisory.status == "withdrawn"]
    assert not withdrawn, [f"{f.path}:{f.line} {f.advisory.name}" for f in withdrawn]


test_no_withdrawn_data()
print("nothing withdrawn in shop")
''')
md('''
## 8. Every commit

**With pre-commit**, put this in `.pre-commit-config.yaml` and run `pre-commit install` once.

```yaml
- repo: https://github.com/sharing-123/datarecall
  rev: main
  hooks:
    - id: datarecall
```

**With GitHub Actions**, save this as `.github/workflows/datarecall.yml`.

```yaml
name: datarecall
on: [push, pull_request]
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: sharing-123/datarecall@main
```

**For other tools**, `--json` and `--sarif` print the same findings in a form that programs read.
''')
code('''
import json

report = !datarecall scan lab --json
first = json.loads("\\n".join(report))["findings"][0]
{key: first[key] for key in ("id", "name", "status", "path", "line", "fails")}
''')
md('''
## 9. Your own project

Paste the address of a public repository and run the cell, or leave it empty to scan the folder in `FOLDER`. The code is read where it lies. It is never executed and nothing is sent anywhere.
''')
code('''
REPOSITORY = ""  # @param {type:"string"}
FOLDER = "lab"  # @param {type:"string"}

if REPOSITORY:
    FOLDER = REPOSITORY.rstrip("/").split("/")[-1].removesuffix(".git")
    !git clone --quiet --depth 1 {REPOSITORY} {FOLDER}
!datarecall scan {FOLDER}
''')
md(f'''
## Before you rely on it

A clean result means that nothing on the list was found. The list is short, a name assembled at run time is invisible, and so is a renamed file on your disk. The [README]({REPO}#where-it-falls-short) has the measured error rates and the rest of the limits.

If an entry is wrong or out of date, [open an issue]({REPO}/issues) with a primary source.
''')


def main():
    for i, cell in enumerate(CELLS):
        cell["id"] = f"cell-{i:02d}"
    book = nf.v4.new_notebook(cells=CELLS, metadata={
        "colab": {"provenance": [], "toc_visible": True},
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"}})
    install = next(c for c in CELLS if c.source.startswith("%pip"))
    line, install.source = install.source, "pass"  # the version under test is already installed
    os.environ["PATH"] = sysconfig.get_path("scripts") + os.pathsep + os.environ["PATH"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        NotebookClient(book, timeout=60, record_timing=False, resources={"metadata": {"path": folder}}).execute()
    install.source = line
    book.metadata["language_info"] = {"name": "python"}
    nf.validate(book)
    text = nf.writes(book) + "\n"
    if leaks := [line.strip()[:200] for line in text.splitlines() if Path.home().name in line]:
        sys.exit("an output contains a local path, nothing was written\n" + "\n".join(leaks))
    (ROOT / "examples" / "datarecall.ipynb").write_text(text, encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
