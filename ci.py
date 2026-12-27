"""SeatLab Jenkins entry point. One workspace and cluster per build."""
from pathlib import Path
import os, re, secrets, subprocess as sp, sys, time, json
import requests
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

services=("catalog","booking","web")
tag=os.environ["TAG"]
hub=os.getenv("HUB_USER","")
if not re.fullmatch(r"[a-zA-Z0-9_.-]+",tag): raise ValueError("Invalid image tag")
if hub and not re.fullmatch("[a-z0-9][a-z0-9_-]+",hub): raise ValueError("Invalid Hub namespace")
local=os.getenv("SEAT_DRIVER","minikube")=="k3s"
project="sl-"+tag.lower()
out=Path("artifacts")
out.mkdir(exist_ok=True)
state=Path(".seat-owner")
os.environ["PREFIX"]="seatlab"
os.environ["DB_PASSWORD"]=secrets.token_hex(20)
compose=["docker","compose","--project-name",project]
k=(["docker","exec","-i","seatlab-k3s","kubectl"] if local else
   ["kubectl","--context",project])+["-n","seatlab"]
def run(*cmd,stdin=None,check=True):
    print("+"," ".join(cmd),flush=True)
    sp.run(cmd,check=check,text=True,input=stdin)
def image(s):
    return f"seatlab/{s}:{tag}"
def remote(s):
    return f"{hub}/seatlab-{s}:{tag}"
def build_one(s):
    run("docker","build","-f",s+"/Dockerfile","-t",image(s)+"-build",".")
    run("docker","run","--rm",image(s)+"-build","python","-c","import "+s+".app")
def pytest(mode):
    name="unit" if mode=="unit" else "functional"
    run(sys.executable,"-m","pytest","tests/"+name,"-q","--junitxml=artifacts/"+name+".xml")
def wait(url):
    for _ in range(90):
        try:
            if requests.get(url,timeout=5).ok: return
        except requests.RequestException: pass
        time.sleep(2)
    raise TimeoutError(url)
def apply(path):
    text=Path(path+".yaml").read_text()
    text=text.replace("/data/seatlab-pg","/data/seatlab-pg-"+tag)
    for s in services:
        text=text.replace("seatlab/"+s+":v1",remote(s) if hub else image(s))
    run(*k,"apply","-f","-",stdin=text)
def ready(name):
    run(*k,"rollout","status","deployment/"+name,"--timeout=300s")
def deploy():
    if local:
        if not hub:
            p=sp.Popen(["docker","save","--platform","linux/amd64",*[image(s) for s in services]],stdout=sp.PIPE)
            sp.run(["docker","exec","-i","seatlab-k3s","ctr","-n","k8s.io","images","import","-"],
                   stdin=p.stdout,check=True,stdout=sp.DEVNULL)
            if p.wait(): raise RuntimeError("Image export failed")
    else:
        run("minikube","start","-p",project,"--driver=docker","--cpus=2","--memory=3584mb","--keep-context")
        Path(".profile-created").write_text(project)
        run("minikube","-p",project,"addons","enable","metrics-server")
        if not hub:
            for s in services: run("minikube","-p",project,"image","load",image(s))
    run(*k,"create","namespace","seatlab")
    state.write_text(tag)
    run(*k,"label","ns","seatlab","seatlab-build="+tag)
    for name in ["db","grafana"]:
        secret={"apiVersion":"v1","kind":"Secret","metadata":{"name":name},
                "stringData":{"password":secrets.token_hex(20)}}
        run(*k,"create","-f","-",stdin=json.dumps(secret))
    apply("k8s/storage")
    for s in ["database",*services]:
        apply("k8s/"+s)
        ready(s)
    run(*k,"get","deploy,svc,pvc,pods")
    if os.getenv("RUN_LOAD")!="yes": apply("k8s/hpa")

@contextmanager
def endpoint(s,port,nodeport):
    ip=sp.check_output(
        ["minikube","-p",project,"ip"],
        text=True
    ).strip()

    ports={
        "web":30080,
        "prometheus":30090,
        "grafana":30300
    }

    print("Minikube IP:",ip,flush=True)
    yield f"http://{ip}:{ports[s]}"

