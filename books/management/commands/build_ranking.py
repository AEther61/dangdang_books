"""
给非当当来源的图书生成"该来源评分总榜"（按该站在 book_source 中的评分/评论数排序）。

与旧版的区别：
  - 基于 BookSource 排序，因此已跨站合并到当当的热门书（如《活着》《红楼梦》）也会参与豆瓣/微信读书总榜；
  - 写入 RankingSnapshot 时明确标记 source=douban/weread，避免与当当畅销总榜混在一起。

用法：
    python manage.py build_ranking --source douban
    python manage.py build_ranking --source weread
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from books.models import BookSource, Category, RankingSnapshot
from books.queries import clear_analytics_caches


class Command(BaseCommand):
    help = "给指定来源的图书生成'评分总榜'（基于 book_source，按来源隔离）"

    def add_arguments(self, parser):
        parser.add_argument("--source", default="douban", help="来源：douban / weread")
        parser.add_argument("--limit", type=int, default=1000, help="写入多少条排名")

    def handle(self, *args, **options):
        source = (options["source"] or "").strip()
        limit = options["limit"]
        zongbang, _ = Category.objects.get_or_create(name="总榜")

        ranked_ids = list(
            BookSource.objects.filter(
                source=source, book__is_active=True, rating__isnull=False
            )
            .order_by("-rating", "-review_count", "book_id")
            .values_list("book_id", flat=True)[:limit]
        )
        if not ranked_ids:
            self.stderr.write(f"没有可排名的 {source} 图书（缺 rating）")
            return

        snapshot_date = timezone.localdate()

        created = 0
        updated = 0
        with transaction.atomic():
            RankingSnapshot.objects.filter(
                source=source,
                category=zongbang,
                snapshot_date=snapshot_date,
            ).exclude(book_id__in=ranked_ids).delete()

            for rank_no, book_id in enumerate(ranked_ids, start=1):
                _, is_new = RankingSnapshot.objects.update_or_create(
                    book_id=book_id,
                    source=source,
                    category=zongbang,
                    snapshot_date=snapshot_date,
                    defaults={"rank_no": rank_no},
                )
                if is_new:
                    created += 1
                else:
                    updated += 1

        clear_analytics_caches()
        self.stdout.write(
            self.style.SUCCESS(
                f"[{source}] 评分总榜已生成：{len(ranked_ids)} 条"
                f"（新增 {created}，更新 {updated}），日期 {snapshot_date}"
            )
        )
