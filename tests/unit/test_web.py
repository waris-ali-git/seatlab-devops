from unittest.mock import Mock, patch
from web.app import app
import requests
c = app.test_client()

def test_front_page():
    assert b"Reserve a workshop seat" in c.get("/").data

@patch("web.app.requests.get")
def test_counts(get):
    data=Mock()
    data.json.return_value=[{"id":1,"capacity":12},{"id":2,"capacity":10}]
    tally=Mock()
    tally.json.return_value={"1":3}
    get.side_effect=[data,tally]
    assert [x["left"] for x in c.get("/api/sessions").json]==[9,10]

@patch("web.app.requests.get",side_effect=requests.Timeout())
def test_outage(get):
    assert c.get("/api/sessions").status_code==503

@patch("web.app.requests.post")
def test_conflict(post):
    post.return_value.status_code=409
    post.return_value.json.return_value={"message":"full"}
    assert c.post("/api/reserve",json={"id":1}).status_code==409
