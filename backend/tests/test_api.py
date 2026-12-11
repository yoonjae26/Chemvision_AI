"""API integration tests: auth, RBAC, chemistry endpoints, teacher → classroom → student flow."""


def test_health(client):
    r = client.get("/api/health").json()
    assert r["elements"] == 118 and r["molecules"] >= 13


def test_elements_endpoints(client):
    assert client.get("/api/v1/elements").json()["total"] == 118
    o = client.get("/api/v1/elements/8").json()
    assert o["symbol"] == "O" and o["atomic_model"]["protons"] == 8 and o["atomic_model"]["neutrons"] == 8
    assert client.get("/api/v1/elements/search", params={"q": "Natri"}).json()["items"][0]["symbol"] == "Na"
    assert client.get("/api/v1/elements/999").status_code == 404


def test_molecule_endpoints(client):
    items = client.get("/api/v1/molecules").json()["items"]
    w = next(m for m in items if m["id"] == "h2o")
    assert w["molecular_weight"] == 18.015
    s = client.get("/api/v1/molecules/h2o/structure").json()
    assert len(s["atoms"]) == 3 and len(s["bonds"]) == 2
    assert client.get("/api/v1/molecules/search", params={"q": "Nước"}).json()["items"][0]["id"] == "h2o"
    assert client.post("/api/v1/molecules/validate-formula", json={"formula": "Ca(OH)2"}).json()["valid"]
    assert client.post("/api/v1/molecules/validate-formula", json={"formula": "Ca(OH"}).status_code == 422


def test_chemistry_endpoints(client):
    r = client.post("/api/v1/chemistry/moles/from-mass", json={"formula": "H2O", "mass_g": 18}).json()
    assert r["molar_mass_g_mol"] == 18.015 and r["moles"] == 0.9992
    bad = client.post("/api/v1/chemistry/molar-mass", json={"formula": "Qq"})
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "unknown_element"
    assert client.post("/api/v1/chemistry/moles/from-mass", json={"formula": "H2O", "mass_g": -5}).status_code == 422
    assert client.post("/api/v1/chemistry/concentration", json={"volume": 500, "volume_unit": "mL", "moles": 1}).json()["concentration_mol_l"] == 2
    assert client.post("/api/v1/chemistry/equation/balance", json={"equation": "H2 + O2 -> H2O"}).json()["balanced_equation"] == "2H2 + O2 -> 2H2O"
    assert client.post("/api/v1/chemistry/concentration", json={"volume": 1, "volume_unit": "gallon", "moles": 1}).status_code == 422


def test_auth(client, make_user):
    u = make_user("student")
    assert client.get("/api/v1/auth/me", headers=u["headers"]).json()["role"] == "student"
    assert client.post("/api/v1/auth/register", json={"email": u["user"]["email"], "password": "password123",
                                                       "display_name": "x"}).status_code == 409
    assert client.post("/api/v1/auth/login", json={"email": u["user"]["email"], "password": "wrong-pass"}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": u["user"]["email"], "password": "password123"}).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]}).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": u["access_token"]}).status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401
    p = client.patch("/api/v1/users/me", json={"preferred_language": "vi", "educational_level": "university"}, headers=u["headers"])
    assert p.json()["preferred_language"] == "vi"
    assert client.post("/api/v1/auth/register", json={"email": "short@x.com", "password": "123",
                                                       "display_name": "x"}).status_code == 422


def test_password_is_hashed(client, make_user):
    from app.core.database import SessionLocal
    from app.models import User
    u = make_user("student")
    with SessionLocal() as db:
        row = db.get(User, u["user"]["id"])
        assert row.password_hash.startswith("$2") and "password123" not in row.password_hash


def test_rbac(client, make_user):
    s = make_user("student")
    assert client.post("/api/v1/teacher/lessons/generate", json={"topic": "mole_concept"}, headers=s["headers"]).status_code == 403
    assert client.post("/api/v1/classrooms", json={"name": "x"}, headers=s["headers"]).status_code == 403


