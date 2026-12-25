from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import os, requests, uuid

base=os.getenv("WEB_URL","http://127.0.0.1:18780")
prefix=uuid.uuid4().hex[:6]
def reserve(i):
    r=requests.post(base+"/api/reserve",json={"id":6,"attendee":prefix+str(i)},timeout=15)
    return r.status_code
def left():
    return requests.get(base+"/api/sessions",timeout=10).json()[5]["left"]
n=left()
assert n==12, "Requires a fresh sixth workshop"
with ThreadPoolExecutor(8) as pool:
    same=Counter(pool.map(reserve,[0]*8))
    assert same=={201:1,409:7}, same
    print("Eight concurrent requests, same code:",dict(same))
    others=Counter(pool.map(reserve,range(1,17)))
    print("Sixteen more requests, distinct codes:",dict(others))
    assert others=={201:11,409:5} and left()==0
print("Capacity 12, available seats after test:",left())
