from catalog.app import app
c = app.test_client()

def test_all_workshops():
    rows = c.get("/sessions").json
    assert len(rows)==6 and len({s["id"] for s in rows})==6

def test_filter():
    assert c.get("/sessions?q=kUbEr").json[0]["title"]=="Scale a service"

def test_missing():
    assert c.get("/sessions/77").status_code==404

def test_capacity():
    assert c.get("/sessions/1").json["capacity"]==12
