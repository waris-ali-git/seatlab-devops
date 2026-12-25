"""Selenium smoke checks and screenshots for dashboards, reports and lab output."""
from pathlib import Path
import os, sys, time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.service import Service
out=Path("artifacts").resolve()
out.mkdir(exist_ok=True)
options=webdriver.ChromeOptions()
for x in ("--headless=new","--disable-gpu","--disable-background-networking",
          "--window-size=1350,1100","--disable-dev-shm-usage"):
    options.add_argument(x)
if os.getenv("CHROME_BIN"): options.binary_location=os.environ["CHROME_BIN"]
driver=webdriver.Chrome(options=options,service=Service(os.getenv("CHROMEDRIVER")))
def capture(name,url,width,height,match="",wait=1):
    driver.set_window_size(width,height)
    driver.get(url)
    if match:
        WebDriverWait(driver,55).until(lambda d:match.lower() in d.find_element(By.TAG_NAME,"body").text.lower())
    time.sleep(wait)
    print(name,driver.title,driver.find_element(By.TAG_NAME,"body").text[:230],flush=True)
    driver.save_screenshot(str(out/(name+".png")))
try:
    for target in sys.argv[1:]:
        if target=="grafana":
            url=os.getenv("GRAFANA_URL","http://127.0.0.1:18783")
            period=os.getenv("PERIOD","from=now-10m&to=now")
            capture("grafana",url+"/d/seatlab/workload?orgId=1&"+period+
                "&timezone=utc&kiosk&theme=light",1420,1470,"Ready replicas",8)
        elif target=="prometheus":
            url=os.getenv("PROM_URL","http://127.0.0.1:18782")
            capture("prometheus",url+"/targets",1340,1000,"workshops",2)
        elif target=="release":
            capture("release",os.getenv("WEB_URL","http://127.0.0.1:18781"),1180,930,"workshops.",1)
        elif target.endswith(".html"):
            capture(target[:-5],(out/target).as_uri(),1300,1050,"requests",2)
        elif target.endswith(".txt") or target.endswith(".log"):
            path=out/target
            lines=path.read_text(encoding="utf-8").expandtabs().strip().splitlines()
            capture(path.stem,path.as_uri(),max(680,round(max(map(len,lines))*8+55)),
                    max(370,len(lines)*16+170),"",.2)
finally:
    driver.quit()
