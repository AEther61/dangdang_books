# 多源图书信息管理与比价分析

《高级数据库开发》课程小组项目。使用 **Django + MySQL** 完成图书数据的采集、存储、展示和**多源比价分析**。

**数据来源：三站真实爬取。** 仓库自带当当 + 豆瓣 + 微信读书三个来源：

| 来源 | 价格口径 | 数据量 | 说明 |
|---|---|---|---|
| 当当 | 纸书折后现价 | 9,608 条（44 个分类 × 11 个时间周期） | `data/books.jsonl` |
| 豆瓣读书 | 出版社官方定价 / 口碑 | 8,002 条标签榜数据（25 个标签） | `data/books_douban.jsonl` |
| 微信读书 | 电子书价格 | 8,453 条分类榜数据（19 个大类） | `data/books_weread.jsonl` |

三站数据采用**两阶段严格校验合并**（`douban/weread → dangdang`，再 `weread → douban`，作者冲突自动拦截），形成 **1,573 本多源比价图书**（其中 **225 本三站齐全**、**1,348 本两站覆盖**）。

核心能力：**多来源联动筛选（按 `book_source`）** + **跨站同书合并与口径区分比价** + **MySQL 8.0 高级对象（ngram 全文索引 / 分析视图 / 窗口函数 / 价格审计触发器 / 存储过程）** + **数据完整率与容灾备份监控** + **静态资源全本地化（100% 离线可演示）**。

## 1. 技术栈

| 组件 | 版本/说明 |
|---|---|
| Python | 3.10+（本机为 3.13） |
| Django | 6.0.4 |
| MySQL | 8.0+，库名 `dangdang_books` |
| 驱动 | PyMySQL |
| 页面 | Django Templates + Bootstrap 5.3.3（已本地化至 `static/vendor/`） |
| 图表 | ECharts 5.5.1（已本地化至 `static/vendor/`，离线可用） |
| 数据访问 | 常规筛选用 Django ORM；统计分析、视图、窗口函数与元数据监控用原生参数化 SQL |
| 高级数据库对象 | `FULLTEXT (ngram)`、`v_multi_source_comparison`、`v_monthly_rank_momentum`、价格审计触发器、`sp_sync_book_from_sources` |

## 2. 目录结构

```text
dangdang_books/
├── manage.py
├── requirements.txt
├── .env.example              # 环境变量模板
├── config/                   # Django 项目配置
│   ├── settings.py
│   ├── urls.py
│   └── __init__.py           # 注册 PyMySQL
├── books/                    # 核心应用
│   ├── models.py             # 10 张业务表（含 BookSource 与分平台 RankingSnapshot）
│   ├── views.py              # 5 个核心页面（仪表盘/列表/详情/比价异动分析/数据运维监控）
│   ├── urls.py
│   ├── queries.py            # 原生 SQL 分析层（视图/窗口函数/information_schema 巡检）
│   ├── tests.py              # 14 项自动化测试（模型/导入/合并/触发器/视图/全页面）
│   ├── admin.py
│   ├── migrations/           # 0001~0008（含 0006 高级对象、0007~0008 性能索引与触发器维护计数）
│   └── management/commands/
│       ├── init_demo.py      # 一键建表 + 导入三源数据 + 两阶段合并 + 生成分站总榜
│       ├── merge_sources.py  # 两阶段跨站合并（作者冲突拦截 + 元数据/榜单迁移）
│       ├── build_ranking.py  # 按 book_source 生成豆瓣/微信读书独立评分总榜
│       ├── import_books.py   # 幂等导入 JSONL（弹性日期解析 + 空价保护）
│       ├── backup_db.py      # 一键事务一致性备份（mysqldump）与 DDL 导出
│       └── seed_data.py      # 生成 120 条模拟数据（离线备用）
├── scraper/
│   ├── fetch_ranking.py      # 当当榜单采集脚本
│   ├── fetch_douban.py       # 豆瓣读书标签采集脚本
│   └── fetch_weread.py       # 微信读书分类榜采集脚本
├── templates/                # 5 个核心页面模板
├── static/
│   ├── css/style.css
│   ├── js/app.js             # 主题切换、图表自适应、快捷键、SQL 高亮与复制
│   └── vendor/               # 本地化 Bootstrap 5.3.3 & ECharts 5.5.1
├── data/                     # 三源标准数据集（books / books_douban / books_weread.jsonl）
├── backups/                  # 本地数据库备份目录（.sql 已 gitignore）
├── docs/                     # E-R 图、schema.sql、性能优化实验脚本与 UTF-8 报告
└── scripts/init_db.sql
```

