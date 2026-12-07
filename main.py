"""Astral Age Sprint entrypoint.

Takes the rendered keyframe image that sits next to this script and
places a copy of it where the platform expects the finished entry.
Nothing here renders anything new; the artwork is already done and
this file is only the delivery step that hands it over.
"""

import os
import shutil
import sys
from pathlib import Path


SOURCE_FILENAME = "keyframes.jpg"
DESTINATION_FILENAME = "entry.png"
FALLBACK_OUTPUT_DIR = "/output"


def script_folder() -> Path:
    return Path(__file__).resolve().parent


def chosen_output_folder() -> Path:
    configured = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    if configured:
        return Path(configured)
    return Path(FALLBACK_OUTPUT_DIR)


def deliver() -> Path:
    here = script_folder()
    source = here / SOURCE_FILENAME
    if not source.is_file():
        raise FileNotFoundError(f"expected source image beside script: {source}")

    target_folder = chosen_output_folder()
    target_folder.mkdir(parents=True, exist_ok=True)
    target = target_folder / DESTINATION_FILENAME
    shutil.copyfile(source, target)
    if target.stat().st_size == 0:
        raise ValueError(f"copy came out empty, refusing to hand it over: {target}")
    return target


def main() -> int:
    try:
        written = deliver()
    except FileNotFoundError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    print(written)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
