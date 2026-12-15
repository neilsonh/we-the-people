import shutil
import subprocess
from datetime import date

from core.settings import DATA, env_file

KEEP = 7
CONTAINER = "we-the-people-db-1"


def docker():
    return shutil.which("docker") or "/usr/local/bin/docker"


def prune(folder, keep=KEEP):
    dumps = sorted(folder.glob("congress-*.dump"))
    for old in dumps[:-keep] if len(dumps) > keep else []:
        old.unlink()
    return [d.name for d in sorted(folder.glob("congress-*.dump"))]


def run(today=None):
    env = env_file()
    folder = DATA / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"congress-{(today or date.today()).isoformat()}.dump"
    partial = target.with_suffix(".partial")
    with open(partial, "wb") as out:
        subprocess.run(
            [
                docker(),
                "exec",
                CONTAINER,
                "pg_dump",
                "-U",
                env.get("POSTGRES_USER", "congress"),
                "-Fc",
                env.get("POSTGRES_DB", "congress"),
            ],
            stdout=out,
            stderr=subprocess.PIPE,
            check=True,
            timeout=1800,
        )
    partial.replace(target)
    return {"file": str(target), "mb": round(target.stat().st_size / 1e6, 1), "kept": len(prune(folder))}
