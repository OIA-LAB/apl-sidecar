# SPDX-License-Identifier: FSL-1.1-ALv2
"""Assemble the static web-demo site from files already in this repository.

Output layout (the relative structure the playground front end expects):

    index.html              English front page, copied from pages/index.html
    zh-tw/index.html        Traditional Chinese front page, from pages/zh-tw/
    site.css                stylesheet shared by both front pages, from pages/
    app/local_playground/   the playground, byte-identical to the package
    examples/               scenario fixtures
    spec/                   public verification keys and receipt documents

Standard library only and no import of the package itself, so the publishing
workflow can run it on a bare Python. The same script produces the directory
used for local acceptance:

    python scripts/build_pages_site.py --out <empty or new directory>

Nothing here publishes anything. Every link and resource path in the output is
relative, so the directory can be served from any sub-path of any static host.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]
PACKAGE = REPO / "src" / "apl_sidecar"
PAGES = REPO / "pages"
# Front-page files, published at the same relative path they have under pages/.
FRONT_FILES = ("index.html", "zh-tw/index.html", "site.css")
REPO_URL = "https://github.com/OIA-LAB/apl-sidecar"
TREES = ("app/local_playground", "examples", "spec")
SKIP_DIRS = frozenset({"__pycache__"})
SKIP_SUFFIXES = frozenset({".py", ".pyc"})
SKIP_NAMES = frozenset({"receipt.local.json", "receipt.live.json"})


class SiteError(Exception):
    """The site could not be assembled or failed its own checks."""


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.values: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src") and value is not None:
                self.values.append((tag, name, value))


def html_links(path: Path) -> list[tuple[str, str, str]]:
    """(tag, attribute, value) for every href and src in one html file."""
    parser = _Links()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser.values


def _publishable(relative: Path) -> bool:
    return (relative.suffix.lower() not in SKIP_SUFFIXES
            and relative.name not in SKIP_NAMES
            and not SKIP_DIRS.intersection(relative.parts))


def _copy_tree(source: Path, destination: Path) -> int:
    copied = 0
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if not path.is_file() or not _publishable(relative):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        copied += 1
    return copied


def _resolves(out: Path, page: Path, value: str) -> bool:
    """True when a relative href/src names a file (or a directory with an
    index.html) inside the site."""
    path = urlsplit(value).path
    if not path:  # a bare "#fragment" or "?query" stays on the same page
        return True
    target = (page.parent / path).resolve()
    if out not in (target, *target.parents):
        return False
    if path.endswith("/") or target.is_dir():
        return (target / "index.html").is_file()
    return target.is_file()


def check_site(out: Path) -> list[str]:
    """Problems found in an assembled site; an empty list means it is sound."""
    problems = []
    out = out.resolve()
    for required in ("app/local_playground/index.html", *FRONT_FILES):
        if not (out / required).is_file():
            problems.append(f"{required} is missing from the site")
    for page in sorted(out.rglob("*.html")):
        name = page.relative_to(out).as_posix()
        for tag, attribute, value in html_links(page):
            if value.startswith("/"):
                problems.append(f"{name}: <{tag} {attribute}=\"{value}\"> is not relative")
            elif value == REPO_URL:
                continue
            elif urlsplit(value).scheme or value.startswith("//"):
                problems.append(f"{name}: <{tag} {attribute}=\"{value}\"> is another origin")
            elif not _resolves(out, page, value):
                problems.append(f"{name}: <{tag} {attribute}=\"{value}\"> points at nothing")
    for key in sorted(out.rglob("*.pem")):
        if "PRIVATE" in key.read_text(encoding="utf-8", errors="replace"):
            problems.append(f"{key.relative_to(out).as_posix()}: private key material")
    for stray in sorted(out.rglob("*")):
        relative = stray.relative_to(out)
        if stray.is_file() and not _publishable(relative):
            problems.append(f"{relative.as_posix()}: must not be published")
    return problems


def build(out: Path) -> int:
    """Assemble the site into `out` and return the number of files written."""
    out = out.resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SiteError(f"refusing to write into a non-empty path: {out}")
    if out == REPO or PACKAGE in (out, *out.parents):
        raise SiteError(f"refusing to write over the source tree: {out}")
    for name in FRONT_FILES:
        if not (PAGES / name).is_file():
            raise SiteError(f"front page source is missing: {PAGES / name}")
    out.mkdir(parents=True, exist_ok=True)
    for name in FRONT_FILES:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAGES / name, out / name)
    written = len(FRONT_FILES)
    for tree in TREES:
        source = PACKAGE.joinpath(*tree.split("/"))
        if not source.is_dir():
            raise SiteError(f"source tree is missing: {source}")
        written += _copy_tree(source, out.joinpath(*tree.split("/")))
    problems = check_site(out)
    if problems:
        raise SiteError("assembled site failed its checks:\n  " + "\n  ".join(problems))
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True, type=Path,
                        help="directory to create (must be empty or absent)")
    args = parser.parse_args(argv)
    try:
        written = build(args.out)
    except SiteError as exc:
        print(f"build_pages_site: {exc}", file=sys.stderr)
        return 1
    print(f"build_pages_site: wrote {written} files to {args.out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
