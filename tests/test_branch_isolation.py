from conftest import csrf


def test_staff_cannot_read_change_or_delete_another_branch_item(clinics):
    client, db, tokens, ids = clinics
    item = db.execute("INSERT INTO knowledge(branch_id,scope,title,body) VALUES (%s,'branch','Private fee','750') RETURNING id",
                      (ids[1],)).fetchone()["id"]
    page = client.post("/login", data=dict(username=tokens[0], password=tokens[0], csrf=csrf(client.get("/login"))))
    key = csrf(page)
    assert "Private fee" not in client.get("/knowledge").text
    assert client.post("/knowledge/save", data=dict(csrf=key,item_id=item,title="Changed",body="Changed")).status_code == 404
    assert client.post(f"/knowledge/{item}/delete", data=dict(csrf=key)).status_code == 404
    assert db.execute("SELECT title FROM knowledge WHERE id=%s",(item,)).fetchone()["title"] == "Private fee"


def test_patient_session_belongs_to_one_branch(clinics):
    client, _, tokens, _ = clinics
    key = csrf(client.get("/chat/" + tokens[0]))
    assert client.post(f"/chat/{tokens[0]}/start", data=dict(csrf=key,name="Demo",email="demo@example.invalid")).status_code == 200
    assert client.post(f"/chat/{tokens[1]}/ask", data=dict(csrf=key,question="Clinic hours?")).status_code == 403
