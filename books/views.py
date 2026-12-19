import time
from decimal import Decimal

from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Exists, F, OuterRef, Q
from django.shortcuts import get_object_or_404, render
from django.utils.functional import cached_property


class _CachedCountPaginator(Paginator):
    """对无关键词/无分类筛选的常规列表分页缓存 COUNT(*)，避免翻页重复全表计数。"""

    def __init__(self, object_list, per_page, count_cache_key=None, **kwargs):
        self._count_cache_key = count_cache_key
        super().__init__(object_list, per_page, **kwargs)

    @cached_property
    def count(self):
        if self._count_cache_key:
            cached = cache.get(self._count_cache_key)
            if cached is not None:
                return cached
        total = super().count
        if self._count_cache_key:
            cache.set(self._count_cache_key, total, 300)
        return total

from .models import Book, BookSource, Category
from .queries import (
    PRICE_TYPE_LABELS,
    SOURCE_LABELS,
    VALID_SOURCES,
    get_analytics_data,
    get_dashboard_data,
    get_system_status_data,
)

SOURCE_CHOICES = [
    ("all", "全部来源"),
    ("dangdang", "当当"),
    ("douban", "豆瓣读书"),
    ("weread", "微信读书"),
]

MULTI_CHOICES = [
    ("all", "全部图书"),
    ("2", "多源比价（≥2站）"),
    ("3", "三站齐全（3站）"),
]


def _normalize_source(value):
    value = (value or "").strip().lower()
    return value if value in VALID_SOURCES else "all"


def _normalize_multi(value):
    value = (value or "").strip().lower()
    return value if value in {"all", "2", "3"} else "all"


