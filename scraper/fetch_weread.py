"""
微信读书 分类榜单采集脚本

数据源：微信读书「分类」页面背后的 bookListInCategory API（返回 JSON，带 __INITIAL_STATE__ 数据源同款字段）
  https://weread.qq.com/web/bookListInCategory/<categoryId>?maxIndex=<offset>
  - 每次返回 20 条，maxIndex 步长 20
  - 单个分类约可翻到 500 条（超过后返回空）
  - 19 个大类（精品小说 / 历史 / 文学 / 艺术 / ... / 医学健康）

用法：
    python scraper/fetch_weread.py                 # 默认抓前 5 个大类各 10 页
    python scraper/fetch_weread.py --all-categories --pages 25
    python scraper/fetch_weread.py --only 精品小说,文学 --pages 25
    python scraper/fetch_weread.py --resume

输出：data/updates/books_weread.jsonl
"""

import argparse

if __package__:
    from .collection import collect, OUTPUT, run_cli
else:
    from collection import collect, OUTPUT, run_cli
import re
import sys
import time

import requests

BASE = "https://weread.qq.com/web/bookListInCategory/{cid}?maxIndex={idx}"
CATEGORY_PAGE = "https://weread.qq.com/web/category/100000"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://weread.qq.com/web/category/100000",
}

# 19 个大类（CategoryId -> 中文名）
CATEGORIES = {
    "100000": "精品小说",
    "200000": "历史",
    "300000": "文学",
    "400000": "艺术",
    "500000": "人物传记",
    "600000": "哲学宗教",
    "700000": "计算机",
    "800000": "心理",
    "900000": "社会文化",
    "1000000": "个人成长",
    "1100000": "经济理财",
    "1200000": "政治军事",
    "1300000": "童书",
    "1400000": "教育学习",
    "1500000": "科学技术",
    "1600000": "生活百科",
    "1700000": "期刊杂志",
    "1800000": "原版书",
    "2100000": "医学健康",
}

NAME_TO_ID = {v: k for k, v in CATEGORIES.items()}

DEFAULT_OUT = OUTPUT / "books_weread.jsonl"


def fetch_json(session, cid, idx, retries=3):
    url = BASE.format(cid=cid, idx=idx)
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, headers=HEADERS, timeout=25)
            if r.status_code != 200:
                print(f"  [{cid}] idx={idx} status={r.status_code}", file=sys.stderr)
            r.raise_for_status()
            return r.json()
        except Exception as exc:  # noqa: BLE001
            if attempt == retries:
                print(f"  放弃 {url}: {type(exc).__name__}", file=sys.stderr)
                return None
            time.sleep(1.5 * attempt)
    return None


def parse_book(bookitem, category, rank):
    """把微信读书的 bookInfo 转成统一 JSONL 记录。"""
    bi = bookitem.get("bookInfo") or {}
    bid = str(bi.get("bookId") or "")

    # newRating 是按千分制换算：861 -> 8.6；newRatingCount 评分人数
    rating = None
    nr = bi.get("newRating")
    if isinstance(nr, (int, float)) and nr:
        rating = round(nr / 100, 1)

    # 价格：centPrice 是"分"（6840 -> 68.40）；realPrice 同单位
    price = None
    for key in ("centPrice", "realPrice"):
        v = bi.get(key)
        if isinstance(v, (int, float)) and v >= 0:
            price = f"{v / 100:.2f}"
            break

    # 出版时间 "2018-06-08 00:00:00" -> "2018-06-08"
    pub = str(bi.get("publishTime") or "").split(" ")[0].strip() or None

    # 作者：微信读书的 author 是整串（可能有 "译" 等），这里原样
    author = str(bi.get("author") or "").strip()
    authors = [a.strip() for a in re.split(r"[,，、;；/]", author) if a.strip()]

    cats = []
    for c in (bi.get("categories") or []):
        t = str(c.get("title") or "").strip()
        if t:
            cats.append(t)
    if not cats and bi.get("category"):
        cats = [str(bi["category"]).strip()]

    # 正确的详情页 URL：deepLink（book-detail?type=1&v=<hash>），
    # 回退 readerLink（web/reader/<hash>）。不能用 bookId 拼 URL（会 404）。
    detail_url = str(bi.get("deepLink") or bi.get("readerLink") or "").strip()

    return {
        "source": "weread",
        "rank": rank,
        "ranking_category": category,
        "ranking_period": "微信读书分类",
        "ranking_kind": "category",
        "title": (bi.get("title") or "").strip(),
        "dangdang_id": "",
        "weread_id": bid,
        "source_id": bid,
        "source_url": detail_url,
        "price": price,
        "original_price": None,
        "rating": rating,
        "review_count": int(bi.get("newRatingCount") or 0),
        "authors": authors,
        "publisher": "",
        "publish_date": pub or "",
        "cover_url": str(bi.get("cover") or "").strip(),
        "detail_url": detail_url,
        "categories": cats or [category],
        "reading_count": bookitem.get("readingCount") or 0,
        "word_count": bi.get("wordCount"),
    }


def crawl(session, args):
    if args.only:
        targets = [NAME_TO_ID.get(t.strip(), t.strip()) for t in args.only.split(",")]
        if any(t not in CATEGORIES for t in targets):
            raise ValueError("未知分类")
    else:
        targets = list(CATEGORIES)[:None if args.all_categories else (args.categories or 5)]

    def page_data(cid, page):
        start = (page - 1) * 20
        data = fetch_json(session, cid, start)
        if not data or data.get("hasMore") not in (0, 1):
            raise ValueError("接口异常或缺少分页标志")
        return [parse_book(item, CATEGORIES[cid], start+i) for i, item in
                enumerate(data["books"], 1)], not data["hasMore"]

    def throttled(target, page):
        batch = page_data(target, page)
        time.sleep(args.delay)
        return batch

    return collect("weread", targets, throttled, args.pages, args.out, args.resume)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description="抓取微信读书分类图书列表")
    parser.add_argument("--pages", type=int, default=10, help="每个分类翻几页（每页 20 条）")
    parser.add_argument("--categories", type=int, default=0, help="抓前 N 个大类（默认前 5 个）")
    parser.add_argument("--only", default="", help="只抓指定分类名，逗号分隔还是 id 都可")
    parser.add_argument("--all-categories", action="store_true", help="全部 19 个大类")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--delay", type=float, default=0.8, help="每页间隔秒数")
    parser.add_argument("--resume", action="store_true")
    return parser.parse_args(argv)


def main():
    args = arguments()
    with requests.Session() as session:
        rows = crawl(session, args)
    print(f"完成 {len(rows)} 条 -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli(main))
