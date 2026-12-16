from datetime import date, datetime, timedelta, timezone

from core.fetch import fetch
from federal.campaigns import endpoints as ep
from federal.campaigns import store

SOURCE = "fec.gov"
DAILY = ("cn", "cm", "ccl", "weball", "webk")
WEEKLY = ("pas2",)


def current_cycle(today):
    return today.year + today.year % 2


def loaded_at(conn, cycle, name):
    row = conn.execute("SELECT loaded_at FROM campaign_loads WHERE cycle=? AND file=?", (cycle, name)).fetchone()
    return datetime.strptime(row[0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) if row else None


def settled_on(cycle):
    return date(cycle + 1, 7, 1)


def due(conn, cycle, name, today):
    last = loaded_at(conn, cycle, name)
    if last is None:
        return True
    if cycle < current_cycle(today):
        if today >= settled_on(cycle):
            return last.date() < settled_on(cycle)
        return today - last.date() > timedelta(days=30)
    age = datetime.now(timezone.utc) - last
    return age > (timedelta(hours=20) if name in DAILY else timedelta(days=6))


def campaigns_job(conn, today=None):
    today = today or date.today()
    cycle = current_cycle(today)
    result = {}
    for c in (cycle - 2, cycle):
        for name in DAILY + WEEKLY:
            if not due(conn, c, name, today):
                continue
            url = ep.FEC_BULK.format(cycle=c, name=name, yy=str(c)[2:])
            data = fetch(conn, SOURCE, url, raw=True, missing_ok=True)
            if data is None:
                result[f"{name}{str(c)[2:]}"] = "not published"
                continue
            result[f"{name}{str(c)[2:]}"] = store.replace(conn, name, c, data)
            conn.commit()
    return result or {"up_to_date": True}
