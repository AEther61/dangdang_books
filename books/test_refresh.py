import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command, CommandError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from books.management.commands import update_books
from books.models import Book, BookSource, CrawlLog, RankingSnapshot
from scraper.collection import collect
from scraper.fetch_douban import parse_pub
from scraper.fetch_ranking import parse_months
from scraper.fetch_weread import parse_book


def row(i, price="25"):
    return dict(source="dangdang", title=f"测试书{i}", source_id=str(i), dangdang_id=str(i),
                price=price, ranking_kind="recent7", ranking_period="近7日",
                ranking_category="总榜", rank=i, snapshot_date=timezone.localdate().isoformat())


class CollectorTests(SimpleTestCase):
    def test_parsers(self):
        self.assertEqual(parse_months("2026:3,6,9")[-1], (2026, 9))
        data = parse_pub("作者 / 译者 / 出版社 / 2020-1 / ￥49.00")
        self.assertEqual((data["authors"], data["publisher"], data["price"]), (["作者"], "出版社", "49.00"))
        self.assertIsNone(parse_pub("作者 / 出版社 / 1993.11 / HK$99")["price"])
        self.assertEqual(parse_book({"bookInfo": {"centPrice": 0}}, "文学", 1)["price"], "0.00")

    def test_failed_page_resume_and_fresh_run(self):
        calls = []

        def fetch(target, page):
            calls.append(page)
            if len(calls) == 2:
                raise TimeoutError()
            return [row(i + 20 * (page-1)) for i in range(1, 21)], False

        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test"
            path.write_bytes(b"old")
            args = ("dangdang", ["test"], fetch, 2, path)
            with self.assertRaises(ValueError):
                collect(*args)
            self.assertEqual(path.read_bytes(), b"old")
            self.assertEqual(len(collect(*args, resume=True)), 40)
            self.assertEqual(Path(str(path)+".bak").read_bytes(), b"old")
            collect(*args, resume=True)
            self.assertEqual(calls, [1, 2, 2, 1, 2])

    def test_all_sites_protect_previous_output(self):
        with tempfile.TemporaryDirectory() as d:
            for site, _, _ in update_books.SITES.values():
                path = Path(d) / "file.jsonl"
                path.write_bytes(b"previous")
                with patch.object(site, "fetch_json" if hasattr(site, "fetch_json") else "fetch", return_value=None):
                    with self.assertRaises(ValueError):
                        site.crawl(None, site.arguments(["--out", str(path)]))
                self.assertEqual(path.read_bytes(), b"previous")

    def test_empty_and_duplicate_pages(self):
        with tempfile.TemporaryDirectory() as d:
            for batch in ([], [row(1)] * 20):
                with self.assertRaises(ValueError):
                    collect("dangdang", ["test"], lambda *_: (batch, False), 1, Path(d)/"out")


class UpdateTests(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(update_books, "OUTPUT", Path(tmp.name)))
        self.download = self.enterContext(patch.object(update_books, "download"))

    def test_dry_run(self):
        self.download.return_value = [row(1)]
        call_command("update_books", dry_run=True)
        self.assertFalse(Book.objects.exists())
        self.assertFalse(CrawlLog.objects.exists())

    def test_refresh_and_repeat(self):
        for price in ["25", "26", "26"]:
            self.download.return_value = [row(1, price)]
            call_command("update_books", source="dangdang")
        self.assertEqual(BookSource.objects.get().price, 26)
        self.assertEqual(RankingSnapshot.objects.count(), 1)

    def test_rollback_and_continue(self):
        self.download.side_effect = [[row(1), row(2, None)], TimeoutError(), [
            dict(row(3), source="weread", dangdang_id="", ranking_category="文学", rating=8)
        ]]
        with self.assertRaises(CommandError):
            call_command("update_books")
        self.assertEqual(Book.objects.get().source, "weread")
        self.assertEqual(CrawlLog.objects.filter(status="failed").count(), 2)

    def test_preserve_missing_price(self):
        for price in ["25", None]:
            self.download.return_value = [dict(row(1, price), source="douban", dangdang_id="", ranking_category="文学")]
            call_command("update_books", source="douban")
        self.assertEqual(BookSource.objects.get().price, 25)


    def test_safe_cross_site_link(self):
        self.download.return_value = [dict(row(1), authors=["甲"])]
        call_command("update_books", source="dangdang")
        for i, author in enumerate(["乙", "甲"], 2):
            self.download.return_value = [dict(row(i), title="测试书1", source="douban",
                                               dangdang_id="", authors=[author], ranking_category="文学")]
            call_command("update_books", source="douban")
        self.assertEqual(Book.objects.count(), 2)
        self.assertEqual(BookSource.objects.get(source_id="3").book.dangdang_id, "1")
