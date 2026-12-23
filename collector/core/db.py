import atexit
import hashlib
import os
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import psycopg
from psycopg import sql
from psycopg.adapt import Loader

from core.settings import COLLECTOR, env_file

TOPICS = (
    "core",
    "federal/votes",
    "federal/bills",
    "federal/why",
    "federal/hearings",
    "federal/floor",
    "federal/disclosures",
    "federal/lobbying",
    "federal/campaigns",
    "federal/districts",
    "federal/rules",
    "state/people",
    "state/bills",
    "state/districts",
    "federal/members",
    "people",
)
STAMP = "%Y-%m-%dT%H:%M:%SZ"


def now():
    return datetime.now(timezone.utc).strftime(STAMP)


def utc_stamp(value):
    value = (value or "").strip()
    if not value:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return f"{value}T23:59:59Z"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).strftime(STAMP)


def upsert(conn, table, rows, key):
    if not rows:
        return 0
    cols = list(rows[0])
    updates = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in key)
    action = f"DO UPDATE SET {updates}" if updates else "DO NOTHING"
    conn.executemany(
        f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})"
        f" ON CONFLICT({', '.join(key)}) {action}",
        [[r[c] for c in cols] for r in rows],
    )
    return len(rows)


class Row(tuple):
    def __new__(cls, values, names, index):
        row = super().__new__(cls, values)
        row.names, row.index = names, index
        return row

    def __getitem__(self, key):
        return tuple.__getitem__(self, self.index[key] if isinstance(key, str) else key)

    def keys(self):
        return self.names


def rows(cursor):
    names = [c.name for c in cursor.description or []]
    index = {n: i for i, n in enumerate(names)}
    return lambda values: Row(values, names, index)


def placeholders(sql):
    return sql.replace("%", "%%").replace("?", "%s")


class Database:
    def __init__(self, pg):
        self.pg = pg

    def execute(self, sql, params=None):
        cursor = self.pg.cursor()
        cursor.execute(sql if params is None else placeholders(sql), params)
        return cursor

    def executemany(self, sql, seq):
        cursor = self.pg.cursor()
        cursor.executemany(placeholders(sql), list(seq))
        return cursor

    def commit(self):
        self.pg.commit()

    def rollback(self):
        self.pg.rollback()

    def close(self):
        self.pg.close()


def database_url(test=False):
    name = "WE_THE_PEOPLE_TEST_DB" if test else "WE_THE_PEOPLE_DB"
    if os.environ.get(name):
        return os.environ[name]
    env = env_file()
    user, password = env.get("POSTGRES_USER", "congress"), env.get("POSTGRES_PASSWORD", "")
    port, db = env.get("POSTGRES_PORT", "5435"), env.get("POSTGRES_DB", "congress")
    return (
        f"postgresql://{user}:{password}@127.0.0.1:{port}/{db}_test"
        if test
        else (f"postgresql://{user}:{password}@127.0.0.1:{port}/{db}")
    )


class NumberLoader(Loader):
    def load(self, data):
        number = Decimal(bytes(data).decode())
        return int(number) if number.as_tuple().exponent >= 0 else float(number)


def open_pg(url):
    pg = psycopg.connect(url, row_factory=rows)
    pg.adapters.register_loader("numeric", NumberLoader)
    return pg


def scratch_schema():
    url = database_url(test=True)
    try:
        pg = open_pg(url)
    except psycopg.OperationalError:
        base = url.rsplit("/", 1)
        with psycopg.connect(base[0] + "/postgres", autocommit=True) as admin:
            admin.execute(f'CREATE DATABASE "{base[1]}"')
        pg = open_pg(url)
    schema = f"t_{uuid.uuid4().hex[:12]}"
    pg.execute(f"CREATE SCHEMA {schema}")
    pg.execute(f"SET search_path TO {schema}, public")
    SCRATCH.append((url, schema))
    return pg


def drop_scratch():
    if not SCRATCH:
        return
    with psycopg.connect(SCRATCH[0][0], autocommit=True) as pg:
        for _, schema in SCRATCH:
            pg.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")


SCRATCH = []
atexit.register(drop_scratch)


def sql_files(name):
    missing = [topic for topic in TOPICS if not (COLLECTOR / topic / "schema.sql").exists()]
    if missing:
        raise FileNotFoundError(f"no schema.sql in {', '.join(missing)}")
    return [path.read_text() for topic in TOPICS if (path := COLLECTOR / topic / name).exists()]


def prepare(pg):
    pg.execute("SELECT pg_advisory_xact_lock(4242)")
    files = sql_files("schema.sql") + sql_files("views.sql")
    digest = hashlib.sha256("\0".join(files).encode()).hexdigest()
    pg.execute("CREATE TABLE IF NOT EXISTS schema_digest (id BIGINT PRIMARY KEY CHECK (id = 1), digest TEXT NOT NULL)")
    current = pg.execute("SELECT digest FROM schema_digest").fetchone()
    if not current or current[0] != digest:
        for text in files:
            pg.execute(text)
        pg.execute(
            "INSERT INTO schema_digest (id, digest) VALUES (1, %s) ON CONFLICT (id) DO UPDATE SET digest = excluded.digest",
            (digest,),
        )
    pg.commit()


WEB_READER = "congress_web"


def grant_reader(pg, role, password):
    exists = pg.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
    name = sql.Identifier(role)
    if not exists:
        pg.execute(sql.SQL("CREATE ROLE {} LOGIN").format(name))
    schema = sql.Identifier(pg.execute("SELECT current_schema()").fetchone()[0])
    database = sql.Identifier(pg.execute("SELECT current_database()").fetchone()[0])
    owner = sql.Identifier(pg.execute("SELECT current_user").fetchone()[0])
    for statement in (
        sql.SQL("ALTER ROLE {} WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}").format(
            name, sql.Literal(password)
        ),
        sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(name),
        sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(database, name),
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, name),
        sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(schema, name),
        sql.SQL("ALTER DEFAULT PRIVILEGES FOR ROLE {} IN SCHEMA {} GRANT SELECT ON TABLES TO {}").format(
            owner, schema, name
        ),
    ):
        pg.execute(statement)
    pg.commit()


def connect(target=None):
    pg = scratch_schema() if target == ":memory:" else open_pg(target or database_url())
    prepare(pg)
    return Database(pg)
