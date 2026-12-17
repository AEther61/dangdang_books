"""
回填当当的 BookSource 记录。

当当数据是 BookSource 表引入之前导入的，所以 Book 有 source='dangdang' 但没有对应 BookSource。
本命令给每个 source='dangdang' 的 Book 补一条 BookSource。
"""

from django.core.management.base import BaseCommand

from books.models import Book, BookSource


class Command(BaseCommand):
    help = "给现有当当图书回填 BookSource 记录"

    def handle(self, *args, **options):
        created = 0
        for b in Book.objects.filter(source="dangdang").select_related():
            if BookSource.objects.filter(book=b, source="dangdang").exists():
                continue
            BookSource.objects.create(
                book=b,
                source="dangdang",
                source_id=b.dangdang_id or "",
                source_url=b.detail_url,
                price=b.price,
                original_price=b.original_price,
                rating=b.rating,
                review_count=b.review_count,
            )
            created += 1
        self.stdout.write(self.style.SUCCESS(f"回填当当 BookSource：{created} 条"))
