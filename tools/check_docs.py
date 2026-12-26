#!/usr/bin/env python3
"""Finds what the docs point at that is not there.

    python3 tools/check_docs.py

Checks every tracked .md and .html: the links and pictures, and in the .md files the files named by a path
(`docs/plan.md`). A named path counts as there if any file of the repository ends in it, so it can be written from a
device's folder. Pages in a history/ folder are records: only their links are checked. Links to files git ignores
(figures from copyrighted manuals) are left out. Exits 1 if anything is missing.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINK = re.compile(r'\]\(([^)#\s]+)(?:#[^)]*)?\)|(?:src|href)="([^"#]+)"')
NAMED = re.compile(r"`((?:[\w.-]+/)+[\w.-]+\.(?:md|py|html|kt|go|sh))`")


def tracked():
    out = subprocess.run(["git", "-C", ROOT, "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\0") if f and os.path.exists(os.path.join(ROOT, f))]


def ignored(path):
    return subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", path]).returncode == 0


def missing(page, files):
    with open(os.path.join(ROOT, page), encoding="utf-8") as f:
        text = f.read()
    for a, b in LINK.findall(text):
        link = a if page.endswith(".md") else b     # in a page, "](" is JavaScript
        link = link or b
        if "://" in link or link.startswith(("data:", "mailto:")) or not re.fullmatch(r"[\w./-]+", link):
            continue
        path = os.path.normpath(os.path.join(ROOT, os.path.dirname(page), link))
        if not os.path.exists(path) and not ignored(path):
            yield link
    if page.endswith(".md") and "/history/" not in page:
        for name in sorted({re.sub(r"^(\.{1,2}/)+", "", n) for n in NAMED.findall(text)}):
            if not any(("/" + f).endswith("/" + name) for f in files):
                yield name


def main():
    files = tracked()
    bad = [(page, name) for page in files if page.endswith((".md", ".html")) for name in missing(page, files)]
    for page, name in bad:
        print("%s -> %s" % (page, name))
    print("%d missing" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
