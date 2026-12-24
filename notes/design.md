# Design draft

Nothing here is implemented.

## Command

```
datarecall scan [PATH] [--json | --sarif] [--min-confidence high|medium|low] [--fail-on STATUS]
datarecall show ID
```

Exit code 0 means nothing at or above the threshold, 1 means findings, 2 means the scan itself failed. Scanning is offline and the advisories ship inside the wheel.

A finding carries the file, the line, the advisory id, the matched text, the status, the date, the primary source and the suggested replacement.

## Advisory record

```yaml
id: DR-2023-0001
name: Books3
aliases: [the_pile_books3]
status: withdrawn        # withdrawn, corrected, superseded, disputed, license-changed
date: null               # null when the source gives none
scope: the Hugging Face copy
identifiers:
  huggingface: [the_pile_books3, defunct-datasets/the_pile_books3]
hashes: []
reason: Defunct on the Hub after reported copyright infringement.
source: {url: ..., accessed: 2026-12-24, publisher: Hugging Face}
replacement: null
```

`scope` is an addition to the brief. Several withdrawals concern one hosted copy or one version, and calling the whole dataset withdrawn would be false.

## Confidence

| Level | Evidence | Default |
|---|---|---|
| high | an exact id inside a known loader, a DOI, a known download URL, a file hash | reported |
| medium | a distinctive name in config, SQL or a path | reported |
| low | an ambiguous name such as `c4` or `boston` in prose | hidden |

Python is parsed with `ast`, notebooks cell by cell, the rest line by line. A suppression comment, `# datarecall: ignore[ID]`, covers deliberate use such as teaching.

## Corrections

An issue template lets a maintainer dispute an entry. A disputed entry with no surviving primary source is removed.
