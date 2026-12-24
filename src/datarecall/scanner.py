"""Static scanning. Files are read and parsed, never executed."""

from __future__ import annotations

import ast
import copy
import io
import json
import os
import re
import tokenize
import warnings
from bisect import bisect_right
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from .advisories_db import Advisory, load_advisories

LEVELS = {"low": 0, "medium": 1, "high": 2}
CODE = {".r", ".sql"}
CONFIG = {".yaml", ".yml", ".toml", ".json", ".cfg", ".ini"}
PROSE = {".md", ".rst", ".rmd", ".qmd"}
SKIP_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", "site-packages",
    "dist-packages", ".tox", ".nox", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints",
}
MAX_BYTES = 5_000_000
HF_LOADERS = {"datasets.load_dataset", "datasets.load_dataset_builder", "datasets.load.load_dataset"}
HF_CALL = re.compile(r"""\bload_dataset(?:_builder)?\(\s*(?:path\s*=\s*)?["']([^"']+)["']""")
HF_URL = re.compile(r"(?:huggingface\.co|hf\.co)/datasets/([\w.-]+(?:/[\w.-]+)?)|hf://datasets/([\w.-]+/[\w.-]+)")
IGNORE = re.compile(r"datarecall:\s*ignore(?:\[([^\]]*)\])?")


@dataclass
class Finding:
    advisory: Advisory
    path: str
    line: int
    text: str
    confidence: str
    cell: int | None = None
    more: list = field(default_factory=list)

    def as_dict(self) -> dict:
        a = self.advisory
        return {
            "id": a.id, "name": a.name, "status": a.status, "date": a.date, "path": self.path,
            "line": self.line, "cell": self.cell, "other_lines": self.more, "text": self.text,
            "confidence": self.confidence, "scope": a.scope, "reason": a.reason,
            "source": a.source["url"], "replacement": a.replacement,
        }


@dataclass
class Result:
    findings: list
    scanned: int
    skipped: list


def _name_pattern(name: str) -> str:
    parts = [re.escape(p) for p in re.split(r"[-_\s]+", name) if p]
    end = r"(?![A-Za-z0-9])" if name[-1].isalnum() else ""
    return r"(?<![A-Za-z0-9])" + r"[-_ ]?".join(parts) + end


_SEPARATORS = str.maketrans("", "", "-_ ")


def _squash(text: str) -> str:
    return text.lower().translate(_SEPARATORS)


class _Rules:
    def __init__(self, advisories: list[Advisory]):
        self.advisories = advisories
        self.hf, self.hf_globs, self.python, self.openml = {}, [], {}, {}
        self.text, self.words, self.idle = [], {"fetchopenml"}, False
        for a in advisories:
            m = a.match
            for i in m.get("huggingface", []):
                if "*" in i:
                    self.hf_globs.append((i.lower(), a))
                else:
                    self.hf[i.lower()] = a
            self.python |= {i: a for i in m.get("python", [])}
            self.openml |= {i.lower(): a for i in m.get("openml", [])}
            unless = self._join(m.get("unless", []))
            for key, level in (("names", "medium"), ("weak_names", "low")):
                if m.get(key):
                    self.text.append((a, level, self._join(m[key]), unless, [_squash(n) for n in m[key]]))
            self.words |= {_squash(i.split("*")[0]) for i in m.get("huggingface", [])}
            self.words |= {_squash(i.rsplit(".", 1)[-1]) for i in m.get("python", [])}
            addresses = m.get("urls", []) + m.get("dois", [])
            if addresses:
                links = [re.escape(u) + r"(?![A-Za-z0-9])" for u in addresses]
                self.text.append((a, "high", re.compile("|".join(links), re.IGNORECASE), None, [_squash(u) for u in addresses]))

    @staticmethod
    def _join(names):
        return re.compile("|".join(map(_name_pattern, names)), re.IGNORECASE) if names else None

    def narrowed(self, source: str) -> _Rules:
        """Drop the text patterns that cannot occur in this file. Most files keep none."""
        squashed, small = _squash(source), copy.copy(self)
        small.text = [t for t in self.text if any(word in squashed for word in t[4])]
        small.idle = not small.text and not any(word in squashed for word in self.words)
        return small

    def hub(self, name: str) -> Advisory | None:
        name = name.lower().strip("/")
        return self.hf.get(name) or next((a for g, a in self.hf_globs if fnmatchcase(name, g)), None)

    def in_text(self, text: str, prose: bool):
        """Yield (advisory, confidence, offset, matched text)."""
        for m in HF_URL.finditer(text):
            if a := self.hub(m[1] or m[2]):
                yield a, "high", m.start(), m[0]
        for a, level, pattern, unless, _ in self.text:
            spans = None
            for m in pattern.finditer(text):
                if unless and spans is None:
                    spans = [u.span() for u in unless.finditer(text)]
                # Exceptions come in order and never overlap, so only the last one to start can cover this.
                k = bisect_right(spans, m.start(), key=lambda s: s[0]) if spans else 0
                if k and m.end() <= spans[k - 1][1]:
                    continue
                yield a, "low" if prose and level == "medium" else level, m.start(), m[0]


