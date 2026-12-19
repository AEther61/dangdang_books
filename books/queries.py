"""
原生 SQL 分析查询层 —— 支撑仪表盘、比价与异动分析页、数据可靠性监控页。

设计原则：
  - 简单单表筛选走 Django ORM（views.py）；
  - 多表聚合、跨站比价视图（v_multi_source_comparison）、窗口函数（v_monthly_rank_momentum）、
    以及 information_schema 元数据巡检走原生参数化 SQL，便于答辩时逐条展示与 EXPLAIN。
"""

from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import connection

VALID_SOURCES = {"all", "dangdang", "douban", "weread"}
SOURCE_LABELS = {
    "all": "全部来源",
    "dangdang": "当当",
    "douban": "豆瓣读书",
    "weread": "微信读书",
}
PRICE_TYPE_LABELS = {
    "dangdang": "纸书现价",
    "douban": "官方定价",
    "weread": "电子书价",
}
RANKING_TITLE_LABELS = {
    "all": "当当畅销总榜 Top 10",
    "dangdang": "当当畅销总榜 Top 10",
    "douban": "豆瓣评分总榜 Top 10",
    "weread": "微信读书评分总榜 Top 10",
}


def _fetch_all(sql, params=None):
    """执行参数化查询并返回字典列表。"""
    with connection.cursor() as cursor:
        cursor.execute(sql, params or [])
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def clear_analytics_caches():
    """在数据导入、合并、更新榜单或后台增删改后清理全部相关统计与列表计数缓存。"""
    cache.clear()


