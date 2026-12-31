"""Run a command and repeat what matters as GitHub annotations, which anybody can read without logging in.

    python3 tools/ci_report.py -- python3 tools/ci.py linux --bootstrap
    python3 tools/ci_report.py --pictures build/window-test -- python3 tools/window_test.py linux build/linux-x64/vyre
    python3 tools/ci_report.py --pictures build/window-test     (sends the pictures that did not fit the first time)

GitHub cuts a message after 4096 characters and keeps ten errors, ten warnings and ten notices for each step and
fifty for each job. A picture is therefore sent in parts with the titles "picture NAME 1/3", "picture NAME 2/3" and
so on. Put the messages after each other and decode them as base64.
"""
import argparse
import base64
from pathlib import Path
import os
import re
import shutil
import subprocess
import sys
import zlib

LONGEST = 4000
# GitHub adds an error of its own when a step fails.
ROOM = {"error": 9, "warning": 10, "notice": 10}
SENT = "sent.txt"
MISTAKE = re.compile(r"^(error\b|fatal\b|\S+: (fatal )?error\b|\[\w+\] rejected|clang\S*: error|ld\S*: error|E: |Undefined symbols"
                     r"|Traceback|.*undefined (reference|symbol)|\w*Error: )")


class Annotations:
    def __init__(self):
        self.left = dict(ROOM)

    def add(self, kind, title, text):
        if self.left[kind] <= 0 or not text:
            return False
        self.left[kind] -= 1
        encoded = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        title = title.replace("%", "%25").replace(":", "%3A").replace(",", "%2C")
        print(f"::{kind} title={title}::{encoded}", flush=True)
        return True


def parts(lines, most, longest=LONGEST):
    """Whole lines put together to at most `most` texts that fit in an annotation."""
    out, now = [], ""
    for line in lines:
        line = line[:longest]
        if now and len(now) + 1 + len(line) > longest:
            out.append(now)
            now = ""
        now = now + "\n" + line if now else line
    return (out + [now] if now else out)[:most]


def tail(lines, longest=LONGEST):
    kept, size = [], 0
    for line in reversed(lines):
        size += min(len(line), 600) + 1
        if size > longest:
            break
        kept.append(line[:600])
    return "\n".join(reversed(kept))


def blocks(lines, start, more):
    """The lines that match, each with the lines after it that belong to it."""
    out, i = [], 0
    while i < len(lines):
        if start(lines[i]):
            out.append(lines[i])
            i += 1
            while i < len(lines) and more(lines[i], len(out)) and not start(lines[i]):
                out.append(lines[i])
                i += 1
        else:
            i += 1
    return out


def crashes(lines):
    out, now = [], None
    for line in lines:
        if line.startswith("=== crash"):
            now = [line]
            out.append(now)
        elif line.startswith("=== end"):
            now = None
        elif now is not None:
            now.append(line)
    return ["\n".join(c)[:LONGEST] for c in out]


def mistakes(lines):
    """What compilers, linkers and Python complain about, with a few lines of context."""
    left = [0]

    def start(line):
        if MISTAKE.match(line):
            left[0] = 12
            return True
        return False

    def more(line, _count):
        left[0] -= 1
        return left[0] >= 0 and bool(line.strip())
    return blocks(lines, start, more)


def explain(notes, lines, code):
    for text in crashes(lines)[:3]:
        notes.add("error", "Crash", text)
    wrong = blocks(lines, lambda s: s.startswith("FEL"), lambda s, _n: s.startswith("     "))
    for text in parts(wrong, 2):
        notes.add("error", f"Failed checks ({sum(s.startswith('FEL') for s in wrong)})", text)
    if code:
        for text in parts(mistakes(lines), 2):
            notes.add("error", "Errors", text)
        notes.add("error", f"The last lines, exit code {code}", tail(lines[-60:]))
    good = [s for s in lines if s.startswith("ok ") or s.startswith("     ")]
    for text in parts(good, 1):
        notes.add("notice", f"Passed checks ({sum(s.startswith('ok ') for s in good)})", text)


def run(command):
    """Passes the output on while it comes. Gives back the lines and the exit code."""
    lines = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        for raw in process.stdout:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            lines.append(line)
            print(line, flush=True)
    return lines, process.returncode


