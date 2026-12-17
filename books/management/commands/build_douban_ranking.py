"""
给豆瓣来源的图书生成“豆瓣总榜”（按评分/评价数排序）。

豆瓣数据只有标签榜（数学/小说/… 各 100 名），没有全局总榜。
仪表盘的“最新总榜 Top 10”按 category.name='总榜' 查 ranking_snapshot，
所以豆瓣筛选下会为空。

本命令按豆瓣评分排序生成一份“豆瓣总榜”快照：
  - 取 source='douban' 且 rating 不为空的书
  - 按 rating DESC, review_count DESC, id ASC 排序
  - 写入 ranking_snapshot（category=总榜, snapshot_date=豆瓣数据日期）
  - 前 N 条写入（默认 1000 条）

用法：
    python manage.py build_douban_ranking
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from books.models import Book, Category, RankingSnapshot


class Command(BaseCommand):
    help = "给豆瓣图书生成“豆瓣总榜”（按评分排序的 ranking_snapshot）"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=1000, help="写入多少条排名")

    def handle(self, *args, **options):
        limit = options["limit"]
        zongbang, _ = Category.objects.get_or_create(name="总榜")

        books = (
            Book.objects.filter(source="douban", is_active=True, rating__isnull=False)
            .order_by("-rating", "-review_count", "id")
            .values_list("id", flat=True)
        )
        ranked_ids = list(books[:limit])
        if not ranked_ids:
            self.stderr.write("没有可排名的豆瓣图书（缺 rating）")
            return

        # 用豆瓣数据的 snapshot_date（已有豆瓣 ranking_snapshot 的日期）作为统一日期
        douban_date = (
            RankingSnapshot.objects.filter(book__source="douban")
            .order_by("-snapshot_date")
            .values_list("snapshot_date", flat=True)
            .first()
        )
        if not douban_date:
            from django.utils import timezone

            douban_date = timezone.localdate()

        created = 0
        updated = 0
        with transaction.atomic():
            for rank_no, book_id in enumerate(ranked_ids, start=1):
                obj, is_new = RankingSnapshot.objects.update_or_create(
                    book_id=book_id,
                    category=zongbang,
                    snapshot_date=douban_date,
                    defaults={"rank_no": rank_no},
                )
                if is_new:
                    created += 1
                else:
                    updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"豆瓣总榜已生成：{len(ranked_ids)} 条（新增 {created}，更新 {updated}），"
                f"日期 {douban_date}"
            )
        )
