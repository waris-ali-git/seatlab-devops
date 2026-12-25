import os, uuid, pytest
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.chrome.service import Service

out=Path("artifacts")
out.mkdir(exist_ok=True)
base=os.getenv("WEB_URL","http://127.0.0.1:18780")

@pytest.fixture(scope="module")
def browser():
    options=webdriver.ChromeOptions()
    for x in ("--headless=new","--window-size=1180,930","--disable-gpu",
              "--disable-dev-shm-usage","--disable-background-networking"):
        options.add_argument(x)
    if os.getenv("CHROME_BIN"):
        options.binary_location=os.environ["CHROME_BIN"]
    driver=webdriver.Chrome(service=Service(os.getenv("CHROMEDRIVER")),options=options)
    yield driver
    driver.quit()

@pytest.fixture
def page(browser,request):
    try:
        browser.get(base)
        WebDriverWait(browser,20).until(lambda d:len(d.find_elements(By.TAG_NAME,"article"))==6)
        yield browser
    finally:
        if getattr(request.node,"failed",True):
            browser.save_screenshot(str(out/(request.node.name+"-failure.png")))

def submit(page,expected):
    page.find_element(By.CSS_SELECTOR,"#session-3 button").click()
    WebDriverWait(page,12).until(lambda d:expected in d.find_element(By.ID,"status").text)

def test_catalog(page):
    assert "Scale a service" in page.find_element(By.ID,"session-3").text
    page.save_screenshot(str(out/"workshops.png"))

def test_invalid_code(page):
    submit(page,"Use 3 to 24")
    page.save_screenshot(str(out/"validation.png"))

def test_booking(page):
    def remaining():
        return int(page.find_element(By.CSS_SELECTOR,"#session-3 .left").text.split()[0])
    before=remaining()
    page.find_element(By.ID,"attendee").send_keys("LAB-"+uuid.uuid4().hex[:5].upper())
    submit(page,"Seat confirmed")
    assert remaining()==before-1
    page.save_screenshot(str(out/"confirmed.png"))
    submit(page,"already have a seat")
    assert remaining()==before-1
    page.save_screenshot(str(out/"duplicate.png"))
    page.refresh()
    WebDriverWait(page,10).until(lambda d:d.find_elements(By.CSS_SELECTOR,"#session-3 .left"))
    assert remaining()==before-1
