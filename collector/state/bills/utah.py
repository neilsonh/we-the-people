import html
import json
import re

from state.bills import endpoints as ep

PAGE = re.compile(r"https://le\.utah\.gov/~(\d{4})(S\d+)?/bills/static/([A-Z]+\d+)\.html")
BULLET = re.compile(r"<ltbullet(\d?)>")


class Unreadable(ValueError):
    pass


def address(page):
    found = PAGE.fullmatch(page or "")
    if not found:
        raise Unreadable(f"no data file for {page}")
    year, special, number = found.groups()
    session = f"{year}{special or 'GS'}"
    return session, number, ep.UTAH_BILL.format(session=session, number=number)


def words(text):
    if re.search(r"</?[a-zA-Z]", text):
        raise Unreadable(f"unknown markup: {text[:80]}")
    return " ".join(html.unescape(text).split())


def lines(text):
    found = []
    for piece in re.split(r"<hr>", text or ""):
        bullet = BULLET.match(piece.strip())
        line = words(BULLET.sub("", piece.strip(), count=1))
        if line:
            found.append(f"{'  ' * int(bullet[1] or 0)}- {line}" if bullet else line)
    return "\n".join(found) or None


def description(text, session, number):
    bill = json.loads(text)
    try:
        same = (bill["sessionID"], bill["billNumber"]) == (session, number)
        general, highlights = bill["generalProvisions"], bill["highlightedProvisions"]
    except (KeyError, TypeError) as e:
        raise Unreadable(f"unexpected data file: {e!r}"[:200]) from e
    if not same:
        raise Unreadable(f"asked for {session} {number}, got {bill['sessionID']} {bill['billNumber']}")
    return {"general": lines(general), "highlights": lines(highlights), "version": bill.get("billNumberLong")}
