# 多源榜单数据格式

本项目包含**三个来源**的真实采集标准数据集，已随仓库提交：

| 文件 | 来源 | 价格口径 | 原始规模 | 抓取脚本 |
|---|---|---|---|---|
| `data/books.jsonl` | 当当畅销榜 | 纸书折后现价 | 9,608 条 / 44 分类 / 11 时间周期 | `scraper/fetch_ranking.py` |
| `data/books_douban.jsonl` | 豆瓣读书标签榜 | 出版社官方定价 | 8,002 条 / 25 标签 | `scraper/fetch_douban.py` |
| `data/books_weread.jsonl` | 微信读书分类榜 | 电子书价格 | 8,453 条 / 19 大类 | `scraper/fetch_weread.py` |

clone 项目后运行 `python manage.py init_demo --reset` 即可一键建表、导入三份数据集、执行两阶段严格跨站合并（`douban/weread → dangdang` 与 `weread → douban`）并生成各平台评分总榜，最终得到 **22,347 本标准图书、24,145 条 `book_source`、1,573 本多源比价图书（含 225 本三站齐全）**。

## 字段说明

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | string | 书名，必填 |
| `price` | number / null | 该站价格（当当必填，豆瓣/微信读书允许为空） |
| `rank` | number | 在该榜单内的排名 |
| `ranking_category` | string | 榜单分类名，如 `总榜`、`童书`、`小说` |
| `ranking_period` | string | 时间维度：当当月榜为 `2026-01` ~ `2026-10`，当期榜为 `近7日` |
| `ranking_kind` | string | 榜单类型：`month` / `recent7` / `24hours` / `tag`(豆瓣) / `category`(微信读书) |
| `categories` | array | 图书所属分类列表 |
| `source` | string | 来源标识：`dangdang` / `douban` / `weread` |
| `source_id` | string | 站内唯一 ID（当当商品 ID / 豆瓣 subject ID / 微信读书 bookId） |
| `source_url` | string | 来源原页面地址 |
| `original_price` | number / null | 原价（当当提供） |
| `rating` | number / null | 评分，0–10 |
| `review_count` | number | 评论/评分人数 |
| `authors` | array | 作者列表 |
| `publisher` | string | 出版社名称（跨站合并时自动向缺出版社记录回填） |
| `publish_date` | string | 出版日期（导入器支持 `YYYY-MM-DD`、`YYYY-M`、`YYYY.M`、`YYYY年M月` 等弹性解析） |
| `cover_url` | string | 封面图片地址 |
| `detail_url` | string | 详情页地址 |
| `isbn` | string | ISBN（可选） |
| `snapshot_date` | string | 快照日期 `YYYY-MM-DD`，缺省由 `ranking_period` 换算 |

## 时间维度换算规则

| `ranking_period` 示例 | 入库后的 `snapshot_date` |
|---|---|
| `2026-01` ~ `2026-10` | 对应月份最后一天（如 `2026-07-31`） |
| `近7日` / 其他当期榜 | 导入当天 |

## 单独导入与更新命令

```bash
python manage.py import_books data/books.jsonl --source dangdang
python manage.py import_books data/books_douban.jsonl --source douban
python manage.py import_books data/books_weread.jsonl --source weread
python manage.py merge_sources
python manage.py build_ranking --source douban
python manage.py build_ranking --source weread
```
