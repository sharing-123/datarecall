# datarecall

Some datasets get taken down, replaced or found to be faulty after people have built on them. datarecall reads your source tree and tells you which of yours are on that list, where they are used, and what the primary source says.

```
datarecall scan .
```

It parses Python and notebooks, and matches text in R, SQL, config files and Markdown. Nothing is executed and nothing leaves your machine. Note that the report quotes the matched text, so dataset names will show up in CI logs.

Withdrawn and superseded datasets give exit code 1. Corrected and disputed ones are printed as notes, because using CIFAR-10 is not a mistake. Change that with `--fail-on`. Add `--json` or `--sarif` for machines, and `# datarecall: ignore[DR-0002]` on a line you have already thought about.

## What it cannot see

A dataset name built at run time is missed, and so is a local file that was renamed. A name that only appears in prose or a comment is hidden unless you pass `--min-confidence low`. The list is short and hand checked, so silence means that nothing on the list was found.

## Entries

Every record in `src/datarecall/advisories` cites a source and says which copy or version it covers. If one is wrong or unfair, open an issue with the correction template.
