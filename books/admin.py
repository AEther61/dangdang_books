from django.contrib import admin

from .models import (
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
from .queries import clear_analytics_caches


class BookSourceInline(admin.TabularInline):
    model = BookSource
    extra = 0
    fields = ["source", "price", "rating", "review_count", "source_id"]


class BookAuthorInline(admin.TabularInline):
    model = BookAuthor
    extra = 0
    autocomplete_fields = ["author"]


class BookCategoryInline(admin.TabularInline):
    model = BookCategory
    extra = 0
    autocomplete_fields = ["category"]


class RankingSnapshotInline(admin.TabularInline):
    model = RankingSnapshot
    extra = 0
    fields = ["source", "category", "rank_no", "snapshot_date"]
    ordering = ["-snapshot_date", "rank_no"]


class PriceHistoryInline(admin.TabularInline):
    model = PriceHistory
    extra = 0
    fields = ["price", "recorded_at", "source"]
    ordering = ["-recorded_at"]


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    list_display = ["name", "website", "created_at"]
    search_fields = ["name"]


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    search_fields = ["name"]


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "isbn",
        "publisher",
        "price",
        "rating",
        "review_count",
        "publish_date",
        "is_active",
        "source",
    ]
    list_filter = ["publisher", "categories", "is_active", "source"]
    search_fields = ["title", "subtitle", "isbn", "authors__name", "publisher__name"]
    list_select_related = ["publisher"]
    date_hierarchy = "publish_date"
    inlines = [
        BookAuthorInline,
        BookCategoryInline,
        RankingSnapshotInline,
        PriceHistoryInline,
        BookSourceInline,
    ]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        clear_analytics_caches()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        clear_analytics_caches()


@admin.register(BookSource)
class BookSourceAdmin(admin.ModelAdmin):
    list_display = ["book", "source", "price", "rating", "review_count", "source_id"]
    list_filter = ["source"]
    search_fields = ["book__title", "source_id"]
    list_select_related = ["book"]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        clear_analytics_caches()

    def delete_model(self, request, obj):
        super().delete_model(request, obj)
        clear_analytics_caches()


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "parent", "created_at"]
    list_filter = ["parent"]
    search_fields = ["name"]


@admin.register(BookAuthor)
class BookAuthorAdmin(admin.ModelAdmin):
    list_display = ["book", "author", "author_order"]
    search_fields = ["book__title", "author__name"]
    autocomplete_fields = ["book", "author"]


@admin.register(BookCategory)
class BookCategoryAdmin(admin.ModelAdmin):
    list_display = ["book", "category", "is_primary"]
    list_filter = ["category", "is_primary"]
    search_fields = ["book__title", "category__name"]
    autocomplete_fields = ["book", "category"]


@admin.register(RankingSnapshot)
class RankingSnapshotAdmin(admin.ModelAdmin):
    list_display = ["book", "source", "category", "rank_no", "snapshot_date"]
    list_filter = ["source", "category", "snapshot_date"]
    search_fields = ["book__title"]
    date_hierarchy = "snapshot_date"
    autocomplete_fields = ["book", "category"]


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ["book", "price", "recorded_at", "source"]
    list_filter = ["source"]
    search_fields = ["book__title"]
    date_hierarchy = "recorded_at"
    autocomplete_fields = ["book"]


@admin.register(CrawlLog)
class CrawlLogAdmin(admin.ModelAdmin):
    list_display = [
        "started_at",
        "source",
        "status",
        "records_found",
        "records_saved",
        "finished_at",
    ]
    list_filter = ["status", "source"]
    search_fields = ["message"]
    date_hierarchy = "started_at"