def monitor():
    cfg=[p for p in Path("monitor").iterdir() if p.is_file() and p.name not in ("access.yaml","monitoring.yaml")]
    config={"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"monitoring"},
            "data":{p.name:p.read_text(encoding="utf-8") for p in cfg}}
    run(*k,"create","-f","-",stdin=json.dumps(config))
    apply("monitor/access")
    apply("monitor/monitoring")
    for s in ["observer","prometheus","grafana"]: ready(s)
    with endpoint("web",8080,18781) as url:
        wait(url+"/ready")
        assert len(requests.get(url+"/api/sessions",timeout=8).json())==6
    with endpoint("prometheus",9090,18782) as url:
        wait(url+"/-/ready")
        for _ in range(30):
            data=requests.get(url+"/api/v1/query",params={"query":"up"},timeout=8).json()
            results=data["data"]["result"]
            if len(results)>=5 and all(x["value"][1]=="1" for x in results): break
            time.sleep(3)
        else: raise RuntimeError("Prometheus targets unavailable")
        (out/"targets.json").write_text(json.dumps(data,indent=2))
        print("Healthy targets",len(results))
    run(*k,"get","deploy,pods,hpa")
def cleanup():
    run(*compose,"down","-v")
    if state.exists() and state.read_text()==tag:
        identity=sp.check_output(k+["get","namespace","seatlab","-o","jsonpath={.metadata.labels.seatlab-build}"],text=True)
        if identity!=tag: raise RuntimeError("Namespace belongs to another run")
        run(*k,"delete","namespace","seatlab","--timeout=240s")
        run(*k,"delete","pv","seatlab-pg","--ignore-not-found")
        state.unlink()
    if not local and Path(".profile-created").exists() and Path(".profile-created").read_text()==project:
        run("minikube","delete","-p",project)
    for s in services:
        if local: run("docker","exec","seatlab-k3s","crictl","rmi",remote(s) if hub else image(s),check=False)
        for ref in [image(s),image(s)+"-build"]+([remote(s)] if hub else []):
            run("docker","image","rm",ref,check=False)
action=sys.argv[1]
if action=="check":
    run("git","status","--short","--branch")
    run("git","log","-1","--oneline")
elif action=="build":
    with ThreadPoolExecutor(2) as pool: list(pool.map(build_one,services))
elif action=="unit": pytest("unit")
elif action=="images":
    for s in services:
        run("docker","tag",image(s)+"-build",image(s))
elif action=="publish":
    assert hub
    for s in services:
        run("docker","tag",image(s),remote(s))
        run("docker","push",remote(s))
elif action=="functional":
    try:
        run(*compose,"up","-d","--no-build")
        os.environ["WEB_URL"]="http://127.0.0.1:18780"
        wait(os.environ["WEB_URL"]+"/ready")
        for _ in range(60):
            try:
                r=requests.get(
                    "http://127.0.0.1:4444/status",
                    timeout=3
                )
                if r.json()["value"]["ready"]:
                    break
            except Exception:
                pass
            time.sleep(2)
        else:
            raise RuntimeError("Selenium not ready")
        for _ in range(60):
            try:
                r=requests.get(
                    "http://127.0.0.1:4444/status",
                    timeout=3
                )
                if r.json()["value"]["ready"]:
                    break
            except Exception:
                pass
            time.sleep(2)
        else:
            raise RuntimeError("Selenium not ready")
        pytest("functional")
        run(sys.executable,"tests/race.py")
    finally: run(*compose,"down","-v")
elif action=="deploy": deploy()
elif action=="monitor": monitor()
elif action=="experiment":
    with endpoint("web",8080,18781) as url:
        os.environ["WEB_URL"]=url
        os.environ["KUBECTL"]=" ".join(k[:-2])
        wait(url+"/ready")
        run(sys.executable,"tests/experiment.py","resilience")
        run(sys.executable,"tests/experiment.py")
elif action=="cleanup": cleanup()
else: raise ValueError("Unknown action")
