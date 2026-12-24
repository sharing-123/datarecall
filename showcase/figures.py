"""Draws the SVG figures in the README, for light and dark pages, and fills the numbers in README.md.

    python showcase/figures.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = json.loads((ROOT / "docs" / "evidence.json").read_text(encoding="utf8"))
CI = json.loads((ROOT / "docs" / "ci.json").read_text(encoding="utf8"))
SANS, SERIF = "Segoe UI,Helvetica,Arial,sans-serif", "Cormorant,Georgia,serif"
THEMES = {"dark": {"card": "#17110e", "line": "#4a3527", "ink": "#f1e8d9", "soft": "#b3a595", "seal": "#ef6a5c", "bronze": "#d59a66"},
          "light": {"card": "#fbf6ee", "line": "#dcc9b2", "ink": "#2a1c14", "soft": "#75614f", "seal": "#b3202a", "bronze": "#8f5727"}}


def save(name, theme, height, label, body):
    (ROOT / "assets" / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{height}" viewBox="0 0 1200 {height}" role="img" aria-label="{label}">{body}</svg>\n',
        encoding="utf8", newline="\n")


def cards(c):
    lab, public = E["labelled"], E["public"]
    items = [(E["advisories"]["total"], "entries, each with a source", "ink"), (f"{lab['precision']}%", "precision on unseen files", "seal"),
             (f"{lab['recall']}%", "recall on the same files", "seal"), (f"{public['files_per_second']:,}", "files read per second", "bronze")]
    body = ""
    for i, (value, label, tone) in enumerate(items):
        x = 6 + i * 299
        body += (f'<rect x="{x}" y="6" width="291" height="160" rx="10" fill="{c["card"]}" stroke="{c["line"]}"/>'
                 f'<circle cx="{x + 262}" cy="34" r="8" fill="{c["seal"]}"/><circle cx="{x + 262}" cy="34" r="4.5" fill="none" stroke="{c["card"]}"/>'
                 f'<text x="{x + 26}" y="96" font-family="{SERIF}" font-size="62" fill="{c[tone]}">{value}</text>'
                 f'<text x="{x + 26}" y="136" font-family="{SANS}" font-size="18" fill="{c["soft"]}">{label}</text>')
    return body


def score(c):
    lab, body = E["labelled"], f'<rect x="1" y="1" width="1198" height="258" rx="10" fill="{c["card"]}" stroke="{c["line"]}"/>'
    for i, (name, key, note) in enumerate((("Precision", "precision", f"{lab['tp']} of {lab['tp'] + lab['fp']} reports were right"),
                                           ("Recall", "recall", f"{lab['tp']} of {lab['tp'] + lab['fn']} uses were found"))):
        y, x = 88 + i * 104, lambda v: 230 + v * 8.6
        low, high = lab[key + "_ci"]
        body += (f'<text x="44" y="{y + 8}" font-family="{SERIF}" font-size="32" fill="{c["ink"]}">{name}</text>'
                 f'<rect x="{x(0)}" y="{y - 3}" width="860" height="6" rx="3" fill="{c["line"]}"/>'
                 f'<rect x="{x(low):.0f}" y="{y - 12}" width="{(high - low) * 8.6:.0f}" height="24" rx="12" fill="{c["bronze"]}" opacity=".5"/>'
                 f'<circle cx="{x(lab[key]):.0f}" cy="{y}" r="13" fill="{c["seal"]}"/>'
                 f'<text x="{x(lab[key]):.0f}" y="{y - 24}" text-anchor="middle" font-family="{SANS}" font-size="20" fill="{c["ink"]}">{lab[key]}%</text>'
                 f'<text x="230" y="{y + 38}" font-family="{SANS}" font-size="17" fill="{c["soft"]}">{note}, 95% interval {low} to {high}</text>')
    return body


def numbers():
    """Every number in the README sits between markers and is written from here."""
    lab, public, adv = E["labelled"], E["public"], E["advisories"]
    values = {"total": adv["total"], **adv["status"], "files": lab["files"], "tp": lab["tp"], "fp": lab["fp"], "fn": lab["fn"], "tn": lab["tn"],
              "reported": lab["tp"] + lab["fp"], "uses": lab["tp"] + lab["fn"], "precision": lab["precision"], "recall": lab["recall"],
              "precision_ci": " to ".join(map(str, lab["precision_ci"])), "recall_ci": " to ".join(map(str, lab["recall_ci"])),
              "repos": public["repos"], "public_files": public["files"], "speed": public["files_per_second"], "to_act": public["repos_to_act_on"],
              "blocks": public["blocks"], "raw": public["file_findings"], "largest": public["largest"]["files"], "largest_hits": public["largest"]["files_naming_it"],
              "largest_seconds": public["largest"]["seconds"], "tests": CI["tests"], "machines": len(CI["environments"]),
              "undated": sum(a["date"] is None for a in adv["list"])}
    path = ROOT / "README.md"
    text = path.read_text(encoding="utf8")

    def fill(m):
        v = values[m[1]]
        return f"<!--{m[1]}-->{v:,}<!---->" if isinstance(v, int) else f"<!--{m[1]}-->{v}<!---->"
    text = re.sub(r"<!--(\w+)-->.*?<!---->", fill, text)
    block = "```text\n" + "\n\n".join(E["example"].strip().split("\n\n")) + "\n```"
    text = re.sub(r"(<!-- example -->\n).*?(<!-- end -->)", lambda m: m[1] + block + "\n" + m[2], text, flags=re.DOTALL)
    path.write_text(text, encoding="utf8", newline="\n")


for theme, colors in THEMES.items():
    save("cards", theme, 172, "Key figures", cards(colors))
    save("score", theme, 260, "Precision and recall with their intervals", score(colors))
numbers()
