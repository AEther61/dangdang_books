"""
豆瓣读书图书采集脚本

数据源：豆瓣读书「按标签」图书列表页（https://book.douban.com/tag/<标签>）
可以按标签名抓取最多 50 页 × 20 条 = 1000 条/标签，覆盖 145 个标签。

用法：
    python scraper/fetch_douban.py                    # 默认抓核心 10 个标签，每个 5 页
    python scraper/fetch_douban.py --tags 15 --pages 20
    python scraper/fetch_douban.py --only 小说,文学 --pages 5
    python scraper/fetch_douban.py --all-tags --pages 50
    python scraper/fetch_douban.py --resume           # 断点续爬：跳过已抓的标签

输出：data/books_douban.jsonl（格式与当当数据一致，多一个 source 字段）
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests
from parsel import Selector

BASE = "https://book.douban.com/tag/{tag}?start={start}&type=T"
TAG_LIST_URL = "https://book.douban.com/tag/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 默认的 10 个核心标签（覆盖主流图书分类）
DEFAULT_TAGS = [
    "小说", "文学", "历史", " psychology", "哲学", "经济",
    "计算机", "科普", "传记", "艺术",
]

# 标签名统一（英文/中文混写纠正）
TAG_ALIAS = {"psychology": "心理学"}

DATE = re.compile(r"^\d{4}(-\d{1,2}){0,2}$")
# 豆瓣偶尔用“1993.11”这种年份.月份写法当日期
DATE_YEAR_DOT = re.compile(r"^(19|20)\d{2}\.\d{1,2}$")
PRICE = re.compile(r"^([\d.]+)\s*元?$")

DEFAULT_OUT = Path(__file__).resolve().parent.parent / "data" / "books_douban.jsonl"


def text_of(node):
    if node is None:
        return ""
    return re.sub(r"\s+", " ", " ".join(node.xpath(".//text()").getall())).strip()


def parse_pub(pub):
    """解析豆瓣的 .pub 字符串。

    "陆庆屹 / 新星出版社 / 2026-8 / 59.00元"
    "[德] 米切尔·恩德 / 郭瑶 / 北京联合出版公司 / 2026-10-20 / 68.00元"
    "金庸 / 海口-南海出版社 / 1993.11"        ← 年份.月份写法，不是价格
    返回：author, translator, publisher, publish_date, price
    """
    parts = [p.strip() for p in (pub or "").split("/") if p.strip()]
    publish_date = ""
    price = None
    rest = []

    for p in parts:
        if (DATE.match(p) or DATE_YEAR_DOT.match(p)) and not publish_date:
            publish_date = p.replace(".", "-") if DATE_YEAR_DOT.match(p) else p
        elif PRICE.match(p) and (("元" in p) or ("." in p) or len(p) <= 4):
            m = PRICE.match(p)
            if m:
                price = m.group(1)
        else:
            rest.append(p)

    # rest 里最后一个是出版社；作者/译者在前
    publisher = rest[-1] if rest else ""
    authors = rest[:-1] if len(rest) > 1 else rest

    return {
        "authors": authors,
        "publisher": publisher,
        "publish_date": publish_date,
        "price": price,
    }


def parse_rating(item):
    raw = (item.css(".rating_nums::text").get() or "").strip()
    try:
        return float(raw) if raw else None
    except ValueError:
        return None


def parse_review_count(item):
    raw = text_of(item.css(".pl"))
    m = re.search(r"([\d,]+)", raw)
    return int(m.group(1).replace(",", "")) if m else 0


def parse_item(item, tag, rank):
    title = (item.css("h2 a::attr(title)").get() or "").strip()
    url = (item.css("h2 a::attr(href)").get() or "").strip()
    cover = (item.css(".pic img::attr(src)").get() or "").strip()
    pub = (item.css(".pub::text").get() or "").strip()
    desc = " ".join(x.strip() for x in item.css(".info p::text").getall()).strip()
    desc = re.sub(r"\s+", " ", desc)

    info = parse_pub(pub)

    m = re.search(r"/subject/(\d+)", url)
    source_id = m.group(1) if m else ""

    return {
        "source": "douban",
        "rank": rank,
        "ranking_category": tag,
        "ranking_period": "豆瓣标签",
        "ranking_kind": "tag",
        "title": title,
        "dangdang_id": "",
        "douban_id": source_id,
        "source_id": source_id,
        "source_url": url,
        "price": info["price"],
        "original_price": None,
        "rating": parse_rating(item),
        "review_count": parse_review_count(item),
        "authors": info["authors"],
        "publisher": info["publisher"],
        "publish_date": info["publish_date"],
        "cover_url": cover,
        "detail_url": url,
        "categories": [tag],
    }


def fetch(session, url, retries=3):
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 403:
                print(f"  403 被限流，等待重试...", file=sys.stderr)
                time.sleep(5 * attempt)
                continue
            r.raise_for_status()
            r.encoding = "utf-8"
            return Selector(r.text)
        except Exception as exc:
            if attempt == retries:
                print(f"  放弃 {url}: {type(exc).__name__}", file=sys.stderr)
                return None
            time.sleep(1.5 * attempt)
    return None


def crawl_tag(session, tag, pages, delay):
    """抓一个标签的多页。"""
    records = []
    empty_streak = 0
    for page in range(1, pages + 1):
        start = (page - 1) * 20
        sel = fetch(session, BASE.format(tag=tag, start=start))
        if sel is None:
            break
        items = sel.css("li.subject-item")
        if not items:
            empty_streak += 1
            if empty_streak >= 1:
                print(f"  [{tag}] 第 {page} 页无数据，停止（标签可能已到上限）")
                break
            continue
        for item in items:
            rec = parse_item(item, tag, len(records) + 1)
            if rec["title"]:
                records.append(rec)
        if page % 10 == 0:
            print(f"  [{tag}] 已到第 {page} 页，累计 {len(records)} 条")
        time.sleep(delay)
    return records


def discover_tags(session):
    """从 /tag/ 页面解析全部标签名。"""
    sel = fetch(session, TAG_LIST_URL)
    if sel is None:
        return []
    names = []
    for a in sel.css("a[href*='/tag/']"):
        name = (a.css("::text").get() or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def main():
    parser = argparse.ArgumentParser(description="抓取豆瓣读书标签图书列表")
    parser.add_argument("--pages", type=int, default=5, help="每个标签抓几页（每页 20 条）")
    parser.add_argument("--tags", type=int, default=0, help="抓前 N 个标签（默认核心 10 个）")
    parser.add_argument("--only", default="", help="只抓指定标签，逗号分隔，如 小说,文学")
    parser.add_argument("--all-tags", action="store_true", help="抓全部分类标签")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--delay", type=float, default=1.0, help="每页间隔秒数")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    session = requests.Session()

    # 选择标签
    if args.only:
        tags = [t.strip() for t in args.only.split(",") if t.strip()]
    elif args.all_tags:
        tags = discover_tags(session)
        print(f"发现 {len(tags)} 个标签")
    else:
        tags = [TAG_ALIAS.get(t, t) for t in DEFAULT_TAGS]
        if args.tags:
            tags = tags[: args.tags]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    done_tags = set()
    if args.resume and out_path.exists():
        with out_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        obj = json.loads(line)
                        existing.append(obj)
                        done_tags.add(obj.get("ranking_category", ""))
                    except json.JSONDecodeError:
                        pass
        print(f"断点续爬：已完成 {len(done_tags)} 个标签，跳过")

    all_records = list(existing)
    for i, tag in enumerate(tags, 1):
        if tag in done_tags:
            continue
        print(f"[{i}/{len(tags)}] 抓取标签：{tag}")
        recs = crawl_tag(session, tag, args.pages, args.delay)
        print(f"  -> {len(recs)} 条")
        all_records.extend(recs)

    # 去重：按豆瓣 id（同一本书出现在多个标签只留一条）
    seen = set()
    unique = []
    for rec in all_records:
        key = rec.get("source_id") or rec.get("title")
        if key in seen:
            continue
        seen.add(key)
        unique.append(rec)

    with out_path.open("w", encoding="utf-8") as f:
        for rec in unique:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n完成：{len(unique)} 条（去重后） -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
