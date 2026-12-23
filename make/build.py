"""Fill the numbers of results/summary.json, and those of make/grid.py under grid/, into the two manuscripts (make/README.tmpl.md -> README.md, make/README.ja.tmpl.md -> README.ja.md).
A field is written {{path/to/value|format}}. The path walks through summary.json, its parts separated by slashes; it may start with 100* (per cent) or 1÷ (inverse), as in {{100*sizes/3%/found_share/Hill|.0f}}.
The build stops if a field cannot be filled, or if any braces are left.
Usage: python -I make/build.py [--check]     (--check: do not write, only tell whether the built files are up to date)
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(HERE, "make"))
import events
import grid


def value(S, path):
    v = S
    for k in path.split("/"):
        v = v[k]
    return v


def fill(text, S):
    def one(m):
        path, form = m[1], m[2] or ""
        scale = re.match(r"(100\*|1÷)?(.*)", path)
        v = value(S, scale[2])
        v = 100 * v if scale[1] == "100*" else 1 / v if scale[1] == "1÷" else v
        return format(v, form)
    out = re.sub(r"\{\{([^{}|]+)(?:\|([^{}]*))?\}\}", one, text)
    if "{{" in out or "}}" in out:
        raise SystemExit("stop: unfilled field")
    return out


def main():
    S = json.load(open(os.path.join(HERE, "results", "summary.json"), encoding="utf-8"))
    S["grid"] = grid.nested()
    bad = []
    for name in ("README", "README.ja"):
        text = open(os.path.join(HERE, "make", name + ".tmpl.md"), encoding="utf-8").read()
        text = fill(text.replace("[[events]]", events.table("ja" if name.endswith(".ja") else "en")), S)      # the table of section 4.9
        path = os.path.join(HERE, name + ".md")
        if "--check" in sys.argv:
            if not os.path.exists(path) or open(path, encoding="utf-8").read() != text:
                bad.append(name)
        else:
            open(path, "w", encoding="utf-8").write(text)
            print(name, len(text))
    if bad:
        raise SystemExit(f"stop: out of date {bad}")


if __name__ == "__main__":
    main()
