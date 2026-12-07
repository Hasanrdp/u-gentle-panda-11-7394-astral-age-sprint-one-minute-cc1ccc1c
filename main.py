#!/usr/bin/env python3
"""Astral Age - Episode One: The First Light (make.fun entry program).

The graded program: copies the sheet of stills from this repository's
video (keyframes.jpg) to /output/entry.png and prints that path.
Standard library only; no network, no clock, no randomness.
"""
import hashlib
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))

# Pinned sheet: the keyframes.jpg this program must hand in.
# Regenerate with make_video.py + the rules' ffmpeg commands if it changes.
EXPECTED_SHA256 = "9bf16b5a3b3fd8a0f4827f72b5c3e6870d33073bdab0f91abfb60cb9b65a13ff"
EXPECTED_BYTES = 149097


def main():
    src = os.path.join(HERE, "keyframes.jpg")
    data = open(src, "rb").read()
    if len(data) != EXPECTED_BYTES:
        raise SystemExit(f"keyframes.jpg is {len(data)} bytes, "
                         f"expected {EXPECTED_BYTES}")
    if hashlib.sha256(data).hexdigest() != EXPECTED_SHA256:
        raise SystemExit("keyframes.jpg sha256 mismatch: sheet changed")
    out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"),
                       "entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