def get_dashboard_data(source="all", use_cache=True):
    """首页仪表盘数据：所有 KPI、图表和榜单均按 book_source / source_count 高速联动。"""
    if source not in VALID_SOURCES:
        source = "all"

    cache_key = f"dashboard:{source}"
    if use_cache:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    if source == "all":
        book_agg = _fetch_all(
            """
            SELECT
                COUNT(*) AS book_count,
                COUNT(DISTINCT publisher_id) AS publisher_count,
                ROUND(AVG(price), 2) AS avg_price,
                COALESCE(SUM(CASE WHEN source_count >= 2 THEN 1 ELSE 0 END), 0) AS multi_source_books,
                COALESCE(SUM(CASE WHEN source_count >= 3 THEN 1 ELSE 0 END), 0) AS three_source_books
            FROM book
            WHERE is_active = 1
            """
        )[0]
        author_count = _fetch_all("SELECT COUNT(*) AS c FROM author")[0]["c"]
        snapshot_days = _fetch_all(
            "SELECT COUNT(DISTINCT snapshot_date) AS c FROM ranking_snapshot"
        )[0]["c"]
        source_record_count = _fetch_all("SELECT COUNT(*) AS c FROM book_source")[0]["c"]

        stats = {
            "book_count": book_agg["book_count"],
            "publisher_count": book_agg["publisher_count"],
            "author_count": author_count,
            "avg_price": book_agg["avg_price"],
            "snapshot_days": snapshot_days,
            "source_record_count": source_record_count,
            "multi_source_books": book_agg["multi_source_books"],
            "three_source_books": book_agg["three_source_books"],
        }

        top_publishers = _fetch_all(
            """
            SELECT p.name AS name, COUNT(*) AS value
            FROM book b
            JOIN publisher p ON p.id = b.publisher_id
            WHERE b.is_active = 1
            GROUP BY p.id, p.name
            ORDER BY value DESC, p.name ASC
            LIMIT 8
            """
        )

        price_bands = _fetch_all(
            """
            SELECT
                band AS name,
                COUNT(*) AS value
            FROM (
                SELECT
                    CASE
                        WHEN price < 40 THEN '40元以下'
                        WHEN price < 60 THEN '40-60元'
                        WHEN price < 80 THEN '60-80元'
                        WHEN price < 100 THEN '80-100元'
                        ELSE '100元以上'
                    END AS band,
                    CASE
                        WHEN price < 40 THEN 1
                        WHEN price < 60 THEN 2
                        WHEN price < 80 THEN 3
                        WHEN price < 100 THEN 4
                        ELSE 5
                    END AS band_order
                FROM book
                WHERE is_active = 1 AND price IS NOT NULL
            ) t
            GROUP BY band, band_order
            ORDER BY band_order ASC
            """
        )
    else:
        book_agg = _fetch_all(
            """
            SELECT
                COUNT(*) AS book_count,
                COUNT(DISTINCT b.publisher_id) AS publisher_count,
                ROUND(AVG(bs.price), 2) AS avg_price,
                COUNT(*) AS source_record_count,
                COALESCE(SUM(CASE WHEN b.source_count >= 2 THEN 1 ELSE 0 END), 0) AS multi_source_books,
                COALESCE(SUM(CASE WHEN b.source_count >= 3 THEN 1 ELSE 0 END), 0) AS three_source_books
            FROM book_source bs
            JOIN book b ON b.id = bs.book_id
            WHERE bs.source = %s AND b.is_active = 1
            """,
            [source],
        )[0]
        author_count = _fetch_all(
            """
            SELECT COUNT(DISTINCT ba.author_id) AS c
            FROM book_source bs
            JOIN book_author ba ON ba.book_id = bs.book_id
            WHERE bs.source = %s
            """,
            [source],
        )[0]["c"]
        snapshot_days = _fetch_all(
            "SELECT COUNT(DISTINCT snapshot_date) AS c FROM ranking_snapshot WHERE source = %s",
            [source],
        )[0]["c"]

        stats = {
            "book_count": book_agg["book_count"],
            "publisher_count": book_agg["publisher_count"],
            "author_count": author_count,
            "avg_price": book_agg["avg_price"],
            "snapshot_days": snapshot_days,
            "source_record_count": book_agg["source_record_count"],
            "multi_source_books": book_agg["multi_source_books"],
            "three_source_books": book_agg["three_source_books"],
        }

        top_publishers = _fetch_all(
            """
            SELECT p.name AS name, COUNT(DISTINCT b.id) AS value
            FROM book_source bs
            JOIN book b ON b.id = bs.book_id
            JOIN publisher p ON p.id = b.publisher_id
            WHERE b.is_active = 1 AND bs.source = %s
            GROUP BY p.id, p.name
            ORDER BY value DESC, p.name ASC
            LIMIT 8
            """,
            [source],
        )

        price_bands = _fetch_all(
            """
            SELECT
                band AS name,
                COUNT(*) AS value
            FROM (
                SELECT
                    CASE
                        WHEN bs.price < 40 THEN '40元以下'
                        WHEN bs.price < 60 THEN '40-60元'
                        WHEN bs.price < 80 THEN '60-80元'
                        WHEN bs.price < 100 THEN '80-100元'
                        ELSE '100元以上'
                    END AS band,
                    CASE
                        WHEN bs.price < 40 THEN 1
                        WHEN bs.price < 60 THEN 2
                        WHEN bs.price < 80 THEN 3
                        WHEN bs.price < 100 THEN 4
                        ELSE 5
                    END AS band_order
                FROM book_source bs
                WHERE bs.source = %s AND bs.price IS NOT NULL
            ) t
            GROUP BY band, band_order
            ORDER BY band_order ASC
            """,
            [source],
        )

    # 榜单来源隔离：全部来源时首页展示当当真实畅销总榜，避免多站 #1 混排
    ranking_source = "dangdang" if source == "all" else source
    latest_row = _fetch_all(
        "SELECT MAX(snapshot_date) AS latest FROM ranking_snapshot WHERE source = %s",
        [ranking_source],
    )
    latest_snapshot_date = latest_row[0]["latest"] if latest_row else None

    top_books = []
    if latest_snapshot_date:
        top_books = _fetch_all(
            """
            SELECT
                b.id,
                b.title,
                COALESCE(bs.price, b.price) AS price,
                COALESCE(bs.rating, b.rating) AS rating,
                rs.rank_no,
                b.source_count
            FROM ranking_snapshot rs
            JOIN book b ON b.id = rs.book_id
            LEFT JOIN book_source bs ON bs.book_id = b.id AND bs.source = %s
            WHERE rs.source = %s
              AND rs.snapshot_date = %s
              AND (
                  rs.category_id IS NULL
                  OR rs.category_id = (SELECT id FROM category WHERE name = '总榜' LIMIT 1)
              )
              AND b.is_active = 1
            ORDER BY rs.rank_no ASC
            LIMIT 10
            """,
            [ranking_source, ranking_source, latest_snapshot_date],
        )

    # 各平台收录分布（直接走覆盖索引 idx_bs_src_book_pr）
    source_dist = _fetch_all(
        """
        SELECT source AS name, COUNT(*) AS value
        FROM book_source
        GROUP BY source
        ORDER BY value DESC
        """
    )

    result = {
        "stats": stats,
        "latest_snapshot_date": latest_snapshot_date,
        "ranking_title": RANKING_TITLE_LABELS.get(source, "最新总榜 Top 10"),
        "ranking_source": ranking_source,
        "price_type_label": PRICE_TYPE_LABELS.get(source, "综合展示价"),
        "top_books": top_books,
        "publisher_chart": {
            "labels": [row["name"] for row in top_publishers],
            "values": [row["value"] for row in top_publishers],
        },
        "price_chart": {
            "labels": [row["name"] for row in price_bands],
            "values": [row["value"] for row in price_bands],
        },
        "source_dist": {
            "labels": [SOURCE_LABELS.get(r["name"], r["name"]) for r in source_dist],
            "values": [r["value"] for r in source_dist],
        },
        "multi_source_count": stats["multi_source_books"] or 0,
        "three_source_count": stats["three_source_books"] or 0,
        "current_source": source,
    }
    if use_cache:
        cache.set(cache_key, result, 300)
    return result


