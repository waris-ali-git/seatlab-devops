import os
import re
import psycopg
import requests
from common import app_for, run
from flask import request

app = app_for("booking")
catalog = os.getenv("CATALOG","http://catalog:8080")
def db():
    return psycopg.connect(connect_timeout=3)

def init():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS reservations (
          session_id integer NOT NULL, attendee text NOT NULL,
          created_at timestamptz DEFAULT now(),
          PRIMARY KEY (session_id,attendee))""")

@app.errorhandler(psycopg.Error)
def db_error(error):
    return {"message":"Database unavailable."},503

@app.get("/ready")
def ready():
    with db() as c:
        c.execute("SELECT 1 FROM reservations LIMIT 1")
    return "ready"

@app.get("/counts")
def counts():
    with db() as c:
        rows = c.execute("SELECT session_id, count(*) FROM reservations GROUP BY 1")
        return {str(s):n for s,n in rows}

@app.post("/reserve")
def reserve():
    data = request.get_json(silent=True) or {}
    if not isinstance(data,dict):
        return {"message":"Expected a reservation."},400
    sid = data.get("id")
    who = data.get("attendee")
    if type(sid) is not int or not 1 <= sid <= 999:
        return {"message":"Select a workshop."},400
    if not isinstance(who,str) or not re.fullmatch(r"[A-Za-z0-9-]{3,24}",who):
        return {"message":"Use 3 to 24 letters, digits or hyphens."},400
    item = requests.get(f"{catalog}/sessions/{sid}",timeout=4)
    if item.status_code == 404:
        return {"message":"Unknown workshop."},404
    item.raise_for_status()
    with db() as c:
        # Serialize writes per workshop across all replicas.
        c.execute("SELECT pg_advisory_xact_lock(%s)", (sid,))
        n,duplicate = c.execute("""SELECT count(*),bool_or(attendee=%s)
            FROM reservations WHERE session_id=%s""",(who.upper(),sid)).fetchone()
        if duplicate:
            return {"message":"You already have a seat in this workshop."},409
        if n >= item.json()["capacity"]:
            return {"message":"This workshop is full."},409
        c.execute("INSERT INTO reservations(session_id,attendee) VALUES (%s,%s)",
                  (sid,who.upper()))
    return {"message":"Seat confirmed for "+item.json()["title"]+"."},201

if __name__ == "__main__":
    init()
    run(app)
