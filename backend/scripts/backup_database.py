from __future__ import annotations

import argparse
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts.mysql_backup_common import (
    configured_settings,
    mysql_option_file,
    resolve_mysql_binary,
    run_mysql_command,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Back up the configured MySQL database")
    parser.add_argument("--output", required=True, help="Output .sql file")
    parser.add_argument("--mysql-binary-dir")
    arguments = parser.parse_args()
    settings = configured_settings()
    binary = resolve_mysql_binary(arguments.mysql_binary_dir, "mysqldump")
    output = Path(arguments.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with mysql_option_file(settings) as option_file:
        result = run_mysql_command(
            [
                binary,
                f"--defaults-extra-file={option_file}",
                "--single-transaction",
                "--routines",
                "--triggers",
                "--no-tablespaces",
                "--set-gtid-purged=OFF",
                "--default-character-set=utf8mb4",
                f"--result-file={output}",
                settings.db_name,
            ]
        )
    if result.returncode != 0:
        print(f"数据库备份失败：{result.stderr.strip() or result.stdout.strip()}")
        return result.returncode
    content = output.read_text(encoding="utf-8", errors="ignore")
    if "CREATE TABLE" not in content and "CREATE DATABASE" not in content:
        print("备份文件内容校验失败：未发现建表语句")
        return 1
    print(
        f"备份完成：数据库 {settings.db_name} → {output}（{output.stat().st_size} 字节）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