def _dotted(node: ast.AST, imports: dict) -> str | None:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name) or node.id not in imports:
        return None
    return ".".join([imports[node.id], *reversed(parts)])


def _argument(call: ast.Call, position: int, keyword: str):
    node = next((k.value for k in call.keywords if k.arg == keyword), None)
    if node is None and len(call.args) > position:
        node = call.args[position]
    return node.value if isinstance(node, ast.Constant) else None


def _parse(source: str) -> ast.Module:
    with warnings.catch_warnings():  # invalid escapes in the scanned code are not our business
        warnings.simplefilter("ignore")
        return ast.parse(source)


def _python(source: str, rules: _Rules):
    """Yield (advisory, confidence, line, text) for one Python source."""
    tree = _parse(source)
    imports, docstrings, hub_ids = {}, set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                imports[n.asname or n.name.split(".")[0]] = n.name if n.asname else n.name.split(".")[0]
                if a := rules.python.get(n.name):
                    yield a, "high", node.lineno, n.name
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for n in node.names:
                full = f"{node.module}.{n.name}"
                imports[n.asname or n.name] = full
                if a := rules.python.get(full) or rules.python.get(node.module):
                    yield a, "high", node.lineno, full
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            docstrings.add(id(node.value))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Attribute, ast.Name)):
            full = _dotted(node, imports)
            if full and (a := rules.python.get(full)):
                yield a, "high", node.lineno, full
        elif isinstance(node, ast.Call):
            full = _dotted(node.func, imports)
            if full in HF_LOADERS:
                hub_ids.update(id(n) for n in [*node.args[:1], *(k.value for k in node.keywords if k.arg == "path")])
                name = _argument(node, 0, "path")
                if isinstance(name, str) and (a := rules.hub(name)):
                    yield a, "high", node.lineno, name
            elif full == "sklearn.datasets.fetch_openml":
                for name in (_argument(node, 0, "name"), _argument(node, 99, "data_id")):
                    if a := rules.openml.get(str(name).lower()):
                        yield a, "high", node.lineno, str(name)
        elif isinstance(node, ast.ClassDef):  # class BookCorpus(Dataset) is a loader in all but name
            for a, level, _, text in rules.in_text(node.name, False):
                yield a, level, node.lineno, text
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            breaks = None
            for a, level, offset, text in rules.in_text(node.value, id(node) in docstrings):
                if breaks is None:
                    breaks = [m.start() for m in re.finditer("\n", node.value)]
                # Someone's derivative is not the dataset it is named after, unless the images
                # or text it was built from have been withdrawn.
                if id(node) in hub_ids and a.status != "withdrawn":
                    continue
                yield a, level, node.lineno + bisect_right(breaks, offset), text
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type == tokenize.COMMENT:
            for a, level, _, text in rules.in_text(tok.string, True):
                yield a, level, tok.start[0], text


def _lines(source: str, rules: _Rules, prose: bool, comment: str | None = None):
    for number, line in enumerate(source.splitlines(), 1):
        cut = line.find(comment) if comment else -1
        for a, level, offset, text in rules.in_text(line, prose):
            yield a, "low" if level == "medium" and 0 <= cut <= offset else level, number, text
        for m in HF_CALL.finditer(line):
            if (a := rules.hub(m[1])) and not (0 <= cut <= m.start()):
                yield a, "medium", number, m[1]


def _code(source: str, rules: _Rules) -> list:
    """Parse Python, and fall back to line matching when it does not parse."""
    try:
        return list(_python(source, rules))
    except (SyntaxError, ValueError, RecursionError, tokenize.TokenError):
        return list(_lines(source, rules, prose=False, comment="#"))