## 3. 快速启动

### 3.1 创建 MySQL 数据库

```bash
mysql -u root -p < scripts/init_db.sql
```

如果 `mysql` 不在 PATH 中，用完整路径，例如：

```bash
"D:\Develop\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < scripts/init_db.sql
```

也可以手动在 MySQL 客户端执行：

```sql
CREATE DATABASE IF NOT EXISTS dangdang_books
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;
```

### 3.2 安装依赖

建议使用虚拟环境（可选）：

```bash
cd <项目目录>/dangdang_books
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3.3 配置 `.env`

从模板复制一份，再改成你本机 MySQL 的密码和端口：

```bash
copy .env.example .env
```

```ini
DB_NAME=dangdang_books
DB_USER=root
DB_PASSWORD=你的密码
DB_HOST=127.0.0.1
DB_PORT=3306
```

`.env` 已加入 `.gitignore`，不要提交到 GitHub。需要重置时参考 `.env.example`。

> 如果本机 MySQL 8.0 不在默认 3306（比如另装了实例），把 `DB_PORT` 改成实际端口即可。

### 3.4 一键初始化数据（推荐）

建表（含视图/触发器/存储过程/全文索引）+ 导入当当/豆瓣/微信读书三源数据 + 两阶段严格合并 + 分站总榜生成，**一条命令搞定**：

```bash
python manage.py init_demo --reset
```

初始化完成后库里有：

| 内容 | 数量 |
|---|---|
| 标准图书（`book`） | **22,347**（主来源：当当 7,860 + 豆瓣 7,448 + 微信读书 7,039） |
| 平台来源记录（`book_source`） | **24,145**（当当 7,860 + 豆瓣 7,832 + 微信读书 8,453，`source_id` 完整率 100%） |
| 多源比价图书（`v_multi_source_comparison`） | **1,573**（2 站 1,348 本 + 3 站齐全 225 本；拦截作者冲突 591 起） |
| 榜单快照（`ranking_snapshot`） | 分平台隔离（当当 11 周期月榜/当期榜 + 豆瓣/微信读书各 1,000 条评分总榜） |
| 价格审计历史（`price_history`） | **23,008**（由 MySQL 触发器自动写入） |
| 采集/导入日志（`crawl_log`） | 3 条（全量成功） |

> 常用运维与测试命令：
> - 运行自动化测试：`python manage.py test books -v 2`（23 项测试全部通过）
> - 一键全库备份校验：`python manage.py backup_db --verify`
> - 导出最新 DDL：`python manage.py backup_db --schema-only --out docs/schema.sql`
> - 重跑性能对比实验：`python docs/perf_experiment.py`

### 3.5 启动

```bash
python manage.py runserver
```

打开：

- 仪表盘：<http://127.0.0.1:8000/>
- 图书列表：<http://127.0.0.1:8000/books/>（支持 `?multi=2` / `?multi=3` 与 `ngram` 全文索引）
- 比价与异动分析：<http://127.0.0.1:8000/analytics/>（MySQL 视图 + 窗口函数 + SQL 折叠面板）
- 数据监控与运维：<http://127.0.0.1:8000/system/>（数据完整率、高级数据库对象、采集日志、本地备份）
- 图书详情：从任意列表或榜单点进单本图书
- 后台管理：<http://127.0.0.1:8000/admin/>（可选，先执行 `python manage.py createsuperuser`）

### 3.6 在 PyCharm 中运行

本项目可以直接使用**本机 Python 解释器**（3.12），不需要单独建虚拟环境。

1. 先确认依赖已装到本机 Python：

   ```bash
   python -m pip install -r requirements.txt
   ```

2. `File → Settings → Project: 高级数据库 → Python Interpreter`，选择 `Add Interpreter → Add Local Interpreter → System Interpreter`
3. 解释器路径选本机 Python，例如 `C:\Users\<用户名>\AppData\Local\Programs\Python\Python312\python.exe`
4. 打开右上角的运行配置下拉框，选 **`dangdang_books`**（已预置的 Django Server 配置）直接运行

`dangdang_books` 这个运行配置已经设置好：

- Script：`dangdang_books/manage.py`，参数 `runserver`
- Working directory：`dangdang_books/`
- 数据库连接自动从 `.env` 读取，不需要在 PyCharm 里另配环境变量

> 如果习惯用虚拟环境，`python -m venv .venv` 后把解释器指向 `.venv\Scripts\python.exe` 也可以，两者效果一致。

注意：`templates/` 下的是 **Django 模板**，双击只能查看/编辑源码，不能像普通 HTML 一样直接预览。要看页面效果，必须启动 Django 后访问 <http://127.0.0.1:8000/>。

### 3.7 在 PyCharm 的 Database 面板中查看数据（可选）

答辩时需要现场查表，可以加一个数据源：

| 项 | 值 |
|---|---|
| Host | `127.0.0.1` |
| Port | `3307`（注意不是 3306） |
| User | `root` |
| Password | 与 `.env` 中 `DB_PASSWORD` 一致 |
| Database | `dangdang_books` |

端口填错会连到另一个 MySQL 实例，看不到本项目的表。

## 4. 数据来源与采集

### 4.1 标准数据集

`data/books.jsonl` 是本项目的**标准数据集**，已随仓库提交，`init_demo` 直接读取它。

- 来源：当当网畅销书排行榜，**全部分类 + 时间维度（月榜）**
- 规模：**9608 条榜单记录，7865 本图书，44 个分类，11 个时间周期**
- 字段：排名、分类、周期、书名、当当 ID、现价、原价、评分、评论数、作者、出版社、出版日期、封面、详情页链接
- 字段说明见 [`data/README.md`](data/README.md)

**时间维度**：抓取 2026 年 1~10 月的月榜（每月 180 条），加上当期「近 7 日」榜（7808 条）。同一本书在不同月份的排名都会保留，可做排名变化分析。

| 时间周期 | 记录数 |
|---|---|
| 2026-01 ~ 2026-10（月榜各 180 条） | 1800 |
| 近 7 日（44 个分类 × 180 条） | 7808 |

**分类覆盖**：总榜 + 43 个一级分类（童书、小说、文学、历史、计算机/网络、哲学/宗教、医学、法律、建筑、农业/林业等），每个分类各 180 条（9 页 × 20 条）。

各分类分布（近 7 日榜，每类 180 条）：

| 分类 | 条数 | 分类 | 条数 |
|---|---|---|---|
| 总榜 | 180 | 心理学 | 180 |
| 童书 | 180 | 青春文学 | 180 |
| 中小学用书 | 180 | 管理 | 180 |
| 小说 | 180 | 社会科学 | 180 |
| 文学 | 180 | 政治军事 | 180 |
| 外语 | 180 | 古籍 | 180 |
| 历史 | 180 | 亲子家教 | 180 |
| 动漫幽默 | 180 | 科普读物 | 180 |
| 哲学宗教 | 180 | 传记 | 180 |
| 成功励志 | 180 | 保健养生 | 180 |
| 艺术 | 180 | 法律 / 教材 / 经济 | 各 180 |

完整 43 个分类见 `data/books.jsonl` 的 `categories` 字段。

### 4.2 豆瓣数据（第二个来源）

`data/books_douban.jsonl` 来自豆瓣读书「按标签」图书列表页，是第二个数据来源。

- 来源：豆瓣读书 `https://book.douban.com/tag/<标签>`
- 规模：**8002 条，25 个标签**（小说/文学/历史/心理学/哲学/社会学/传记/艺术/政治/宗教/数学/科学/科普/经济学/管理/经济/金融/投资/营销/创业/互联网/编程/算法/设计/中国历史）
- 每个标签最多 50 页 × 20 条 = **1000 条上限**
- 字段：书名、豆瓣 ID、价格、评分、评论数、作者、出版社、出版日期、封面、详情页链接

