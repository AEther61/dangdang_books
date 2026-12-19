import json
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import skipUnless

from django.core.cache import cache
from django.core.management import call_command
from django.db import connection
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from books.management.commands.import_books import parse_flexible_date
from books.management.commands.merge_sources import (
    authors_compatible,
    normalize_author,
    normalize_title,
)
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


class ModelAndParserTests(TestCase):
    def test_discount_handles_null_price_without_crashing(self):
        book = Book.objects.create(
            title="空价格测试书",
            source="dangdang",
            price=None,
            original_price=Decimal("58.00"),
        )
        self.assertIsNone(book.discount)

    def test_discount_normal_calculation(self):
        book = Book.objects.create(
            title="折扣计算测试书",
            source="dangdang",
            price=Decimal("30.00"),
            original_price=Decimal("40.00"),
        )
        self.assertEqual(book.discount, Decimal("7.5"))

    def test_parse_flexible_date(self):
        self.assertEqual(parse_flexible_date("2026-04-15"), date(2026, 4, 15))
        self.assertEqual(parse_flexible_date("2026-4"), date(2026, 4, 1))
        self.assertEqual(parse_flexible_date("1993.11"), date(1993, 11, 1))
        self.assertEqual(parse_flexible_date("2020年6月"), date(2020, 6, 1))
        self.assertEqual(parse_flexible_date("2018"), date(2018, 1, 1))
        self.assertIsNone(parse_flexible_date("未知日期"))

    def test_title_and_author_normalization(self):
        self.assertEqual(
            normalize_title("活着（余华代表作，精装）"),
            normalize_title("活着"),
        )
        self.assertEqual(normalize_author("[美] 加缪 著"), normalize_author("加缪"))
        self.assertTrue(authors_compatible({"余华"}, {"余华作品"}))
        self.assertFalse(authors_compatible({"鲁迅"}, {"老舍"}))