def get_analytics_data(use_cache=True):
    """多源比价与异动分析页数据：基于优化后的 MySQL 视图与 8.0 窗口函数。"""
    cache_key = "analytics:v1"
    if use_cache:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    summary = _fetch_all(
        """
        SELECT
            COUNT(*) AS total_multi,
            SUM(CASE WHEN source_count >= 3 THEN 1 ELSE 0 END) AS three_source_count,
            ROUND(AVG(price_spread), 2) AS avg_price_spread,
            ROUND(AVG(rating_spread), 2) AS avg_rating_spread,
            ROUND(AVG(
                CASE
                    WHEN dangdang_price > 0
                     AND douban_price BETWEEN 10 AND 500
                     AND dangdang_price <= douban_price
                    THEN dangdang_vs_douban_discount
                END
            ), 1) AS avg_dangdang_discount
        FROM v_multi_source_comparison
        """
    )[0]

    platform_stats = _fetch_all(
        """
        SELECT
            source,
            COUNT(*) AS book_count,
            ROUND(AVG(price), 2) AS avg_price,
            ROUND(AVG(rating), 2) AS avg_rating
        FROM book_source
        GROUP BY source
        ORDER BY book_count DESC
        """
    )

    discount_sql = """
SELECT book_id, title, publisher_name,
       dangdang_price, douban_price, weread_price,
       dangdang_vs_douban_discount,
       ROUND(douban_price - dangdang_price, 2) AS saved_amount,
       source_count
FROM v_multi_source_comparison
WHERE dangdang_price IS NOT NULL
  AND douban_price BETWEEN 10 AND 500
  AND dangdang_price > 0
  AND dangdang_price < douban_price
ORDER BY dangdang_vs_douban_discount ASC, saved_amount DESC
LIMIT 15
    """.strip()
    top_discounts = _fetch_all(discount_sql)

    rating_gap_sql = """
SELECT book_id, title,
       dangdang_rating, douban_rating, weread_rating,
       min_rating, max_rating, rating_spread, source_count
FROM v_multi_source_comparison
WHERE rating_spread IS NOT NULL
  AND rating_spread > 0
  AND min_rating > 0
ORDER BY rating_spread DESC, source_count DESC, max_rating DESC
LIMIT 15
    """.strip()
    rating_divergences = _fetch_all(rating_gap_sql)

    paper_ebook_sql = """
SELECT book_id, title,
       dangdang_price, weread_price,
       paper_vs_ebook_diff,
       dangdang_rating, weread_rating
FROM v_multi_source_comparison
WHERE dangdang_price IS NOT NULL
  AND weread_price IS NOT NULL
  AND dangdang_price BETWEEN 5 AND 500
  AND weread_price BETWEEN 1 AND 500
ORDER BY ABS(paper_vs_ebook_diff) DESC
LIMIT 15
    """.strip()
    paper_vs_ebook = _fetch_all(paper_ebook_sql)

    risers_sql = """
SELECT book_id, title, price, rating,
       prev_date, prev_rank, snapshot_date, rank_no, rank_change
FROM v_monthly_rank_momentum
WHERE rank_change IS NOT NULL
  AND rank_change > 0
ORDER BY rank_change DESC, snapshot_date DESC, rank_no ASC
LIMIT 12
    """.strip()
    rank_risers = _fetch_all(risers_sql)

    evergreens_sql = """
SELECT DISTINCT book_id, title, price, rating,
       snapshots_on_chart, avg_rank, best_rank
FROM v_monthly_rank_momentum
WHERE snapshots_on_chart >= 3
ORDER BY snapshots_on_chart DESC, avg_rank ASC, best_rank ASC
LIMIT 12
    """.strip()
    rank_evergreens = _fetch_all(evergreens_sql)

    result = {
        "summary": summary,
        "platform_chart": {
            "labels": [SOURCE_LABELS.get(r["source"], r["source"]) for r in platform_stats],
            "avg_prices": [float(r["avg_price"] or 0) for r in platform_stats],
            "avg_ratings": [float(r["avg_rating"] or 0) for r in platform_stats],
            "counts": [r["book_count"] for r in platform_stats],
        },
        "platform_stats": [
            {
                **r,
                "label": SOURCE_LABELS.get(r["source"], r["source"]),
                "price_type": PRICE_TYPE_LABELS.get(r["source"], "参考价"),
            }
            for r in platform_stats
        ],
        "top_discounts": top_discounts,
        "rating_divergences": rating_divergences,
        "paper_vs_ebook": paper_vs_ebook,
        "rank_risers": rank_risers,
        "rank_evergreens": rank_evergreens,
        "sql_snippets": {
            "discount": discount_sql,
            "rating_gap": rating_gap_sql,
            "paper_ebook": paper_ebook_sql,
            "risers": risers_sql,
            "evergreens": evergreens_sql,
        },
    }
    if use_cache:
        cache.set(cache_key, result, 300)
    return result


