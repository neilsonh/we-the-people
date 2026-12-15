import fcntl

from core.db import now
from core.fetch import Blocked
from core.settings import DATA


def job(conn, name, fn):
    with open(DATA / f"{name}.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log(f"{name}: already running elsewhere; skipped")
            return 0
        return locked_job(conn, name, fn)


def locked_job(conn, name, fn):
    conn.execute(
        "UPDATE crawl_runs SET status='interrupted', finished_at=COALESCE(finished_at, started_at)"
        " WHERE job=? AND status='running'",
        (name,),
    )
    run_id = conn.execute(
        "INSERT INTO crawl_runs (job, started_at) VALUES (?, ?) RETURNING id", (name, now())
    ).fetchone()[0]
    conn.commit()
    try:
        result = fn()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='complete', note=? WHERE id=?",
            (now(), str(result)[:1000], run_id),
        )
        conn.commit()
        log(f"{name}: {result}")
        return 0
    except Blocked as e:
        conn.rollback()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='blocked', note=? WHERE id=?", (now(), str(e), run_id)
        )
        conn.commit()
        log(f"{name}: blocked, source paused: {e}")
        return 1
    except Exception as e:
        conn.rollback()
        conn.execute(
            "UPDATE crawl_runs SET finished_at=?, status='failed', note=? WHERE id=?",
            (now(), f"{type(e).__name__}: {e}"[:1000], run_id),
        )
        conn.commit()
        log(f"{name}: failed: {type(e).__name__}: {e}")
        return 1


def log(msg):
    print(f"[{now()}] {msg}", flush=True)
