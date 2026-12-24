# Novelty check, 24 December 2026

Status: open. No competitor has been executed yet, so the gate has not been passed. Everything in the table comes from reading source code and documentation.

The name `datarecall` returned 404 on PyPI. GitHub has two unrelated repositories with similar names, one last touched in 2013 and one in 2022.

| Tool | Input | What it reports | Knows a dataset was withdrawn |
|---|---|---|---|
| [aibom](https://github.com/Hts-Public-Fork/aibom) 0.2.0 | a source tree | that `load_dataset(` or a storage URI appears, through one regex per loader | no, the rule never reads the dataset name |
| [datasetvet](https://github.com/moelsaka01/datasetvet) 0.1.0 | one Hugging Face id | licence conflicts, dead links, duplicates, leakage | no withdrawal check found in its source |
| [DataSentinel](https://github.com/m-rishab/DataSentinal) | one Kaggle or Hugging Face URL | a trust score, plus Crossref retraction checks on citing papers | no, it checks papers |
| [dataset-audit-cli](https://github.com/xaizan100/dataset-audit-cli) 0.1.0 | a tabular file | leakage, drift, quality | no |
| [depdesk](https://pypi.org/project/depdesk/) 0.3.0 | a source tree | retired LLM models | no, it covers models |

`datasetvet` is the strongest neighbour and was missing from the original brief. It has a CLI, a GitHub Action and a published study of 500 datasets. It asks whether one Hugging Face dataset is sound today. It needs the user to name that dataset first.

The idea of a central record of deprecated datasets is not new either. Luccioni, Crawford and colleagues proposed one in [A Framework for Deprecating Datasets](https://arxiv.org/abs/2111.04424). The searches found no maintained implementation, which is weaker than proof that none exists.

## The sentence the gate asks for

Provisional, until the tools have been run. aibom says that a repository loads some dataset, ours says that line 7 loads one its publisher has withdrawn, and `load_dataset("the_pile_books3")` is the example.

## Still to do

Run aibom, datasetvet and DataSentinel on the same sample repository and record the raw output here.
