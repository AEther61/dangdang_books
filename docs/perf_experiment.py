"""
高级数据库性能优化实验（真实 MySQL 8.0 数据，自动读取 .env 配置）。

覆盖 4 组实验并输出 UTF-8 格式的 EXPLAIN ANALYZE 原始计划至 docs/perf_experiment_output.txt：
  1. B-Tree 排序索引（idx_book_rating）：当前真实全量表 + 20 万行放大表
  2. 中文全文索引（FULLTEXT ngram）对比 LIKE '%关键词%'：真实全量表 + 20 万行放大表
  3. 复合索引验证：分平台总榜 Top 10（idx_ranking_src_date_rank）与价格历史（idx_price_book_time）
  4. 高级数据库对象：多源比价视图（v_multi_source_comparison）与窗口函数视图（v_monthly_rank_momentum）
"""

import os
from pathlib import Path

import pymysql
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

OUT_PATH = Path(__file__).resolve().parent / "perf_experiment_output.txt"

CONF = dict(
    host=os.environ.get("DB_HOST", "127.0.0.1"),
    port=int(os.environ.get("DB_PORT", "3306")),
    user=os.environ.get("DB_USER", "root"),
    password=os.environ.get("DB_PASSWORD", ""),
    database=os.environ.get("DB_NAME", "dangdang_books"),
    charset="utf8mb4",
)

Q_RANKING = "SELECT id, title, price, rating FROM {table} ORDER BY rating DESC LIMIT 20"
Q_LIKE = "SELECT id, title, price, rating FROM {table} WHERE title LIKE '%人工智能%' LIMIT 20"
Q_FULLTEXT = (
    "SELECT id, title, price, rating FROM {table} "
    "WHERE MATCH(title, subtitle) AGAINST('人工智能' IN NATURAL LANGUAGE MODE) LIMIT 20"
)


