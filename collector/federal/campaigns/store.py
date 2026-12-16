from core.db import now
from federal.campaigns import fec


def money_columns(conn, table):
    return {
        r[0]
        for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name=? AND data_type='double precision'"
            " AND table_schema = current_schema()",
            (table,),
        )
    }


def replace(conn, name, cycle, zip_bytes):
    table, _, key = fec.FILES[name]
    cols = fec.columns(name)
    seen, unique = set(), []
    for row in fec.rows(name, zip_bytes, cycle, money_columns(conn, table)):
        ident = tuple(row[cols.index(k)] for k in key)
        if ident in seen:
            continue
        seen.add(ident)
        unique.append(row)
    conn.execute(f"DELETE FROM {table} WHERE cycle=?", (cycle,))
    with conn.pg.cursor().copy(f"COPY {table} ({', '.join(cols)}) FROM STDIN") as copy:
        for row in unique:
            copy.write_row(row)
    conn.execute(
        "INSERT INTO campaign_loads (cycle, file, loaded_at, row_count) VALUES (?, ?, ?, ?)"
        " ON CONFLICT (cycle, file) DO UPDATE SET loaded_at=excluded.loaded_at, row_count=excluded.row_count",
        (cycle, name, now(), len(unique)),
    )
    return len(unique)
