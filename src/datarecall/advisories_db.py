"""Loading and validation of the advisory records."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib.resources import files
from pathlib import Path

import yaml

_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # the C parser is several times faster

STATUSES = ("withdrawn", "superseded", "license-changed", "corrected", "disputed")
SOURCE_KINDS = ("author", "host", "paper", "third-party")
MATCH_KEYS = ("huggingface", "python", "openml", "urls", "dois", "names", "weak_names", "unless")
FIELDS = {"id", "name", "aliases", "status", "date", "scope", "reason", "source", "replacement", "match"}


@dataclass(frozen=True)
class Advisory:
    id: str
    name: str
    status: str
    date: str | None
    scope: str
    reason: str
    source: dict
    replacement: str | None
    aliases: list = field(default_factory=list)
    match: dict = field(default_factory=dict)


def problems(record: object) -> list[str]:
    """Return what is wrong with a record, or an empty list."""
    if not isinstance(record, dict):
        return ["the file is not a mapping"]
    found = []
    if missing := FIELDS - record.keys():
        found.append(f"missing fields {sorted(missing)}")
    if extra := record.keys() - FIELDS:
        found.append(f"unknown fields {sorted(map(str, extra))}")
    if found:
        return found
    if not re.fullmatch(r"DR-\d{4}", str(record["id"])):
        found.append("id must look like DR-0001")
    if record["status"] not in STATUSES:
        found.append(f"status must be one of {STATUSES}")
    if record["date"] is not None and not re.fullmatch(r"\d{4}(-\d\d){0,2}", str(record["date"])):
        found.append("date must be a quoted YYYY, YYYY-MM or YYYY-MM-DD, or null")
    for key in ("name", "scope", "reason"):
        if not isinstance(record[key], str) or not record[key].strip():
            found.append(f"{key} is empty")
    source = record["source"]
    if not isinstance(source, dict) or source.keys() != {"url", "publisher", "kind", "accessed"}:
        found.append("source needs exactly url, publisher, kind and accessed")
    else:
        if not re.match(r"https?://", str(source["url"])):
            found.append("source.url must be a web address")
        if source["kind"] not in SOURCE_KINDS:
            found.append(f"source.kind must be one of {SOURCE_KINDS}")
    match = record["match"]
    if not isinstance(match, dict) or not match.keys() <= set(MATCH_KEYS):
        found.append(f"match accepts only {MATCH_KEYS}")
    elif not match.keys() - {"unless"}:
        found.append("match has nothing to look for")
    elif any(not isinstance(v, list) or not all(isinstance(i, str) and i for i in v) for v in match.values()):
        found.append("every match value must be a list of text")
    return found


def load_advisories(folder: str | Path | None = None) -> list[Advisory]:
    root = Path(folder) if folder else files("datarecall") / "advisories"
    out, seen = [], set()
    for path in sorted(root.iterdir(), key=lambda p: p.name):
        if not path.name.endswith(".yaml"):
            continue
        try:
            record = yaml.load(path.read_text(encoding="utf-8"), Loader=_LOADER)
        except yaml.YAMLError as exc:
            raise ValueError(f"{path.name} is not valid YAML. {exc}") from exc
        if bad := problems(record):
            raise ValueError(f"{path.name} is invalid. " + ". ".join(bad))
        if record["id"] in seen:
            raise ValueError(f"{path.name} reuses the id {record['id']}")
        seen.add(record["id"])
        out.append(Advisory(**record))
    return out
