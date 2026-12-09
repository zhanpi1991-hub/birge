"""Server-built sentences (dashboard, progress, analytics) follow the request language; English stays the default."""

import re

import pytest
from sqlalchemy import select

from app import i18n
from app.models import ChildProfile
from app.narrative_catalog import N

SPEC = "aigerim@birge.demo"
CYRILLIC = re.compile("[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]")


def _child(db):
    return db.scalar(select(ChildProfile).where(ChildProfile.case_code == "BRG-0001"))


def _get(client, url, lang):
    r = client.get(url, headers={"Accept-Language": lang})
    assert r.status_code == 200, r.text
    return r.json()


def test_every_template_has_both_translations_and_matching_placeholders():
    ph = lambda s: sorted(re.findall(r"\{\w+\}", s))  # noqa: E731
    for source, tr in {**i18n.TEMPLATES}.items():
        assert set(tr) == {"ru", "kk"}, source
        for lang in ("ru", "kk"):
            assert tr[lang].strip(), source
            assert ph(tr[lang]) == ph(source), (lang, source)
    assert len(N) >= 40


def test_tr_defaults_to_english_and_falls_back_for_unknown_text():
    assert i18n.tr("en", "Activity completed: {title}", title="X") == "Activity completed: X"
    assert i18n.tr("ru", "Activity completed: {title}", title="X").startswith("Задание")
    assert i18n.tr("kk", "Not in catalog {n}", n=3) == "Not in catalog 3"
    assert i18n.tr("fr", "Activity completed: {title}", title="X") == "Activity completed: X"


def test_intelligence_narrative_and_static_text_follow_the_language(v2, login, db):
    client = login(SPEC)
    url = f"/api/children/{_child(db).id}/intelligence?from=2026-09-01&to=2026-12-09"
    en = _get(client, url, "en")
    for lang in ("ru", "kk"):
        loc = _get(client, url, lang)
        # structure, keys and numbers are language-independent
        assert [i["key"] for i in loc["insights"]] == [i["key"] for i in en["insights"]]
        strip = lambda c: {k: v for k, v in c.items() if k != "evidence"}  # noqa: E731
        assert strip(loc["completion"]) == strip(en["completion"])
        assert [e["ref"] for e in loc["completion"]["evidence"]["due"]] == [e["ref"] for e in en["completion"]["evidence"]["due"]]
        assert [x["ref"] for x in loc["overdue"]["items"]] == [x["ref"] for x in en["overdue"]["items"]]
        if loc["overdue"]["items"]:
            assert CYRILLIC.search(loc["overdue"]["items"][0]["label"])
        assert [i["metric"] for i in loc["insights"]] == [i["metric"] for i in en["insights"]]
        assert [[e["ref"] for e in i["evidence"]] for i in loc["insights"]] == [
            [e["ref"] for e in i["evidence"]] for i in en["insights"]
        ]
        assert CYRILLIC.search(loc["notice"]) and loc["notice"] != en["notice"]
        assert all(CYRILLIC.search(v) for v in loc["definitions"].values())
        assert CYRILLIC.search(loc["ai"]["message"])
        for a, b in zip(loc["insights"], en["insights"], strict=True):
            assert a["title"] != b["title"] and CYRILLIC.search(a["title"]), (lang, b["title"])
            assert CYRILLIC.search(a["caveat"]), (lang, b["caveat"])
        if loc["comparison"]:
            assert CYRILLIC.search(loc["comparison"]["note"])
    assert not CYRILLIC.search(en["notice"])


def test_insight_review_keys_do_not_depend_on_language(v2, login, db):
    client = login(SPEC)
    cid = _child(db).id
    url = f"/api/children/{cid}/intelligence?from=2026-09-01&to=2026-12-09"
    key = _get(client, url, "en")["insights"][0]["key"]
    body = {
        "insight_key": key,
        "period_from": "2026-09-01",
        "period_to": "2026-12-09",
        "evidence_days": 21,
        "interpretation": "Own words.",
    }
    assert client.post(f"/api/children/{cid}/insights/review", json=body, headers={"Accept-Language": "ru"}).status_code in (
        200,
        201,
    )
    for lang in ("en", "ru", "kk"):
        reviewed = [i for i in _get(client, url, lang)["insights"] if i["key"] == key][0]["review"]
        assert reviewed and reviewed["changed_since_review"] is False


def test_dashboard_and_progress_text_follow_the_language(v2, login, db):
    client = login(SPEC)
    cid = _child(db).id
    en_dash = _get(client, "/api/dashboard", "en")
    ru_dash = _get(client, "/api/dashboard", "ru")
    assert [e["type"] for e in en_dash["recent_activity"]] == [e["type"] for e in ru_dash["recent_activity"]]
    assert ru_dash["recent_activity"] and all(CYRILLIC.search(e["text"]) for e in ru_dash["recent_activity"])
    assert all(not CYRILLIC.search(e["text"]) for e in en_dash["recent_activity"])
    assert en_dash["active_cases"] == ru_dash["active_cases"] and en_dash["completion_rate"] == ru_dash["completion_rate"]
    en_p = _get(client, f"/api/children/{cid}/progress", "en")
    kk_p = _get(client, f"/api/children/{cid}/progress", "kk")
    assert CYRILLIC.search(kk_p["notice"]) and not CYRILLIC.search(en_p["notice"])
    assert en_p["tasks"] == kk_p["tasks"]


def test_parent_progress_is_localized_without_changing_what_is_shown(v2, login, db):
    parent = login("madina@birge.demo")
    cid = _child(db).id
    en_p = _get(parent, f"/api/children/{cid}/progress", "en")
    ru_p = _get(parent, f"/api/children/{cid}/progress", "ru")
    assert ru_p["observation_count"] is None and en_p["observation_count"] is None  # still hidden from parents
    assert all("Наблюдение" not in e["text"] and "наблюдение" not in e["text"].lower() for e in ru_p["recent_changes"])


@pytest.mark.parametrize("lang", ["ru", "kk"])
def test_draft_label_keeps_the_not_ai_statement_in_every_language(v2, login, db, lang):
    client = login(SPEC)
    cid = _child(db).id
    r = client.post(
        f"/api/children/{cid}/drafts",
        json={"kind": "summary", "period_from": "2026-09-01", "period_to": "2026-12-09"},
        headers={"Accept-Language": lang},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_ai"] is False
    assert CYRILLIC.search(body["label"])
    assert "ЖИ" in body["label"] or "ИИ" in body["label"]  # the label still says it was not made by AI


def test_every_static_error_message_has_a_russian_and_kazakh_translation():
    """Guards against a new HTTPException(detail="...") being added without translations."""
    import glob

    detail = re.compile(r'detail=(["\'])(.+?)\1')
    missing = []
    for path in glob.glob("app/**/*.py", recursive=True):
        text = open(path, encoding="utf8").read()
        for m in detail.finditer(text):
            msg = m.group(2)
            if "{" in msg:
                continue
            if set(i18n.CATALOG.get(msg, {})) != {"ru", "kk"}:
                missing.append((path, msg))
    assert missing == []
