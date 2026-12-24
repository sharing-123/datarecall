# Novelty check, 24 December 2026

Status: passed. aibom, the only one that also reads a source tree for datasets, was installed and run. The others were judged from their source code and documentation.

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

aibom says that a repository loads some dataset, ours says that line 4 loads one its host has withdrawn, and `load_dataset("the_pile_books3")` is the example.

## What was run

aibom 0.2.0 read a small repository with four planted problems, namely Books3 through `load_dataset`, `load_boston` from scikit-learn, a DukeMTMC path in a YAML file and a mention of Tiny Images in the README. It left with exit code 0 and one finding of level info, "Loads a Hugging Face dataset". It quoted the line and advised checking licence and provenance. Nothing in the output says that this dataset was withdrawn, and the other three were not mentioned.

DataSentinel was installed and read but not run, because it takes the URL of one dataset and cannot be pointed at a repository. datasetvet was only read, for the same reason. If either gains a source scan or a list of withdrawn datasets, this comparison has to be done again.
