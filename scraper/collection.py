"""Shared validation, same-day page checkpoints and atomic publication."""
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from django.core.files import locks

DATA = Path(__file__).resolve().parents[1] / "data"
OUTPUT = DATA / "updates"
CST = timezone(timedelta(hours=8))


def now():
    return datetime.now(CST)


@contextmanager
def exclusive(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        if not locks.lock(handle, locks.LOCK_EX | locks.LOCK_NB):
            raise RuntimeError(f"已有任务正在运行 {path}")
        try:
            yield
        finally:
            locks.unlock(handle)


def atomic_write(path, lines):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
        try:
            for line in lines:
                tmp.write(line)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            tmp.close()
            name.unlink(missing_ok=True)
            raise
    try:
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


def validate(rows, source, last=False):
    if not rows or len(rows) > 20 or (len(rows) < 20 and not last):
        raise ValueError(f"页记录数异常 {len(rows)}，请检查分页或页面结构")
    for row in rows:
        if not row.get("title") or not row.get("source_id") or row["source"] != source:
            raise ValueError("缺少书名、来源或站内 ID")
        for field, maximum in (("rating", 10), ("price", 99999999), ("original_price", 99999999)):
            value = row.get(field)
            if value is not None and not 0 <= Decimal(str(value)) <= maximum:
                raise ValueError(f"{field} 超出范围")
        if source == "dangdang" and not row["price"]:
            raise ValueError("当当缺少价格")
        if (row.get("review_count") or 0) < 0:
            raise ValueError("评价人数异常")


def collect(source, targets, fetch_page, pages, path, resume=False, publish=True):
    """Each target is a tuple. fetch_page returns (records, explicit_end)."""
    path = Path(path).resolve()
    if path in {(DATA / n).resolve() for n in ("books.jsonl", "books_douban.jsonl", "books_weread.jsonl")}:
        raise ValueError("标准数据受保护，请使用其他输出路径")
    if not targets or pages < 1:
        raise ValueError("没有可采集的目标或页数无效")
    checkpoint = path.with_name(path.name + ".partial")
    day = now().date().isoformat()
    spec = json.dumps([source, day, targets, pages], ensure_ascii=False)
    rows, seen = [], set()
    with exclusive(path.with_name(path.name + ".lock")):
        cached = {}
        if resume and checkpoint.exists():
            with checkpoint.open(encoding="utf8", errors="replace") as f:
                if f.readline().strip() == spec:
                    for line in f:
                        if not line.endswith("\n"):
                            break
                        try:
                            index, page, batch, last = json.loads(line)
                        except (ValueError, TypeError):
                            break
                        cached[index, page] = (batch, last)
        # Rebuild only the validated prefix, including after an interrupted write.
        if not cached:
            atomic_write(checkpoint, [(spec + "\n").encode()])
        else:
            with checkpoint.open("rb+") as f:
                for _ in range(len(cached) + 1):
                    f.readline()
                f.truncate()
        with checkpoint.open("a", encoding="utf8") as log:
            for index, target in enumerate(targets):
                for page in range(1, pages + 1):
                    hit = (index, page) in cached
                    try:
                        batch, last = cached[index, page] if hit else fetch_page(target, page)
                        stamp = now()
                        if stamp.date().isoformat() != day:
                            raise ValueError("采集跨日，请重新执行")
                        for row in batch:
                            if not hit:
                                row.update(source=source, fetched_at=stamp.isoformat())
                                row["source_id"] = row.get("source_id") or row.get("dangdang_id")
                                if row["ranking_kind"] != "month":
                                    row["snapshot_date"] = day
                        validate(batch, source, last)
                        for row in batch:
                            key = (row["source_id"], row["ranking_category"], row["ranking_period"])
                            if key in seen:
                                raise ValueError(f"榜单重复 ID {key[0]}，请检查分页")
                            seen.add(key)
                        if not hit:
                            log.write(json.dumps([index, page, batch, last], ensure_ascii=False) + "\n")
                            log.flush()
                            os.fsync(log.fileno())
                        rows.extend(batch)
                    except Exception as exc:
                        raise ValueError(f"{source} {target} 第 {page} 页失败 {exc}") from exc
                    if last:
                        break
        if not any(r["price"] is not None for r in rows):
            raise ValueError("整批缺少价格，暂停发布")
        if not any(r.get("authors") for r in rows) and any("authors" in r for r in rows):
            raise ValueError("整批缺少作者，暂停发布")
        if publish:
            if path.exists():
                with path.open("rb") as old:
                    atomic_write(path.with_name(path.name + ".bak"), old)
            atomic_write(path, ((json.dumps(r, ensure_ascii=False) + "\n").encode() for r in rows))
            checkpoint.unlink(missing_ok=True)
        return rows


def run_cli(main):
    try:
        return main()
    except Exception as exc:
        print(f"采集失败，检查输出与断点：{exc}", file=sys.stderr)
        return 1