### 4.3 跨站合并（同书多源）

同一个网站之间不同站点的同一本书，用**归一化书名**匹配后合并：

- 归一化规则：全角转半角 → 去掉括号内容（副标题）→ 去掉标点空格 → 小写
- 例：`局外人 / 加缪`（豆瓣）↔ `局外人 / 加缪`（当当）
- 合并结果：**986 本**同时拥有 2 个及以上来源的比价数据

合并后：
- `book` 表里是合并后的"标准图书"（`source` 字段记主来源）
- `book_source` 表里保存每站各自的价格 / 评分 / 评论数 / 原页面链接
- 详情页「多方比价」表展示 `book_source` 的数据

### 4.4 重新采集

#### 日常更新

在项目根目录激活虚拟环境后执行。已有库无需重新初始化。请勿用 `init_demo --reset` 更新，它会清空业务数据。

```powershell
# 先检查三个网站，使用临时目录，不写业务库
python manage.py update_books --dry-run
# 每站一个榜单的第一页，正式更新本地数据库
python manage.py update_books
# 扩展到当当自动发现的分类和总榜、豆瓣 25 个标签、微信读书 19 个分类
python manage.py update_books --wide --pages 2
# 同日重试失败来源时，保持与失败任务相同的范围和页数
python manage.py update_books --source douban --wide --pages 2 --resume
```

