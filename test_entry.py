#!/usr/bin/env python3
"""Self-test: PNG signature, 1024x1024 dimensions, size cap, determinism."""

import hashlib
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def render(path):
    env = dict(os.environ, ENTRY_OUT=path)
    subprocess.run([sys.executable, "-P", "-s",
                    os.path.join(HERE, "main.py")],
                   check=True, env=env, capture_output=True)
    with open(path, "rb") as fh:
        return fh.read()


def main():
    with tempfile.TemporaryDirectory() as tmp:
        first = render(os.path.join(tmp, "a.png"))
        second = render(os.path.join(tmp, "b.png"))
    assert first[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    assert struct.unpack(">II", first[16:24]) == (1024, 1024), "bad size"
    assert len(first) <= 1048576, "over the 1 MiB cap"
    assert hashlib.sha256(first).digest() == hashlib.sha256(second).digest(), \
        "output is not deterministic"
    print(f"ok: 1024x1024 PNG, {len(first)} bytes, deterministic")


if __name__ == "__main__":
    main()
