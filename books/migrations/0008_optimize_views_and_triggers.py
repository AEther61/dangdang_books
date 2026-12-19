"""性能优化迁移：回填 source_count、函数索引、触发器自动维护计数、优化比价与窗口函数视图。"""

from django.db import migrations


V_MULTI_SOURCE_COMPARISON_OPT_SQL = """
CREATE OR REPLACE VIEW v_multi_source_comparison AS
SELECT
    b.id AS book_id,
    b.title,
    b.source AS primary_source,
    p.name AS publisher_name,
    COUNT(DISTINCT bs.source) AS source_count,
    MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) AS dangdang_price,
    MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) AS douban_price,
    MAX(CASE WHEN bs.source = 'weread' THEN bs.price END) AS weread_price,
    MAX(CASE WHEN bs.source = 'dangdang' THEN bs.rating END) AS dangdang_rating,
    MAX(CASE WHEN bs.source = 'douban' THEN bs.rating END) AS douban_rating,
    MAX(CASE WHEN bs.source = 'weread' THEN bs.rating END) AS weread_rating,
    MIN(bs.price) AS min_price,
    MAX(bs.price) AS max_price,
    (MAX(bs.price) - MIN(bs.price)) AS price_spread,
    CASE
        WHEN MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) > 0
        THEN ROUND(
            MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END)
            / MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) * 10,
            1
        )
        ELSE NULL
    END AS dangdang_vs_douban_discount,
    CASE
        WHEN MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'weread' THEN bs.price END) IS NOT NULL
        THEN (
            MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END)
            - MAX(CASE WHEN bs.source = 'weread' THEN bs.price END)
        )
        ELSE NULL
    END AS paper_vs_ebook_diff,
    MIN(bs.rating) AS min_rating,
    MAX(bs.rating) AS max_rating,
    (MAX(bs.rating) - MIN(bs.rating)) AS rating_spread
FROM book b
JOIN book_source bs ON bs.book_id = b.id
LEFT JOIN publisher p ON p.id = b.publisher_id
WHERE b.is_active = 1
  AND b.source_count >= 2
GROUP BY b.id, b.title, b.source, p.name
HAVING COUNT(DISTINCT bs.source) >= 2
"""

V_MONTHLY_RANK_MOMENTUM_OPT_SQL = """
CREATE OR REPLACE VIEW v_monthly_rank_momentum AS
WITH overall_ranks AS (
    SELECT
        rs.book_id,
        b.title,
        b.price,
        b.rating,
        rs.snapshot_date,
        rs.rank_no,
        LAG(rs.rank_no) OVER (PARTITION BY rs.book_id ORDER BY rs.snapshot_date) AS prev_rank,
        LAG(rs.snapshot_date) OVER (PARTITION BY rs.book_id ORDER BY rs.snapshot_date) AS prev_date,
        COUNT(*) OVER (PARTITION BY rs.book_id) AS snapshots_on_chart,
        ROUND(AVG(rs.rank_no) OVER (PARTITION BY rs.book_id), 1) AS avg_rank,
        MIN(rs.rank_no) OVER (PARTITION BY rs.book_id) AS best_rank
    FROM ranking_snapshot rs
    JOIN book b ON b.id = rs.book_id
    WHERE rs.source = 'dangdang'
      AND b.is_active = 1
      AND (
          rs.category_id IS NULL
          OR rs.category_id = (SELECT id FROM category WHERE name = '总榜' LIMIT 1)
      )
)
SELECT
    book_id,
    title,
    price,
    rating,
    snapshot_date,
    rank_no,
    prev_rank,
    prev_date,
    CASE
        WHEN prev_rank IS NOT NULL THEN CAST(prev_rank AS SIGNED) - CAST(rank_no AS SIGNED)
        ELSE NULL
    END AS rank_change,
    snapshots_on_chart,
    avg_rank,
    best_rank
FROM overall_ranks
"""

TRG_PRICE_INSERT_OPT_SQL = """
CREATE TRIGGER trg_book_source_price_insert
AFTER INSERT ON book_source
FOR EACH ROW
BEGIN
    UPDATE book SET source_count = source_count + 1 WHERE id = NEW.book_id;
    IF NEW.price IS NOT NULL THEN
        INSERT INTO price_history (book_id, price, recorded_at, source)
        VALUES (NEW.book_id, NEW.price, COALESCE(NEW.updated_at, NOW(6)), NEW.source);
    END IF;
END
"""

TRG_AFTER_DELETE_SQL = """
CREATE TRIGGER trg_book_source_after_delete
AFTER DELETE ON book_source
FOR EACH ROW
BEGIN
    UPDATE book SET source_count = GREATEST(source_count - 1, 0) WHERE id = OLD.book_id;
END
"""

TRG_PRICE_INSERT_OLD_SQL = """
CREATE TRIGGER trg_book_source_price_insert
AFTER INSERT ON book_source
FOR EACH ROW
BEGIN
    IF NEW.price IS NOT NULL THEN
        INSERT INTO price_history (book_id, price, recorded_at, source)
        VALUES (NEW.book_id, NEW.price, COALESCE(NEW.updated_at, NOW(6)), NEW.source);
    END IF;
END
"""

