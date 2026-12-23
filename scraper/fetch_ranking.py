"""
当当图书畅销榜采集脚本

支持三类榜单：
    1. 近 7 日榜（recent7）—— 总榜 + 各分类分榜，代表"当前"状态
    2. 月榜（month）    —— 各月畅销排行，提供"时间维度"历史数据
    3. 近 24 小时榜（24hours）

用法：
    # 默认：总榜近7日，5 页
    python scraper/fetch_ranking.py

    # 全部 43 个分类 × 5 页（近7日榜）
    python scraper/fetch_ranking.py --all-categories --pages 5

    # 时间维度：2026 年 1-10 月，总榜各 5 页
    python scraper/fetch_ranking.py --months 2026:1-10 --pages 5

    # 一次全要：43 分类近7日 + 10 个月的历史
    python scraper/fetch_ranking.py --all-categories --months 2026:1-10 --pages 5

分类名从榜单页导航自动发现，不硬编码；空页停止发布。
加 --resume 继续当天未完成的同参数任务。

字段说明见 data/README.md。仅采集公开榜单信息，每页间隔默认 0.8 秒。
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
from parsel import Selector

# 榜单类型 -> URL 模板占位符
#   recent7 / 24hours: {code}-recent7-0-0-1-{page}
#   month:            {code}-month-{year}-{month}-1-{page}
URLS = {
    "recent7": "http://bang.dangdang.com/books/bestsellers/{code}-recent7-0-0-1-{page}",
    "24hours": "http://bang.dangdang.com/books/bestsellers/{code}-24hours-0-0-1-{page}",
    "month": "http://bang.dangdang.com/books/bestsellers/{code}-month-{year}-{month}-1-{page}",
}

OVERALL_CODE = "01.00.00.00.00.00"

# 分类名里的斜杠统一去掉，避免在页面/筛选里显示和 URL 参数出问题。
CATEGORY_ALIAS = {
    "动漫/幽默": "动漫幽默",
    "美食/烹饪": "美食烹饪",
    "家居/休闲": "家居休闲",
    "医学/卫生": "医学卫生",
    "考试/教辅": "考试教辅",
    "文学/小说": "文学小说",
    "哲学/宗教": "哲学宗教",
    "经济/管理": "经济管理",
    "少儿/母婴": "少儿母婴",
    "旅游/地图": "旅游地图",
    "时尚/美妆": "时尚美妆",
    "家庭/家居": "家庭家居",
    "农业/林业": "农业林业",
    "工业/技术": "工业技术",
    "计算机/网络": "计算机网络",
    "亲子/家教": "亲子家教",
    "育儿/早教": "育儿早教",
    "孕产/胎教": "孕产胎教",
    "保健/养生": "保健养生",
    "成功/励志": "成功励志",
    "休闲/爱好": "休闲爱好",
    "手工/DIY": "手工DIY",
    "体育/运动": "体育运动",
    "政治/军事": "政治军事",
    "两性关系": "两性关系",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

DEFAULT_OUT = OUTPUT / "books.jsonl"


def clean_name(name):
    """分类名去斜杠、去后缀。"""
    if not name:
        return ""
    name = CATEGORY_ALIAS.get(name, name)
    return name.replace("/", "").strip()


def text_of(node):
    if node is None:
        return ""
    return re.sub(r"\s+", " ", " ".join(node.xpath(".//text()").getall())).strip()


def parse_rating(item):
    width = item.css(".star .level span::attr(style)").get()
    if not width:
        return None
    match = re.search(r"width:\s*([\d.]+)%", width)
    return round(float(match.group(1)) / 10, 1) if match else None


def parse_review_count(item):
    raw = text_of(item.css(".star a"))
    match = re.search(r"([\d,]+)", raw)
    return int(match.group(1).replace(",", "")) if match else 0


def parse_price(item):
    """返回 (现价, 原价)。同一商品有秒杀价+活动价时只取第一段。"""
    current = text_of(item.css(".price .price_n"))
    original = text_of(item.css(".price .price_r"))
    cur_m = re.search(r"[\d.]+", current.replace(",", ""))
    ori_m = re.search(r"[\d.]+", original.replace(",", ""))
    return (
        cur_m.group(0) if cur_m else None,
        ori_m.group(0) if ori_m else None,
    )


def parse_category_from_title(title, kind):
    """从页面 title 解析分类名。

    第1页: “小说畅销榜-近7日畅销书排行榜-…”
    第2页: “第2页_小说畅销榜-近7日畅销书排行榜-…”  ← 多出页码前缀，必须先剥掉
    月榜:  “图书畅销榜-1月畅销书排行榜-…”
    """
    title = (title or "").strip()
    if not title:
        return ""
    # 去掉“第N页_”这类分页前缀
    title = re.sub(r"^第\d+页[_\-]?", "", title).strip()
    head = re.split(r"[-_]", title)[0]
    head = re.sub(r"(类图书|畅销榜|排行榜)$", "", head).strip()
    if head in ("", "总", "总榜", "图书"):
        return "总榜"
    return clean_name(head) or "总榜"


def parse_item(item, rank, category, kind, period):
    title = item.css(".name a::attr(title)").get() or text_of(item.css(".name a"))
    detail_url = item.css(".name a::attr(href)").get() or ""
    cover_url = item.css(".pic img::attr(src)").get() or ""

    pid = ""
    match = re.search(r"product\.dangdang\.com/(\d+)\.html", detail_url)
    if match:
        pid = match.group(1)

    infos = item.css(".publisher_info")
    authors, publish_date, publisher = [], "", ""
    if len(infos) >= 1:
        authors = [text_of(a) for a in infos[0].css("a") if text_of(a)]
    if len(infos) >= 2:
        if infos[1].css("span"):
            publish_date = text_of(infos[1].css("span"))
        links = [text_of(a) for a in infos[1].css("a") if text_of(a)]
        publisher = links[0] if links else ""

    current_price, original_price = parse_price(item)

    return {
        "rank": rank,
        "ranking_category": category,
        "ranking_period": period,   # 时间维度：如 “2026-07” 或 “近7日”
        "ranking_kind": kind,       # recent7 / month / 24hours
        "title": title.strip(),
        "dangdang_id": pid,
        "price": current_price,
        "original_price": original_price,
        "rating": parse_rating(item),
        "review_count": parse_review_count(item),
        "authors": authors,
        "publisher": publisher,
        "publish_date": publish_date,
        "cover_url": cover_url,
        "detail_url": detail_url,
        "categories": [category],
    }


def build_url(kind, code, page, year=None, month=None):
    return URLS[kind].format(code=code, page=page, year=year, month=month)


def fetch(session, url, retries=3):
    for attempt in range(1, retries + 1):
        try:
            r = session.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            r.encoding = "gbk"
            return Selector(r.text)
        except Exception as exc:  # noqa: BLE001
            if attempt == retries:
                print(f"    放弃 {url}: {type(exc).__name__}", file=sys.stderr)
                return None
            time.sleep(1.0 * attempt)
    return None


def discover_categories(session):
    """从总榜页导航解析全部分类名与编码。"""
    sel = fetch(session, build_url("recent7", OVERALL_CODE, 1))
    if sel is None:
        return {}
    mapping = {}
    pattern = re.compile(r"/books/bestsellers/([\d.]+)-(recent7|24hours)-")
    for link in sel.css("a[href*=bestsellers]"):
        href = link.css("::attr(href)").get() or ""
        name = text_of(link)
        if not name:
            continue
        match = pattern.search(href)
        if not match:
            continue
        code = match.group(1)
        if code == OVERALL_CODE:
            continue
        name = clean_name(name)
        if name and name not in ("近24小时", "近7日", "近30日"):
            mapping.setdefault(name, code)
    return mapping


def parse_months(spec):
    result = []
    year = None
    for part in spec.split(",") if spec else []:
        if ":" in part:
            year, part = part.split(":", 1)
            year = int(year)
        a, _, b = part.partition("-")
        if not year or not 1 <= int(a) <= int(b or a) <= 12:
            raise ValueError("月份格式如 2026:1-3,6")
        result.extend((year, m) for m in range(int(a), int(b or a) + 1))
    return list(dict.fromkeys(result))


def crawl(session, args):
    targets = [("month", OVERALL_CODE, "总榜", y, m) for y, m in parse_months(args.months)]
    if args.kind != "month":
        targets.append((args.kind, OVERALL_CODE, "总榜", None, None))
        if args.all_categories or args.categories or args.only:
            cats = discover_categories(session)
            names = [n.strip() for n in args.only.split(",")] if args.only else list(cats)[:args.categories or None]
            if not names or any(n not in cats for n in names):
                raise ValueError("分类发现失败或指定分类不存在")
            targets.extend((args.kind, cats[n], n, None, None) for n in names)

    def page_data(target, page):
        kind, code, category, y, m = target
        period = f"{y}-{m:02d}" if kind == "month" else ("近7日" if kind == "recent7" else "近24小时")
        sel = fetch(session, build_url(kind, code, page, y, m))
        if sel is None:
            raise ValueError("请求失败")
        items = sel.css("ul.bang_list li")
        return [parse_item(item, (page-1)*20+i, category, kind, period)
                for i, item in enumerate(items, 1)], False

    def throttled(target, page):
        batch = page_data(target, page)
        time.sleep(args.delay)
        return batch

    return collect("dangdang", targets, throttled, args.pages, args.out, args.resume)


def arguments(argv=None):
    parser = argparse.ArgumentParser(description="抓取当当畅销榜（支持分类 + 时间维度）")
    parser.add_argument("--pages", type=int, default=5, help="每个榜单抓几页，默认 5（每页 20 条）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="输出 JSONL 路径")
    parser.add_argument("--delay", type=float, default=0.8, help="每页间隔秒数")
    parser.add_argument("--all-categories", action="store_true", help="抓全部分类（当前 43 个）")
    parser.add_argument("--categories", type=int, default=0, metavar="N", help="抓前 N 个分类")
    parser.add_argument("--only", default="", help="只抓指定分类，逗号分隔")
    parser.add_argument("--months", default="", help="月榜，如 2026:1-10")
    parser.add_argument("--kind", default="recent7", choices=list(URLS), help="榜单类型")
    parser.add_argument("--resume", action="store_true", help="断点续爬：跳过已抓过的组合")
    return parser.parse_args(argv)


def main():
    args = arguments()
    with requests.Session() as session:
        rows = crawl(session, args)
    print(f"完成 {len(rows)} 条 -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli(main))