默认抓当当近 7 日总榜、豆瓣小说、微信读书精品小说，每页通常 20 条。只刷新榜单覆盖的书，未上榜的书保留旧值。豆瓣和微信读书评分总榜依据库内已有评分重算，可能包含未更新的图书。避免同日反复切换采集范围，旧榜单记录可能仍然存在。

- 三站分别提交事务。请求失败、页数异常、重复 ID、整批缺价或写库错误会使该来源失败，其他来源继续处理。通过命令退出码和 `crawl_log` 查看结果。数据库不可用时查看终端报错。
- 先按平台 ID 更新。新来源只在书名相同、归一化作者有交集、已知出版社无冲突且候选唯一时关联，不删除旧书。缺价保留历史有效值，外币不作人民币定价。匹配不能保证版本完全一致。
- 采集时间 `fetched_at` 使用北京时间，当期榜用 `snapshot_date`，历史月榜按月末归档。价格审计由 MySQL 触发器在写库时记录。旧演示文件没有采集时间，重新导入会按导入日生成当期快照。
- 文件在 `data/updates/daily/` 按站原子替换，保留上一版 `.bak`。文件代表通过校验的采集结果，入库状态以日志为准。相同任务用 `--resume` 恢复当天未完成的页，成功后自动清除断点。重复失败可去掉该参数重新采集。HTML 页不足 20 条也会停止发布，请核实末页和页面结构后调整页数。

#### Windows 定时运行

需要项目目录内的 `.venv`、可用的 MySQL 和已配置的 `.env`。默认不注册任务。

```powershell
.\scripts\schedule_updates.ps1
# 确认预览后按需注册，每天 09:00 在当前用户会话运行
.\scripts\schedule_updates.ps1 -Install
Get-ScheduledTaskInfo -TaskName ShumaiDailyRefresh
Disable-ScheduledTask -TaskName ShumaiDailyRefresh
```

安装时可选 `-Wide -Pages 2`。默认仅采集每站首榜首页。任务计划程序中可检查上次结果和修改时间。机器关机、账号未登录或站点限制访问都会影响执行。遇到限流请降低频率。

#### 只采集文件

