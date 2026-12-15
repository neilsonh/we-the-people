import os
from pathlib import Path

COLLECTOR = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("WE_THE_PEOPLE_DATA") or Path.home() / ".we-the-people")
ROOT_ENV = COLLECTOR.parent / ".env"
ENV_FILE = COLLECTOR / ".env"


def env_file(path=ROOT_ENV):
    found = {}
    if path.exists():
        for line in path.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() and v.strip():
                found[k.strip()] = v.strip()
    return found


def setting(name, env_file=None):
    if os.environ.get(name, "").strip():
        return os.environ[name].strip()
    env_file = env_file or ENV_FILE
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() == name and v.strip():
                return v.strip()
    return None


def api_key(env_file=None):
    return setting("CONGRESS_API_KEY", env_file)
