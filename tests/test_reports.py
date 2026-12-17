from datetime import timedelta

from app import auth, reports
from conftest import csrf
from scripts.seed_demo import add_report_examples


def add_message(db, branch, question, created, rating=None, pending_at=None):
    patient = db.execute("INSERT INTO patients(branch_id,name,email) VALUES (%s,'Demo','demo@example.invalid') "
                         "RETURNING id", (branch,)).fetchone()["id"]
    message = db.execute("INSERT INTO messages(branch_id,patient_id,question,answer,language,is_urgent,status,"
                         "rating,created_at) VALUES (%s,%s,%s,'Demo','en',false,%s,%s,%s) RETURNING id",
                         (branch, patient, question, "pending" if pending_at else "answered", rating, created)).fetchone()
    if pending_at:
        db.execute("INSERT INTO pending_questions(branch_id,message_id,created_at) VALUES (%s,%s,%s)",
                   (branch, message["id"], pending_at))


def test_report_access(clinics):
    client, db, tokens, ids = clinics
    url = "/head-office/reports"
    def redirected():
        page = client.get(url, follow_redirects=False)
        assert page.status_code == 303 and page.headers["location"] == "/login"

    redirected()
    chat = "/chat/" + tokens[0]
    client.post(chat + "/start", data=dict(csrf=csrf(client.get(chat)), name="Demo", email="demo@example.invalid"))
    redirected()
    key = csrf(client.get("/login"))
    dashboard = client.post("/login", data=dict(csrf=key, username=tokens[0], password=tokens[0]))
    assert url not in dashboard.text
    assert client.get(url).status_code == 403
    username = "hq-" + tokens[0]
    db.execute("INSERT INTO users(username,role,password_hash) VALUES (%s,'head_office',%s)",
               (username, auth.passwords.hash(username)))
    dashboard = client.post("/login", data=dict(csrf=csrf(dashboard), username=username, password=username))
    assert url in dashboard.text
    page = client.get(url)
    assert page.status_code == 200 and len(page.context["rows"]) >= 8 * len(ids)
    assert sum(row["branch_id"] == ids[0] for row in page.context["rows"]) == 8
    assert "Top 5 unanswered questions" in page.text
    assert client.get(url + "?weeks=1").context["weeks"] == 1
    assert client.get(url + "?weeks=0").status_code == 422


def test_weekly_counts_and_ist_boundary(clinics):
    _, db, tokens, (active, second) = clinics
    idle = db.execute("INSERT INTO branches(name,phone,chat_token) VALUES ('Idle','555',%s) RETURNING branch_id",
                      ("idle-" + tokens[0],)).fetchone()["branch_id"]
    monday = db.execute("SELECT date_trunc('week', now() AT TIME ZONE 'Asia/Kolkata') "
                        "AT TIME ZONE 'Asia/Kolkata' AS start").fetchone()["start"]
    sunday = monday - timedelta(seconds=1)
    add_message(db, active, "First?", sunday, "bad", monday)
    add_message(db, active, "Second?", monday, "good")
    add_message(db, second, "Third?", monday, pending_at=monday)
    rows = reports.weekly_branch_stats(2)
    assert [r["week_start"] for r in rows] == sorted((r["week_start"] for r in rows), reverse=True)
    for branch, expected in [(active, [(1, 1, 0, 1), (1, 0, 1, 0)]),
                             (second, [(1, 0, 0, 1), (0, 0, 0, 0)]),
                             (idle, [(0, 0, 0, 0), (0, 0, 0, 0)])]:
        branch_rows = [r for r in rows if r["branch_id"] == branch]
        assert [tuple(r[k] for k in ("questions","good","bad","pending")) for r in branch_rows] == expected
        assert all(r["week_start"].weekday() == 0 and r["week_end"].weekday() == 6 for r in branch_rows)


def test_top_five(clinics):
    _, db, names, (first, second) = clinics
    now = db.execute("SELECT now() AS t").fetchone()["t"]
    for branch, q in [(first, "  Which gate? "), (second, "WHICH GATE?\t"), (second, "Which gate?")]:
        add_message(db, branch, q, now, pending_at=now)
    for i in range(6):
        created = now - timedelta(days=i+1)
        add_message(db, first, f"Question {i}?", created, pending_at=created)
    rows = reports.top_pending_questions()
    assert len(rows) == 5
    assert rows[0] == dict(question="Which gate?", occurrences=3, branches=sorted(names))
    assert [r["question"] for r in rows[1:]] == [f"Question {i}?" for i in range(4)]


def test_report_seed_can_run_twice(clinics):
    _, db, _, ids = clinics
    for _ in range(2):
        for branch in ids:
            add_report_examples(db, branch)
    for branch in ids:
        rows = [r for r in reports.weekly_branch_stats(2) if r["branch_id"] == branch]
        assert [(r["questions"], r["good"], r["bad"], r["pending"]) for r in rows] == [
            (2, 0, 1, 1), (1, 1, 0, 0)]
