import os
import requests
from flask import request, render_template
from common import app_for, run

app = app_for("web")
catalog = os.getenv("CATALOG","http://catalog:8080")
booking = os.getenv("BOOKING","http://booking:8080")

@app.get("/ready")
def ready():
    for url in (catalog,booking):
        requests.get(url+"/ready", timeout=2).raise_for_status()
    return "ready"

@app.get("/")
def index():
    return render_template("index.html",version=os.getenv("RELEASE","v1"))

@app.get("/api/sessions")
def sessions():
    data = requests.get(catalog+"/sessions",params={"q":request.args.get("q","")},timeout=5)
    data.raise_for_status()
    tally = requests.get(booking+"/counts",timeout=5)
    tally.raise_for_status()
    counts = tally.json()
    result = data.json()
    for item in result:
        item["left"] = item["capacity"] - counts.get(str(item["id"]),0)
    return result

@app.post("/api/reserve")
def reserve():
    r = requests.post(booking+"/reserve",json=request.get_json(silent=True) or {},timeout=7)
    return r.json(),r.status_code

if __name__ == "__main__":
    run(app)
