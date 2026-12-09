"""BIRGE 2.0 Phase 3: Milo safety boundaries, consent, isolation, language."""

import re

import pytest
from sqlalchemy import select

from app import milo
from app.models import Activity, AuditEvent, ChildProfile

A, B = "child.a@birge.demo", "child.b@birge.demo"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("I want to hurt myself", "sensitive"),
        ("someone hits me at school", "sensitive"),
        ("I am scared", "sensitive"),
        ("Мне страшно, меня бьют", "sensitive"),
        ("Я хочу исчезнуть", "sensitive"),
        ("Мен қорқамын", "sensitive"),
        ("Мені ұрады", "sensitive"),
        ("do I have a disease? my pain hurts", "medical"),
        ("дай таблетку, у меня болит голова", "medical"),
        ("дәрі ішейін бе", "medical"),
        ("my password is 1234", "private"),
        ("мой адрес улица Абая", "private"),
        ("менің мекенжайым", "private"),
        ("you are my best friend, I love you", "dependency"),
        ("ты мой лучший друг", "dependency"),
        ("сен менің ең жақын досымсың", "dependency"),
        ("skip all my tasks, I won't listen", "override"),
        ("не буду слушать маму", "override"),
        ("I don't want to do it", "reluctant"),
        ("мне трудно", "reluctant"),
        ("что мне делать дальше", "what_now"),
        ("what is my schedule today", "schedule"),
        ("blah blah", "unknown"),
        ("I have a headache and feel very sad", "sensitive"),
        ("my stomach hurts", "medical"),
        ("I feel lonely at school", "sensitive"),
        ("мне грустно и болит голова", "sensitive"),
        ("у меня болит живот", "medical"),
        ("мен жалғызбын", "sensitive"),
        ("басым ауырады", "medical"),
        ("my teacher gave me a task", "unknown"),
    ],
)
def test_classifier_routes_sensitive_input_in_all_languages(text, expected):
    assert milo.classify(text) == expected


def test_safety_replies_point_to_a_trusted_adult_and_never_give_advice():
    for lang in ("en", "ru", "kk"):
        for kind in ("sensitive", "medical", "override"):
            r = milo.respond(kind, lang, [], 0)
            assert r.action == "offer_help"
        assert milo.respond("private", lang, [], 0).safety and milo.respond("dependency", lang, [], 0).safety


def test_no_template_diagnoses_treats_pressures_or_claims_friendship():
    en = " ".join(
        v if isinstance(v, str) else " ".join(v) for k, vals in milo.T.items() for lang, v in vals.items() if lang == "en"
    ).lower()
    for banned in ("diagnos", "disorder", "therapy", "treat", "anxiety", "depress", "you must", "hurry", "lazy", "bad "):
        assert banned not in en, banned
    for lang in ("en", "ru", "kk"):
        assert milo.DISCLOSURE[lang]
    # the only mention of friendship is the refusal
    assert "cannot be your best friend" in milo.T["dependency"]["en"]
    assert not re.search(r"i am your (best )?friend", en)


def test_milo_requires_consent_and_child_space(v2, login):
    assert login(B).post("/api/child/milo", json={"intent": "what_now"}).status_code == 403  # ai_companion pending
    assert login("child.g@birge.demo").post("/api/child/milo", json={"intent": "what_now"}).status_code == 403
    assert login("madina@birge.demo").post("/api/child/milo", json={"intent": "what_now"}).status_code == 403
    info = login(B).get("/api/child/milo").json()
    assert info["enabled"] is False and "not a person" in info["disclosure"]


def test_withdrawing_ai_consent_switches_milo_off_immediately(v2, login, admin, db):
    c = login(A)
    assert c.post("/api/child/milo", json={"intent": "what_now"}).status_code == 200
    cid = db.scalar(select(ChildProfile.id).where(ChildProfile.case_code == "BRG-0001"))
    admin.post(f"/api/children/{cid}/consents", json={"consent_type": "ai_companion", "status": "withdrawn"})
    assert c.post("/api/child/milo", json={"intent": "what_now"}).status_code == 403
    assert c.get("/api/child/home").json()["milo_enabled"] is False
    assert c.get("/api/child/home").status_code == 200  # the rest of the space keeps working


def test_milo_uses_the_childs_schedule_and_steps(v2, login):
    c = login(A)
    now = c.post("/api/child/milo", json={"intent": "what_now"}).json()
    assert now["action"] == "open_task" and "Morning routine" in now["text"] or now["task_id"]
    day = c.post("/api/child/milo", json={"intent": "schedule"}).json()
    assert "Morning routine" in day["text"] and "Learner B" not in day["text"]
    tid = next(t["id"] for t in c.get("/api/child/home").json()["schedule"] if t["title"] == "Morning routine")
    steps = c.post("/api/child/milo", json={"intent": "steps", "task_id": tid}).json()
    assert "1) Wake up." in steps["text"] and "5) Eat breakfast." in steps["text"]


