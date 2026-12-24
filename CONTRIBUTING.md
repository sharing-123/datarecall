# Contributing

## Adding an entry

Copy a file in `src/datarecall/advisories`, give it the next free id and change the contents. Read the primary source from beginning to end first. That means a notice from the authors or the host, their repository, or a paper that examined the data. A news story or a blog post about somebody else's announcement is not enough.

Write what the source says and leave out what you think of it. If the source gives no date, use `null`. Fill in `scope` with care, because many withdrawals concern one hosted copy. Never link to a copy of data that has been withdrawn.

Put exact ids under `huggingface`, `python`, `urls` or `dois`. Use `names` only for words nobody would write by accident, and `weak_names` for the rest. List corrected versions with similar names under `unless`.

## Changing the scanner

```
uv venv
uv pip install -e ".[test]"
uv run --no-sync pytest -n auto
```

Every rule needs a test that it fires and a test that it stays quiet. `showcase/labelled.jsonl` is a held out set. Please do not tune rules against it, or its numbers stop meaning anything.