# ------------------------------------------------------------- Pictures
def read_png(data):
    """Width, height and the rows of an ordinary PNG as bytes with red, green and blue."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG picture")
    at, packed, palette, head = 8, b"", b"", b""
    while at < len(data):
        size, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8]
        body = data[at + 8:at + 8 + size]
        at += size + 12
        if kind == b"IHDR":
            head = body
        elif kind == b"PLTE":
            palette = body
        elif kind == b"IDAT":
            packed += body
    wide, high = int.from_bytes(head[:4], "big"), int.from_bytes(head[4:8], "big")
    depth, colour, woven = head[8], head[9], head[12]
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[colour]
    if woven or depth == 16 and colour == 3:
        raise ValueError("this kind of PNG is not read")
    raw, stride, step = zlib.decompress(packed), (wide * channels * depth + 7) // 8, max(1, channels * depth // 8)
    before, rows = bytearray(stride), []
    for y in range(high):
        way, row = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if way == 1:
            for i in range(step, stride):
                row[i] = (row[i] + row[i - step]) & 255
        elif way == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, before))
        elif way == 3:
            for i in range(stride):
                row[i] = (row[i] + ((row[i - step] if i >= step else 0) + before[i]) // 2) & 255
        elif way == 4:
            for i in range(stride):
                a, b, c = (row[i - step] if i >= step else 0), before[i], (before[i - step] if i >= step else 0)
                p, q, r = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                row[i] = (row[i] + (a if p <= q and p <= r else b if q <= r else c)) & 255
        before = row
        if depth == 16:
            row = row[::2]
        elif depth < 8:
            most = 1 if colour == 3 else 255 // ((1 << depth) - 1)
            row = bytearray((row[i * depth // 8] >> (8 - depth - i * depth % 8) & (1 << depth) - 1) * most for i in range(wide))
        out = bytearray(wide * 3)
        if colour == 3:
            for i in range(3):
                out[i::3] = row.translate(bytes(palette[i::3]).ljust(256, b"\0"))
        else:
            for i in range(3):
                out[i::3] = row[i if channels > 2 else 0::channels]
        rows.append(bytes(out))
    return wide, high, rows


def chunk(kind, body):
    return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")


def write_png(wide, high, rows, colours):
    """A small PNG where every point has the nearest of the most common colours."""
    count = {}
    points = []
    for row in rows:
        line = list(zip(row[0::3], row[1::3], row[2::3]))
        points.append(line)
        for p in line:
            count[p] = count.get(p, 0) + 1
    # Colours that are almost the same share a place, so that more kinds of colours get one.
    groups = {}
    for p, n in count.items():
        g = groups.setdefault(tuple(v >> 4 for v in p), [0, 0, p])
        g[0] += n
        if n > g[1]:
            g[1], g[2] = n, p
    chosen = [g[2] for g in sorted(groups.values(), key=lambda g: -g[0])[:colours]]
    near = {p: min(range(len(chosen)), key=lambda i: sum((a - b) ** 2 for a, b in zip(chosen[i], p))) for p in count}
    depth = 4 if colours <= 16 else 8
    raw = bytearray()
    for line in points:
        raw.append(0)
        numbers = [near[p] for p in line]
        if depth == 4:
            numbers.append(0)
            raw += bytes(numbers[i] << 4 | numbers[i + 1] for i in range(0, wide, 2))
        else:
            raw += bytes(numbers)
    head = wide.to_bytes(4, "big") + high.to_bytes(4, "big") + bytes((depth, 3, 0, 0, 0))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"PLTE", b"".join(map(bytes, chosen)))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def smaller(path, widest, colours, temp):
    """The picture as a PNG that is at most `widest` points wide and has few colours."""
    source = path
    if shutil.which("convert") and os.name != "nt":
        subprocess.run(["convert", path, "-resize", f"{widest}x>", "-depth", "8", temp], check=True)
        source = temp
    elif shutil.which("sips"):
        wide = int.from_bytes(path.read_bytes()[16:20], "big")
        if wide > widest:
            subprocess.run(["sips", "--resampleWidth", str(widest), path, "--out", temp], check=True, stdout=subprocess.DEVNULL)
            source = temp
    wide, high, rows = read_png(source.read_bytes())
    temp.unlink(missing_ok=True)
    if wide > widest:
        across, down = [i * wide // widest * 3 for i in range(widest)], high * widest // wide
        rows = [b"".join(rows[y * high // down][x:x + 3] for x in across) for y in range(down)]
        wide, high = widest, down
    return write_png(wide, high, rows, colours)


def send_pictures(notes, folder, most=8, longest=45000):
    """Sends what there is room for. Pictures of failures come first."""
    sent = folder / SENT
    done = set(sent.read_text(encoding="utf-8").split("\n")) if sent.is_file() else set()
    waiting = sorted((p for p in folder.glob("*.png") if p.name not in done), key=lambda p: ("-FEL-" not in p.name, p.name))
    for path in waiting[:most]:
        for widest, colours in ((900, 16), (640, 8)):
            try:
                text = base64.b64encode(smaller(path, widest, colours, folder / "small.tmp")).decode("ascii")
            except (OSError, ValueError, KeyError, zlib.error, subprocess.CalledProcessError) as error:
                print(f"{path.name}: {error}")
                text = ""
                break
            pieces = [text[i:i + LONGEST] for i in range(0, len(text), LONGEST)]
            if len(text) <= longest and len(pieces) <= notes.left["notice"] + notes.left["warning"]:
                break
        else:
            print(f"{path.name}: no room for {len(text)} characters")
            continue
        for i, piece in enumerate(pieces if text else ()):
            notes.add("notice" if notes.left["notice"] else "warning", f"picture {path.stem} {i + 1}/{len(pieces)}", piece)
        done.add(path.name)
        sent.write_text("\n".join(sorted(done)), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pictures", type=Path, metavar="FOLDER", help="Send the PNG pictures in this folder as well")
    parser.add_argument("command", nargs="*", metavar="COMMAND", help="What to run, after --")
    args = parser.parse_args()
    if not args.command and not args.pictures:
        parser.error("nothing to do")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    lines, code = run(args.command) if args.command else ([], 0)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        notes = Annotations()
        explain(notes, lines, code)
        if args.pictures and args.pictures.is_dir():
            send_pictures(notes, args.pictures)
    # A program that was ended by a signal has a negative number, which is no exit code.
    sys.exit(code if 0 <= code < 256 else 1)


if __name__ == "__main__":
    main()
