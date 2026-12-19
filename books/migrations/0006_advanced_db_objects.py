"""创建高级数据库对象：ngram 全文索引、分析视图、价格审计触发器与同步存储过程。"""

from django.db import migrations


V_MULTI_SOURCE_COMPARISON_SQL = """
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

V_MONTHLY_RANK_MOMENTUM_SQL = """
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

TRG_PRICE_INSERT_SQL = """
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

TRG_PRICE_UPDATE_SQL = """
CREATE TRIGGER trg_book_source_price_update
AFTER UPDATE ON book_source
FOR EACH ROW
BEGIN
    IF NEW.price IS NOT NULL AND (OLD.price IS NULL OR OLD.price <> NEW.price) THEN
        INSERT INTO price_history (book_id, price, recorded_at, source)
        VALUES (NEW.book_id, NEW.price, COALESCE(NEW.updated_at, NOW(6)), NEW.source);
    END IF;
END
"""

SP_SYNC_BOOK_SQL = """
CREATE PROCEDURE sp_sync_book_from_sources(IN p_book_id BIGINT)
BEGIN
    DECLARE v_primary_source VARCHAR(32);
    DECLARE v_best_price DECIMAL(10, 2);
    DECLARE v_best_rating DECIMAL(3, 1);
    DECLARE v_max_reviews INT UNSIGNED;

    SELECT source INTO v_primary_source FROM book WHERE id = p_book_id LIMIT 1;

    SELECT
        COALESCE(
            MAX(CASE WHEN source = v_primary_source THEN price END),
            MIN(price)
        ),
        COALESCE(
            MAX(CASE WHEN source = v_primary_source THEN rating END),
            MAX(rating)
        ),
        COALESCE(MAX(review_count), 0)
    INTO v_best_price, v_best_rating, v_max_reviews
    FROM book_source
    WHERE book_id = p_book_id;

    UPDATE book
    SET price = COALESCE(v_best_price, price),
        rating = COALESCE(v_best_rating, rating),
        review_count = GREATEST(review_count, COALESCE(v_max_reviews, 0))
    WHERE id = p_book_id;
END
"""


def create_mysql_objects(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE()
              AND table_name = 'book'
              AND index_name = 'ft_book_title'
            """
        )
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "CREATE FULLTEXT INDEX ft_book_title ON book (title, subtitle) WITH PARSER ngram"
            )

        cursor.execute(V_MULTI_SOURCE_COMPARISON_SQL)
        cursor.execute(V_MONTHLY_RANK_MOMENTUM_SQL)

        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_insert")
        cursor.execute(TRG_PRICE_INSERT_SQL)

        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_update")
        cursor.execute(TRG_PRICE_UPDATE_SQL)

        cursor.execute("DROP PROCEDURE IF EXISTS sp_sync_book_from_sources")
        cursor.execute(SP_SYNC_BOOK_SQL)


def drop_mysql_objects(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("DROP PROCEDURE IF EXISTS sp_sync_book_from_sources")
        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_update")
        cursor.execute("DROP TRIGGER IF EXISTS trg_book_source_price_insert")
        cursor.execute("DROP VIEW IF EXISTS v_monthly_rank_momentum")
        cursor.execute("DROP VIEW IF EXISTS v_multi_source_comparison")
        cursor.execute(
            """
            SELECT COUNT(*) FROM information_schema.statistics
            WHERE table_schema = DATABASE()
              AND table_name = 'book'
              AND index_name = 'ft_book_title'
            """
        )
        if cursor.fetchone()[0] > 0:
            cursor.execute("ALTER TABLE book DROP INDEX ft_book_title")


class Migration(migrations.Migration):

    dependencies = [
        ("books", "0005_rankingsnapshot_source_and_indexes"),
    ]

    operations = [
        migrations.RunPython(create_mysql_objects, drop_mysql_objects),
    ]