def test_ai_tutor_chat(client, make_user):
    s = make_user("student")
    r = client.post("/api/v1/ai/tutor/chat", json={"message": "36 g H2O là bao nhiêu mol?", "language": "vi"},
                    headers=s["headers"]).json()
    assert r["calculation"]["moles"] == 1.998 and r["language"] == "vi" and r["conversation_id"]
    r2 = client.post("/api/v1/ai/tutor/chat", json={"message": "Explain molar mass", "language": "en",
                                                    "conversation_id": r["conversation_id"]}, headers=s["headers"])
    assert r2.status_code == 200
    conv = client.get(f"/api/v1/ai/conversations/{r['conversation_id']}", headers=s["headers"]).json()
    assert len(conv["messages"]) == 4
    other = make_user("student")
    assert client.get(f"/api/v1/ai/conversations/{r['conversation_id']}", headers=other["headers"]).status_code == 404


def test_full_teacher_student_flow(client, make_user):
    admin = make_user("institution_admin", organization_name="Seoul Science High")
    code = admin["user"]["organization"]["join_code"]
    t = make_user("teacher", organization_code=code)
    s = make_user("student")
    outsider = make_user("teacher")

    # lesson: generate → edit → export
    les = client.post("/api/v1/teacher/lessons/generate", json={"topic": "mole_concept", "language": "ko",
                                                               "educational_level": "high_school"}, headers=t["headers"])
    assert les.status_code == 201, les.text
    lid = les.json()["id"]
    content = les.json()["content"]
    content["lesson_title"] = "수정된 제목"
    content.pop("_meta")
    assert client.patch(f"/api/v1/teacher/lessons/{lid}", json={"content": content}, headers=t["headers"]).json()["content"]["lesson_title"] == "수정된 제목"
    html = client.post(f"/api/v1/teacher/lessons/{lid}/export", headers=t["headers"])
    assert html.status_code == 200 and "수정된 제목" in html.text
    assert client.get(f"/api/v1/teacher/lessons/{lid}", headers=outsider["headers"]).status_code == 404

    # quiz
    qz = client.post("/api/v1/teacher/quizzes/generate", json={"topic": "mole_concept", "question_count": 4,
                                                              "calculation_count": 2}, headers=t["headers"]).json()
    assert len(qz["questions"]) == 4

    # classroom
    c = client.post("/api/v1/classrooms", json={"name": "10A1"}, headers=t["headers"]).json()
    j = client.post("/api/v1/classrooms/join", json={"code": c["join_code"]}, headers=s["headers"])
    assert j.status_code == 200 and j.json()["join_code"] is None
    a = client.post(f"/api/v1/classrooms/{c['id']}/assignments", json={"title": "HW1", "quiz_id": qz["id"]},
                    headers=t["headers"]).json()
    # student sees questions without answers
    view = client.get(f"/api/v1/classrooms/{c['id']}/assignments/{a['id']}", headers=s["headers"]).json()
    assert all("answer_index" not in q for q in view["questions"])
    answers = [q["answer_index"] for q in qz["questions"]]
    answers[0] = (answers[0] + 1) % len(qz["questions"][0]["options"])
    sub = client.post(f"/api/v1/classrooms/{c['id']}/assignments/{a['id']}/submit", json={"answers": answers},
                      headers=s["headers"]).json()
    assert sub["score"] == 75.0
    assert client.post(f"/api/v1/classrooms/{c['id']}/assignments/{a['id']}/submit", json={"answers": answers},
                       headers=s["headers"]).status_code == 409

    an = client.get(f"/api/v1/classrooms/{c['id']}/analytics", headers=t["headers"]).json()
    assert an["average_score"] == 75.0 and an["student_count"] == 1 and an["common_misconceptions"]
    # isolation: other teacher cannot see; same-org admin can
    assert client.get(f"/api/v1/classrooms/{c['id']}/analytics", headers=outsider["headers"]).status_code == 404
    assert client.get(f"/api/v1/classrooms/{c['id']}/analytics", headers=admin["headers"]).status_code == 200
    assert client.get(f"/api/v1/classrooms/{c['id']}/report", headers=t["headers"]).status_code == 200

    prog = client.get("/api/v1/progress/me", headers=s["headers"]).json()
    assert prog["items"]
    ov = client.get("/api/v1/organizations/me/overview", headers=admin["headers"]).json()
    assert ov["counts"]["teachers"] == 1 and ov["counts"]["classrooms"] == 1


def test_practice(client, make_user):
    s = make_user("student")
    qs = client.post("/api/v1/practice/generate", json={"topic": "mole_concept", "count": 4}, headers=s["headers"]).json()["questions"]
    res = client.post("/api/v1/practice/submit", json={"questions": qs, "answers": [q["answer_index"] for q in qs]},
                      headers=s["headers"]).json()
    assert res["score"] == 100.0
