"""First-time setup: create the databases, tables and demo accounts.

Asks for your PostgreSQL admin password, which is used once and not saved.
Safe to run more than once; existing data is kept.

Run from the backend folder:  python -m scripts.setup_database
"""

import subprocess
import sys
from getpass import getpass

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from app.config import BACKEND_DIR, settings


def main() -> None:
    url = make_url(settings.database_url)
    databases = [url.database]
    if settings.test_database_url:
        databases.append(make_url(settings.test_database_url).database)

    password = getpass("Password for PostgreSQL user 'postgres': ")
    try:
        connection = psycopg.connect(
            host=url.host,
            port=url.port or 5432,
            user="postgres",
            password=password,
            dbname="postgres",
            autocommit=True,
        )
    except psycopg.OperationalError as error:
        raise SystemExit(f"Could not connect to PostgreSQL: {error}")

    with connection:
        role = sql.Identifier(url.username)
        exists = connection.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (url.username,)
        ).fetchone()
        action = sql.SQL("ALTER" if exists else "CREATE")
        connection.execute(
            sql.SQL("{} ROLE {} LOGIN PASSWORD {}").format(
                action, role, sql.Literal(url.password)
            )
        )
        for name in databases:
            if connection.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
            ).fetchone():
                print(f"exists   {name}")
                continue
            connection.execute(
                sql.SQL("CREATE DATABASE {} OWNER {}").format(sql.Identifier(name), role)
            )
            print(f"created  {name}")

    for command in (["alembic", "upgrade", "head"], ["scripts.seed"]):
        subprocess.run([sys.executable, "-m", *command], cwd=BACKEND_DIR, check=True)
    print("Database is ready.")


if __name__ == "__main__":
    main()
