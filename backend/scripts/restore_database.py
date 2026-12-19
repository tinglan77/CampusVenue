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
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Restore a MySQL backup")
    parser.add_argument("--file", required=True)
    parser.add_argument("--mysql-binary-dir")
    parser.add_argument("--yes", action="store_true", help="Confirm database overwrite")
    parser.add_argument("--allow-non-test", action="store_true")
    arguments = parser.parse_args()
    if not arguments.yes:
        print("恢复会覆盖现有表，请确认后添加 --yes。")
        return 2
    settings = configured_settings()
    if (
        settings.db_name not in {"campus_venue_test", "campus_venue_restore_test"}
        and not arguments.allow_non_test
    ):
        print(
            f"拒绝恢复非测试库 {settings.db_name}；生产恢复需明确添加 --allow-non-test。"
        )
        return 2
    backup = Path(arguments.file).resolve()
    if not backup.is_file():
        print("备份文件不存在")
        return 2
    binary = resolve_mysql_binary(arguments.mysql_binary_dir, "mysql")

    with mysql_option_file(settings) as option_file:
        with backup.open("rb") as stream:
            import subprocess

            result = subprocess.run(
                [
                    binary,
                    f"--defaults-extra-file={option_file}",
                    "--default-character-set=utf8mb4",
                    settings.db_name,
                ],
                stdin=stream,
                capture_output=True,
                text=True,
                check=False,
            )
    if result.returncode != 0:
        print(f"数据库恢复失败：{result.stderr.strip() or result.stdout.strip()}")
        return result.returncode
    print(f"恢复完成：{backup} → 数据库 {settings.db_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

