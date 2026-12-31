"""Collects the licences of the open source code inside CF Auth Pass.

Needs the private project with its installed packages, so it is run by hand when the extension is updated:

    python tools/extension_notices.py <CF-AUTH-PASS project> app/vendor/CF-Auth-Pass-NOTICES.txt
"""
import json
import re
import subprocess
import sys
from pathlib import Path

CRATE = "cf-vault-wasm"
NAMES = re.compile(r"(licen[sc]e|copying|copyright|notice|unlicense)([-_.].*)?", re.I)


def texts(folder):
    return {p.name: p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").strip()
            for p in sorted(folder.iterdir()) if p.is_file() and NAMES.fullmatch(p.name)}


def crates(project):
    """What the WebAssembly file is linked from. Build tools and macros do not end up in it."""
    data = json.loads(subprocess.run(["cargo", "metadata", "--offline", "--locked", "--filter-platform", "wasm32-unknown-unknown", "--format-version", "1"],
                                     cwd=project, capture_output=True, check=True).stdout)
    packages = {p["id"]: p for p in data["packages"]}
    nodes = {n["id"]: n for n in data["resolve"]["nodes"]}
    todo, seen = [next(i for i, p in packages.items() if p["name"] == CRATE)], set()
    while todo:
        at = todo.pop()
        if at in seen or any("proc-macro" in t["kind"] for t in packages[at]["targets"]):
            continue
        seen.add(at)
        todo += [d["pkg"] for d in nodes[at]["deps"] if any(k["kind"] is None for k in d["dep_kinds"])]
    for i in seen:
        p = packages[i]
        if p["source"]:
            yield p["name"], p["version"], p["license"] or "see below", texts(Path(p["manifest_path"]).parent)


def modules(project):
    """What the pages are built from."""
    top = project / "extension/node_modules"
    todo, seen = list(json.loads((project / "extension/package.json").read_text(encoding="utf-8"))["dependencies"]), set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        about = json.loads((top / name / "package.json").read_text(encoding="utf-8"))
        todo += about.get("dependencies", {})
        yield name, about["version"], str(about.get("license", "see below")), texts(top / name)


def main():
    project, out = Path(sys.argv[1]), Path(sys.argv[2])
    parts = [("WebAssembly", sorted(crates(project))), ("Pages", sorted(modules(project)))]
    shared, lines = {}, ["CF Auth Pass contains open source code from the projects below. Each keeps its own licence.", ""]
    for title, found in parts:
        lines += [title, "-" * len(title)]
        for name, version, licence, files in found:
            if not files:
                print(f"No licence file: {name} {version} ({licence})", file=sys.stderr)
            numbers = [shared.setdefault(text, len(shared) + 1) for text in files.values() if text]
            lines.append(f"{name} {version}, {licence}" + (f" [{', '.join(map(str, numbers))}]" if numbers else ""))
        lines.append("")
    for text, number in shared.items():
        lines += ["=" * 78, f"[{number}]", "", text, ""]
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"{sum(len(found) for _, found in parts)} projects, {len(shared)} texts, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