class ImportAndMergeReliabilityTests(TestCase):
    def _write_jsonl(self, rows):
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", encoding="utf-8", delete=False
        )
        for r in rows:
            tmp.write(json.dumps(r, ensure_ascii=False) + "\n")
        tmp.close()
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        return tmp.name

    def test_import_never_overwrites_valid_price_with_null(self):
        dd_file = self._write_jsonl(
            [
                {
                    "title": "从一到无穷大",
                    "dangdang_id": "10001",
                    "price": "30.10",
                    "original_price": "58.00",
                    "rating": 9.5,
                    "publisher": "科学出版社",
                    "authors": ["伽莫夫"],
                    "categories": ["科普"],
                    "rank": 1,
                    "ranking_category": "总榜",
                    "ranking_period": "2026-10",
                }
            ]
        )
        db_file = self._write_jsonl(
            [
                {
                    "source": "douban",
                    "source_id": "db-999",
                    "title": "从一到无穷大",
                    "price": None,
                    "rating": 9.1,
                    "publisher": "科学出版社",
                    "publish_date": "2022-8",
                    "authors": ["[美] 伽莫夫"],
                    "categories": ["科学"],
                    "rank": 3,
                    "ranking_category": "科学",
                }
            ]
        )
        call_command("import_books", dd_file, source="dangdang")
        call_command("import_books", db_file, source="douban")

        book = Book.objects.get(title="从一到无穷大")
        self.assertEqual(book.price, Decimal("30.10"))
        self.assertEqual(book.original_price, Decimal("58.00"))
        self.assertEqual(book.publish_date, date(2022, 8, 1))
        self.assertEqual(book.discount, Decimal("5.2"))
        self.assertEqual(book.sources.count(), 2)
        self.assertEqual(book.sources.get(source="douban").source_id, "db-999")
        # 分类应累加而非被覆盖
        self.assertEqual(
            set(book.categories.values_list("name", flat=True)), {"科普", "科学"}
        )
        self.assertEqual(CrawlLog.objects.count(), 2)

    def test_two_pass_merge_preserves_source_id_and_rejects_author_conflict(self):
        pub = Publisher.objects.create(name="作家出版社")
        a_yuhua = Author.objects.create(name="余华")
        a_other = Author.objects.create(name="完全不同的作者")
        cat_novel = Category.objects.create(name="小说")
        cat_lit = Category.objects.create(name="文学")

        # 当当主书：活着（余华）
        b_dd = Book.objects.create(
            title="活着（精装典藏版）",
            source="dangdang",
            dangdang_id="dd-1",
            price=Decimal("31.00"),
            rating=Decimal("9.0"),
            publisher=pub,
        )
        BookAuthor.objects.create(book=b_dd, author=a_yuhua, author_order=1)
        BookSource.objects.create(
            book=b_dd, source="dangdang", source_id="dd-1", price=Decimal("31.00"), rating=Decimal("9.0")
        )

        # 豆瓣同书：活着（余华） -> 应合并且保留 source_id 与分类
        b_db = Book.objects.create(
            title="活着",
            source="douban",
            price=Decimal("35.00"),
            rating=Decimal("9.4"),
            publish_date=date(2012, 8, 1),
        )
        BookAuthor.objects.create(book=b_db, author=Author.objects.create(name="余华 著"), author_order=1)
        BookCategory.objects.create(book=b_db, category=cat_novel, is_primary=True)
        BookSource.objects.create(
            book=b_db, source="douban", source_id="db-4913064", price=Decimal("35.00"), rating=Decimal("9.4")
        )

        # 微信读书同名但作者冲突 -> 应拒绝合并
        b_conflict = Book.objects.create(
            title="活着",
            source="weread",
            price=Decimal("19.90"),
            rating=Decimal("7.0"),
        )
        BookAuthor.objects.create(book=b_conflict, author=a_other, author_order=1)
        BookSource.objects.create(
            book=b_conflict, source="weread", source_id="wr-conflict", price=Decimal("19.90"), rating=Decimal("7.0")
        )

        # 仅在豆瓣和微信读书存在的书 -> 阶段 2 应合并
        b_db_only = Book.objects.create(
            title="置身事内",
            source="douban",
            price=Decimal("65.00"),
            rating=Decimal("9.1"),
            publisher=pub,
        )
        BookAuthor.objects.create(book=b_db_only, author=Author.objects.create(name="兰小欢"), author_order=1)
        BookSource.objects.create(
            book=b_db_only, source="douban", source_id="db-35546622", price=Decimal("65.00"), rating=Decimal("9.1")
        )

        b_wr_only = Book.objects.create(
            title="置身事内：中国政府与经济发展（微信版）",
            source="weread",
            price=Decimal("39.00"),
            rating=Decimal("9.2"),
        )
        # 无副标题时归一化名需一致，这里用带括号形式测试归一化
        b_wr_only.title = "置身事内（电子书版）"
        b_wr_only.save()
        BookAuthor.objects.create(book=b_wr_only, author=Author.objects.create(name="兰小欢著"), author_order=1)
        BookCategory.objects.create(book=b_wr_only, category=cat_lit, is_primary=True)
        BookSource.objects.create(
            book=b_wr_only, source="weread", source_id="wr-8888", price=Decimal("39.00"), rating=Decimal("9.2")
        )

        call_command("merge_sources")

        b_dd.refresh_from_db()
        # 1) 豆瓣活着已合并到当当活着，保留 source_id、补全 publish_date、迁移分类
        self.assertFalse(Book.objects.filter(pk=b_db.pk).exists())
        self.assertEqual(b_dd.sources.get(source="douban").source_id, "db-4913064")
        self.assertEqual(b_dd.publish_date, date(2012, 8, 1))
        self.assertTrue(b_dd.categories.filter(name="小说").exists())

        # 2) 作者冲突的微信读书《活着》保持独立，未被误合并
        self.assertTrue(Book.objects.filter(pk=b_conflict.pk).exists())

        # 3) 阶段 2 成功把微信读书《置身事内》合并到豆瓣《置身事内》
        self.assertFalse(Book.objects.filter(pk=b_wr_only.pk).exists())
        self.assertEqual(b_db_only.sources.count(), 2)
        self.assertEqual(b_db_only.sources.get(source="weread").source_id, "wr-8888")


