"""AI service boundary: honest fallback, de-identification and the 'draft only' contract."""

from datetime import date

import pytest

from app import ai_service as ai
from app import analytics as an

P = an.Period(date(2026, 12, 1), date(2026, 12, 7))
CHILD, CODE, MOM = "Aruzhan Nurlanova", "BRG-0042", "Gulnara Nurlanova"


def ctx(**kw):
    obs = [
        an.Obs(
            1,
            date(2026, 12, 2),
            5,
            f"{CHILD} struggled with transition; mother {MOM} (+7 701 123 45 67, gulnara@example.com) said evenings are hard",
            "Call the family",
        ),
        an.Obs(2, date(2026, 12, 4), 5, "Transition smoother with the timer", None),
        an.Obs(3, date(2026, 12, 6), None, "Another transition after the break", None),
    ]
    insights = an.build_insights(
        plans=[an.PlanRec(1, "Plan", "active", None, 0)], goals=[], acts=[], obs=obs, miles=[], p=P, today=date(2026, 12, 9)
    )
    base = dict(
        period=P,
        observations=obs,
        goals=[an.GoalRec(5, "Smoother transitions", "in_progress", None, "b", "t", "active")],
        insights=insights,
        completion=an.completion([], P),
        comparison=an.compare([], obs, [], P),
        overdue_count=2,
        goals_needing_review=[{"title": "Smoother transitions", "reason": "Review date reached"}],
        gaps=[i for i in insights if i["type"] == "data_gap"],
        sensitive_terms=[CHILD, CODE, MOM, "Aruzhan", "Gulnara"],
    )
    return ai.DraftContext(**(base | kw))


def test_no_provider_means_deterministic_drafts_labelled_as_such():
    prov, status = ai.get_provider("")
    assert (status.configured, status.is_ai, status.provider) == (False, False, "deterministic")
    for fn in (prov.summarize_observations, prov.draft_report_section, prov.suggest_review_questions):
        d = fn(ctx())
        assert d.is_ai is False and d.requires_approval is True and d.label == ai.CALCULATED_LABEL and d.text.strip()
        assert "AI draft" not in d.label


def test_unknown_provider_name_is_not_pretended():
    prov, status = ai.get_provider("acme-llm")
    assert prov.is_ai is False and status.configured is False and "no adapter" in status.message
    assert ai.ADAPTERS == {}  # nothing is integrated


def test_deterministic_output_is_reproducible_and_states_facts_only():
    a, b = ai.DeterministicDrafts().draft_report_section(ctx()), ai.DeterministicDrafts().draft_report_section(ctx())
    assert a.text == b.text
    assert "not an assessment" in a.text and "No activities were due" in a.text  # no rate invented for an empty period
    q = ai.DeterministicDrafts().suggest_review_questions(ctx())
    assert q.items and all(i.rstrip().endswith("?") for i in q.items)
    assert any("transition" in i for i in q.items) and any("Smoother transitions" in i for i in q.items)
    s = ai.DeterministicDrafts().summarize_observations(ctx())
    assert s.text.startswith("3 observation(s)") and "Call the family" in s.text
    assert [e["id"] for e in s.evidence] == [1, 2, 3]
    empty = ai.DeterministicDrafts().summarize_observations(ctx(observations=[]))
    assert "nothing to summarise" in empty.text and empty.evidence == []
    banned = ("diagnos", "improv", "worsen", "disorder", "autis", "adhd")
    for d in (a, q, s):
        assert not any(w in d.text.lower() for w in banned)


def test_external_payload_has_no_names_codes_contacts_or_ids():
    payload = ai.external_payload(ctx(), "summary")
    blob = str(payload).lower()
    for secret in ("aruzhan", "nurlanova", "gulnara", "brg-0042", "701 123", "example.com"):
        assert secret not in blob, secret
    assert payload["subject"] == "the child" and "[name]" in blob
    assert all(set(o) == {"date", "text", "follow_up"} for o in payload["observations"])  # no ids, no goal links
    assert "evidence" not in payload["completion"]


def test_an_external_adapter_only_ever_receives_the_scrubbed_payload_and_its_output_is_a_draft(monkeypatch):
    seen = []

    class Fake(ai.ExternalProvider):
        name = "fake"

        def _complete(self, payload):
            seen.append(payload)
            return "Model text"

    monkeypatch.setitem(ai.ADAPTERS, "fake", Fake)
    prov, status = ai.get_provider("fake")
    assert status.configured and status.is_ai
    d = prov.suggest_review_questions(ctx())
    assert d.is_ai is True and d.requires_approval is True and d.label == ai.AI_LABEL and d.text == "Model text"
    assert isinstance(seen[0], dict) and "aruzhan" not in str(seen[0]).lower() and "brg-0042" not in str(seen[0]).lower()


@pytest.mark.parametrize("text", ["call +7 (701) 123-45-67 now", "mail me: a.b@c.kz", "ARUZHAN and aruzhan"])
def test_deidentify_text(text):
    out = ai.deidentify_text(text, ["Aruzhan"])
    assert "701" not in out and "@" not in out and "aruzhan" not in out.lower()
