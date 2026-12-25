from pathlib import Path
from flask import Flask, Response
import requests

app=Flask(__name__)
root=Path("/var/run/secrets/kubernetes.io/serviceaccount")
def read(endpoint):
    r=requests.get("https://kubernetes.default.svc"+endpoint,
        headers={"Authorization":"Bearer "+(root/"token").read_text()},
        timeout=3,verify=str(root/"ca.crt"))
    r.raise_for_status()
    return r.json()["items"]

def number(q):
    for suffix,k in {"Ki":1024,"Mi":1024**2,"Gi":1024**3,
                     "n":1e-9,"u":1e-6,"m":1e-3}.items():
        if q.endswith(suffix):
            return float(q[:-len(suffix)])*k
    return float(q)

@app.get("/metrics")
def collect():
    pods=read("/api/v1/namespaces/seatlab/pods")
    metrics=read("/apis/metrics.k8s.io/v1beta1/namespaces/seatlab/pods")
    by_name={m["metadata"]["name"]:m["containers"] for m in metrics}
    lines=[]
    for p in pods:
        meta=p["metadata"]
        name=meta["name"]
        service=meta["labels"].get("app")
        if service not in {"booking","web","catalog","database"}:
            continue
        labels='pod="'+name+'",service="'+service+'"'
        ready=any(c["type"]=="Ready" and c["status"]=="True"
                  for c in p["status"].get("conditions",[]))
        restarts=sum(c["restartCount"] for c in p["status"].get("containerStatuses",[]))
        lines.extend([f"seat_ready{{{labels}}} {int(ready)}",
                      f"seat_restarts{{{labels}}} {restarts}"])
        if name in by_name:
            for key in ("cpu","memory"):
                value=sum(number(c["usage"][key]) for c in by_name[name])
                lines.append(f"seat_{key}{{{labels}}} {value}")
    return Response("\n".join(lines)+"\n",content_type="text/plain; version=0.0.4")
from waitress import serve
serve(app,port=8081)
