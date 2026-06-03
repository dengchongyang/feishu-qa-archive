"""相似问法聚类，输出 Markdown 参考。"""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict

from loguru import logger

from config import settings
from qa_archive.paths import conversation_log_dir, ensure_output_dirs


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a):
        cur = [i + 1]
        for j, cb in enumerate(b):
            ins = cur[j] + 1
            delete = prev[j + 1] + 1
            sub = prev[j] + (0 if ca == cb else 1)
            cur.append(min(ins, delete, sub))
        prev = cur
    return prev[-1]


def run_similar_qa_merge_once() -> None:
    if not settings.similar_qa_merge_enabled:
        return
    path = conversation_log_dir() / "qa_archive.jsonl"
    if not path.is_file():
        return

    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    queries = [((r.get("user_query") or "").strip(), r) for r in rows if (r.get("user_query") or "").strip()]
    if len(queries) < 2:
        return

    threshold = max(1, int(settings.similar_qa_edit_distance_threshold))
    n = len(queries)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            q1, q2 = queries[i][0], queries[j][0]
            if len(q1) > 80 or len(q2) > 80:
                continue
            if _levenshtein(q1, q2) <= threshold:
                union(i, j)

    clusters: dict[int, list[str]] = defaultdict(list)
    for idx, (q, _r) in enumerate(queries):
        clusters[find(idx)].append(q)

    lines = [
        "# 相似问法参考",
        "",
        f"> 按编辑距离 ≤ {threshold} 自动聚类，请人工校对。",
        "",
    ]
    for cid, qs in clusters.items():
        uniq = sorted(set(qs))
        if len(uniq) < 2:
            continue
        lines.append(f"## 簇 {cid}")
        lines.append("")
        for q in uniq:
            lines.append(f"- {q}")
        lines.append("")

    ensure_output_dirs()
    out = conversation_log_dir() / "similar_questions.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info(f"相似问合并已写入 | path={out}")


def start_similar_qa_background() -> None:
    if not settings.similar_qa_merge_enabled:
        return

    def _loop() -> None:
        time.sleep(15)
        while True:
            try:
                run_similar_qa_merge_once()
            except Exception as e:
                logger.exception(f"相似问合并任务异常: {e}")
            time.sleep(max(300, int(settings.similar_qa_merge_interval_seconds)))

    threading.Thread(target=_loop, name="similar-qa-merge", daemon=True).start()
    logger.info("相似问后台合并任务已启动")