def main():
    lines = []

    def log(text=""):
        print(text)
        lines.append(text)

    def explain(cur, sql, label):
        log("\n" + "=" * 74)
        log(f"## {label}")
        log(f"SQL: {sql.strip()}")
        log("-" * 74)
        cur.execute("EXPLAIN ANALYZE " + sql)
        for row in cur.fetchall():
            log(row[0])

    conn = pymysql.connect(**CONF, autocommit=True)
    cur = conn.cursor()
    idx_rating_dropped = False

    try:
        cur.execute("SELECT VERSION(), COUNT(*) FROM book")
        mysql_ver, real_count = cur.fetchone()
        log(f"MySQL 版本：{mysql_ver} | 当前真实 book 表行数：{real_count}")

        # ---------- 实验 1A：真实全量 book 表，有索引 vs 无索引 ----------
        explain(cur, Q_RANKING.format(table="book"), f"1A 真实全量表（{real_count} 行，idx_book_rating 存在）")

        cur.execute("ALTER TABLE book DROP INDEX idx_book_rating")
        idx_rating_dropped = True
        explain(cur, Q_RANKING.format(table="book"), f"1B 真实全量表（{real_count} 行，删除 idx_book_rating 后）")

        cur.execute("CREATE INDEX idx_book_rating ON book (rating DESC)")
        idx_rating_dropped = False
        explain(cur, Q_RANKING.format(table="book"), f"1C 真实全量表（{real_count} 行，恢复 idx_book_rating 后）")

        # ---------- 实验 2A：真实全量 book 表，LIKE '%人工智能%' vs FULLTEXT ngram ----------
        explain(cur, Q_LIKE.format(table="book"), f"2A 真实全量表（{real_count} 行）前导通配符 LIKE 检索")
        explain(cur, Q_FULLTEXT.format(table="book"), f"2B 真实全量表（{real_count} 行）FULLTEXT (ngram) 全文索引检索")

        # ---------- 构建 20 万行放大表用于实验 1D & 2C ----------
        cur.execute("SET SESSION cte_max_recursion_depth = 5000")
        cur.execute("DROP TABLE IF EXISTS book_scale")
        cur.execute(
            """
            CREATE TABLE book_scale (
                id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                title VARCHAR(200) NOT NULL,
                subtitle VARCHAR(200) NOT NULL DEFAULT '',
                price DECIMAL(10,2) NULL,
                rating DECIMAL(3,1) NULL,
                publisher_id BIGINT NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            """
        )
        repeat_n = max(1, (200000 // max(real_count, 1)) + 1)
        cur.execute(
            f"""
            INSERT INTO book_scale (title, subtitle, price, rating, publisher_id)
            SELECT CONCAT(LEFT(b.title, 185), ' #', seq.n), b.subtitle, b.price, b.rating, b.publisher_id
            FROM book b
            JOIN (
                WITH RECURSIVE s(n) AS (
                    SELECT 0 UNION ALL SELECT n + 1 FROM s WHERE n < {repeat_n - 1}
                )
                SELECT n FROM s
            ) seq
            LIMIT 200000
            """
        )
        cur.execute("ANALYZE TABLE book_scale")
        cur.execute("SELECT COUNT(*) FROM book_scale")
        scale_count = cur.fetchone()[0]
        log(f"\n放大测试表 book_scale 行数：{scale_count}")

        explain(cur, Q_RANKING.format(table="book_scale"), f"1D {scale_count} 行放大表（无索引排序）")
        cur.execute("CREATE INDEX idx_scale_rating ON book_scale (rating DESC)")
        explain(cur, Q_RANKING.format(table="book_scale"), f"1E {scale_count} 行放大表（创建 idx_scale_rating DESC 索引后）")

        explain(cur, Q_LIKE.format(table="book_scale"), f"2C {scale_count} 行放大表 LIKE '%人工智能%'（无法命中 B-Tree）")
        cur.execute("CREATE FULLTEXT INDEX ft_scale_title ON book_scale (title, subtitle) WITH PARSER ngram")
        explain(cur, Q_FULLTEXT.format(table="book_scale"), f"2D {scale_count} 行放大表 FULLTEXT (ngram) 全文索引检索")

        # ---------- 实验 3：榜单复合索引与价格历史索引 ----------
        explain(
            cur,
            """
            SELECT b.title, rs.rank_no
            FROM ranking_snapshot rs
            JOIN book b ON b.id = rs.book_id
            LEFT JOIN category c ON c.id = rs.category_id
            WHERE rs.source = 'dangdang'
              AND rs.snapshot_date = (SELECT MAX(snapshot_date) FROM ranking_snapshot WHERE source = 'dangdang')
              AND (rs.category_id IS NULL OR c.name = '总榜')
            ORDER BY rs.rank_no ASC
            LIMIT 10
            """,
            "3A 分平台最新总榜 Top 10（idx_ranking_src_date_rank）",
        )
        explain(
            cur,
            """
            SELECT price, recorded_at, source
            FROM price_history
            WHERE book_id = (SELECT book_id FROM price_history LIMIT 1)
            ORDER BY recorded_at DESC
            LIMIT 12
            """,
            "3B 单书价格审计历史（idx_price_book_time）",
        )

        # ---------- 实验 4：分析视图与 MySQL 8.0 窗口函数 ----------
        explain(
            cur,
            """
            SELECT book_id, title, dangdang_price, douban_price, dangdang_vs_douban_discount
            FROM v_multi_source_comparison
            WHERE dangdang_price IS NOT NULL AND douban_price BETWEEN 10 AND 500
              AND dangdang_price > 0 AND dangdang_price < douban_price
            ORDER BY dangdang_vs_douban_discount ASC
            LIMIT 15
            """,
            "4A 多源比价视图 v_multi_source_comparison（纸书超值折扣 Top 15）",
        )
        explain(
            cur,
            """
            SELECT book_id, title, prev_rank, rank_no, rank_change
            FROM v_monthly_rank_momentum
            WHERE rank_change IS NOT NULL AND rank_change > 0
            ORDER BY rank_change DESC
            LIMIT 12
            """,
            "4B 窗口函数视图 v_monthly_rank_momentum（LAG() 排名飙升黑马 Top 12）",
        )

    finally:
        if idx_rating_dropped:
            cur.execute("CREATE INDEX idx_book_rating ON book (rating DESC)")
        cur.execute("DROP TABLE IF EXISTS book_scale")
        conn.close()
        log("\n临时表 book_scale 已清理，原库索引状态已完整恢复。")

    OUT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n实验报告已写入（UTF-8）：{OUT_PATH}")


if __name__ == "__main__":
    main()