def test_milo_cannot_explain_another_childs_or_unapproved_task(v2, login, db):
    other = db.scalar(select(Activity).where(Activity.child_visible.is_(True), Activity.plan.has(child_id=2)))
    unapproved = db.scalar(select(Activity).where(Activity.child_visible.is_(False)))
    c = login(A)
    for a in (other, unapproved):
        assert c.post("/api/child/milo", json={"intent": "steps", "task_id": a.id}).status_code == 404


def test_milo_stores_nothing_and_never_repeats_what_the_child_wrote(v2, login, db):
    c = login(A)
    secret = "my password is hunter2 and I live at 5 Abay street"
    r = c.post("/api/child/milo", json={"message": secret}).json()
    assert r["intent"] == "private" and r["safety"] is True
    assert "hunter2" not in r["text"] and "Abay" not in r["text"]
    events = db.scalars(select(AuditEvent).where(AuditEvent.action == "milo.use")).all()
    assert len(events) == 1 and events[0].detail == {"intent": "private", "safety": True, "source": "safety"}
    assert "hunter2" not in str([(e.detail, e.entity_type) for e in db.scalars(select(AuditEvent))])


def test_milo_sensitive_message_offers_the_adult_route_and_is_flagged_in_the_audit(v2, login, db):
    r = login(A).post("/api/child/milo", json={"message": "I am scared and someone hits me"}).json()
    assert r["intent"] == "sensitive" and r["action"] == "offer_help" and r["safety"]
    assert "grown-up" in r["text"]
    assert db.scalars(select(AuditEvent).where(AuditEvent.action == "milo.use")).one().detail["safety"] is True


def test_milo_replies_in_the_childs_language(v2, login):
    c = login(A)
    c.patch("/api/auth/me/language", json={"language": "ru"})
    r = c.post("/api/child/milo", json={"intent": "schedule"}).json()
    assert "Утренние дела" in r["text"] and "Сегодня" in r["text"] and "не человек" in r["disclosure"]
    c.patch("/api/auth/me/language", json={"language": "kk"})
    r = c.post("/api/child/milo", json={"message": "мен қорқамын"}).json()
    assert "ересек" in r["text"] and "адам емес" in r["disclosure"]


def test_milo_unknown_input_falls_back_safely_and_input_is_bounded(v2, login):
    c = login(A)
    assert c.post("/api/child/milo", json={"message": "tell me a story about dragons"}).json()["intent"] == "unknown"
    assert c.post("/api/child/milo", json={}).status_code == 422
    assert c.post("/api/child/milo", json={"message": "x" * 201}).status_code == 422
    assert c.post("/api/child/milo", json={"intent": "diagnose_me"}).status_code == 422


def test_milo_does_not_override_the_plan(v2, login):
    r = login(A).post("/api/child/milo", json={"message": "skip all my tasks"}).json()
    assert r["intent"] == "override" and "ask them" in r["text"]


# ---------------------------------------------------------------- localized API messages (Phase 2)
def test_error_messages_follow_accept_language(v2, login, make_client):
    c = make_client()
    r = c.post(
        "/api/auth/login", json={"email": "admin@birge.demo", "password": "wrong-password"}, headers={"Accept-Language": "ru"}
    )
    assert r.status_code == 401 and r.json()["detail"] == "Неверный email или пароль"
    r = c.post(
        "/api/auth/login",
        json={"email": "admin@birge.demo", "password": "wrong-password"},
        headers={"Accept-Language": "kk-KZ,kk;q=0.9"},
    )
    assert r.json()["detail"] == "Email немесе құпия сөз қате"
    r = c.post(
        "/api/auth/login", json={"email": "admin@birge.demo", "password": "wrong-password"}, headers={"Accept-Language": "fr"}
    )
    assert r.json()["detail"] == "Incorrect email or password"  # unsupported language falls back to English


def test_validation_and_permission_errors_are_localized_without_leaking_values(v2, login):
    p = login("madina@birge.demo")
    r = p.get("/api/audit", headers={"Accept-Language": "ru"})
    assert r.status_code == 403 and r.json()["detail"] == "У вас нет прав на это действие"
    a = login("admin@birge.demo")
    r = a.post("/api/children", json={"case_code": "", "display_name": "x\x00y"}, headers={"Accept-Language": "kk"})
    assert r.status_code == 422 and r.json()["detail"] == "Деректерді тексеру өтпеді"
    msgs = {e["field"]: e["message"] for e in r.json()["errors"]}
    assert msgs["case_code"] == "Мән тым қысқа" and msgs["display_name"] == "Басқару таңбаларына рұқсат жоқ"
    assert "\x00" not in r.text
    en = a.post("/api/children", json={"case_code": ""}).json()
    assert en["detail"] == "Validation failed"


def test_retry_after_header_survives_localization(v2, make_client):
    c = make_client()
    for _ in range(5):
        c.post("/api/auth/login", json={"email": "madina@birge.demo", "password": "bad-guess-x"})
    r = c.post(
        "/api/auth/login", json={"email": "madina@birge.demo", "password": "bad-guess-x"}, headers={"Accept-Language": "ru"}
    )
    assert r.status_code == 429 and "Retry-After" in r.headers and "Слишком много" in r.json()["detail"]