以下命令各自写到 `data/updates/books*.jsonl`，不会覆盖随仓库分发的三个标准文件。可用 `--out` 另选路径。独立采集不会自动导入。月榜请选已结束的月份。

```bash
python scraper/fetch_ranking.py --only 童书,小说,历史 --pages 2
python scraper/fetch_ranking.py --kind month --months 2026:3,6,9 --pages 2
python scraper/fetch_douban.py --only 小说,文学 --pages 2
python scraper/fetch_weread.py --only 精品小说 --pages 2
```

### 4.5 导入任意 JSONL

```bash
python manage.py import_books data/books.jsonl --source dangdang
```

导入逻辑：

- 优先按 `isbn` 匹配已有图书，再按 `dangdang_id`，最后按“书名 + 出版社”
- 可同时写入作者、分类、榜单快照和价格历史
- 作者/分类重复会自动去重（如“罗广斌,罗广斌著”）
- 每条记录独立事务，单条失败不影响整批，失败明细写入 `crawl_log`

## 5. 核心页面

| 页面 | 路由 | 数据来源与核心能力 |
|---|---|---|
| 仪表盘 | `/` | 按 `book_source` 联动筛选全部 KPI、出版社柱图、价格区间饼图、三平台收录分布与分平台隔离总榜 Top 10 |
| 图书列表 | `/books/` | 支持 `book_source` 来源筛选、多源比价筛选（≥2站 / 3站齐全）、`ngram` 全文索引切换、查询耗时显示、空值置底排序 |
| 图书详情 | `/books/<id>/` | 封面容错展示、区分价格口径的多方比价（纸书现价 / 官方定价 / 电子书价）与差价解读、当当总榜趋势折线图、触发器价格审计历史 |
| 比价与异动分析 | `/analytics/` | 基于 `v_multi_source_comparison`（纸书超值折扣 / 口碑分歧 / 纸电价差）与 `v_monthly_rank_momentum`（`LAG()` 黑马榜 / 常青榜），附“查看底层 SQL”面板 |
| 数据监控与运维 | `/system/` | 各平台字段完整率、MySQL 视图/触发器/存储过程/全文索引实时元数据、`crawl_log` 审计日志与本地备份快照清单 |

## 6. 验收检查

```text
[x] python manage.py check 无报错
[x] python manage.py test books -v 2 全部 23 项自动化测试通过
[x] python manage.py init_demo --reset 无报错，数据来自 MySQL 8.0
[x] 22,347 本图书 / 24,145 条 BookSource / 1,573 本多源比价图书（225 本三站齐全）
[x] 静态资源（Bootstrap 5.3.3 & ECharts 5.5.1）全本地化，断网可演示
[x] /            仪表盘按 book_source 联动，总榜 Top 10 按平台隔离无重复排名
[x] /books/      支持多源比价一键筛选、ngram 全文索引检索、空值置底排序
[x] /books/<id>/ 详情页口径清晰、无空价崩溃、无空价误标“最低价”、含排名趋势图
[x] /analytics/  实时展示 MySQL 视图与 8.0 窗口函数分析结果及底层 SQL
[x] /system/     实时展示完整率、高级数据库对象状态、crawl_log 与本地备份
[x] python manage.py backup_db --verify 一键备份与校验通过
```

E-R 图、表结构说明和索引优化实验见 [`docs/数据库设计.md`](docs/数据库设计.md)。

## 7. 常见问题

### `Access denied for user 'root'@'localhost'`

`.env` 里的 `DB_PASSWORD` 不正确。确认 MySQL root 密码后修改 `.env`，再执行 `python manage.py migrate`。

### `No module named 'MySQLdb'`

没有安装 PyMySQL，或 `config/__init__.py` 没有执行驱动注册：

```bash
pip install PyMySQL
```

### `Unknown database 'dangdang_books'`

还没有建库，先执行 `scripts/init_db.sql`。

### 页面提示暂无数据

还没有导入数据，执行：

```bash
python manage.py init_demo
```

### 数据量不对 / 想恢复成仓库里的标准数据