V_MULTI_SOURCE_COMPARISON_OLD_SQL = """
CREATE OR REPLACE VIEW v_multi_source_comparison AS
SELECT
    b.id AS book_id,
    b.title,
    b.source AS primary_source,
    p.name AS publisher_name,
    COUNT(DISTINCT bs.source) AS source_count,
    MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) AS dangdang_price,
    MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) AS douban_price,
    MAX(CASE WHEN bs.source = 'weread' THEN bs.price END) AS weread_price,
    MAX(CASE WHEN bs.source = 'dangdang' THEN bs.rating END) AS dangdang_rating,
    MAX(CASE WHEN bs.source = 'douban' THEN bs.rating END) AS douban_rating,
    MAX(CASE WHEN bs.source = 'weread' THEN bs.rating END) AS weread_rating,
    MIN(bs.price) AS min_price,
    MAX(bs.price) AS max_price,
    (MAX(bs.price) - MIN(bs.price)) AS price_spread,
    CASE
        WHEN MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) > 0
        THEN ROUND(
            MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END)
            / MAX(CASE WHEN bs.source = 'douban' THEN bs.price END) * 10,
            1
        )
        ELSE NULL
    END AS dangdang_vs_douban_discount,
    CASE
        WHEN MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END) IS NOT NULL
         AND MAX(CASE WHEN bs.source = 'weread' THEN bs.price END) IS NOT NULL
        THEN (
            MAX(CASE WHEN bs.source = 'dangdang' THEN bs.price END)
            - MAX(CASE WHEN bs.source = 'weread' THEN bs.price END)
        )
        ELSE NULL
    END AS paper_vs_ebook_diff,
    MIN(bs.rating) AS min_rating,
    MAX(bs.rating) AS max_rating,
    (MAX(bs.rating) - MIN(bs.rating)) AS rating_spread
FROM book b
JOIN book_source bs ON bs.book_id = b.id
LEFT JOIN publisher p ON p.id = b.publisher_id
WHERE b.is_active = 1
GROUP BY b.id, b.title, b.source, p.name
HAVING COUNT(DISTINCT bs.source) >= 2
"""

V_MONTHLY_RANK_MOMENTUM_OLD_SQL = """
CREATE OR REPLACE VIEW v_monthly_rank_momentum AS
WITH overall_ranks AS (
    SELECT
        rs.book_id,
        b.title,
        b.price,
        b.rating,
        rs.snapshot_date,
        rs.rank_no,
        LAG(rs.rank_no) OVER (PARTITION BY rs.book_id ORDER BY rs.snapshot_date) AS prev_rank,
        LAG(rs.snapshot_date) OVER (PARTITION BY rs.book_id ORDER BY rs.snapshot_date) AS prev_date,
        COUNT(*) OVER (PARTITION BY rs.book_id) AS snapshots_on_chart,
        ROUND(AVG(rs.rank_no) OVER (PARTITION BY rs.book_id), 1) AS avg_rank,
        MIN(rs.rank_no) OVER (PARTITION BY rs.book_id) AS best_rank
    FROM ranking_snapshot rs
    JOIN book b ON b.id = rs.book_id
    LEFT JOIN category c ON c.id = rs.category_id
    WHERE rs.source = 'dangdang'
      AND b.is_active = 1
      AND (rs.category_id IS NULL OR c.name = '总榜')
)
SELECT
    book_id,
    title,
    price,
    rating,
    snapshot_date,
    rank_no,
    prev_rank,
    prev_date,
    CASE
        WHEN prev_rank IS NOT NULL THEN CAST(prev_rank AS SIGNED) - CAST(rank_no AS SIGNED)
        ELSE NULL
    END AS rank_change,
    snapshots_on_chart,
    avg_rank,
    best_rank
FROM overall_ranks
"""


def apply_optimizations(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    with schema_editor.connection.cursor() as cursor:
        # 1. 回填 book.source_count 冗余计数
        cursor.execute(
            """
            UPDATE book b
            SET b.source_count = (
                SELECT COUNT(*) FROM book_source bs WHERE bs.book_id = b.id
            )
            """
        )

        # 2. 创建函数索引支持价格升序 NULL 置底
        cursor.execute(
            """
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE()
              AND table_name = 'book'
              AND index_name = 'idx_book_active_price_asc'
            """
        )
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "CREATE INDEX idx_book_active_price_asc ON book (is_active, (price IS NULL), price)"
            )

        # 3. 升级 AFTER INSERT 触发器并新增 AFTER DELETE 触发器以自动维护 book.source_count
        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_insert")
        cursor.execute(TRG_PRICE_INSERT_OPT_SQL)

        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_after_delete")
        cursor.execute(TRG_AFTER_DELETE_SQL)

        # 4. 优化分析视图（利用 b.source_count >= 2 与 idx_ranking_src_cat_date）
        cursor.execute(V_MULTI_SOURCE_COMPARISON_OPT_SQL)
        cursor.execute(V_MONTHLY_RANK_MOMENTUM_OPT_SQL)


def revert_optimizations(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_after_delete")
        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_insert")
        cursor.execute(TRG_PRICE_INSERT_OLD_SQL)

        cursor.execute(V_MULTI_SOURCE_COMPARISON_OLD_SQL)
        cursor.execute(V_MONTHLY_RANK_MOMENTUM_OLD_SQL)

        cursor.execute(
            """
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE()
              AND table_name = 'book'
              AND index_name = 'idx_book_active_price_asc'
            """
        )
        if cursor.fetchone()[0] > 0:
            cursor.execute("ALTER TABLE book DROP INDEX idx_book_active_price_asc")


class Migration(migrations.Migration):

    dependencies = [
        ("books", "0007_performance_indexes_and_source_count"),
    ]

    operations = [
        migrations.RunPython(apply_optimizations, revert_optimizations),
    ]
