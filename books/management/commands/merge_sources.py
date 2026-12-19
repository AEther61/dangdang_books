"""
跨站同书合并脚本（双阶段严格校验版）。

逻辑：
  阶段 1：以当当（source='dangdang'）为主库，按归一化书名 + 作者兼容性合并豆瓣与微信读书
  阶段 2：以剩余独立豆瓣（source='douban'）为主库，合并剩余独立微信读书（douban ↔ weread）
  合并规则：
    - 归一化书名相同（且长度 >= 2），同时作者集合存在交集/包含关系，或至少一方缺失作者信息；
    - 双方都有作者但完全不重叠时拒绝误合并；
    - 保留原 BookSource 的真实 source_id / source_url / original_price；
    - 将被合并书的分类、榜单快照迁移到主书，并用单书事务保护一致性；
    - 补齐主书缺失的出版社、出版日期、封面和价格。

用法：
    python manage.py merge_sources
    python manage.py merge_sources --source douban
    python manage.py merge_sources --source weread
    python manage.py merge_sources --dry-run
"""

import re
import unicodedata

from django.core.management.base import BaseCommand
from django.db import transaction

from books.models import Book, BookCategory, BookSource, RankingSnapshot
from books.queries import clear_analytics_caches

MERGE_SOURCES = ["douban", "weread"]


def normalize_title(title):
    """归一化书名用于跨站比对。"""
    if not title:
        return ""
    s = unicodedata.normalize("NFKC", title)
    s = re.sub(r"[（(\[【].*?[)）\]】]", "", s)
    s = re.sub(r"[\s·\-—:：,，.。!！?？\"'“”‘’《》<>、;；]", "", s)
    return s.lower().strip()


def normalize_author(name):
    """作者名归一化：去掉国别前缀、著作后缀与标点空白。"""
    if not name:
        return ""
    s = unicodedata.normalize("NFKC", name)
    s = re.sub(r"^[\[(（【][^\]\)）】]*[\])）】]\s*", "", s)
    s = re.sub(r"[（(\[【].*?[)）\]】]", "", s)
    s = re.sub(r"(等)?(编著|主编|编译|译注|校注|原著|著|编|译|绘|注|整理|出品)$", "", s.strip())
    s = re.sub(r"[\s·\-—.。,，、/]", "", s)
    return s.lower().strip()


def authors_compatible(o_authors, c_authors):
    """判断两组归一化作者是否可视为同一本书。

    - 任一方无作者：允许按书名匹配（调用方需保证书名长度 >= 2）
    - 双方都有作者：必须存在精确交集或长度 >= 2 的包含匹配，否则拒绝合并
    """
    o_clean = {a for a in o_authors if a}
    c_clean = {a for a in c_authors if a}
    if not o_clean or not c_clean:
        return True
    if o_clean & c_clean:
        return True
    for oa in o_clean:
        for ca in c_clean:
            if len(oa) >= 2 and len(ca) >= 2 and (oa in ca or ca in oa):
                return True
    return False


