"""Create and verify a custom-format PostgreSQL backup for Urban Aanchol.

Run from the project root:
    python scripts/backup_database.py

Reads DATABASE_URL from the project-root .env file.
Does not print the connection URL or password.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict, make_conninfo


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"
BACKUP_DIR = PROJECT_ROOT / "backups"


def require_executable(name: str) -> str:
    executable = shutil.which(name)
    if not executable:
        raise RuntimeError(
            f"{name} was not found on PATH. Check the PostgreSQL installation."
        )
    return executable


def main() -> int:
    if not ENV_FILE.is_file():
        raise FileNotFoundError(f"Project .env file not found: {ENV_FILE}")

    load_dotenv(ENV_FILE, override=False)
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured in the project .env file.")

    pg_dump = require_executable("pg_dump")
    pg_restore = require_executable("pg_restore")

    # Confirm that DATABASE_URL points to the expected database.
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database();")
            database_name = cur.fetchone()[0]

    if database_name != "urban_aanchol":
        raise RuntimeError(
            "DATABASE_URL points to an unexpected database. "
            f"Expected 'urban_aanchol', found {database_name!r}. "
            "No backup was started."
        )

    print(f"Database confirmed: {database_name}")

    connection_options = conninfo_to_dict(database_url)
    password = connection_options.pop("password", None)
    safe_conninfo = make_conninfo(**connection_options)

    # Pass the password through the child process environment, not in argv.
    child_env = os.environ.copy()
    if password:
        child_env["PGPASSWORD"] = password

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / (
        f"urban_aanchol_pre_migration_032_{timestamp}.dump"
    )

    dump_command = [
        pg_dump,
        "--dbname",
        safe_conninfo,
        "--format=custom",
        "--compress=6",
        "--file",
        str(backup_path),
    ]

    print("Starting PostgreSQL custom-format backup...")
    print(f"Backup destination: {backup_path.relative_to(PROJECT_ROOT)}")

    try:
        subprocess.run(dump_command, env=child_env, check=True)

        if not backup_path.is_file() or backup_path.stat().st_size == 0:
            raise RuntimeError("Backup file is missing or empty.")

        print("Backup command completed.")
        print(f"Backup size: {backup_path.stat().st_size:,} bytes")

        print("Verifying backup archive with pg_restore --list...")
        result = subprocess.run(
            [pg_restore, "--list", str(backup_path)],
            env=child_env,
            check=True,
            capture_output=True,
            text=True,
        )

        if not result.stdout.strip():
            raise RuntimeError("pg_restore returned an empty archive listing.")

        entry_count = sum(
            1
            for line in result.stdout.splitlines()
            if line.strip() and not line.lstrip().startswith(";")
        )
        print("Archive integrity listing passed.")
        print(f"Archive entries: {entry_count}")
        print("BACKUP PASSED.")
        print("No database schema or data changes were made by this backup script.")
        return 0

    except Exception:
        if backup_path.exists():
            print(
                "WARNING: A backup file was created but verification did not "
                f"complete. Treat it as unverified: {backup_path}"
            )
        raise

    finally:
        child_env.pop("PGPASSWORD", None)


if __name__ == "__main__":
    raise SystemExit(main())
