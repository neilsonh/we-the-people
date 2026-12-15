def congress_for_year(year):
    return (year - 1789) // 2 + 1


def session_for_year(year):
    return 1 if year % 2 == 1 else 2


def year_for(congress, session):
    return 1789 + 2 * (congress - 1) + (session - 1)
