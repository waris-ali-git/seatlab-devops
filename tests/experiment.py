"""Run only in the dedicated seatlab namespace. Start with one web replica and no HPA."""
import csv, json, os, shlex, subprocess as sp, sys, threading, time
from pathlib import Path
from datetime import datetime, timezone
import requests

base=os.getenv("WEB_URL","http://127.0.0.1:18781")
k=shlex.split(os.getenv("KUBECTL","kubectl"))+["-n","seatlab"]
out=Path("artifacts")
out.mkdir(exist_ok=True)
def command(*args,check=True,stdin=None):
    r=sp.run(k+list(args),text=True,input=stdin,capture_output=True,timeout=140)
    if check and r.returncode: raise RuntimeError(r.stderr)
    return r.stdout.strip()
def get(resource):
    return json.loads(command("get",resource,"-o","json"))
def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def record(label):
    status=get("deployment/web")["status"]
    row=[now(),label,status.get("replicas",0),status.get("readyReplicas",0)]
    cpu=[]
    for line in command("top","pod","-l","app=web","--no-headers",check=False).splitlines():
        data=line.split()
        if len(data)==3 and data[1].endswith("m"):
            cpu.append((int(data[1][:-1]),int(data[2].removesuffix("Mi"))))
    row += [sum(c[i] for c in cpu) if cpu else "" for i in range(2)]
    hpa=command("get","hpa","web","--no-headers",check=False)
    row.append(hpa)
    with (out/"samples.csv").open("a",newline="") as f: csv.writer(f).writerow(row)
    print(*row,flush=True)
    return row

def phase(label,users,seconds):
    prefix=str(out/label)
    with open(prefix+".log","w") as log:
        p=sp.Popen([sys.executable,"-m","locust","-f","tests/load.py","--headless",
            "-u",str(users),"-r","4","-t",str(seconds)+"s","--host",base,
            "--csv",prefix,"--only-summary","--html",prefix+".html"],
            stdout=log,stderr=sp.STDOUT)
        while p.poll() is None:
            record(label)
            time.sleep(5)
    if not Path(prefix+"_stats.csv").exists(): raise RuntimeError("See "+prefix+".log")
    result=list(csv.DictReader(open(prefix+"_stats.csv")))[-1]
    print(label,result,flush=True)
    if p.returncode!=0: print("Load failures recorded",flush=True)

def load():
    (out/"samples.csv").write_text("utc,phase,pods,ready,cpu_m,memory_Mi,hpa\n")
    assert get("deployment/web")["spec"]["replicas"]==1
    assert not command("get","hpa","web","--no-headers",check=False)
    phase("normal",1,30)
    phase("ramp",5,30)
    phase("fixed",16,45)
    print(command("apply","-f","-",stdin=Path("k8s/hpa.yaml").read_text()),flush=True)
    phase("scaling",16,105)
    phase("elastic",16,45)
    print(command("get","hpa","-o","wide"),flush=True)
    (out/"hpa-events.txt").write_text(command("describe","hpa","web"))
    assert get("deployment/web")["status"].get("readyReplicas",0)>1, "No scale-out"

def probe(label,action):
    results=[]
    stop=threading.Event()
    def check():
        while not stop.is_set():
            t=time.monotonic()
            try:
                r=requests.get(base+"/api/sessions",timeout=5)
                ok=r.status_code==200 and len(r.json())==6
                code=r.status_code
            except Exception:
                ok=False
                code=0
            results.append([now(),ok,code,round((time.monotonic()-t)*1000,1)])
            stop.wait(.35)
    th=threading.Thread(target=check)
    th.start()
    time.sleep(2)
    try:
        start=time.monotonic()
        action()
        duration=time.monotonic()-start
    finally:
        time.sleep(3)
        stop.set()
        th.join()
        with (out/(label+".csv")).open("w",newline="") as f:
            w=csv.writer(f)
            w.writerow(["utc","valid","status","ms"])
            w.writerows(results)
    print(label,"elapsed",round(duration,2),"s; valid",sum(r[1] for r in results),
          "of",len(results),"worst ms",max(r[3] for r in results),flush=True)
    assert results[-1][1]
def resilience():
    def pods():
        obj=json.loads(command("get","pods","-l","app=catalog","-o","json"))
        return {p["metadata"]["name"] for p in obj["items"] if
            not p["metadata"].get("deletionTimestamp") and
            any(c["type"]=="Ready" and c["status"]=="True"
                for c in p["status"].get("conditions",[]))}
    def failure():
        before=pods()
        assert len(before)==2
        victim=sorted(before)[0]
        print("Ready before:",sorted(before),"\nTerminating",victim,flush=True)
        print(command("delete","pod",victim,"--grace-period=0","--force","--wait=false"))
        for _ in range(60):
            after=pods()
            if len(after)==2 and victim not in after and after-before:
                print("Ready after:",sorted(after),flush=True)
                return
            time.sleep(1)
        raise RuntimeError("Replacement not ready")
    probe("recovery",failure)
    def roll():
        print("Before",requests.get(base+"/health",timeout=5).json())
        print(command("set","env","deployment/web","RELEASE=v2"))
        print(command("rollout","status","deployment/web","--timeout=120s"))
        status=requests.get(base+"/health",timeout=5).json()
        print("After",status,flush=True)
        assert status["version"]=="v2"
    probe("rollout",roll)
if __name__=="__main__":
    if "resilience" in sys.argv: resilience()
    else: load()