@skipUnless(connection.vendor == "mysql", "MySQL 高级数据库对象测试")
class AdvancedMySQLObjectsTests(TestCase):
    def test_price_audit_triggers(self):
        book = Book.objects.create(title="触发器测试书", source="dangdang", price=Decimal("50.00"))
        bs = BookSource.objects.create(
            book=book, source="dangdang", source_id="t-1", price=Decimal("50.00"), rating=Decimal("8.8")
        )
        # INSERT 触发器自动写入 1 条价格历史
        self.assertEqual(PriceHistory.objects.filter(book=book, source="dangdang").count(), 1)

        # 只改评分不改价格，不应重复写入价格历史
        bs.rating = Decimal("9.0")
        bs.save()
        self.assertEqual(PriceHistory.objects.filter(book=book, source="dangdang").count(), 1)

        # 价格变更触发 UPDATE 触发器，新增第 2 条记录
        bs.price = Decimal("42.00")
        bs.save()
        prices = list(
            PriceHistory.objects.filter(book=book, source="dangdang")
            .order_by("id")
            .values_list("price", flat=True)
        )
        self.assertEqual(prices, [Decimal("50.00"), Decimal("42.00")])

    def test_triggers_maintain_book_source_count(self):
        book = Book.objects.create(title="来源计数触发器测试书", source="dangdang", price=Decimal("30.00"))
        self.assertEqual(book.source_count, 0)

        bs1 = BookSource.objects.create(
            book=book, source="dangdang", source_id="sc-1", price=Decimal("30.00")
        )
        book.refresh_from_db()
        self.assertEqual(book.source_count, 1)

        bs2 = BookSource.objects.create(
            book=book, source="douban", source_id="sc-2", price=Decimal("45.00")
        )
        book.refresh_from_db()
        self.assertEqual(book.source_count, 2)

        bs2.delete()
        book.refresh_from_db()
        self.assertEqual(book.source_count, 1)

        bs1.delete()
        book.refresh_from_db()
        self.assertEqual(book.source_count, 0)

    def test_stored_procedure_sync_book_from_sources(self):
        book = Book.objects.create(title="存储过程测试书", source="dangdang", price=None, rating=None)
        BookSource.objects.create(
            book=book, source="douban", source_id="d1", price=Decimal("68.00"), rating=Decimal("8.9"), review_count=120
        )
        BookSource.objects.create(
            book=book, source="weread", source_id="w1", price=Decimal("29.90"), rating=Decimal("9.1"), review_count=500
        )
        with connection.cursor() as cur:
            cur.execute("CALL sp_sync_book_from_sources(%s)", [book.id])
        book.refresh_from_db()
        self.assertEqual(book.price, Decimal("29.90"))
        self.assertEqual(book.rating, Decimal("9.1"))
        self.assertEqual(book.review_count, 500)

    def test_views_and_window_functions(self):
        book = Book.objects.create(
            title="人工智能导论测试", source="dangdang", price=Decimal("30.00"), rating=Decimal("9.2")
        )
        BookSource.objects.create(
            book=book, source="dangdang", source_id="dd1", price=Decimal("30.00"), rating=Decimal("9.2")
        )
        BookSource.objects.create(
            book=book, source="douban", source_id="db1", price=Decimal("60.00"), rating=Decimal("8.2")
        )
        BookSource.objects.create(
            book=book, source="weread", source_id="wr1", price=Decimal("20.00"), rating=Decimal("8.7")
        )

        zongbang = Category.objects.create(name="总榜")
        # 构造先升后降的 3 期月榜，顺便验证 rank_change 为负数时不会 UNSIGNED 下溢
        RankingSnapshot.objects.create(
            book=book, source="dangdang", category=zongbang, snapshot_date=date(2026, 1, 31), rank_no=50
        )
        RankingSnapshot.objects.create(
            book=book, source="dangdang", category=zongbang, snapshot_date=date(2026, 2, 28), rank_no=10
        )
        RankingSnapshot.objects.create(
            book=book, source="dangdang", category=zongbang, snapshot_date=date(2026, 3, 31), rank_no=25
        )

        with connection.cursor() as cur:
            cur.execute(
                """
                SELECT source_count, price_spread, dangdang_vs_douban_discount,
                       paper_vs_ebook_diff, rating_spread
                FROM v_multi_source_comparison
                WHERE book_id = %s
                """,
                [book.id],
            )
            row = cur.fetchone()
            self.assertEqual(row, (3, Decimal("40.00"), Decimal("5.0"), Decimal("10.00"), Decimal("1.0")))

            cur.execute(
                """
                SELECT snapshot_date, rank_no, prev_rank, rank_change, snapshots_on_chart, best_rank
                FROM v_monthly_rank_momentum
                WHERE book_id = %s
                ORDER BY snapshot_date ASC
                """,
                [book.id],
            )
            m_rows = cur.fetchall()
            self.assertEqual(len(m_rows), 3)
            self.assertIsNone(m_rows[0][3])
            self.assertEqual(m_rows[1][3], 40)   # 50 -> 10 上升 40 名
            self.assertEqual(m_rows[2][3], -15)  # 10 -> 25 下降 15 名（无下溢）
            self.assertEqual(m_rows[2][4], 3)
            self.assertEqual(m_rows[2][5], 10)


