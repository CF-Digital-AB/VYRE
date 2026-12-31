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
    """Three sorted lists: plain rules, the names below which every name is one, and the exceptions.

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
    return [sorted(kind, key=lambda name: name.encode("ascii")) for kind in (plain, wild, spared)]


def source(data):
    text = data.decode("utf-8")
    if "===BEGIN ICANN DOMAINS===" not in text or "===END PRIVATE DOMAINS===" not in text:
        raise SystemExit("This is not the whole Public Suffix List")
    version = re.search(r"^// VERSION: (\S+)$", text, re.M)[1]
    plain, wild, spared = rules(text)
    if len(plain) < 5000 or not wild or not spared:
        raise SystemExit("The Public Suffix List is too short")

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
        const("SUFFIXES_NOT", "These are ordinary sites all the same.", spared)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("list", type=Path)
    TARGET.write_text(source(parser.parse_args().list.read_bytes()), encoding="utf-8", newline="\n")
    print(f"{TARGET.relative_to(ROOT)}: {TARGET.stat().st_size} bytes")
