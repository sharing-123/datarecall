<img src="assets/banner.webp" width="100%" alt="A curved wall of glass slabs, the withdrawn ones cracked and sealed with red wax">

# datarecall

[![CI](https://github.com/sharing-123/datarecall/actions/workflows/ci.yml/badge.svg)](https://github.com/sharing-123/datarecall/actions/workflows/ci.yml) ![Python 3.11 to 3.14](https://img.shields.io/badge/python-3.11_to_3.14-8f5727) ![MIT](https://img.shields.io/badge/license-MIT-b3202a)

Some datasets are taken back after people have built on them. datarecall reads your source tree and tells you which of yours are on that list, where they are used, and what the primary source says.

[Install](#install) · [What it prints](#what-it-prints) · [How well it works](#how-well-it-works) · [Where it falls short](#where-it-falls-short) · [Correcting an entry](#correcting-an-entry)

<picture>
<source media="(prefers-color-scheme: dark)" srcset="assets/cards-dark.svg">
<img src="assets/cards-light.svg" width="100%" alt="Entries, precision, recall and speed">
</picture>

<img src="assets/journey.webp" width="100%" alt="One unbroken walk through the seven rooms of the archive">

DukeMTMC and MS-Celeb-1M were both taken down in April 2019. In a 20% sample of the papers published the year after, [Peng, Mathur and Narayanan](https://arxiv.org/abs/2108.02922) still counted 73 that used the first and 54 that used the second. A retracted article carries a notice on every page. A withdrawn dataset leaves behind a dead link and a few thousand copies, and nobody tells the training script.

## Install

It is not on PyPI yet, so for now it installs from the repository.

```
pip install git+https://github.com/sharing-123/datarecall
datarecall scan .
```

The only dependency is PyYAML. Python and notebooks are parsed properly, while R, SQL, YAML, TOML, JSON and Markdown are searched as text. Your code is never executed and nothing leaves the machine. The report quotes the text it matched, so dataset names will show up in your CI logs. Use `--sarif` or `--json` with a redirect if that matters to you.

## What it prints

This is the whole output for the two files in [examples/shop](examples/shop).

<!-- example -->
<!-- end -->

<img src="assets/reading.webp" width="100%" alt="A blade of light passes over two code files and leaves a wax seal on each line that names a withdrawn dataset">

Withdrawn and superseded datasets give exit code 1. Corrected and disputed ones are printed as notes and leave the exit code alone, because training on CIFAR-10 is not a mistake, though you may want to know that 3.25% of its test images have near duplicates. `--fail-on` changes where that line is drawn.

A name that turns up in thousands of files is still one entry.

<img src="assets/folding.webp" width="100%" alt="Thousands of file tiles that name the same dataset rise and fold into a single glass slab">

For a line you have already thought about, add `# datarecall: ignore[DR-0002]`. To run it on every commit or pull request, use one of these.

```yaml
# .pre-commit-config.yaml
- repo: https://github.com/sharing-123/datarecall
  rev: main
  hooks:
    - id: datarecall
```

```yaml
# a step in a GitHub workflow
- uses: sharing-123/datarecall@main
```

## The list

There are <!--total-->0<!----> entries. <!--withdrawn-->0<!----> datasets or hosted copies were withdrawn, <!--superseded-->0<!----> were superseded, <!--corrected-->0<!----> have a published correction and <!--disputed-->0<!----> are disputed. Each one is a small YAML file that names its source, says who published that source, and states which copy or version it covers. That last part matters. The Hub removed one copy of MATH after a takedown notice, which says nothing about your own copy.

<table><tr>
<td width="50%"><img src="assets/vault.webp" alt="One slab for each entry"><br>One slab for each entry. The sealed ones were withdrawn.</td>
<td width="50%"><img src="assets/afterlife.webp" alt="Sheets of paper gather around two sealed slabs"><br>Papers from 2020 that used two datasets withdrawn in 2019.</td>
</tr><tr>
<td width="50%"><img src="assets/rail.webp" alt="Blocks stand on a rail of years"><br>Entries by the year their source gives. <!--undated-->0<!----> have no date, and the report says so.</td>
<td width="50%"><img src="assets/colonnade.webp" alt="Columns wound with pearls"><br>One pearl for each of <!--tests-->0<!----> passing tests on <!--machines-->0<!----> machines.</td>
</tr></table>

## How well it works

I collected files from public repositories with loose searches for dataset names, read each one, and wrote down whether it really used the dataset. The rules were tuned on a first batch and then frozen. The numbers below come from a second batch of <!--files-->0<!----> files that the rules had never been adjusted to.

<picture>
<source media="(prefers-color-scheme: dark)" srcset="assets/score-dark.svg">
<img src="assets/score-light.svg" width="100%" alt="Precision and recall with 95% intervals">
</picture>

<img src="assets/trays.webp" width="100%" alt="Marbles drop into four trays, caught, rightly quiet, missed and false alarms">

It raised <!--reported-->0<!----> reports, of which <!--tp-->0<!----> were right, and it missed <!--fn-->0<!----> of <!--uses-->0<!----> real uses. Most misses fall into two groups. The dataset is named only in a comment or a Markdown cell, which is hidden by default, or the code defines its own loader, such as a local `load_boston()`. False alarms came from models, metrics and corrected versions that share a dataset's name.

One person's reading decided the labels, so treat them as careful and not as settled. The files were found by searching for the names, which makes the test harder than ordinary code and says nothing about how common these datasets are.

For speed I scanned the <!--repos-->0<!----> most starred Python repositories tagged machine-learning on a GitHub runner. That came to <!--public_files-->0<!----> files at about <!--speed-->0<!----> files a second with a warm disk cache. <!--to_act-->0<!----> of those repositories contain something to act on. I am not going to name them. A cold disk is much slower, because opening the files then takes longer than reading them.

## How it decides

```mermaid
%%{init: {"theme": "base", "themeVariables": {"primaryColor": "#fbf6ee", "primaryTextColor": "#2a1c14", "primaryBorderColor": "#8f5727", "lineColor": "#b3202a"}}}%%
flowchart LR
    A[Your files] --> B{Python or notebook}
    B -->|yes| C[Resolve imports and calls]
    B -->|no| D[Search the text]
    C --> E[High confidence]
    D --> F[Medium in code and config]
    D --> G[Low in prose and comments]
    E --> H[One report per dataset]
    F --> H
    G -.->|only on request| H
```

An exact id inside `load_dataset`, a known loader such as `CIFAR10` from torchvision, or a known download address counts as high confidence. A distinctive name in a string, a path or a config file is medium. The same name in a comment, a docstring or a README is low, and stays hidden unless you pass `--min-confidence low`. Short names such as `c4` are only believed inside a loader call. FB15k-237 does not set off FB15k.

## Where it falls short

A name assembled at run time is invisible, and so is a renamed file on your disk. File hashes are not checked. Someone's reupload under an unrelated name will pass. The list is short, it leans towards vision, language and graph benchmarks in English, and it was last read against its sources in December 2026. Silence means that nothing on the list was found. It is not a clean bill of health, and nothing here is legal advice.

`aibom` lists the AI components of a repository, and on the example above it quotes the `load_dataset` line and advises you to check the licence, without knowing that this dataset was withdrawn. `datasetvet` examines the contents and licence of one Hugging Face dataset that you name. Both are worth running, for different questions. A shared public record of deprecated datasets was proposed by [Luccioni, Crawford and colleagues](https://arxiv.org/abs/2111.04424) in 2021, and this list is a small attempt at one that a build can read.

## Correcting an entry

An entry here can cost somebody a reputation. If one is wrong, out of date or unfair, open an issue with the correction template and a primary source. An entry whose source no longer supports it will be removed. New entries follow the same rule, described in [CONTRIBUTING.md](CONTRIBUTING.md).

<img src="assets/phone.webp" width="260" align="right" alt="The site on a phone">

The moving pictures are recorded from the site in `docs`, which draws everything from `docs/evidence.json`. To measure and record it all again, run the following.

```
python showcase/evidence.py path/to/some/repositories/*
python showcase/figures.py
python showcase/record.py
```

MIT licensed. The advisories may be reused under the same terms.
