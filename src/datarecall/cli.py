"""The command line."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .advisories_db import STATUSES, load_advisories
from .scanner import LEVELS, Result, scan

FAIL_ON = "withdrawn,superseded,license-changed"


def _where(f) -> str:
    place = f"{f.path} cell {f.cell} line {f.line}" if f.cell else f"{f.path}:{f.line}"
    more = f" and {len(f.more)} more" if f.more else ""
    return f"{place}{more}  {f.text}  ({f.confidence} confidence)"


def _text(result: Result, failing: set, show: int = 5) -> str:
    """One block per dataset, so that a name used in a thousand files is still one item."""
    groups: dict = {}
    for f in sorted(result.findings, key=lambda f: (-LEVELS[f.confidence], f.path, f.line)):
        groups.setdefault(f.advisory.id, []).append(f)
    order = sorted(groups.values(), key=lambda g: (g[0].advisory.status not in failing, STATUSES.index(g[0].advisory.status), g[0].advisory.id))
    out = []
    for group in order:
        a = group[0].advisory
        out.append(f"{a.status.upper()}{'' if a.status in failing else ' (note)'}  {a.name}  [{a.id}]")
        out += [f"    {_where(f)}" for f in group[:show]]
        if len(group) > show:
            out.append(f"    and {len(group) - show} more files, listed by --json")
        out.append(f"    since        {a.date or 'the source gives no date'}")
        out.append(f"    why          {a.reason}")
        out.append(f"    applies to   {a.scope}")
        out.append(f"    use instead  {a.replacement or 'no replacement on record'}")
        out.append(f"    source       {a.source['url']}\n")
    out += [f"skipped {path}  {why}" for path, why in result.skipped]
    bad = sum(g[0].advisory.status in failing for g in order)
    out.append(f"{result.scanned} files scanned, {bad} datasets to act on, {len(order) - bad} notes, "
               f"{len(result.skipped)} files skipped")
    return "\n".join(out)


def _json(result: Result, failing: set) -> str:
    return json.dumps({
        "version": __version__,
        "scanned": result.scanned,
        "skipped": [{"path": p, "reason": r} for p, r in result.skipped],
        "findings": [f.as_dict() | {"fails": f.advisory.status in failing} for f in result.findings],
    }, indent=2, ensure_ascii=False)


def _sarif(result: Result, failing: set) -> str:
    used = {f.advisory.id: f.advisory for f in result.findings}
    return json.dumps({
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "datarecall", "version": __version__, "rules": [
                {"id": a.id, "shortDescription": {"text": f"{a.name} is {a.status}"},
                 "fullDescription": {"text": a.reason}, "helpUri": a.source["url"]}
                for a in used.values()]}},
            "results": [{
                "ruleId": f.advisory.id,
                "level": "error" if f.advisory.status in failing else "note",
                "message": {"text": f"{f.advisory.name} is {f.advisory.status}. {f.advisory.reason} "
                                    f"Use instead: {f.advisory.replacement or 'no replacement on record'}."},
                "locations": [{"physicalLocation": {
                    "artifactLocation": {"uri": f.path},
                    # Notebook lines are counted per cell, which SARIF cannot express.
                    "region": {"startLine": 1 if f.cell else f.line}}}],
            } for f in result.findings],
        }],
    }, indent=2, ensure_ascii=False)


def _statuses(value: str) -> set:
    chosen = {v.strip() for v in value.split(",") if v.strip()} - {"none"}
    if unknown := chosen - set(STATUSES):
        raise argparse.ArgumentTypeError(f"unknown status {sorted(unknown)}, choose from {', '.join(STATUSES)} or none")
    return chosen


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="datarecall", description="Find withdrawn, superseded and corrected datasets in code.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("scan", help="scan files or folders")
    s.add_argument("paths", nargs="*", default=["."])
    form = s.add_mutually_exclusive_group()
    form.add_argument("--json", action="store_true")
    form.add_argument("--sarif", action="store_true")
    s.add_argument("--min-confidence", choices=list(LEVELS), default="medium")
    s.add_argument("--fail-on", type=_statuses, default=_statuses(FAIL_ON), metavar="STATUSES",
                   help=f"comma separated statuses that give exit code 1 (default {FAIL_ON})")
    s = sub.add_parser("show", help="print one advisory")
    s.add_argument("id")
    sub.add_parser("list", help="list every advisory")
    args = parser.parse_args(argv)
    try:
        advisories = load_advisories()
        if args.command == "scan":
            total = Result([], 0, [])
            for path in args.paths:
                r = scan(path, advisories, args.min_confidence)
                total.findings += r.findings
                total.scanned += r.scanned
                total.skipped += r.skipped
            render = _json if args.json else _sarif if args.sarif else _text
            print(render(total, args.fail_on))
            return int(any(f.advisory.status in args.fail_on for f in total.findings))
        for a in advisories:
            if args.command == "list":
                print(f"{a.id}  {a.status:<16}{a.name}")
            elif a.id == args.id.upper():
                print(json.dumps(vars(a), indent=2, ensure_ascii=False))
                return 0
        if args.command == "show":
            raise ValueError(f"no advisory has the id {args.id}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"datarecall could not finish. {exc}", file=sys.stderr)
        return 2
