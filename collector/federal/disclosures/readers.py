import hashlib
import json
import re
import time
from collections import Counter
from itertools import combinations

READERS = ("anthropic/claude-haiku-5.5", "openai/gpt-6.1-terra", "anthropic/claude-sonnet-5.6")
ALL = len(READERS)


def source(key):
    return f"openrouter-{hashlib.sha256(key.encode()).hexdigest()[:8]}"


def forget_old_keys(conn, key):
    conn.execute("DELETE FROM source_state WHERE source LIKE 'openrouter%' AND source <> ?", (source(key),))
    conn.commit()


class OutOfTime(Exception):
    pass


class Allowance:
    def __init__(self, key, deadline, pages):
        self.key, self.deadline, self.pages = key, deadline, pages
        self.sent, self.cost = 0, 0.0

    def spend(self, cost):
        self.pages, self.sent, self.cost = self.pages - 1, self.sent + 1, self.cost + cost

    def check(self):
        if not self.key or self.pages <= 0 or time.time() >= self.deadline:
            raise OutOfTime


def letters(text):
    return re.sub(r"[^A-Z0-9]", "", re.sub(r"[&+]", " AND ", text.upper()))


def load(folder, filing_id):
    found = []
    for n in range(len(READERS)):
        path = folder / f"{filing_id}.scan{n + 1 if n else ''}.json"
        found.append((path, json.loads(path.read_text()) if path.exists() else None))
    return found


def gather(folder, filing_id, images, read_page, settled, allowance, readers=ALL):
    stored = load(folder, filing_id)
    known = next((len(r["pages"]) for _, r in stored if r), None)
    if known is None:
        allowance.check()
    count = known if known is not None else images.count()
    answers = []
    for i in range(count):
        page_answers = []
        for n in range(readers):
            path, reading = stored[n]
            if reading is None:
                reading = {"filing_id": filing_id, "model": READERS[n], "pages": [None] * count}
                stored[n] = (path, reading)
            if reading["pages"][i] is None:
                allowance.check()
                reading["pages"][i] = read_page(images.page(i), READERS[n])
                allowance.spend(reading["pages"][i]["cost"])
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(reading))
            page_answers.append(reading["pages"][i])
            if len(page_answers) > 1 and settled(page_answers):
                break
        answers.append(page_answers)
    used = max((len(a) for a in answers), default=1)
    return answers, " + ".join(stored[n][1]["model"] for n in range(used) if stored[n][1])


def matching(answers, mark):
    for a, b in combinations(answers, 2):
        if mark(a) == mark(b):
            return a, b
    return None


def seen_twice(row_lists, mark):
    counts = [Counter(map(mark, rows)) for rows in row_lists]
    wanted = {m: sorted((c[m] for c in counts), reverse=True)[1] for m in set().union(*counts)}
    kept = []
    for rows in row_lists:
        for row in rows:
            if wanted[mark(row)] > 0:
                wanted[mark(row)] -= 1
                kept.append(row)
    expected = sorted(map(len, row_lists), reverse=True)[1]
    return kept, max(expected - len(kept), 1)
