"""Scan the working tree, tracked paths and reachable Git objects."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Build the signatures from disjoint fragments so the guard checks itself.
author = rb"ni" + rb"ek"
rules = [
    rb"studio" + rb"bts",
    rb"call" + rb"trigger",
    rb"doorbell" + rb"[-_ ]?companion",
    rb"github\.com/" + author,
    rb"\b" + author + rb"\b",
]
pattern = re.compile(b"|".join(rules), re.IGNORECASE)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    hits = set()

    def scan(name, content):
        if pattern.search(content):
            hits.add(name)

    for raw in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(b"\0"):
        if not raw:
            continue
        name = raw.decode(errors="replace")
        scan(name, raw)
        path = ROOT / name
        if path.is_file() and not path.is_symlink():
            scan(name, path.read_bytes())
    objects = git("rev-list", "--all", "--objects", "--no-object-names")
    with subprocess.Popen(
        ["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as proc:
        for oid in objects.splitlines():
            proc.stdin.write(oid + b"\n")
            proc.stdin.flush()
            _, kind, length = proc.stdout.readline().split()
            scan(kind.decode() + " " + oid.decode()[:12], proc.stdout.read(int(length)))
            assert proc.stdout.read(1) == b"\n"
        proc.stdin.close()
    if proc.returncode:
        raise SystemExit(proc.returncode)
    for hit in sorted(hits):
        print("Restricted reference in", hit)
    print(f"Reference scan: {len(hits)} findings")
    return int(bool(hits))


if __name__ == "__main__":
    raise SystemExit(main())
