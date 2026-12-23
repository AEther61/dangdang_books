"""
从 JSONL 文件导入爬虫数据。

用法：
    python manage.py import_books data/books.jsonl
    python manage.py import_books data/books.jsonl --source dangdang

JSONL 每行一个 JSON 对象，最少需要 title（当当源还要求 price）。字段说明见 data/README.md。
"""

import json
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from books.models import (
    Author,
    Book,
    BookAuthor,
    BookCategory,
    BookSource,
    Category,
    CrawlLog,
    PriceHistory,
    Publisher,
    RankingSnapshot,
)
from books.queries import clear_analytics_caches


def _as_list(value):
    if not value:
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [
        item.strip()
        for item in str(value).replace("，", ",").replace("、", ",").split(",")
        if item.strip()
    ]


def _to_decimal(value):
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None


def parse_flexible_date(value):
    """宽容解析出版日期：支持 YYYY-MM-DD、YYYY-M-D、YYYY-M、YYYY.M、YYYY年M月、YYYY。"""
    if not value:
        return None
    raw = str(value).strip()
    if not raw:
        return None

    parsed = parse_date(raw)
    if parsed:
        return parsed

    normalized = (
        raw.replace(".", "-")
        .replace("/", "-")
        .replace("年", "-")
        .replace("月", "-")
        .replace("日", "")
        .strip("-")
    )
    parts = [p for p in normalized.split("-") if p.isdigit()]
    if not parts:
        return None

    try:
        year = int(parts[0])
        if year < 1000 or year > 2100:
            return None
        month = int(parts[1]) if len(parts) >= 2 else 1
        day = int(parts[2]) if len(parts) >= 3 else 1
        if month < 1 or month > 12:
            month = 1
        if day < 1 or day > 31:
            day = 1
        return date(year, month, day)
    except ValueError:
        try:
            return date(int(parts[0]), int(parts[1]) if len(parts) >= 2 else 1, 1)
        except ValueError:
            return None


def _resolve_snapshot_date(item):
    """把榜单周期换算成快照日期。

    优先级：
      1. 显式 snapshot_date（最准确）
      2. ranking_period = "2026-07" 月榜 -> 该月最后一天（月末代表"这个月"）
      3. ranking_period = "近7日" 等当期榜单 -> 今天
      4. 都没有 -> 今天
    """
    explicit = item.get("snapshot_date")
    if explicit:
        parsed = parse_date(str(explicit))
        if parsed:
            return parsed

    period = str(item.get("ranking_period") or "").strip()
    match = re.match(r"^(\d{4})-(\d{2})$", period)
    if match:
        year, month = int(match.group(1)), int(match.group(2))
        if month == 12:
            first_next = date(year + 1, 1, 1)
        else:
            first_next = date(year, month + 1, 1)
        return first_next - timedelta(days=1)

    return timezone.localdate()