def get_system_status_data(use_cache=True):
    """数据可靠性与运维监控页数据：完整性指标、数据库对象、采集日志、本地备份清单。"""
    cache_key = "system_status:v1"
    if use_cache:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
    db_info = _fetch_all(
        """
        SELECT
            VERSION() AS mysql_version,
            DATABASE() AS db_name,
            ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS total_size_mb
        FROM information_schema.tables
        WHERE table_schema = DATABASE()
        """
    )[0]

    quality_rows = _fetch_all(
        """
        SELECT
            bs.source,
            COUNT(*) AS total_records,
            ROUND(SUM(CASE WHEN bs.price IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS price_rate,
            ROUND(SUM(CASE WHEN bs.rating IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS rating_rate,
            ROUND(SUM(CASE WHEN b.publish_date IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS date_rate,
            ROUND(SUM(CASE WHEN b.publisher_id IS NOT NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS publisher_rate,
            ROUND(SUM(CASE WHEN bs.source_id <> '' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS source_id_rate
        FROM book_source bs
        JOIN book b ON b.id = bs.book_id
        WHERE b.is_active = 1
        GROUP BY bs.source
        ORDER BY total_records DESC
        """
    )
    for row in quality_rows:
        row["label"] = SOURCE_LABELS.get(row["source"], row["source"])
        row["price_type"] = PRICE_TYPE_LABELS.get(row["source"], "参考价")

    business_tables = (
        "book",
        "book_source",
        "publisher",
        "author",
        "book_author",
        "category",
        "book_category",
        "ranking_snapshot",
        "price_history",
        "crawl_log",
    )
    placeholders = ", ".join(["%s"] * len(business_tables))
    table_stats = _fetch_all(
        f"""
        SELECT
            t.table_name AS table_name,
            t.engine AS engine,
            t.table_rows AS approx_rows,
            ROUND((t.data_length + t.index_length) / 1024, 1) AS size_kb,
            (SELECT COUNT(DISTINCT s.index_name)
             FROM information_schema.statistics s
             WHERE s.table_schema = t.table_schema
               AND s.table_name = t.table_name) AS index_count
        FROM information_schema.tables t
        WHERE t.table_schema = DATABASE()
          AND t.table_name IN ({placeholders})
        ORDER BY t.table_name ASC
        """,
        list(business_tables),
    )

    views = _fetch_all(
        """
        SELECT table_name AS name, is_updatable
        FROM information_schema.views
        WHERE table_schema = DATABASE()
        ORDER BY table_name
        """
    )
    triggers = _fetch_all(
        """
        SELECT trigger_name AS name, event_manipulation AS event,
               event_object_table AS target_table, action_timing AS timing
        FROM information_schema.triggers
        WHERE trigger_schema = DATABASE()
        ORDER BY trigger_name
        """
    )
    procedures = _fetch_all(
        """
        SELECT routine_name AS name, routine_type AS kind, created
        FROM information_schema.routines
        WHERE routine_schema = DATABASE()
        ORDER BY routine_name
        """
    )
    fulltext_indexes = _fetch_all(
        """
        SELECT table_name AS table_name, index_name AS index_name,
               GROUP_CONCAT(column_name ORDER BY seq_in_index SEPARATOR ', ') AS columns
        FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND index_type = 'FULLTEXT'
        GROUP BY table_name, index_name
        """
    )

    crawl_logs = _fetch_all(
        """
        SELECT id, source, status, records_found, records_saved,
               started_at, finished_at,
               TIMESTAMPDIFF(SECOND, started_at, finished_at) AS duration_sec,
               message
        FROM crawl_log
        ORDER BY started_at DESC, id DESC
        LIMIT 20
        """
    )
    for log in crawl_logs:
        log["source_label"] = SOURCE_LABELS.get(log["source"], log["source"])

    backup_dir = Path(settings.BASE_DIR) / "backups"
    backups = []
    if backup_dir.exists():
        for f in sorted(backup_dir.glob("*.sql"), key=lambda p: p.stat().st_mtime, reverse=True):
            st = f.stat()
            backups.append(
                {
                    "name": f.name,
                    "size_kb": round(st.st_size / 1024, 1),
                    "modified_at": datetime.fromtimestamp(st.st_mtime),
                }
            )

    result = {
        "db_info": db_info,
        "quality_rows": quality_rows,
        "table_stats": table_stats,
        "views": views,
        "triggers": triggers,
        "procedures": procedures,
        "fulltext_indexes": fulltext_indexes,
        "crawl_logs": crawl_logs,
        "backups": backups,
    }
    if use_cache:
        cache.set(cache_key, result, 15)
    return result
