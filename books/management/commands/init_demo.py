"""
一条命令初始化演示环境：建表 + 导入多源数据 + 跨站合并 + 补价格历史。

用法：
    python manage.py init_demo              # 用 data/books.jsonl + data/books_douban.jsonl
    python manage.py init_demo --reset      # 先清空业务表再导入

流程：
  1. migrate 建表
  2. 导入当当数据（data/books.jsonl）
  3. 导入豆瓣数据（data/books_douban.jsonl）
  4. 回填当当的 BookSource
  5. 跨站合并（按归一化标题匹配同一本书）
  6. 补价格历史

适合别人 clone 项目后直接跑起来，不需要手工执行多个脚本。
"""

from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone

from books.models import Book, BookSource, PriceHistory


class Command(BaseCommand):
    help = "一键初始化演示数据：migrate + 导入多源数据 + 合并 + 补价格历史"

    def add_arguments(self, parser):
        parser.add_argument(
            "--data",
            default="data/books.jsonl",
            help="当当榜单 JSONL 路径，默认 data/books.jsonl",
        )
        parser.add_argument(
            "--douban-data",
            default="data/books_douban.jsonl",
            help="豆瓣榜单 JSONL 路径，默认 data/books_douban.jsonl",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="导入前先清空业务表（会删除现有数据）",
        )
        parser.add_argument(
            "--skip-douban",
            action="store_true",
            help="只导入当当数据，不导入豆瓣",
        )

    def handle(self, *args, **options):
        data_path = Path(options["data"])
        if not data_path.is_absolute():
            data_path = settings.BASE_DIR / data_path
        if not data_path.exists():
            self.stderr.write(f"找不到数据文件：{data_path}")
            return

        douban_path = Path(options["douban_data"])
        if not douban_path.is_absolute():
            douban_path = settings.BASE_DIR / douban_path

        self.stdout.write("[1/5] 建表 ...")
        call_command("migrate", verbosity=0)

        if options["reset"]:
            self.stdout.write("      清空业务表 ...")
            self._reset()

        self.stdout.write("[2/5] 导入当当榜单数据 ...")
        call_command("import_books", str(data_path), source="dangdang")

        if not options["skip_douban"] and douban_path.exists():
            self.stdout.write("[3/5] 导入豆瓣榜单数据 ...")
            call_command("import_books", str(douban_path), source="douban")

            self.stdout.write("[4/5] 跨站合并（同书多源） + 生成豆瓣总榜 ...")
            call_command("merge_sources")
            call_command("build_douban_ranking")
        else:
            self.stdout.write("[3/5] 跳过豆瓣数据")
            self.stdout.write("[4/5] 跳过跨站合并")

        self.stdout.write("[5/5] 补价格历史 ...")
        created = self._seed_price_history()
        self.stdout.write(
            self.style.SUCCESS(
                f"完成：图书 {Book.objects.count()} 本，BookSource "
                f"{BookSource.objects.count()} 条，新增价格记录 {created} 条。"
            )
        )

    def _reset(self):
        tables = [
            "price_history",
            "ranking_snapshot",
            "book_category",
            "book_author",
            "book_source",
            "book",
            "category",
            "author",
            "publisher",
            "crawl_log",
        ]
        with connection.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS=0")
            for table in tables:
                cursor.execute(f"TRUNCATE TABLE `{table}`")
            cursor.execute("SET FOREIGN_KEY_CHECKS=1")

    def _seed_price_history(self):
        now = timezone.now()
        created = 0
        for book in Book.objects.all():
            if book.price is None:
                continue
            if not PriceHistory.objects.filter(book=book).exists():
                PriceHistory.objects.create(
                    book=book,
                    price=book.price,
                    recorded_at=now,
                    source=book.source,
                )
                created += 1
        return created
