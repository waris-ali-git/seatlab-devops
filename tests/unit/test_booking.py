from unittest.mock import patch
from booking.app import app
import pytest
c = app.test_client()

@pytest.mark.parametrize("body",[{},{"id":True,"attendee":"ABC"},
    {"id":1,"attendee":"@"},{"id":2,"attendee":"x"*25},[1]])
def test_reject_bad_input(body):
    assert c.post("/reserve",json=body).status_code==400

@patch("booking.app.requests.get")
def test_unknown(get):
    get.return_value.status_code=404
    assert c.post("/reserve",json={"id":42,"attendee":"LAB"}).status_code==404

@pytest.mark.parametrize("count,exists,code",[(12,False,409),(1,True,409),(11,False,201)])
@patch("booking.app.requests.get")
@patch("booking.app.db")
def test_claim(db,get,count,exists,code):
    get.return_value.json.return_value={"capacity":12,"title":"Test"}
    sql=db.return_value.__enter__.return_value.execute
    sql.return_value.fetchone.return_value=(count,exists)
    r=c.post("/reserve",json={"id":3,"attendee":"LAB"})
    assert r.status_code==code
    assert any("INSERT" in call.args[0] for call in sql.call_args_list)==(code==201)
