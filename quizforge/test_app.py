import io

import pytest

import app as quizforge


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("QUIZFORGE_AI_PROVIDER", "demo")
    monkeypatch.setenv("QUIZFORGE_ADMIN_PASSWORD", "teacher-secret")
    monkeypatch.setattr(quizforge, "DB_PATH", str(tmp_path / "test.db"))
    quizforge.init_db()
    quizforge.app.config.update(TESTING=True)
    with quizforge.app.test_client() as test_client:
        yield test_client


def login_student(client, username="Siva Kumar", roll_number="12345"):
    return client.post("/api/auth/login", json={"username": username, "rollNumber": roll_number})


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_frontend_and_static_assets_are_served(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b'/static/styles.css' in page.data
    assert b'/static/app.js' in page.data
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_student_login_validation_and_session(client):
    # Unauthenticated access is blocked
    assert client.post("/api/quizzes", data={"topic": "DBMS"}).status_code == 401
    assert client.get("/api/auth/me").get_json()["authenticated"] is False

    # Missing fields rejected
    bad = client.post("/api/auth/login", json={"username": "", "rollNumber": "12345"})
    assert bad.status_code == 400
    bad_roll = client.post("/api/auth/login", json={"username": "Siva", "rollNumber": "!"})
    assert bad_roll.status_code == 400

    # Valid login creates student & sets session
    res = login_student(client, "Siva Kumar", "22cs101")
    assert res.status_code == 200
    body = res.get_json()
    assert body["authenticated"] is True
    assert body["student"]["username"] == "Siva Kumar"
    assert body["student"]["rollNumber"] == "22CS101"

    # Session persists across requests
    me = client.get("/api/auth/me").get_json()
    assert me["authenticated"] is True
    assert me["student"]["rollNumber"] == "22CS101"

    # Logout clears session
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").get_json()["authenticated"] is False

    # Mismatched username for existing roll number rejected
    mismatch = login_student(client, "Another Student", "22CS101")
    assert mismatch.status_code == 409


def test_admin_login_protection(client):
    assert client.post("/api/auth/admin", json={"password": "wrong"}).status_code == 401
    ok = client.post("/api/auth/admin", json={"password": "teacher-secret"})
    assert ok.status_code == 200
    assert ok.get_json()["isAdmin"] is True
    assert client.get("/api/auth/me").get_json()["isAdmin"] is True


def _demo_answers_for(difficulty):
    bank = quizforge.DemoProvider.DBMS_QUESTIONS_BY_DIFFICULTY[difficulty]
    return {f"q{idx}": q["answer"] for idx, q in enumerate(bank, 1)}


def test_generate_and_submit_dbms_quiz(client):
    assert login_student(client).status_code == 200
    response = client.post("/api/quizzes", data={
        "topic": "DBMS",
        "difficulty": "Moderate",
        "count": "10",
        "types": ["mcq", "true_false", "short_answer"],
    })
    assert response.status_code == 200
    quiz = response.get_json()
    assert quiz["difficulty"] == "Moderate"
    assert quiz["shareUrl"] == f"/?quiz_id={quiz['quizId']}"
    assert len(quiz["questions"]) == 10
    # Ensure answers and explanations are not leaked before submission
    assert all("answer" not in q and "explanation" not in q for q in quiz["questions"])

    answers = _demo_answers_for("Moderate")
    submitted = client.post(f"/api/quizzes/{quiz['quizId']}/submit", json={"answers": answers})
    assert submitted.status_code == 200
    result = submitted.get_json()
    assert result["objectiveTotal"] == 9
    assert result["score"] == 9
    assert result["percentage"] == 100.0


def test_difficulty_levels_and_validation(client):
    assert login_student(client).status_code == 200
    bad = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Impossible", "count": "10"})
    assert bad.status_code == 400

    easy = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Easy", "count": "10"})
    hard = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Hard", "count": "10"})
    assert easy.status_code == 200
    assert hard.status_code == 200
    assert easy.get_json()["difficulty"] == "Easy"
    assert hard.get_json()["difficulty"] == "Hard"
    assert easy.get_json()["questions"][0]["prompt"] != hard.get_json()["questions"][0]["prompt"]


def test_shared_quiz_link_independent_attempts(client):
    # Student A creates quiz
    assert login_student(client, "Student A", "ROLL001").status_code == 200
    created = client.post("/api/quizzes", data={
        "topic": "DBMS",
        "difficulty": "Hard",
        "count": "10",
        "types": ["mcq", "true_false", "short_answer"],
    }).get_json()
    quiz_id = created["quizId"]

    # Student A submits all correct
    sub_a = client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": _demo_answers_for("Hard")}).get_json()
    assert sub_a["score"] == 9

    # Student B logs in and opens the shared quiz
    client.post("/api/auth/logout")
    assert login_student(client, "Student B", "ROLL002").status_code == 200
    fetched = client.get(f"/api/quizzes/{quiz_id}")
    assert fetched.status_code == 200
    shared = fetched.get_json()
    assert shared["questions"] == created["questions"]
    assert shared["difficulty"] == "Hard"

    # Student B submits wrong answers -> independent attempt, original quiz unchanged
    sub_b = client.post(f"/api/quizzes/{quiz_id}/submit", json={"answers": {"q1": "Wrong"}}).get_json()
    assert sub_b["score"] == 0

    # Student B cannot delete Student A's quiz
    assert client.delete(f"/api/quizzes/{quiz_id}").status_code == 403


def test_student_history_and_privacy_isolation(client):
    # Student A creates and submits a quiz
    assert login_student(client, "Alice", "CS101").status_code == 200
    quiz = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Easy", "count": "10"}).get_json()
    res_a = client.post(f"/api/quizzes/{quiz['quizId']}/submit", json={"answers": _demo_answers_for("Easy")}).get_json()
    assert res_a["username"] == "Alice"
    assert res_a["rollNumber"] == "CS101"
    assert res_a["difficulty"] == "Easy"
    assert res_a["totalQuestions"] == 10
    assert res_a["totalMarks"] == 9
    assert res_a["obtainedMarks"] == 9
    assert res_a["wrongAnswers"] == 0
    assert res_a["performanceMessage"] == "Outstanding!"

    my_a = client.get("/api/my-results").get_json()
    assert my_a["summary"]["totalAttempts"] == 1
    assert my_a["summary"]["highestPercentage"] == 100.0
    assert my_a["summary"]["createdQuizzesCount"] == 1
    assert client.get(f"/api/my-results/{res_a['attemptId']}").status_code == 200

    # Student B logs in and should NOT see Alice's attempts or attempt detail
    client.post("/api/auth/logout")
    assert login_student(client, "Bob", "CS102").status_code == 200
    my_b = client.get("/api/my-results").get_json()
    assert my_b["summary"]["totalAttempts"] == 0
    assert client.get(f"/api/my-results/{res_a['attemptId']}").status_code == 404


def test_admin_dashboard_access_and_filters(client):
    # Two students complete quizzes at different difficulties
    assert login_student(client, "Siva Kumar", "12345").status_code == 200
    q_easy = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Easy", "count": "10"}).get_json()
    res_siva = client.post(f"/api/quizzes/{q_easy['quizId']}/submit", json={"answers": _demo_answers_for("Easy")}).get_json()

    client.post("/api/auth/logout")
    assert login_student(client, "Anita Rao", "67890").status_code == 200
    q_hard = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Hard", "count": "10"}).get_json()
    client.post(f"/api/quizzes/{q_hard['quizId']}/submit", json={"answers": {"q1": "Wrong"}})

    # Regular student cannot access admin dashboard
    assert client.get("/api/admin/dashboard").status_code == 403

    # Admin logs in
    assert client.post("/api/auth/admin", json={"password": "teacher-secret"}).status_code == 200
    dash = client.get("/api/admin/dashboard").get_json()
    assert dash["summary"]["totalStudents"] == 2
    assert dash["summary"]["totalAttempts"] == 2
    assert dash["summary"]["highestPercentage"] == 100.0
    assert dash["summary"]["averagePercentage"] == 50.0
    assert len(dash["results"]) == 2
    assert len(dash["students"]) == 2

    # Filters: roll_number, username, topic, difficulty, date
    by_roll = client.get("/api/admin/dashboard?roll_number=12345").get_json()
    assert len(by_roll["results"]) == 1
    assert by_roll["results"][0]["username"] == "Siva Kumar"

    by_user = client.get("/api/admin/dashboard?username=anita").get_json()
    assert len(by_user["results"]) == 1
    assert by_user["results"][0]["rollNumber"] == "67890"

    by_diff = client.get("/api/admin/dashboard?difficulty=Hard").get_json()
    assert len(by_diff["results"]) == 1
    assert by_diff["results"][0]["difficulty"] == "Hard"

    by_topic = client.get("/api/admin/dashboard?topic=DBMS").get_json()
    assert len(by_topic["results"]) == 2

    today = res_siva["completedAt"][:10]
    by_date = client.get(f"/api/admin/dashboard?date={today}").get_json()
    assert len(by_date["results"]) == 2

    # Invalid filter rejected
    assert client.get("/api/admin/dashboard?difficulty=Ultra").status_code == 400
    assert client.get("/api/admin/dashboard?date=not-a-date").status_code == 400


def test_frontend_routes_and_relational_persistence(client):
    assert client.get("/").status_code == 200
    assert client.get("/?quiz_id=abc123").status_code == 200
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200

    cfg = client.get("/api/config").get_json()
    assert cfg["difficultyLevels"] == ["Easy", "Moderate", "Hard"]
    assert cfg["adminConfigured"] is True

    assert login_student(client, "Priya", "22CS202").status_code == 200
    quiz = client.post("/api/quizzes", data={"topic": "DBMS", "difficulty": "Moderate", "count": "10"}).get_json()
    sub = client.post(f"/api/quizzes/{quiz['quizId']}/submit", json={"answers": _demo_answers_for("Moderate")}).get_json()

    con = quizforge.db()
    fk_status = con.execute("PRAGMA foreign_keys").fetchone()[0]
    q_count = con.execute("SELECT COUNT(*) FROM questions WHERE quiz_id = ?", (quiz["quizId"],)).fetchone()[0]
    aa_count = con.execute("SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?", (sub["attemptId"],)).fetchone()[0]
    con.close()
    assert fk_status == 1
    assert q_count == 10
    assert aa_count == 10


def test_invalid_count_is_bad_request(client):
    assert login_student(client).status_code == 200
    response = client.post("/api/quizzes", data={"topic": "DBMS", "count": "many"})
    assert response.status_code == 400
    assert "valid question count" in response.get_json()["error"]


def test_unreadable_upload_is_bad_request(client):
    assert login_student(client).status_code == 200
    response = client.post("/api/quizzes", data={
        "topic": "DBMS",
        "count": "10",
        "types": ["mcq", "true_false", "short_answer"],
        "file": (io.BytesIO(b"not a pdf"), "notes.pdf", "application/pdf"),
    })
    assert response.status_code == 400
    assert "could not be read" in response.get_json()["error"] or "readable study text" in response.get_json()["error"]