class Command(BaseCommand):
    help = "跨站同书合并：先合并至当当主库，再合并豆瓣与微信读书"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source", default="", help="只合并指定来源到当当主库，如 douban / weread"
        )
        parser.add_argument("--dry-run", action="store_true", help="只看匹配结果，不写库")

    def handle(self, *args, **options):
        dry = options["dry_run"]
        only_source = (options["source"] or "").strip()
        sources = [only_source] if only_source in MERGE_SOURCES else MERGE_SOURCES

        # 阶段 1：以当当为主库，合并 douban / weread
        dd_idx = self._build_index("dangdang")
        for src in sources:
            self._merge_into_index(src, "dangdang", dd_idx, dry)

        # 阶段 2：若未指定单一来源，再将剩余独立微信读书合并到独立豆瓣
        if not only_source:
            db_idx = self._build_index("douban")
            self._merge_into_index("weread", "douban", db_idx, dry)

        if not dry:
            clear_analytics_caches()

    def _build_index(self, primary_source):
        books = (
            Book.objects.filter(source=primary_source, is_active=True)
            .prefetch_related("authors", "sources")
        )
        idx = {}
        for book in books:
            key = normalize_title(book.title)
            if len(key) < 2:
                continue
            authors = {normalize_author(a.name) for a in book.authors.all()}
            existing_sources = {s.source for s in book.sources.all()}
            idx.setdefault(key, []).append((book, authors, existing_sources))
        return idx

    def _merge_into_index(self, src, primary_source, idx, dry):
        other_books = list(
            Book.objects.filter(source=src, is_active=True)
            .select_related("publisher")
            .prefetch_related("authors", "sources", "book_categories", "ranking_snapshots")
        )
        matched = 0
        skipped_conflict = 0
        kept = 0

        for obook in other_books:
            key = normalize_title(obook.title)
            cands = idx.get(key, []) if len(key) >= 2 else []
            target_entry = None

            if cands:
                o_authors = {normalize_author(a.name) for a in obook.authors.all()}
                # 优先选择作者精确/子串匹配且尚未包含 src 来源的候选书
                for entry in cands:
                    cand_book, c_authors, cand_sources = entry
                    if src in cand_sources:
                        continue
                    if authors_compatible(o_authors, c_authors):
                        target_entry = entry
                        break
                if target_entry is None:
                    skipped_conflict += 1

            if target_entry is not None:
                target, _, target_sources = target_entry
                matched += 1
                if not dry:
                    self._merge_book_pair(obook, target, src)
                target_sources.add(src)
            else:
                kept += 1
                if not dry:
                    if not any(s.source == src for s in obook.sources.all()):
                        BookSource.objects.get_or_create(
                            book=obook,
                            source=src,
                            defaults={
                                "source_url": obook.detail_url,
                                "price": obook.price,
                                "original_price": obook.original_price,
                                "rating": obook.rating,
                                "review_count": obook.review_count,
                            },
                        )

        self.stdout.write(
            self.style.SUCCESS(
                f"[{src} -> {primary_source}] 合并完成：成功合并 {matched} 本，"
                f"作者冲突跳过 {skipped_conflict} 本，独立保留 {kept} 本"
            )
        )

    def _merge_book_pair(self, obook, target, src):
        obs = next((s for s in obook.sources.all() if s.source == src), None)
        source_id = obs.source_id if obs else ""
        source_url = (obs.source_url if obs else "") or obook.detail_url
        price = obs.price if obs else obook.price
        original_price = obs.original_price if obs else obook.original_price
        rating = obs.rating if obs else obook.rating
        review_count = obs.review_count if obs else obook.review_count

        with transaction.atomic():
            BookSource.objects.update_or_create(
                book=target,
                source=src,
                defaults={
                    "source_id": source_id,
                    "source_url": source_url,
                    "price": price,
                    "original_price": original_price,
                    "rating": rating,
                    "review_count": review_count,
                },
            )

            # 补齐主书缺失字段（绝不覆盖已有主来源价格）
            updated_fields = []
            if target.publisher_id is None and obook.publisher_id is not None:
                target.publisher_id = obook.publisher_id
                updated_fields.append("publisher")
            if target.publish_date is None and obook.publish_date is not None:
                target.publish_date = obook.publish_date
                updated_fields.append("publish_date")
            if not target.cover_url and obook.cover_url:
                target.cover_url = obook.cover_url
                updated_fields.append("cover_url")
            if target.price is None and price is not None:
                target.price = price
                updated_fields.append("price")
            if target.rating is None and rating is not None:
                target.rating = rating
                updated_fields.append("rating")
            if updated_fields:
                target.save(update_fields=updated_fields + ["updated_at"])

            # 迁移分类关联
            for bc in obook.book_categories.all():
                BookCategory.objects.get_or_create(
                    book=target,
                    category_id=bc.category_id,
                    defaults={"is_primary": False},
                )

            # 迁移该来源的榜单快照
            for rs in obook.ranking_snapshots.all():
                RankingSnapshot.objects.update_or_create(
                    book=target,
                    source=rs.source,
                    category_id=rs.category_id,
                    snapshot_date=rs.snapshot_date,
                    defaults={"rank_no": rs.rank_no},
                )

            obook.delete()
