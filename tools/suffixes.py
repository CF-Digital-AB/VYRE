"""Write app/src/suffixes.blood from the Public Suffix List.

    python3 tools/suffixes.py public_suffix_list.dat

Download the list from https://publicsuffix.org/list/public_suffix_list.dat and nowhere else.
"""
import argparse
import hashlib
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "app/src/suffixes.blood"


def ascii_name(name):
    """The form that web engines use in addresses."""
    labels = []
    for label in unicodedata.normalize("NFKC", name).lower().split("."):
        labels.append(label if label.isascii() else "xn--" + label.encode("punycode").decode("ascii"))
    return ".".join(labels)


def rules(text):
    """Four sorted lists: plain rules, the names below which every name is one, the exceptions, and the sites that
    have such endings below them.

    An ending of a single label is left out, because that is what applies to every name without a rule.
    """
    plain, wild, spared = set(), set(), set()
    for line in text.splitlines():
        rule = line.split()[0] if line.strip() else ""
        if not rule or rule.startswith("//"):
            continue
        into = plain
        if rule.startswith("!"):
            into, rule = spared, rule[1:]
        elif rule.startswith("*."):
            into, rule = wild, rule[2:]
        name = ascii_name(rule)
        if not re.fullmatch(r"[a-z0-9_-]+(\.[a-z0-9_-]+)*", name):
            raise SystemExit(f"Not a rule that VYRE can use: {line}")
        if into is not plain or "." in name:
            into.add(name)
    shared = set()
    for name in plain | wild:
        labels = name.split(".")
        # A site is one label longer than an ending. Everything above "com" in "a.b.example.com" is looked at.
        for start in range(0 if name in wild else 1, len(labels) - 1):
            above = labels[start:]
            ending = ".".join(above[1:])
            if ".".join(above) not in plain and (len(above) == 2 or ending in plain) and ending not in wild:
                shared.add(".".join(above))
    return [sorted(kind, key=lambda name: name.encode("ascii")) for kind in (plain, wild, spared, shared)]


def source(data):
    text = data.decode("utf-8").replace("\r\n", "\n")
    version = re.search(r"^// VERSION: (\S+)$", text, re.M)
    parts = [re.search(f"===BEGIN {name} DOMAINS===(.*)===END {name} DOMAINS===", text, re.S) for name in ("ICANN", "PRIVATE")]
    # Fewer rules than this mean that something is missing. The list only grows.
    if not version or not all(parts) or any(len(rules(part[1])[0]) < least for part, least in zip(parts, (5000, 3000))):
        raise SystemExit("This is not the whole Public Suffix List")
    version = version[1]
    plain, wild, spared, shared = rules(text)
    if not {"co.uk", "github.io"} <= set(plain) or "ck" not in wild or "www.ck" not in spared:
        raise SystemExit("The Public Suffix List lacks rules that it has always had")

    def const(name, about, names):
        return f'// {about}\nconst {name}: str = r#"' + "\n".join(names) + '"#\n'
    return "\n".join((
        "namespace vyre\n",
        "// Written by tools/suffixes.py. Do not edit it by hand.\n"
        f"// From the Public Suffix List, version {version}\n"
        f"// SHA-256 {hashlib.sha256(data).hexdigest()}\n"
        "// https://publicsuffix.org/list/public_suffix_list.dat\n"
        "// The list is subject to the terms of the Mozilla Public License, v. 2.0. If a copy of the MPL was not\n"
        "// distributed with this file, You can obtain one at https://mozilla.org/MPL/2.0/.\n",
        const("SUFFIXES", "Endings below which different people have their own sites.", plain),
        const("SUFFIXES_BELOW", "Every name directly below one of these is such an ending.", wild),
        const("SUFFIXES_NOT", "These are ordinary sites all the same.", spared),
        const("SUFFIXES_UNDER", "Sites with endings below them, so that not every name below them is theirs.", shared)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("list", type=Path)
    TARGET.write_text(source(parser.parse_args().list.read_bytes()), encoding="utf-8", newline="\n")
    print(f"{TARGET.relative_to(ROOT)}: {TARGET.stat().st_size} bytes")
