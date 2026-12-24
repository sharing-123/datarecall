"""Asks every source link in the advisories whether it still answers, and fails on the ones that are gone.

Sites that turn scripts away are listed for a person to open. They do not fail the run.
"""
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from datarecall import load_advisories


def status(url):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (link check)"}), timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
        except OSError as e:
            last = str(e)
    return last


advisories = load_advisories()
with ThreadPoolExecutor(8) as pool:
    answers = list(pool.map(lambda a: status(a.source["url"]), advisories))
gone = 0
for a, answer in zip(advisories, answers):
    if answer != 200:
        dead = answer in (404, 410)
        gone += dead
        print("gone " if dead else "check", a.id, answer, a.source["url"])
print(f"{answers.count(200)} of {len(advisories)} links answered, {gone} gone")
sys.exit(1 if gone else 0)
