from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Book, BookSource, Category
from .queries import SOURCE_LABELS, VALID_SOURCES, get_dashboard_data

# 来源筛选下拉的选项
SOURCE_CHOICES = [
    ("all", "全部来源"),
    ("dangdang", "当当"),
    ("douban", "豆瓣读书"),
    ("weread", "微信读书"),
]


def _normalize_source(value):
    value = (value or "").strip().lower()
    return value if value in VALID_SOURCES else "all"


def dashboard(request):
    """首页仪表盘：数字卡片 + 图表 + 最新总榜前十，支持按来源筛选。"""
    source = _normalize_source(request.GET.get("source"))
    context = get_dashboard_data(source=source)
    context["source"] = source
    context["source_choices"] = SOURCE_CHOICES
    context["source_label"] = SOURCE_LABELS.get(source, "全部来源")
    return render(request, "books/dashboard.html", context)


def book_list(request):
    """图书列表：支持搜索、分类筛选、排序和分页，并可按来源筛选。"""
    keyword = request.GET.get("q", "").strip()
    category_id = request.GET.get("category", "").strip()
    sort = request.GET.get("sort", "rating")
    source = _normalize_source(request.GET.get("source"))

    books = (
        Book.objects.filter(is_active=True)
        .select_related("publisher")
        .prefetch_related("authors", "categories", "sources")
    )

    if source != "all":
        books = books.filter(source=source)

    if keyword:
        books = books.filter(
            Q(title__icontains=keyword)
            | Q(subtitle__icontains=keyword)
            | Q(isbn__icontains=keyword)
            | Q(authors__name__icontains=keyword)
            | Q(publisher__name__icontains=keyword)
        ).distinct()

    selected_category_id = int(category_id) if category_id.isdigit() else None
    if selected_category_id:
        books = books.filter(categories__id=selected_category_id).distinct()

    sort_map = {
        "rating": ("-rating", "-review_count", "title"),
        "price_asc": ("price", "title"),
        "price_desc": ("-price", "title"),
        "newest": ("-publish_date", "title"),
        "title": ("title",),
    }
    books = books.order_by(*sort_map.get(sort, sort_map["rating"]))

    paginator = Paginator(books, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    context = {
        "page_obj": page_obj,
        "categories": Category.objects.order_by("name"),
        "keyword": keyword,
        "selected_category_id": selected_category_id,
        "sort": sort,
        "query_string": params.urlencode(),
        "source": source,
        "source_choices": SOURCE_CHOICES,
    }
    return render(request, "books/book_list.html", context)


def book_detail(request, pk):
    """图书详情：基本信息、多方比价、榜单记录、价格历史、同出版社推荐。"""
    book = get_object_or_404(
        Book.objects.select_related("publisher").prefetch_related(
            "authors", "categories", "sources"
        ),
        pk=pk,
        is_active=True,
    )

    # 多方比价：这本书在各站点的价格/评分
    sources = list(book.sources.order_by("price"))
    cheapest = sources[0] if sources else None
    best_rated = max(sources, key=lambda s: (s.rating or 0)) if sources else None
    multi_source = len(sources) >= 2

    rankings = (
        book.ranking_snapshots.select_related("category")
        .order_by("-snapshot_date", "rank_no")[:12]
    )
    latest_overall = (
        book.ranking_snapshots.filter(category__isnull=True)
        .order_by("-snapshot_date")
        .first()
    )
    latest_category = (
        book.ranking_snapshots.filter(category__isnull=False)
        .select_related("category")
        .order_by("-snapshot_date")
        .first()
    )

    price_history = list(book.price_history.order_by("-recorded_at")[:12])
    price_history.reverse()
    price_change = None
    if len(price_history) >= 2:
        diff = price_history[-1].price - price_history[0].price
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
            .order_by("-rating")[:4]
        )

    context = {
        "book": book,
        "sources": sources,
        "cheapest": cheapest,
        "best_rated": best_rated,
        "multi_source": multi_source,
        "rankings": rankings,
        "latest_overall": latest_overall,
        "latest_category": latest_category,
        "price_history": price_history,
        "price_change": price_change,
        "related_books": related_books,
    }
    return render(request, "books/book_detail.html", context)
