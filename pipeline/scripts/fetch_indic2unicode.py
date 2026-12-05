"""Fetch indic2unicode (GPLv3, Sushant Sinha) at a pinned commit into data/vendor/ and port it
to Python 3 there. It is not committed to this repo: see docs/README.md, "Legacy Hindi fonts".

Usage (from pipeline/): uv run --extra hindi python scripts/fetch_indic2unicode.py
"""
import re
import sys
import urllib.request

from atlas.paths import DATA

REPO = "https://raw.githubusercontent.com/rohit-gupta/indic2unicode"
COMMIT = "393d6a3fae6d06b48306b5d90df0fff625e224b7"  # 13 Aug 2017, master
FILES = (
    "LICENSE", "COPYING", "__init__.py", "fonts/__init__.py", "fonts/basefont.py",
    "fonts/aryan2.py", "fonts/surekh.py", "langs/__init__.py", "langs/baselang.py",
    "langs/devanagari.py",
)
# Python 2 -> 3 rewrites, applied in order to every .py file.
PORT = (
    (re.compile(r"([\w.]+)\.has_key\(([^)]*)\)"), r"(\2 in \1)"),
    (re.compile(r"return self\.tokendict\.keys\(\) \+ self\.conjunct_tokens\.keys\(\)"),
     "return list(self.tokendict) + list(self.conjunct_tokens)"),
    (re.compile(r"for k in waitTokens\.keys\(\):"), "for k in list(waitTokens):"),
    (re.compile(r"types\.ListType"), "list"),
    (re.compile(r"errs = self\.errchars\.keys\(\)"),
     "errs = sorted(self.errchars, key=self.errchars.get)"),
    (re.compile(r"\n\s*errs\.sort\(lambda[^\n]*"), ""),
    (re.compile(r"^from baselang import", re.MULTILINE), "from .baselang import"),
    (re.compile(r"^from basefont import", re.MULTILINE), "from .basefont import"),
    (re.compile(r"^from indic2unicode\.langs import", re.MULTILINE), "from ..langs import"),
)


def port(source: str) -> str:
    for pattern, repl in PORT:
        source = pattern.sub(repl, source)
    return source


def main() -> None:
    target = DATA / "vendor" / "indic2unicode"
    for name in FILES:
        url = f"{REPO}/{COMMIT}/{name}"
        with urllib.request.urlopen(url, timeout=60) as resp:
            text = resp.read().decode("utf-8")
        out = target / name
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(port(text) if name.endswith(".py") else text, encoding="utf-8")
        print(f"wrote {out}")
    if "has_key" in "".join(p.read_text() for p in target.rglob("*.py")):
        sys.exit("port incomplete: has_key remains")


if __name__ == "__main__":
    main()
