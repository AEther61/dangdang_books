"""
一条命令初始化演示环境：建表 + 导入三源数据 + 跨站合并 + 生成各来源总榜 + 补价格历史。

用法：
    python manage.py init_demo              # 用 data/books*.jsonl
    python manage.py init_demo --reset      # 先清空业务表再导入

流程：
  1. migrate 建表
  2. 导入当当数据（data/books.jsonl）
  3. 导入豆瓣数据（data/books_douban.jsonl）
  4. 导入微信读书数据（data/books_weread.jsonl）
  5. 跨站合并（按归一化标题匹配同一本书）
  6. 生成豆瓣/微信读书"总榜"（按评分排序）
  7. 补价格历史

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
    help = "一键初始化演示数据：migrate + 导入三源数据 + 合并 + 生成总榜 + 补价格历史"

    def add_arguments(self, parser):
        parser.add_argument("--data", default="data/books.jsonl", help="当当 JSONL 路径")
        parser.add_argument("--douban-data", default="data/books_douban.jsonl", help="豆瓣 JSONL 路径")
        parser.add_argument("--weread-data", default="data/books_weread.jsonl", help="微信读书 JSONL 路径")
        parser.add_argument("--reset", action="store_true", help="导入前先清空业务表")
        parser.add_argument("--skip-douban", action="store_true", help="跳过豆瓣数据")
        parser.add_argument("--skip-weread", action="store_true", help="跳过微信读书数据")

    def handle(self, *args, **options):
        data_path = self._resolve(options["data"])
        if not data_path.exists():
            self.stderr.write(f"找不到数据文件：{data_path}")
            return
        douban_path = self._resolve(options["douban_data"])
        weread_path = self._resolve(options["weread_data"])

        self.stdout.write("[1/6] 建表 ...")
        call_command("migrate", verbosity=0)

        if options["reset"]:
            self.stdout.write("      清空业务表 ...")
            self._reset()

        self.stdout.write("[2/6] 导入当当榜单数据 ...")
        call_command("import_books", str(data_path), source="dangdang")

        step = 3
        if not options["skip_douban"] and douban_path.exists():
            self.stdout.write(f"[{step}/6] 导入豆瓣榜单数据 ...")
            call_command("import_books", str(douban_path), source="douban")
            step += 1
        else:
            self.stdout.write(f"[{step}/6] 跳过豆瓣数据")
            step += 1

        if not options["skip_weread"] and weread_path.exists():
            self.stdout.write(f"[{step}/6] 导入微信读书数据 ...")
            call_command("import_books", str(weread_path), source="weread")
            step += 1
        else:
            self.stdout.write(f"[{step}/6] 跳过微信读书数据")
            step += 1

        self.stdout.write(f"[{step}/6] 跨站合并 + 生成各来源总榜 ...")
        call_command("merge_sources")
        if not options["skip_douban"]:
            call_command("build_ranking", source="douban")
        if not options["skip_weread"]:
            call_command("build_ranking", source="weread")
        step += 1

        self.stdout.write(f"[{step}/6] 补价格历史 ...")
        created = self._seed_price_history()
        self.stdout.write(
            self.style.SUCCESS(
                f"完成：图书 {Book.objects.count()} 本，BookSource "
                f"{BookSource.objects.count()} 条，新增价格记录 {created} 条。"
            )
        )

    def _resolve(self, p):
        p = Path(p)
        return p if p.is_absolute() else settings.BASE_DIR / p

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
