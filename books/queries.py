"""
仪表盘用的分析查询 —— 支持按来源筛选（全部 / dangdang / douban）。

简单查询放在 views 里用 ORM；这里用原生 SQL 演示聚合、分组和连接，
也方便答辩时直接讲“这个数字来自哪条 SQL”。
"""

from django.db import connection

# 来源筛选：None/'all' 表示全部；'dangdang' / 'douban' / 'weread' 表示单站
VALID_SOURCES = {"all", "dangdang", "douban", "weread"}
SOURCE_LABELS = {
    "all": "全部来源",
    "dangdang": "当当",
    "douban": "豆瓣读书",
    "weread": "微信读书",
}


def _fetch_all(sql, params=None):
    """执行查询并返回字典列表。"""
    with connection.cursor() as cursor:
        cursor.execute(sql, params or [])
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def _source_filter(source, alias="b"):
    """返回 (WHERE片段, 参数列表)。全部来源时返回空。"""
    if source in (None, "", "all"):
        return "", []
    return f"AND {alias}.source = %s", [source]


def get_dashboard_data(source="all"):
    """仪表盘数据。source 指定来源筛选，默认全部来源。"""
    if source not in VALID_SOURCES:
        source = "all"

    book_where, book_params = _source_filter(source)

    stats = _fetch_all(
        f"""
        SELECT
            (SELECT COUNT(*) FROM book b WHERE b.is_active = 1 {book_where}) AS book_count,
            (SELECT COUNT(*) FROM publisher) AS publisher_count,
            (SELECT COUNT(*) FROM author) AS author_count,
            (SELECT ROUND(AVG(price), 2) FROM book b WHERE b.is_active = 1 {book_where}) AS avg_price,
            (SELECT COUNT(DISTINCT snapshot_date) FROM ranking_snapshot) AS snapshot_days,
            (SELECT COUNT(*) FROM book_source bs
               WHERE 1=1 {"AND bs.source = %s" if source != "all" else ""}
            ) AS source_record_count,
            (SELECT COUNT(*) FROM book b WHERE b.is_active = 1
               AND EXISTS (SELECT 1 FROM book_source bs WHERE bs.book_id = b.id
                           GROUP BY bs.book_id HAVING COUNT(*) >= 2)) AS multi_source_books
        """,
        # book_where 出现 2 次 -> 参数也要出现 2 次；再补 source_record_count 的
        book_params + book_params + ([source] if source != "all" else []),
    )[0]

    latest_snapshot_date = _fetch_all(
        "SELECT MAX(snapshot_date) AS latest FROM ranking_snapshot"
    )[0]["latest"]

    top_publishers = _fetch_all(
        f"""
        SELECT p.name AS name, COUNT(*) AS value
        FROM book b
        JOIN publisher p ON p.id = b.publisher_id
        WHERE b.is_active = 1 {book_where}
        GROUP BY p.id, p.name
        ORDER BY value DESC, p.name ASC
        LIMIT 8
        """,
        book_params,
    )

    price_bands = _fetch_all(
        f"""
        SELECT
            CASE
                WHEN price < 40 THEN '40元以下'
                WHEN price < 60 THEN '40-60元'
                WHEN price < 80 THEN '60-80元'
                WHEN price < 100 THEN '80-100元'
                ELSE '100元以上'
            END AS name,
            COUNT(*) AS value,
            MIN(price) AS min_price
        FROM book b
        WHERE is_active = 1 AND b.price IS NOT NULL {book_where}
        GROUP BY
            CASE
                WHEN price < 40 THEN '40元以下'
                WHEN price < 60 THEN '40-60元'
                WHEN price < 80 THEN '60-80元'
                WHEN price < 100 THEN '80-100元'
                ELSE '100元以上'
            END
        ORDER BY min_price ASC
        """,
        book_params,
    )

    top_books = []
    if latest_snapshot_date:
        # 总榜有两种表示：category_id IS NULL（旧样例数据），
        # 或者分类名为“总榜”（爬虫导入数据）。这里都算总榜。
        top_books = _fetch_all(
            f"""
            SELECT b.id, b.title, b.price, b.rating, rs.rank_no
            FROM ranking_snapshot rs
            JOIN book b ON b.id = rs.book_id
            LEFT JOIN category c ON c.id = rs.category_id
            WHERE rs.snapshot_date = %s
              AND (rs.category_id IS NULL OR c.name = '总榜')
              AND b.is_active = 1 {book_where}
            ORDER BY rs.rank_no ASC
            LIMIT 10
            """,
            [latest_snapshot_date] + book_params,
        )

    # 来源分布（饼图用）：按 book 主来源统计
    # 只在“全部来源”时显示全部分布；选了某个来源后，饼图只显示该来源（100%）
    if source == "all":
        source_dist = _fetch_all(
            """
            SELECT b.source AS name, COUNT(*) AS value
            FROM book b
            WHERE b.is_active = 1
            GROUP BY b.source
            ORDER BY value DESC
            """
        )
    else:
        source_dist = _fetch_all(
            """
            SELECT b.source AS name, COUNT(*) AS value
            FROM book b
            WHERE b.is_active = 1 AND b.source = %s
            GROUP BY b.source
            """,
            [source],
        )

    # 多方比价统计：同时有 2 个及以上来源的图书
    multi_source_count = _fetch_all(
        """
        SELECT COUNT(*) AS c FROM (
            SELECT book_id FROM book_source GROUP BY book_id HAVING COUNT(DISTINCT source) >= 2
        ) t
        """
    )[0]["c"] or 0

    return {
        "stats": stats,
        "latest_snapshot_date": latest_snapshot_date,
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
        "multi_source_count": multi_source_count,
        "current_source": source,
    }
