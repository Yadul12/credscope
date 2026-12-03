"""Local portable PostgreSQL 16 bootstrapper & connection helper for CredScope.

Supports both:
  1. Standard external/Docker PostgreSQL via CREDSCOPE_PG_* env vars.
  2. Portable local PostgreSQL 16 binaries installed in .pgbin/pgsql/bin
     (initialized in .pgdata/ on port 55432 with trust auth for localhost).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import psycopg

from src.config import PG_DATABASE, PG_HOST, PG_PASSWORD, PG_PORT, PG_USER, PROJECT_ROOT

PGBIN_DIR = PROJECT_ROOT / ".pgbin" / "pgsql" / "bin"
PGDATA_DIR = PROJECT_ROOT / ".pgdata"
PGLOG_FILE = PROJECT_ROOT / "postgres_runtime.log"


def get_connection(dbname: str = PG_DATABASE) -> psycopg.Connection:
    """Open a psycopg3 connection to the configured CredScope PostgreSQL server."""
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=dbname,
        user=PG_USER,
        password=PG_PASSWORD,
        connect_timeout=5,
    )


def is_postgres_ready(dbname: str = "postgres") -> bool:
    """Check whether PostgreSQL accepts connections."""
    try:
        with get_connection(dbname=dbname) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                return cur.fetchone() == (1,)
    except Exception:
        return False


def ensure_portable_postgres_running() -> bool:
    """Initialize (if needed) and start the local portable PostgreSQL 16 server."""
    if is_postgres_ready("postgres"):
        _ensure_database_exists()
        return True

    initdb = PGBIN_DIR / ("initdb.exe" if os.name == "nt" else "initdb")
    pg_ctl = PGBIN_DIR / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
    if not pg_ctl.exists():
        raise FileNotFoundError(
            f"PostgreSQL is not reachable at {PG_HOST}:{PG_PORT} and portable binaries "
            f"were not found at {PGBIN_DIR}. Start Docker (`docker compose up -d`) or "
            "configure CREDSCOPE_PG_* environment variables."
        )

    if not (PGDATA_DIR / "PG_VERSION").exists():
        PGDATA_DIR.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                str(initdb),
                "-D", str(PGDATA_DIR),
                "-U", PG_USER,
                "-E", "UTF8",
                "-A", "trust",
                "--no-locale",
            ],
            check=True,
        )

    # Remove stale postmaster.pid if PostgreSQL is not responding
    pid_file = PGDATA_DIR / "postmaster.pid"
    if pid_file.exists() and not is_postgres_ready("postgres"):
        pid_file.unlink(missing_ok=True)

    # Start pg_ctl daemon on configured port
    subprocess.run(
        [
            str(pg_ctl),
            "-D", str(PGDATA_DIR),
            "-l", str(PGLOG_FILE),
            "-o", f"-p {PG_PORT} -k '' -h {PG_HOST}" if os.name != "nt" else f"-p {PG_PORT} -h {PG_HOST}",
            "start",
        ],
        check=True,
    )
    _ensure_database_exists()
    return is_postgres_ready(PG_DATABASE)


def _ensure_database_exists() -> None:
    """Create the target database if it does not already exist."""
    with get_connection("postgres") as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (PG_DATABASE,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{PG_DATABASE}";')


def stop_portable_postgres() -> None:
    """Gracefully stop the local portable PostgreSQL 16 server if running."""
    pg_ctl = PGBIN_DIR / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
    if pg_ctl.exists() and (PGDATA_DIR / "postmaster.pid").exists():
        subprocess.run([str(pg_ctl), "-D", str(PGDATA_DIR), "-m", "fast", "stop"], check=False)


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "start"
    if action == "start":
        ok = ensure_portable_postgres_running()
        print(f"PostgreSQL ready on {PG_HOST}:{PG_PORT}/{PG_DATABASE}: {ok}")
    elif action == "stop":
        stop_portable_postgres()
        print("Portable PostgreSQL stopped.")
    elif action == "status":
        print(f"PostgreSQL ready ({PG_DATABASE}): {is_postgres_ready(PG_DATABASE)}")
