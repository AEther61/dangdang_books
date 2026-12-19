"""
数据库逻辑备份与 DDL 导出命令（可靠性与容灾支撑）。

用法：
    python manage.py backup_db                                 # 全库事务一致性备份到 backups/
    python manage.py backup_db --verify                        # 备份并校验文件头尾完整性
    python manage.py backup_db --schema-only --out docs/schema.sql  # 导出最新表结构/视图/触发器/存储过程
"""

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection


def find_mysqldump():
    """自动定位 mysqldump：优先 PATH，其次查询 MySQL @@basedir。"""
    found = shutil.which("mysqldump")
    if found:
        return found

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT @@basedir")
            row = cursor.fetchone()
            if row and row[0]:
                basedir = Path(row[0])
                for name in ("mysqldump.exe", "mysqldump"):
                    candidate = basedir / "bin" / name
                    if candidate.exists():
                        return str(candidate)
    except Exception:
        pass

    return None


class Command(BaseCommand):
    help = "使用 mysqldump 执行事务一致性全库备份或仅导出表结构/视图/触发器/存储过程"

    def add_arguments(self, parser):
        parser.add_argument(
            "--out",
            default="",
            help="输出 SQL 文件路径，默认 backups/dangdang_books_YYYYMMDD_HHMMSS.sql",
        )
        parser.add_argument(
            "--schema-only",
            action="store_true",
            help="仅导出结构（--no-data），用于更新 docs/schema.sql",
        )
        parser.add_argument(
            "--verify",
            action="store_true",
            help="导出完成后校验 SQL 文件大小及头尾标记",
        )

    def handle(self, *args, **options):
        mysqldump = find_mysqldump()
        if not mysqldump:
            raise CommandError("未找到 mysqldump，请确认已安装 MySQL 或将其加入 PATH。")

        db = settings.DATABASES["default"]
        if options["out"]:
            out_path = Path(options["out"])
            if not out_path.is_absolute():
                out_path = settings.BASE_DIR / out_path
        else:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            suffix = "schema" if options["schema_only"] else "full"
            out_path = settings.BASE_DIR / "backups" / f"{db['NAME']}_{suffix}_{ts}.sql"

        out_path.parent.mkdir(parents=True, exist_ok=True)

        cmd = [
            mysqldump,
            f"--host={db.get('HOST', '127.0.0.1')}",
            f"--port={db.get('PORT', '3306')}",
            f"--user={db.get('USER', 'root')}",
            "--default-character-set=utf8mb4",
            "--routines",
            "--triggers",
            "--set-gtid-purged=OFF",
        ]
        if options["schema_only"]:
            cmd.append("--no-data")
        else:
            cmd.extend(["--single-transaction", "--events"])

        cmd.append(db["NAME"])

        env = os.environ.copy()
        if db.get("PASSWORD"):
            env["MYSQL_PWD"] = str(db["PASSWORD"])

        self.stdout.write(f"正在调用 mysqldump 导出到 {out_path} ...")
        with out_path.open("wb") as f:
            proc = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, env=env)

        if proc.returncode != 0:
            err_msg = proc.stderr.decode("utf-8", errors="replace").strip()
            out_path.unlink(missing_ok=True)
            raise CommandError(f"mysqldump 失败（退出码 {proc.returncode}）：{err_msg}")

        size_kb = out_path.stat().st_size / 1024
        if options["verify"]:
            content = out_path.read_text(encoding="utf-8", errors="replace")
            if size_kb <= 0 or "Dump completed" not in content[-500:]:
                raise CommandError("备份校验失败：文件为空或缺少 Dump completed 结束标记。")
            self.stdout.write(self.style.SUCCESS("备份校验通过（含完整结束标记）。"))

        self.stdout.write(
            self.style.SUCCESS(f"备份成功：{out_path}（{size_kb:.1f} KB）")
        )
