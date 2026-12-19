from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from app.core.config import Settings, get_settings


def resolve_mysql_binary(explicit: str | None, default_name: str) -> str:
    configured = explicit or os.getenv("MYSQL_BINARY_PATH")
    candidate = Path(configured) / default_name if configured and Path(configured).is_dir() else configured
    if candidate:
        return str(candidate)
    found = shutil.which(default_name)
    if not found:
        raise RuntimeError(f"找不到 {default_name}，请通过 --mysql-binary-dir 或 PATH 提供")
    return found


def _option_value(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "")


@contextmanager
def mysql_option_file(settings: Settings):
    handle, path = tempfile.mkstemp(prefix="campus-venue-mysql-", suffix=".cnf")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write("[client]\n")
            stream.write(f'host="{_option_value(settings.db_host)}"\n')
            stream.write(f"port={settings.db_port}\n")
            stream.write(f'user="{_option_value(settings.db_user)}"\n')
            stream.write(
                f'password="{_option_value(settings.db_password)}"\n'
            )
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        yield path
    finally:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def run_mysql_command(arguments: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        arguments,
        capture_output=True,
        text=True,
        check=False,
    )


def configured_settings() -> Settings:
    return get_settings()

