"""
给非当当来源的图书生成"该来源总榜"（按评分/评价数排序）。

当当有真实畅销榜；豆瓣/微信读书只有分类榜，没有全局总榜。
仪表盘的"最新总榜 Top 10"按 category.name='总榜' 查 ranking_snapshot，
所以筛选某个非当当来源时 Top10 会为空。

本命令按评分排序生成该来源的"总榜"快照：
  - 取 source=指定来源 且 rating 不为空的书
  - 按 rating DESC, review_count DESC, id ASC 排序
  - 写入 ranking_snapshot（category=总榜, snapshot_date=当天）
  - 前 N 条写入（默认 1000 条）

用法：
    python manage.py build_ranking --source douban
    python manage.py build_ranking --source weread
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from books.models import Book, Category, RankingSnapshot


class Command(BaseCommand):
    help = "给指定来源的图书生成'总榜'（按评分排序）"

    def add_arguments(self, parser):
        parser.add_argument("--source", default="douban", help="来源：douban / weread")
        parser.add_argument("--limit", type=int, default=1000, help="写入多少条排名")

    def handle(self, *args, **options):
        source = (options["source"] or "").strip()
        limit = options["limit"]
        zongbang, _ = Category.objects.get_or_create(name="总榜")

        books = (
            Book.objects.filter(source=source, is_active=True, rating__isnull=False)
            .order_by("-rating", "-review_count", "id")
            .values_list("id", flat=True)
        )
        ranked_ids = list(books[:limit])
        if not ranked_ids:
            self.stderr.write(f"没有可排名的 {source} 图书（缺 rating）")
            return

        # 用当天作为快照日期（这些来源的"总榜"是本次生成的）
        snapshot_date = timezone.localdate()

        created = 0
        updated = 0
        with transaction.atomic():
            for rank_no, book_id in enumerate(ranked_ids, start=1):
                obj, is_new = RankingSnapshot.objects.update_or_create(
                    book_id=book_id,
                    category=zongbang,
                    snapshot_date=snapshot_date,
                    defaults={"rank_no": rank_no},
                )
                if is_new:
                    created += 1
                else:
                    updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"[{source}] 总榜已生成：{len(ranked_ids)} 条"
                f"（新增 {created}，更新 {updated}），日期 {snapshot_date}"
            )
        )
