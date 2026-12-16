from people import identity


def people_job(conn):
    return identity.link_people(conn)


def merge_job(conn, old, new):
    identity.merge_people(conn, old, new)
    return identity.link_people(conn)
