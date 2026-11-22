import sqlite3


class Wrapper:
    def __init__(self):
        self.conn = sqlite3.connect("x.db")

    def get_db_connection(self):
        return self.conn


wrapper = Wrapper()


def direct_inline(name):
    cur = sqlite3.connect("x.db").cursor()
    return cur.execute(f"SELECT * FROM users WHERE username='{name}'")  # cas A


def direct_variable(name):
    cur = sqlite3.connect("x.db").cursor()
    stmt = "SELECT * FROM users WHERE username='%s'" % name
    return cur.execute(stmt)  # cas B


def via_wrapper(name):
    cur = wrapper.get_db_connection().cursor()
    return cur.execute(f"SELECT * FROM users WHERE username='{name}'")  # cas C (comme TIWAP)