def _hits(path: Path, source: str, rules: _Rules):
    """Yield (cell, source, hits) for each independently numbered part of a file."""
    kind = path.suffix.lower()
    if kind == ".ipynb":
        book = json.loads(source)
        cells = book.get("cells") if isinstance(book, dict) else None
        if not isinstance(cells, list):
            raise ValueError("not a version 4 notebook")
        language = ((book.get("metadata") or {}).get("kernelspec") or {}).get("language", "python")
        earlier, seen = "", {}
        for number, cell in enumerate(cells, 1):
            text = cell.get("source", "")
            text = "".join(text) if isinstance(text, list) else str(text)
            if cell.get("cell_type") != "code":
                yield number, text, list(_lines(text, rules, prose=True))
            elif str(language).lower() != "python":
                yield number, text, list(_lines(text, rules, prose=False, comment="#"))
            else:
                clean = re.sub(r"(?m)^(\s*)[%!].*$", r"\1pass", text)
                # Imports from earlier cells are put on one line so that names resolve.
                hits = _code(earlier + "\n" + clean, rules) if earlier else _code(clean, rules)
                shift = 1 if earlier else 0
                yield number, text, [(a, c, n - shift, t) for a, c, n, t in hits if n > shift]
                for line in _imports(clean):  # each import is kept once, in the place where it came last
                    seen.pop(line, None)
                    seen[line] = None
                earlier = "; ".join(seen)
    elif rules.idle:  # nothing in this file could match, so it is not worth parsing
        yield None, source, []
    elif kind in {".py", ".pyi"}:
        yield None, source, _code(source, rules)
    else:
        comment = {".r": "#", ".sql": "--", ".yaml": "#", ".yml": "#", ".toml": "#"}.get(kind)
        yield None, source, list(_lines(source, rules, kind in PROSE, comment))


def _imports(source: str) -> list[str]:
    try:
        tree = _parse(source)
    except (SyntaxError, ValueError, RecursionError):
        return []
    return [ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]


def _files(root: Path):
    if root.is_file():
        yield root
        return
    wanted = {".py", ".pyi", ".ipynb"} | CODE | CONFIG | PROSE
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            if Path(name).suffix.lower() in wanted:
                yield Path(folder, name)


def _ignored(line: str, advisory: Advisory) -> bool:
    m = IGNORE.search(line)
    return bool(m) and (m[1] is None or advisory.id in re.split(r"[,\s]+", m[1]))


def scan(path=".", advisories=None, min_confidence: str = "medium") -> Result:
    """Scan a file or folder and return one finding per advisory and file."""
    root = Path(path)
    if not root.exists():
        raise FileNotFoundError(f"{path} does not exist")
    rules = _Rules(load_advisories() if advisories is None else advisories)
    floor = LEVELS[min_confidence]
    findings, skipped, scanned, is_folder = [], [], 0, root.is_dir()
    for file in _files(root):
        shown = (file.relative_to(root) if is_folder else file).as_posix()
        try:
            with file.open("rb") as handle:
                raw = handle.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                skipped.append((shown, "larger than 5 MB"))
                continue
            source = raw.decode("utf-8-sig").replace("\r\n", "\n")
            parts = list(_hits(file, source, rules.narrowed(source)))
        except (OSError, ValueError, RecursionError, AttributeError) as exc:
            skipped.append((shown, f"{type(exc).__name__} {exc}"[:120]))
            continue
        scanned += 1
        best: dict[str, Finding] = {}
        for cell, source, hits in parts:
            lines, ignored = source.splitlines(), {}
            for a, level, number, text in sorted(hits, key=lambda h: (h[2], -LEVELS[h[1]])):
                if LEVELS[level] < floor:
                    continue
                if (a.id, number) not in ignored:
                    ignored[a.id, number] = _ignored(lines[number - 1] if 0 < number <= len(lines) else "", a)
                if ignored[a.id, number]:
                    continue
                old, new = best.get(a.id), Finding(a, shown, number, text, level, cell)
                if old is None:
                    best[a.id] = new
                    continue
                if LEVELS[level] > LEVELS[old.confidence]:
                    new.more, best[a.id], old = [*old.more, _place(old)], new, new
                elif _place(new) != _place(old):
                    old.more.append(_place(new))
        for f in best.values():
            f.more = [p for p in dict.fromkeys(f.more) if p != _place(f)]
        findings += best.values()
    return Result(findings, scanned, skipped)


def _place(f: Finding):
    return f"{f.cell}:{f.line}" if f.cell else f.line
