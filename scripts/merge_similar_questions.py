#!/usr/bin/env python3
"""对 qa_archive.jsonl 执行一次相似问聚类。"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main() -> int:
    from qa_archive import run_similar_qa_merge_once

    run_similar_qa_merge_once()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
