"""Build and validate the public bundle using the published seed counts.

The public bundle contains subjects with different Library sizes (for example
MAT406 has 12 seeds).  This helper reads each subject's existing manifest and
rebuilds the whole bundle with the right per-subject seed range, without
needing a hard-coded subject list.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.build_public_bundle import _public_subjects, build


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="outputs/public_bundle")
    args = parser.parse_args()
    out = Path(args.out)
    seeds_by_subject: dict[str, list[int]] = {}
    for subject in _public_subjects():
        if not subject.available:
            continue
        manifest = out / "library" / subject.code / "manifest.json"
        if not manifest.is_file():
            continue
        count = int(json.loads(manifest.read_text(encoding="utf-8")).get(
            "count") or 0)
        if count > 0:
            seeds_by_subject[subject.code] = list(range(1, count + 1))
    if not seeds_by_subject:
        raise SystemExit("no published subjects found in bundle")
    build(out, [], subjects=list(seeds_by_subject),
          seeds_by_subject=seeds_by_subject)
    print("validated subjects:", ", ".join(
        f"{code}({len(seeds)})" for code, seeds in seeds_by_subject.items()))


if __name__ == "__main__":
    main()