class Command(BaseCommand):
    help = "从 JSONL 文件导入图书数据（爬虫输出）"

    def add_arguments(self, parser):
        parser.add_argument(
            "path",
            nargs="?",
            default="data/books.jsonl",
            help="JSONL 文件路径，默认 data/books.jsonl",
        )
        parser.add_argument(
            "--source",
            default="dangdang",
            help="数据来源标识，默认 dangdang",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        if not path.is_absolute():
            path = settings.BASE_DIR / path

        if not path.exists():
            raise CommandError(f"文件不存在：{path}")

        source = options["source"]
        started_at = timezone.now()
        found = 0
        saved = 0
        errors = []

        with path.open("r", encoding="utf-8") as file:
            for line_no, line in enumerate(file, start=1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue

                found += 1
                try:
                    item = json.loads(line)
                    with transaction.atomic():
                        self._import_item(item, source)
                    saved += 1
                except Exception as exc:  # 单条数据失败不影响后续记录
                    errors.append(f"第 {line_no} 行：{exc}")

        if not found:
            errors.append("空文件")
        status = "success" if not errors else ("partial" if saved > 0 else "failed")
        CrawlLog.objects.create(
            source=source,
            status=status,
            records_found=found,
            records_saved=saved,
            started_at=started_at,
            finished_at=timezone.now(),
            message="\n".join(errors[:20]),
        )

        if errors:
            self.stdout.write(self.style.WARNING(f"导入完成，但有 {len(errors)} 条失败："))
            for message in errors[:20]:
                self.stdout.write(f"  - {message}")
            self.stdout.write(f"成功导入 {saved} / {found} 条。")
        else:
            self.stdout.write(self.style.SUCCESS(f"导入完成：{saved} 条。"))
        clear_analytics_caches()
        if errors:
            raise CommandError(f"导入异常 {len(errors)} 项")

    def _import_item(self, item, source, *, refresh=False):
        title = str(item.get("title") or "").strip()
        if not title:
            raise ValueError("缺少 title")

        item_source = str(item.get("source") or source or "dangdang").strip()
        price = _to_decimal(item.get("price"))
        if price is None and item_source not in ("douban", "weread"):
            raise ValueError("缺少有效的 price")

        isbn = str(item.get("isbn") or "").strip() or None
        dangdang_id = str(item.get("dangdang_id") or "").strip() or None
        source_id = str(
            item.get("source_id")
            or item.get("douban_id")
            or item.get("weread_id")
            or ""
        ).strip()
        if not source_id and item_source == "dangdang":
            source_id = dangdang_id or ""

        publisher = None
        publisher_name = str(item.get("publisher") or "").strip()
        if publisher_name:
            publisher, _ = Publisher.objects.get_or_create(name=publisher_name[:100])

        book = None
        if isbn:
            book = Book.objects.filter(isbn=isbn).first()
        if book is None and dangdang_id:
            book = Book.objects.filter(dangdang_id=dangdang_id).first()
        if book is None and (refresh or item_source in ("douban", "weread")) and source_id:
            bs = (
                BookSource.objects.filter(source=item_source, source_id=source_id)
                .select_related("book")
                .first()
            )
            if bs:
                book = bs.book
        if refresh and book is not None and BookSource.objects.filter(
            book=book, source=item_source
        ).exclude(source_id__in=["", source_id]).exists():
            raise ValueError("已有来源 ID 冲突，需人工核对")
        if refresh and book is None:
            # Only link a unique exact title/author match. Never delete another book.
            from .merge_sources import normalize_author
            authors = {normalize_author(a) for a in _as_list(item.get("authors"))} - {""}
            matches = []
            for candidate in Book.objects.filter(title=title, is_active=True).exclude(
                source=item_source
            ).exclude(sources__source=item_source).prefetch_related("authors"):
                if publisher and candidate.publisher_id not in (None, publisher.pk):
                    continue
                if authors.intersection(normalize_author(a.name) for a in candidate.authors.all()):
                    matches.append(candidate)
            if len(matches) == 1:
                book = matches[0]
        elif book is None and publisher is not None:
            book = Book.objects.filter(title=title, publisher=publisher).first()
        elif book is None and not source_id:
            book = Book.objects.filter(title=title, source=item_source).first()

        parsed_date = parse_flexible_date(item.get("publish_date"))
        original_price = _to_decimal(item.get("original_price"))
        rating = _to_decimal(item.get("rating"))
        review_count = int(item.get("review_count") or 0)

        fields = {
            "title": title[:200],
            "price": price,
            "isbn": isbn,
            "dangdang_id": dangdang_id,
            "publisher": publisher,
            "subtitle": str(item.get("subtitle") or "").strip()[:200],
            "original_price": original_price,
            "rating": rating,
            "review_count": review_count,
            "publish_date": parsed_date,
            "cover_url": str(item.get("cover_url") or "").strip()[:500],
            "detail_url": str(item.get("detail_url") or "").strip()[:500],
            "description": str(item.get("description") or "").strip(),
            "is_active": True,
            "source": item_source,
        }

        is_new_book = book is None
        if is_new_book:
            book = Book.objects.create(**fields)
        else:
            same_primary_source = book.source == item_source
            for field, value in fields.items():
                if field == "source":
                    continue
                if field == "title":
                    if same_primary_source and value and not refresh:
                        book.title = value
                elif field == "price":
                    # 绝不用空价格覆盖已有有效价格；非主来源仅在主记录缺价时补齐
                    if value is not None and (same_primary_source or book.price is None):
                        book.price = value
                elif field in ("original_price", "rating"):
                    if value is not None and (
                        same_primary_source or getattr(book, field) is None
                    ):
                        setattr(book, field, value)
                elif field == "review_count":
                    if (not refresh and value > book.review_count) or (same_primary_source and (value or not refresh)):
                        book.review_count = value
                elif field in ("publisher", "isbn", "dangdang_id", "publish_date"):
                    if value and ((same_primary_source and not refresh) or not getattr(book, field)):
                        setattr(book, field, value)
                elif field in ("subtitle", "cover_url", "detail_url", "description"):
                    if value and ((same_primary_source and not refresh) or not getattr(book, field)):
                        setattr(book, field, value)
            book.save()

        # 写入 BookSource（触发器 trg_book_source_price_* 会自动记入 price_history）
        if item_source:
            source_url = str(
                item.get("source_url") or item.get("detail_url") or ""
            ).strip()[:500]
            values = dict(source_id=source_id[:64], source_url=source_url,
                          price=price, original_price=original_price,
                          rating=rating, review_count=review_count)
            values = {k: v for k, v in values.items() if v not in (None, "")}
            if refresh and not review_count:
                values.pop("review_count")
            BookSource.objects.update_or_create(book=book, source=item_source, defaults=values)

        if "authors" in item:
            author_names = _as_list(item.get("authors"))
            seen_authors = set()
            cleaned = []
            for name in author_names:
                name = name[:100]
                if name and name not in seen_authors:
                    seen_authors.add(name)
                    cleaned.append(name)
            if cleaned and (
                is_new_book
                or (book.source == item_source and not refresh)
                or not book.book_authors.exists()
            ):
                book.book_authors.all().delete()
                for order, name in enumerate(cleaned, start=1):
                    author, _ = Author.objects.get_or_create(name=name)
                    BookAuthor.objects.get_or_create(
                        book=book,
                        author=author,
                        defaults={"author_order": order},
                    )

        if "categories" in item:
            category_names = _as_list(item.get("categories"))
            seen_categories = set()
            cleaned_categories = []
            for name in category_names:
                name = name[:100]
                if name and name not in seen_categories:
                    seen_categories.add(name)
                    cleaned_categories.append(name)
            if cleaned_categories:
                has_primary = book.book_categories.filter(is_primary=True).exists()
                for order, name in enumerate(cleaned_categories):
                    category, _ = Category.objects.get_or_create(name=name)
                    BookCategory.objects.get_or_create(
                        book=book,
                        category=category,
                        defaults={"is_primary": (not has_primary and order == 0)},
                    )

        rank = item.get("rank")
        if rank not in (None, ""):
            snapshot_date = _resolve_snapshot_date(item)
            ranking_category = None
            ranking_category_name = str(item.get("ranking_category") or "").strip()[:100]
            if ranking_category_name:
                ranking_category, _ = Category.objects.get_or_create(
                    name=ranking_category_name
                )
            RankingSnapshot.objects.update_or_create(
                book=book,
                source=item_source,
                category=ranking_category,
                snapshot_date=snapshot_date,
                defaults={"rank_no": int(rank)},
            )

        if item.get("recorded_at") and price is not None:
            recorded_at = parse_datetime(str(item["recorded_at"]))
            if recorded_at is None:
                raise ValueError("recorded_at 不是有效的时间格式")
            if timezone.is_naive(recorded_at):
                recorded_at = timezone.make_aware(recorded_at)
            PriceHistory.objects.update_or_create(
                book=book,
                recorded_at=recorded_at,
                source=item_source,
                defaults={"price": price},
            )
