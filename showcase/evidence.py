"""Measures every number used in the README and on the site, and writes docs/evidence.json.

    python showcase/evidence.py                 # advisories, example, labelled files
    python showcase/evidence.py REPO [REPO ...]  # also time a scan of these checkouts

Repositories are reported as totals. Their names never reach the output.
"""
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from datarecall import load_advisories, scan

# Table 2 of https://arxiv.org/abs/2108.02922. Papers published in 2020 within a 20% sample, after both were taken down in 2019.
AFTERLIFE = [{"name": "DukeMTMC", "papers": 73}, {"name": "MS-Celeb-1M", "papers": 54}]
ADVISORIES = load_advisories()
FAILS = {"withdrawn", "superseded", "license-changed"}


def wilson(hits, n, z=1.959964):
    if not n:
        return None
    p, d = hits / n, 1 + z * z / n
    middle, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * (middle - half), 1), round(100 * (middle + half), 1)]


def advisories():
    every = ADVISORIES
    return {
        "total": len(every),
        "status": Counter(a.status for a in every),
        "source": Counter(a.source["kind"] for a in every),
        "list": [{"id": a.id, "name": a.name, "status": a.status, "date": a.date} for a in every],
    }


def example():
    """The example project line by line, with the advisory each line sets off."""
    folder, hits = ROOT / "examples" / "shop", {}
    for f in scan(folder, ADVISORIES).findings:
        for line in [f.line, *f.more]:
            hits[f.path, line] = f.advisory.name
    return [{"name": p.name, "lines": [{"text": text, "hit": hits.get((p.name, i))} for i, text in
            enumerate(p.read_text(encoding="utf8").splitlines(), 1) if text.strip()]} for p in sorted(folder.iterdir(), reverse=True)]


def labelled():
    """Each line of labelled.jsonl is an excerpt of a public file, the advisory in question and a label given by reading the file."""
    rows = [json.loads(line) for line in (ROOT / "showcase" / "labelled.jsonl").read_text(encoding="utf8").splitlines()]
    cells, misses = Counter(), []
    with tempfile.TemporaryDirectory() as tmp:
        for i, row in enumerate(rows):
            file = Path(tmp, f"{i}{row['kind']}")
            file.write_text(row["text"], encoding="utf8")
            found = {f.advisory.id for f in scan(file, ADVISORIES).findings}
            outcome = ("tp" if row["uses"] else "fp") if row["id"] in found else ("fn" if row["uses"] else "tn")
            cells[outcome] += 1
            if outcome in ("fp", "fn"):
                misses.append({"row": i + 1, "id": row["id"], "outcome": outcome, "why": row.get("note", "")})
    tp, fp, fn, tn = (cells[k] for k in ("tp", "fp", "fn", "tn"))
    return {
        "files": len(rows), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(100 * tp / (tp + fp), 1), "precision_ci": wilson(tp, tp + fp),
        "recall": round(100 * tp / (tp + fn), 1), "recall_ci": wilson(tp, tp + fn), "mistakes": misses,
    }


def public(repos):
    files, flagged, blocks, act, most, times = 0, 0, 0, 0, None, []
    for repo in repos:
        scan(repo)  # warms the file cache
        runs = []
        for _ in range(5):
            start = time.perf_counter()
            result = scan(repo)
            runs.append(time.perf_counter() - start)
        names = Counter(f.advisory.id for f in result.findings)
        files += result.scanned
        flagged += len(result.findings)
        blocks += len(names)
        act += any(f.advisory.status in FAILS for f in result.findings)
        times.append(statistics.median(runs))
        if names and (most is None or max(names.values()) > most["files_naming_it"]):
            most = {"files": result.scanned, "files_naming_it": max(names.values()), "reported_as": len(names),
                    "seconds": round(times[-1], 2)}
    return {"repos": len(repos), "files": files, "file_findings": flagged, "blocks": blocks, "repos_to_act_on": act,
            "largest": most, "files_per_second": round(files / sum(times)), "machine": f"{platform.system()}, Python {platform.python_version()}"}


def main():
    path = ROOT / "docs" / "evidence.json"
    old = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    shop = subprocess.run([sys.executable, "-m", "datarecall", "scan", "."], cwd=ROOT / "examples" / "shop", capture_output=True,
                          check=False, text=True, encoding="utf8", env=os.environ | {"PYTHONPATH": str(ROOT / "src")})
    out = {"advisories": advisories(), "example": shop.stdout, "example_exit": shop.returncode, "files": example(),
           "afterlife": AFTERLIFE, "labelled": labelled()}
    if sys.argv[1:] or "public" in old:
        out["public"] = public(sys.argv[1:]) if sys.argv[1:] else old["public"]
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("advisories", "example")}, indent=1))


if __name__ == "__main__":
    main()
