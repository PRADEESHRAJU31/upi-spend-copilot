import sqlite3

def connect():
    con = sqlite3.connect("memory.db")
    con.execute("CREATE TABLE IF NOT EXISTS rules (merchant TEXT PRIMARY KEY, category TEXT)")
    return con

def rules():
    with connect() as con:
        return dict(con.execute("SELECT merchant, category FROM rules"))

def remember(merchant, category):
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO rules VALUES (?, ?)", (merchant, category))

def rate(utr, worth):
    with connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS ratings (utr TEXT PRIMARY KEY, worth INTEGER)")
        con.execute("INSERT OR REPLACE INTO ratings VALUES (?, ?)", (utr, worth))

def ratings():
    with connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS ratings (utr TEXT PRIMARY KEY, worth INTEGER)")
        return dict(con.execute("SELECT utr, worth FROM ratings"))
