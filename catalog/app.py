from common import app_for, run
from flask import request

app = app_for("catalog")
sessions = [
    ("Container basics", "Docker", "Mon", "09:00", "Lab 2"),
    ("Build a pipeline", "Jenkins", "Tue", "11:00", "Lab 1"),
    ("Scale a service", "Kubernetes", "Wed", "14:00", "Lab 3"),
    ("Instrument an API", "Prometheus", "Thu", "09:00", "Lab 2"),
    ("Design a dashboard", "Grafana", "Thu", "14:00", "Lab 1"),
    ("Restore a database", "PostgreSQL", "Fri", "11:00", "Lab 3")]
items = {n:dict(id=n, title=t, topic=k, day=d, time=h, room=r, capacity=12)
         for n,(t,k,d,h,r) in enumerate(sessions,1)}

@app.get("/sessions")
def listing():
    q = request.args.get("q","").casefold().strip()
    return [s for s in items.values()
            if q in (s["topic"]+" "+s["title"]).casefold()]

@app.get("/sessions/<int:sid>")
def detail(sid):
    if sid not in items:
        return {"message":"Unknown workshop."},404
    return items[sid]

@app.get("/ready")
def ready():
    return "ready"

if __name__ == "__main__":
    run(app)
