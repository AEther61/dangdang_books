"""Refresh selected public lists without resetting demo tables."""
import tempfile
from pathlib import Path

import requests
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, connection, transaction
from django.utils import timezone

from books.models import CrawlLog
from books.queries import clear_analytics_caches
from scraper import fetch_douban, fetch_ranking, fetch_weread
from scraper.collection import OUTPUT, exclusive
from .import_books import Command as Importer


SITES = {
    "dangdang": (fetch_ranking, [], ["--all-categories"]),
    "douban": (fetch_douban, ["--tags", "1"], ["--only", "小说,文学,历史,心理学,哲学,社会学,传记,艺术,政治,宗教,数学,科学,科普,经济学,管理,经济,金融,投资,营销,创业,互联网,编程,算法,设计,中国历史"]),
    "weread": (fetch_weread, ["--categories", "1"], ["--all-categories"]),
}


def download(source, folder, options):
    site, sample, wide = SITES[source]
    args = site.arguments([
        "--pages", str(options["pages"]), "--out", str(folder / (source + ".jsonl")),
        *(wide if options["wide"] else sample),
    ])
    args.resume = options["resume"]
    with requests.Session() as session:
        return site.crawl(session, args)


class Command(BaseCommand):
    help = "刷新当当总榜、豆瓣小说、微信读书精品小说。--wide 扩展分类，--dry-run 仅采集检查。"
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--source", choices=["all", *SITES], default="all")
        parser.add_argument("--pages", type=int, default=1)
        for flag in ("wide", "resume", "dry-run"):
            parser.add_argument("--" + flag, action="store_true")

    def handle(self, *args, **opts):
        if opts["pages"] < 1:
            raise CommandError("页数必须为正数")
        sources = SITES if opts["source"] == "all" else [opts["source"]]
        failed = []
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) if opts["dry_run"] else OUTPUT / "daily"
            with exclusive(folder / "update.lock"):
                for source in sources:
                    try:
                        self.refresh(source, folder, opts)
                    except Exception as exc:
                        failed.append(source)
                        self.stderr.write(f"{source} 失败 {exc}")
        if failed:
            raise CommandError("更新失败 " + ", ".join(failed))

    def refresh(self, source, folder, opts):
        started = timezone.now()
        rows = []
        try:
            rows = download(source, folder, opts)
            if not rows or any(row["snapshot_date"] != timezone.localdate().isoformat() for row in rows):
                raise ValueError("空批次或非今日快照")
            summary = f"{source} {len(rows)} 条，缺价 {sum(r['price'] is None for r in rows)} 条"
            if opts["dry_run"]:
                self.stdout.write("仅检查 " + summary)
                return
            if not connection.in_atomic_block:
                close_old_connections()
            importer = Importer()
            with transaction.atomic():
                for row in rows:
                    importer._import_item(row, source, refresh=True)
                if source != "dangdang":
                    call_command("build_ranking", source=source, stdout=self.stdout)
                CrawlLog.objects.create(source=source, started_at=started, finished_at=timezone.now(),
                                        status="success", records_found=len(rows),
                                        records_saved=len(rows), message=summary)
                transaction.on_commit(clear_analytics_caches, robust=True)
            self.stdout.write(summary)
        except Exception as exc:
            if not opts["dry_run"]:
                if not connection.in_atomic_block:
                    close_old_connections()
                CrawlLog.objects.create(source=source, started_at=started, finished_at=timezone.now(),
                                        status="failed", records_found=len(rows), message=str(exc)[:1000])
            raise