```bash
python manage.py init_demo --reset
```

这会把业务表清空后重新导入 `data/books.jsonl`。

### 想更新成最新的榜单数据

见第 4.4 节。先执行 `python manage.py update_books --dry-run`，再按所需范围运行正式更新。

### 端口被占用

```bash
python manage.py runserver 8001
```

## 8. 项目约定

- **数据库结构以 `books/models.py` 为准**，需要提交 SQL 时用 `mysqldump --no-data` 导出。
- 不实现登录和自定义 CRUD，数据维护使用 Django Admin。
- 任务书只作参考，实际开发允许交叉和调整。
- 验收前 2–3 天冻结功能，只修 bug，不加页面。

## 9. 小组协作流程（Git 分支）

### 9.1 仓库所有者：邀请组员

1. 打开 GitHub 仓库的 **Settings**
2. 左侧选择 **Collaborators**（新版界面为 **Access → Collaborators**）
3. 点击 **Add people**
4. 输入组员的 GitHub 用户名或绑定邮箱
5. 角色选择 **Write**（可以 clone、commit、push）
6. 发送邀请

组员在 GitHub 通知页或邮件里点击 **Accept invitation** 后，才拥有推送权限。

> 把组员的 GitHub 用户名收集好，不要通过密码共享账号。

### 9.2 组员首次拉取和初始化

```bash
git clone https://github.com/AEther61/dangdang_books.git
cd dangdang_books

# 创建虚拟环境（Windows cmd）
python -m venv .venv
.venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 复制环境变量模板，并填写自己电脑的 MySQL 密码和端口
copy .env.example .env

# 建空库
mysql -u root -p < scripts/init_db.sql

# 一条命令建表 + 导入当当 + 豆瓣双源数据 + 跨站合并
python manage.py init_demo

# 启动
python manage.py runserver
```

PowerShell 用户把激活命令换成：

```powershell
.venv\Scripts\Activate.ps1
```

`.env` 不进入 Git，每个人使用自己的本地数据库密码。

> **不需要重新跑爬虫。** `data/books.jsonl`（当当）和 `data/books_douban.jsonl`（豆瓣）已随仓库提交，`init_demo` 直接读它们。日常更新见第 4.4 节。

### 9.3 每次开发：先同步，再开分支

```bash
# 1. 切到主分支并拉取最新代码
git switch main
git pull origin main

# 2. 新建自己的功能分支（名字按功能取）
git switch -c feature/book-list

# 3. 修改代码、本地测试
python manage.py check
python manage.py runserver

# 4. 提交
git add .
git commit -m "完成图书列表搜索和分页"

# 5. 推送到 GitHub
git push -u origin feature/book-list
```

分支命名建议：

| 前缀 | 用途 | 示例 |
|---|---|---|
| `feature/` | 新功能 | `feature/book-detail` |
| `fix/` | 修 bug | `fix/dashboard-sql` |
| `docs/` | 文档 | `docs/er-diagram` |

### 9.4 发起 Pull Request 并合并

1. 推送分支后，GitHub 会提示 **Compare & pull request**，点击它
2. `base` 选 `main`，`compare` 选自己的功能分支
3. 填写改动说明，点击 **Create pull request**
4. 由仓库所有者或其他组员检查后点击 **Merge pull request**
5. 合并后删除远程功能分支

合并完成后，每个人本地更新：

```bash
git switch main
git pull origin main
git branch -d feature/book-list
```

### 9.5 协作注意事项

- 每次开新分支前先 `git pull origin main`，避免基于旧代码开发。
- 一个分支只做一件事，提交信息写清楚做了什么。
- **不要提交** `.env`、`.venv/`、`.idea/`、`__pycache__/`，这些已经在 `.gitignore` 中。
- 数据库密码只保存在各自电脑的 `.env` 里，不要发到群里或写进代码。
- 如果 `git push` 被拒绝，先 `git pull --rebase origin main`，解决冲突后再推送。
- 验收前 2–3 天冻结功能，只修 bug。