@override_settings(ALLOWED_HOSTS=["127.0.0.1", "localhost", "testserver"])
class ViewsAndUITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(HTTP_HOST="127.0.0.1")
        self.pub = Publisher.objects.create(name="人民文学出版社")
        self.zongbang = Category.objects.create(name="总榜")

        # 多源合并书（主来源当当，同时有豆瓣空价格、微信有价格）
        self.b_multi = Book.objects.create(
            title="活着",
            source="dangdang",
            dangdang_id="dd-15",
            publisher=self.pub,
            price=Decimal("31.00"),
            original_price=Decimal("45.00"),
            rating=Decimal("9.0"),
            review_count=10000,
        )
        BookSource.objects.create(
            book=self.b_multi, source="dangdang", source_id="dd-15", price=Decimal("31.00"), rating=Decimal("9.0")
        )
        BookSource.objects.create(
            book=self.b_multi, source="douban", source_id="db-15", price=None, rating=Decimal("9.4")
        )
        BookSource.objects.create(
            book=self.b_multi, source="weread", source_id="wr-15", price=Decimal("27.00"), rating=Decimal("9.2")
        )

        # 空价格但有原价的异常书（验证不 500、排序置底、无裸 ¥）
        self.b_null = Book.objects.create(
            title="无价格参考书",
            source="douban",
            price=None,
            original_price=Decimal("88.00"),
            rating=Decimal("8.5"),
        )
        BookSource.objects.create(
            book=self.b_null, source="douban", source_id="db-null", price=None, rating=Decimal("8.5")
        )

        # 各平台同日总榜 #1，验证首页不会混排成多个 #1
        RankingSnapshot.objects.create(
            book=self.b_multi, source="dangdang", category=self.zongbang, snapshot_date=date(2026, 12, 20), rank_no=1
        )
        RankingSnapshot.objects.create(
            book=self.b_multi, source="douban", category=self.zongbang, snapshot_date=date(2026, 12, 20), rank_no=1
        )
        RankingSnapshot.objects.create(
            book=self.b_multi, source="weread", category=self.zongbang, snapshot_date=date(2026, 12, 20), rank_no=1
        )

    def test_dashboard_all_sources_and_no_duplicate_rank_one(self):
        for src in ("all", "dangdang", "douban", "weread"):
            resp = self.client.get(reverse("books:dashboard"), {"source": src})
            self.assertEqual(resp.status_code, 200)
            ranks = [r["rank_no"] for r in resp.context["top_books"]]
            self.assertEqual(len(ranks), len(set(ranks)), f"source={src} 存在重复排名")

    def test_book_list_source_filter_includes_merged_books_and_null_last_sort(self):
        # 切到豆瓣来源时，合并后的《活着》必须能查到
        resp = self.client.get(reverse("books:book_list"), {"source": "douban", "q": "活着"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["page_obj"].paginator.count, 1)
        # 所有筛选链接都不能重复拼接 source= 或 multi=
        import re
        html = resp.content.decode("utf-8")
        for href in re.findall(r'href="(\?[^"]+)"', html):
            self.assertLessEqual(href.count("source="), 1, f"重复拼接 source=: {href}")
            self.assertLessEqual(href.count("multi="), 1, f"重复拼接 multi=: {href}")

        # FULLTEXT ngram 检索模式能正常返回 200
        resp_ft = self.client.get(reverse("books:book_list"), {"q": "活着", "ft": "1"})
        self.assertEqual(resp_ft.status_code, 200)
        self.assertEqual(resp_ft.context["search_mode"], "fulltext")

        # 价格升序：NULL 价格必须排在最后，且页面不出现裸露 ¥
        resp_asc = self.client.get(reverse("books:book_list"), {"sort": "price_asc"})
        items = list(resp_asc.context["page_obj"])
        self.assertEqual(items[0].id, self.b_multi.id)
        self.assertEqual(items[-1].id, self.b_null.id)
        self.assertNotIn(">¥<", resp_asc.content.decode("utf-8"))

        # 多源筛选
        resp_m3 = self.client.get(reverse("books:book_list"), {"multi": "3"})
        self.assertEqual(resp_m3.context["page_obj"].paginator.count, 1)

    def test_book_detail_cheapest_ignores_null_and_null_price_no_500(self):
        # 1) 空价格 + 有原价：不能 500
        resp_null = self.client.get(reverse("books:book_detail", args=[self.b_null.pk]))
        self.assertEqual(resp_null.status_code, 200)
        self.assertIn("暂无报价", resp_null.content.decode("utf-8"))

        # 2) 多源书里豆瓣价格为 None，最低价应是微信读书 ¥27.00，最高分应是豆瓣 9.4
        resp = self.client.get(reverse("books:book_detail", args=[self.b_multi.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["cheapest"].source, "weread")
        self.assertEqual(resp.context["best_rated"].source, "douban")
        self.assertIsNotNone(resp.context["latest_overall"])
        self.assertEqual(resp.context["latest_overall"].rank_no, 1)

    def test_analytics_and_system_status_pages(self):
        resp_a = self.client.get(reverse("books:analytics"))
        self.assertEqual(resp_a.status_code, 200)
        self.assertIn("v_multi_source_comparison", resp_a.content.decode("utf-8"))

        resp_s = self.client.get(reverse("books:system_status"))
        self.assertEqual(resp_s.status_code, 200)
        body = resp_s.content.decode("utf-8")
        self.assertIn("v_multi_source_comparison", body)
        self.assertIn("trg_book_source_price_insert", body)
        self.assertIn("sp_sync_book_from_sources", body)
        self.assertIn("ft_book_title (book: title, subtitle)", body)
        self.assertIn("<code>book_source</code>", body)
        self.assertIn("InnoDB", body)
