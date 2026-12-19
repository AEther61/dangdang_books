"""
跨站同书合并脚本（通用版）。

逻辑：
  1. 以当当（source='dangdang'）为主库，建立归一化书名索引
  2. 对其余来源（douban / weread）的独立 Book 记录，按归一化标题 + 作者匹配
  3. 匹配上的：把该来源数据写入主 Book 的 BookSource，并删除重复的 Book 记录
  4. 匹配不上的：保留独立 Book + BookSource

归一化规则（用于比对）：
  - 全角转半角
  - 去掉（…）、[...] 这类副标题/修饰
  - 去掉空白标点
  - 小写

用法：
    python manage.py merge_sources
    python manage.py merge_sources --source douban
    python manage.py merge_sources --source weread
    python manage.py merge_sources --dry-run
"""

import re
import unicodedata

from django.core.management.base import BaseCommand

from books.models import Book, BookSource

# 需要与当当主库合并的"非主"来源
MERGE_SOURCES = ["douban", "weread"]


def normalize_title(title):
    """归一化书名用于跨站比对。"""
    if not title:
        return ""
    s = unicodedata.normalize("NFKC", title)
    s = re.sub(r"[（(\[【].*?[)）\]】]", "", s)
    s = re.sub(r"[\s·\-—:：,，.。!！?？\"'“”‘’《》<>]", "", s)
    return s.lower().strip()


def normalize_author(name):
    """作者名归一化：去掉国别前缀如“[韩]”。"""
    if not name:
        return ""
    s = unicodedata.normalize("NFKC", name)
    s = re.sub(r"^[\[(（【][^\]\)）】]*[\])）】]\s*", "", s)
    return re.sub(r"\s+", "", s).strip()


class Command(BaseCommand):
    help = "把非当当来源的图书与当当图书按书名+作者合并（同书跨站）"

    def add_arguments(self, parser):
        parser.add_argument("--source", default="", help="只合并指定来源，如 douban / weread")
        parser.add_argument("--dry-run", action="store_true", help="只看匹配结果，不写库")

    def handle(self, *args, **options):
        dry = options["dry_run"]
        only_source = (options["source"] or "").strip()
        sources = [only_source] if only_source in MERGE_SOURCES else MERGE_SOURCES

        # 1. 所有当当主记录的归一化索引
        dd_books = list(Book.objects.filter(source="dangdang"))
        idx = {}
        for b in dd_books:
            key = normalize_title(b.title)
            if key:
                idx.setdefault(key, []).append(b)

        for src in sources:
            self._merge_source(src, idx, dry)

    def _merge_source(self, src, idx, dry):
        other_books = list(Book.objects.filter(source=src))
        matched = 0
        created = 0
        for obook in other_books:
            key = normalize_title(obook.title)
            cands = idx.get(key, [])
            target = None
            if cands:
                o_authors = set(
                    normalize_author(a) for a in
                    obook.authors.values_list("name", flat=True)
                )
                for cand in cands:
                    c_authors = set(
                        normalize_author(a) for a in
                        cand.authors.values_list("name", flat=True)
                    )
                    if not o_authors or not c_authors or (o_authors & c_authors):
                        target = cand
                        break
                if target is None:
                    target = cands[0]

            if target:
                matched += 1
                if not dry:
                    BookSource.objects.update_or_create(
                        book=target, source=src,
                        defaults={
                            "source_id": obook.dangdang_id or "",
                            "source_url": obook.detail_url,
                            "price": obook.price,
                            "rating": obook.rating,
                            "review_count": obook.review_count,
                        },
                    )
                    obook.delete()
            else:
                created += 1
                if not dry:
                    BookSource.objects.get_or_create(
                        book=obook, source=src,
                        defaults={
                            "source_url": obook.detail_url,
                            "price": obook.price,
                            "rating": obook.rating,
                            "review_count": obook.review_count,
                        },
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"[{src}] 合并完成：匹配并合并 {matched} 本，独立保留 {created} 本"
            )
        )
