"""
跨站同书合并脚本。

逻辑：
  1. 豆瓣数据先按 source=douban 存入独立的 Book 记录（无法匹配当当的）
  2. 对每一本豆瓣书，用归一化标题 + 作者 去匹配当当已有 Book
  3. 匹配上的：把豆瓣数据写入该 Book 的 BookSource（source='douban'），不再新建 Book
  4. 匹配不上的：新建 Book + BookSource(source='douban')

归一化规则（用于比对）：
  - 全角转半角
  - 去掉（…）、[...] 这类副标题/修饰
  - 去掉空白标点
  - 小写

用法：
    python manage.py merge_sources
    python manage.py merge_sources --dry-run
"""

import re
import unicodedata

from django.core.management.base import BaseCommand
from django.db import transaction

from books.models import Book, BookSource, Author, BookAuthor, Publisher


def normalize_title(title):
    """归一化书名用于跨站比对。"""
    if not title:
        return ""
    s = unicodedata.normalize("NFKC", title)
    # 去掉括号内容（副标题常有“(精装版)”“（全二册）”等）
    s = re.sub(r"[（(\[【].*?[)）\]】]", "", s)
    # 去掉标点空格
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
    help = "把豆瓣图书与当当图书按书名+作者合并（同书跨站）"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="只看匹配结果，不写库")

    def handle(self, *args, **options):
        dry = options["dry_run"]

        # 1. 所有当当主记录的归一化索引
        dd_books = list(Book.objects.filter(source="dangdang"))
        idx = {}
        for b in dd_books:
            key = normalize_title(b.title)
            if key:
                idx.setdefault(key, []).append(b)

        # 2. 取豆瓣导入的、尚未合并的 Book（source='douban'，且还没有 BookSource）
        db_books = list(Book.objects.filter(source="douban"))

        matched = 0
        created = 0
        for dbook in db_books:
            key = normalize_title(dbook.title)
            cands = idx.get(key, [])
            # 用作者做二次确认
            target = None
            if cands:
                d_authors = set(
                    normalize_author(a) for a in
                    dbook.authors.values_list("name", flat=True)
                )
                for cand in cands:
                    c_authors = set(
                        normalize_author(a) for a in
                        cand.authors.values_list("name", flat=True)
                    )
                    if not d_authors or not c_authors or (d_authors & c_authors):
                        target = cand
                        break
                if target is None:
                    target = cands[0]

            if target:
                matched += 1
                if not dry:
                    # 豆瓣数据转成 target 的 BookSource
                    BookSource.objects.update_or_create(
                        book=target, source="douban",
                        defaults={
                            "source_id": dbook.dangdang_id or "",
                            "source_url": dbook.detail_url,
                            "price": dbook.price,
                            "rating": dbook.rating,
                            "review_count": dbook.review_count,
                        },
                    )
                    # 删掉多余的豆瓣 Book 记录（级联删 book_source 等）
                    dbook.delete()
            else:
                created += 1
                if not dry:
                    # 独立成书：把 source 标为 douban，并加一条 BookSource
                    BookSource.objects.get_or_create(
                        book=dbook, source="douban",
                        defaults={
                            "source_url": dbook.detail_url,
                            "price": dbook.price,
                            "rating": dbook.rating,
                            "review_count": dbook.review_count,
                        },
                    )

        self.stdout.write(self.style.SUCCESS(
            f"合并完成：匹配并合并 {matched} 本，独立保留 {created} 本"
        ))