def _fulltext_search_ids(keyword):
    """调用 MySQL ngram 全文索引检索书名/副标题，返回匹配 book_id 列表。"""
    if connection.vendor != "mysql":
        return None
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM book
            WHERE is_active = 1
              AND MATCH(title, subtitle) AGAINST (%s IN NATURAL LANGUAGE MODE)
            ORDER BY MATCH(title, subtitle) AGAINST (%s IN NATURAL LANGUAGE MODE) DESC
            LIMIT 1000
            """,
            [keyword, keyword],
        )
        return [row[0] for row in cursor.fetchall()]


def dashboard(request):
    """首页仪表盘：数字卡片 + 图表 + 最新总榜前十，支持按来源筛选。"""
    source = _normalize_source(request.GET.get("source"))
    context = get_dashboard_data(source=source)
    context["source"] = source
    context["source_choices"] = SOURCE_CHOICES
    context["source_label"] = SOURCE_LABELS.get(source, "全部来源")
    return render(request, "books/dashboard.html", context)


def book_list(request):
    """图书列表：支持搜索（普通 / ngram 全文索引）、分类、来源（按 book_source）、多源比价筛选与空值置底排序。"""
    t0 = time.perf_counter()
    keyword = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "").strip()
    sort = request.GET.get("sort", "rating")
    source = _normalize_source(request.GET.get("source"))
    multi = _normalize_multi(request.GET.get("multi"))
    use_fulltext = request.GET.get("ft", "").strip() in ("1", "true", "on")

    books = (
        Book.objects.filter(is_active=True)
        .defer("description")
        .select_related("publisher")
        .prefetch_related("authors", "categories", "sources")
    )

    # 按 Exists 子查询关联筛选 book_source，避免 SELECT DISTINCT book.* 全字段去重
    if source != "all":
        books = books.filter(
            Exists(BookSource.objects.filter(book_id=OuterRef("pk"), source=source))
        )

    # 直接命中冗余计数复合索引 idx_book_active_srccnt_rating，零 JOIN、零 GROUP BY
    if multi in ("2", "3"):
        books = books.filter(source_count__gte=int(multi))

    search_mode = "like"
    if keyword:
        if use_fulltext and len(keyword) >= 2:
            ft_ids = _fulltext_search_ids(keyword)
            if ft_ids is not None:
                books = books.filter(id__in=ft_ids)
                search_mode = "fulltext"
        if search_mode == "like":
            books = books.filter(
                Q(title__icontains=keyword)
                | Q(subtitle__icontains=keyword)
                | Q(isbn__icontains=keyword)
                | Q(authors__name__icontains=keyword)
                | Q(publisher__name__icontains=keyword)
            )

    selected_category_id = int(category_id) if category_id.isdigit() else None
    if selected_category_id:
        books = books.filter(categories__id=selected_category_id)

    if (keyword and search_mode == "like") or selected_category_id:
        books = books.distinct()

    sort_map = {
        "rating": ("-rating", "-review_count", "id"),
        "price_asc": (F("price").asc(nulls_last=True), "id"),
        "price_desc": ("-price", "id"),
        "newest": ("-publish_date", "id"),
        "title": ("title", "id"),
    }
    books = books.order_by(*sort_map.get(sort, sort_map["rating"]))

    count_cache_key = (
        f"book_list_count:{source}:{multi}"
        if not keyword and not selected_category_id
        else None
    )
    paginator = _CachedCountPaginator(books, 20, count_cache_key=count_cache_key)
    page_obj = paginator.get_page(request.GET.get("page"))
    # 触发当前页求值以准确统计耗时
    list(page_obj.object_list)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    base_params = request.GET.copy()
    base_params.pop("page", None)

    source_params = base_params.copy()
    source_params.pop("source", None)

    multi_params = base_params.copy()
    multi_params.pop("multi", None)

    categories = cache.get("categories:list")
    if categories is None:
        categories = list(Category.objects.order_by("name"))
        cache.set("categories:list", categories, 300)

    context = {
        "page_obj": page_obj,
        "categories": categories,
        "keyword": keyword,
        "selected_category_id": selected_category_id,
        "sort": sort,
        "query_string": base_params.urlencode(),
        "source_query_string": source_params.urlencode(),
        "multi_query_string": multi_params.urlencode(),
        "source": source,
        "source_choices": SOURCE_CHOICES,
        "source_labels": SOURCE_LABELS,
        "multi": multi,
        "multi_choices": MULTI_CHOICES,
        "use_fulltext": use_fulltext,
        "search_mode": search_mode,
        "elapsed_ms": elapsed_ms,
    }
    return render(request, "books/book_list.html", context)


def book_detail(request, pk):
    """图书详情：基本信息、多方比价（含价格口径与差价解读）、榜单走势图、价格历史、同出版社推荐。"""
    book = get_object_or_404(
        Book.objects.select_related("publisher").prefetch_related(
            "authors", "categories", "sources"
        ),
        pk=pk,
        is_active=True,
    )

    # 多方比价：有价格来源排前，无价格来源置后；最低价 / 最高分严格过滤 NULL
    raw_sources = list(book.sources.all())
    sources = sorted(
        raw_sources,
        key=lambda s: (s.price is None, s.price if s.price is not None else Decimal("999999"), s.source),
    )
    for s in sources:
        s.price_type_label = PRICE_TYPE_LABELS.get(s.source, "参考价")

    priced_sources = [s for s in sources if s.price is not None]
    rated_sources = [s for s in sources if s.rating is not None]
    cheapest = min(priced_sources, key=lambda s: s.price) if len(priced_sources) >= 2 else None
    best_rated = max(rated_sources, key=lambda s: s.rating) if len(rated_sources) >= 2 else None
    multi_source = len(sources) >= 2

    # 比价洞察：区分纸书现价 / 官方定价 / 电子书价
    by_src = {s.source: s for s in sources}
    comparison_insights = {}
    dd = by_src.get("dangdang")
    db = by_src.get("douban")
    wr = by_src.get("weread")
    if dd and db and dd.price is not None and db.price is not None and db.price > 0:
        comparison_insights["vs_douban_discount"] = (
            dd.price / db.price * Decimal("10")
        ).quantize(Decimal("0.1"))
        comparison_insights["vs_douban_saved"] = db.price - dd.price
    if dd and wr and dd.price is not None and wr.price is not None:
        comparison_insights["paper_vs_ebook_diff"] = dd.price - wr.price
    if len(rated_sources) >= 2:
        comparison_insights["rating_spread"] = (
            max(s.rating for s in rated_sources) - min(s.rating for s in rated_sources)
        )

    rankings = (
        book.ranking_snapshots.select_related("category")
        .order_by("-snapshot_date", "rank_no")[:15]
    )
    overall_filter = Q(category__isnull=True) | Q(category__name="总榜")
    latest_overall = (
        book.ranking_snapshots.filter(overall_filter)
        .order_by("-snapshot_date", "rank_no")
        .first()
    )
    latest_category = (
        book.ranking_snapshots.filter(category__isnull=False)
        .exclude(category__name="总榜")
        .select_related("category")
        .order_by("-snapshot_date", "rank_no")
        .first()
    )

    # 当当跨月总榜排名走势（用于 ECharts 折线图）
    dd_overall_history = list(
        book.ranking_snapshots.filter(overall_filter, source="dangdang")
        .order_by("snapshot_date")
        .values("snapshot_date", "rank_no")
    )
    ranking_trend = {
        "dates": [r["snapshot_date"].strftime("%Y-%m-%d") for r in dd_overall_history],
        "ranks": [r["rank_no"] for r in dd_overall_history],
    }

    price_history = list(book.price_history.order_by("-recorded_at")[:15])
    price_history.reverse()
    for ph in price_history:
        ph.source_label = SOURCE_LABELS.get(ph.source, ph.source)

    price_change = None
    same_src_ph = [p for p in price_history if p.source == book.source]
    if len(same_src_ph) >= 2:
        diff = same_src_ph[-1].price - same_src_ph[0].price
        if diff > 0:
            price_change = {"direction": "上涨", "amount": diff}
        elif diff < 0:
            price_change = {"direction": "下降", "amount": abs(diff)}
        else:
            price_change = {"direction": "持平", "amount": diff}

    related_books = Book.objects.none()
    if book.publisher_id:
        related_books = (
            Book.objects.filter(publisher_id=book.publisher_id, is_active=True)
            .exclude(pk=book.pk)
            .select_related("publisher")
            .prefetch_related("authors")
            .order_by(F("rating").desc(nulls_last=True))[:4]
        )

    context = {
        "book": book,
        "primary_source_label": SOURCE_LABELS.get(book.source, book.source),
        "primary_price_type": PRICE_TYPE_LABELS.get(book.source, "参考价"),
        "sources": sources,
        "cheapest": cheapest,
        "best_rated": best_rated,
        "multi_source": multi_source,
        "comparison_insights": comparison_insights,
        "rankings": rankings,
        "latest_overall": latest_overall,
        "latest_category": latest_category,
        "ranking_trend": ranking_trend,
        "price_history": price_history,
        "price_change": price_change,
        "related_books": related_books,
    }
    return render(request, "books/book_detail.html", context)


def analytics(request):
    """多源比价与榜单异动分析页（展示 MySQL 视图与 8.0 窗口函数）。"""
    context = get_analytics_data()
    return render(request, "books/analytics.html", context)


def system_status(request):
    """数据可靠性与运维监控页（数据完整率、数据库对象状态、采集日志、本地备份清单）。"""
    context = get_system_status_data()
    return render(request, "books/system_status.html", context)
