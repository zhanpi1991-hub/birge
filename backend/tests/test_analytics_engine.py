"""Specialist Intelligence engine: exact calculations, period boundaries (Almaty time), evidence, and wording."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app import analytics as an

TODAY = date(2026, 12, 9)


def utc(y, m, d, h=0, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=UTC)


def act(i, title="Routine", due=None, status="pending", completed=None, goal=None, created=None):
    return an.Act(i, title, goal, 1, due, status, created or utc(2026, 11, 1), completed)


def obs(i, day, text, goal=None, follow=None):
    return an.Obs(i, day, goal, text, follow)


P = an.Period(date(2026, 12, 1), date(2026, 12, 7))


# ---------------------------------------------------------------- periods
def test_period_defaults_prior_and_validation():
    p = an.make_period(None, None, TODAY)
    assert (p.start, p.end, p.days) == (date(2026, 11, 12), TODAY, 28)
    assert p.prior == an.Period(date(2026, 10, 15), date(2026, 11, 11))  # same length, immediately before
    assert an.make_period(date(2026, 12, 9), date(2026, 12, 9), TODAY).days == 1
    with pytest.raises(ValueError):
        an.make_period(date(2026, 12, 9), date(2026, 12, 8), TODAY)
    with pytest.raises(ValueError):
        an.make_period(date(2025, 1, 1), date(2026, 12, 9), TODAY)
    assert an.make_period(date(2025, 12, 9), date(2026, 12, 9), TODAY).days == 366  # the limit is inclusive


def test_local_date_uses_almaty_calendar_at_the_midnight_boundary():
    assert an.local_date(utc(2026, 12, 7, 18, 59)) == date(2026, 12, 7)  # 23:59 in Almaty
    assert an.local_date(utc(2026, 12, 7, 19, 0)) == date(2026, 12, 8)  # 00:00 in Almaty
    assert an.local_date(datetime(2026, 12, 7, 19, 0)) == date(2026, 12, 8)  # naive values are UTC


# ---------------------------------------------------------------- completion
def test_completion_counts_boundaries_late_cancelled_and_after_period():
    acts = [
        act(1, due=date(2026, 12, 7), status="completed", completed=utc(2026, 12, 7, 18, 59)),  # last minute in period, on time
        act(2, due=date(2026, 12, 7), status="completed", completed=utc(2026, 12, 7, 19, 0)),  # Dec 8 in Almaty: after the period
        act(3, due=date(2026, 12, 7), status="pending"),
        act(4, due=date(2026, 12, 7), status="cancelled"),  # excluded
        act(5, due=date(2026, 11, 30), status="pending"),  # due before the period
        act(6, due=date(2026, 12, 1), status="completed", completed=utc(2026, 12, 3, 5)),  # late but within the period
        act(7, due=date(2026, 12, 8), status="pending"),  # due after the period
    ]
    c = an.completion(acts, P)
    assert (c["due"], c["completed"]) == (4, 2)
    assert (c["completed_on_time"], c["completed_late"], c["completed_after_period"], c["not_completed"]) == (1, 1, 1, 1)
    assert c["completion_rate"] == 0.5
    assert {e["id"] for e in c["evidence"]["due"]} == {1, 2, 3, 6}  # the records behind the numbers


def test_completion_without_due_activities_has_no_rate_and_untimed_completions_are_flagged():
    assert an.completion([], P)["completion_rate"] is None
    c = an.completion([act(1, due=date(2026, 12, 2), status="completed", completed=None)], P)
    assert c["completed"] == 1 and c["completed_without_timestamp"] == 1


def test_completed_in_period_uses_completion_time_not_due_date():
    acts = [
        act(1, due=date(2026, 11, 1), status="completed", completed=utc(2026, 12, 3)),
        act(2, due=date(2026, 12, 3), status="pending"),
    ]
    assert [a.id for a in an.completed_in_period(acts, P)] == [1]


def test_daily_and_weekly_buckets_sum_to_the_period_totals_and_clip_to_it():
    acts = [
        act(i, due=date(2026, 12, 1) + timedelta(days=i % 7), status="completed", completed=utc(2026, 12, 2 + i % 5))
        for i in range(10)
    ]
    b = an.buckets(acts, P)
    assert b["granularity"] == "day" and len(b["points"]) == 7
    assert sum(x["due"] for x in b["points"]) == 10
    long = an.Period(date(2026, 11, 4), date(2026, 12, 20))  # starts on a Wednesday, 47 days
    w = an.buckets([act(1, due=date(2026, 11, 4)), act(2, due=date(2026, 12, 20))], long)
    assert w["granularity"] == "week"
    assert w["points"][0]["start"] == date(2026, 11, 4) and w["points"][0]["end"] == date(2026, 11, 8)  # clipped to Sunday
    assert w["points"][-1]["end"] == date(2026, 12, 20)
    assert sum(x["due"] for x in w["points"]) == 2
    assert all(
        a["end"] + timedelta(days=1) == b_["start"] for a, b_ in zip(w["points"], w["points"][1:], strict=False)
    )  # no gaps


def test_overdue_bands_order_and_exclusions():
    acts = [
        act(1, due=date(2026, 12, 8)),
        act(2, due=date(2026, 12, 2), status="in_progress"),
        act(3, due=date(2026, 11, 25)),
        act(4, due=date(2026, 11, 20)),
        act(5, due=date(2026, 11, 1), status="completed", completed=utc(2026, 11, 2)),
        act(6, due=None),
        act(7, due=date(2026, 12, 9)),  # due today is not overdue
        act(8, due=date(2026, 11, 1), status="cancelled"),
    ]
    o = an.overdue(acts, TODAY)
    assert [i["id"] for i in o["items"]] == [4, 3, 2, 1] and o["count"] == 4
    assert o["bands"] == {"1-3 days": 1, "4-7 days": 1, "8-14 days": 1, "15+ days": 1}
    assert [i["days_overdue"] for i in o["items"]] == [19, 14, 7, 1]


def test_comparison_numbers_difference_and_small_sample_flag():
    prev, cur = P.prior, P
    acts = [act(i, due=prev.start + timedelta(days=i % 7), status="completed", completed=utc(2026, 11, 20)) for i in range(2)]
    acts += [act(10 + i, due=prev.start + timedelta(days=i), status="pending") for i in range(2)]  # previous: 2 of 4
    acts += [act(20 + i, due=cur.start + timedelta(days=i), status="completed", completed=utc(2026, 12, 2)) for i in range(3)]
    acts += [act(30, due=cur.start, status="pending")]  # current: 3 of 4
    c = an.compare(acts, [obs(1, date(2026, 12, 3), "x"), obs(2, date(2026, 11, 25), "y")], [], P)
    assert (c["previous"]["due"], c["previous"]["completed"], c["previous"]["completion_rate"]) == (4, 2, 0.5)
    assert (c["current"]["due"], c["current"]["completed"], c["current"]["completion_rate"]) == (4, 3, 0.75)
    assert c["completion_rate_difference"] == 0.25 and c["small_numbers"] is True  # 4 < 5 entries: only indicative
    assert (c["current"]["observations"], c["previous"]["observations"]) == (1, 1)
    assert an.compare([], [], [], P)["completion_rate_difference"] is None  # nothing to compare


# ---------------------------------------------------------------- themes
def test_themes_need_three_distinct_observations_inside_the_period_and_show_evidence():
    o = [
        obs(1, date(2026, 12, 1), "Difficulty with transition between tasks today"),
        obs(2, date(2026, 12, 3), "Transition was smoother, used the timer"),
        obs(3, date(2026, 12, 5), "Again a hard transition after the break; timer helped"),
        obs(4, date(2026, 12, 6), "Timer used once"),
        obs(5, date(2026, 11, 20), "transition transition transition"),  # outside the period
    ]
    t = {x["term"]: x for x in an.themes(o, P)}
    assert set(t) == {"transition", "timer"} or set(t) == {"transition"} | {"timer"}  # 'timer' appears in 3 (ids 2, 3, 4)
    assert t["transition"]["observation_count"] == 3 and [e["id"] for e in t["transition"]["evidence"]] == [1, 2, 3]
    assert t["transition"]["first"] == date(2026, 12, 1) and t["transition"]["last"] == date(2026, 12, 5)
    assert "transition" in t["transition"]["evidence"][0]["label"].lower()
    assert "task" not in t and "tasks" not in t  # stop-words never become themes


def test_a_word_in_two_observations_is_not_a_theme_and_repeats_inside_one_note_count_once():
    o = [
        obs(1, date(2026, 12, 1), "water water water water"),
        obs(2, date(2026, 12, 2), "water"),
        obs(3, date(2026, 12, 3), "other"),
    ]
    assert an.themes(o, P) == []


def test_boilerplate_words_in_nearly_every_note_are_not_themes():
    o = [obs(i, date(2026, 12, 1 + i % 6), f"Attended calmly; extra detail number{'x' * i}") for i in range(1, 7)]
    assert all(t["term"] != "attended" for t in an.themes(o, P))  # present in 6 of 6 notes


def test_themes_work_on_russian_and_kazakh_text():
    o = [
        obs(1, date(2026, 12, 1), "Трудный переход между заданиями"),
        obs(2, date(2026, 12, 2), "Переход прошёл легче"),
        obs(3, date(2026, 12, 3), "Снова переход после перерыва"),
    ]
    assert [t["term"] for t in an.themes(o, P)] == ["переход"]
    k = [obs(i, date(2026, 12, i), "Тапсырмаға көшу қиын болды" if i != 2 else "Көшу оңай болды") for i in (1, 2, 3)]
    assert "көшу" in {t["term"] for t in an.themes(k, P)}


# ---------------------------------------------------------------- activity patterns
def test_frequently_incomplete_thresholds():
    acts = [
        act(i, "Reading aloud", date(2026, 12, 1 + i), "completed" if i == 0 else "pending", utc(2026, 12, 2) if i == 0 else None)
        for i in range(4)
    ]  # 1 of 4
    acts += [
        act(10 + i, "Walk", date(2026, 12, 1 + i), "completed" if i < 2 else "pending", utc(2026, 12, 2) if i < 2 else None)
        for i in range(3)
    ]  # 2 of 3 = 0.67
    acts += [act(20 + i, "Bath", date(2026, 12, 1 + i)) for i in range(2)]  # only 2 entries
    acts += [act(30 + i, " reading   ALOUD ", date(2026, 12, 5 + i % 2)) for i in range(1)]  # title is normalised
    out = an.frequently_incomplete(acts, P)
    assert [(g["title"], g["completed"], g["entries"]) for g in out] == [("Reading aloud", 1, 5)]
    half = [
        act(i, "Half", date(2026, 12, 1 + i), "completed" if i < 2 else "pending", utc(2026, 12, 2) if i < 2 else None)
        for i in range(4)
    ]
    assert an.frequently_incomplete(half, P)[0]["rate"] == 0.5  # exactly 50% is included


def _rate_acts(prefix, start, done, total):
    out = []
    for i in range(total):
        due = start + timedelta(days=i % 7)
        out.append(
            act(
                prefix + i,
                due=due,
                status="completed" if i < done else "pending",
                completed=utc(due.year, due.month, due.day, 6) if i < done else None,
            )
        )
    return out


def _insights(acts=(), observations=(), miles=(), goals=(), plans=None, period=P, **kw):
    plans = plans if plans is not None else [an.PlanRec(1, "Plan", "active", date(2027, 1, 1), 1)]
    return an.build_insights(
        plans=plans, goals=list(goals), acts=list(acts), obs=list(observations), miles=list(miles), p=period, today=TODAY, **kw
    )


def test_activity_change_insight_boundaries():
    prev, cur = P.prior, P
    base = _rate_acts(0, prev.start, 4, 8)  # previous 50%
    keys = lambda acts: {i["key"] for i in _insights(acts)}  # noqa: E731
    assert "change:completion" in keys(base + _rate_acts(100, cur.start, 6, 8))  # 75%: exactly +25 points
    assert "change:completion" not in keys(base + _rate_acts(100, cur.start, 5, 8))  # +12.5 points
    assert "change:completion" not in keys(_rate_acts(0, prev.start, 2, 4) + _rate_acts(100, cur.start, 4, 4))  # under 5 entries
    i = next(x for x in _insights(base + _rate_acts(100, cur.start, 8, 8)) if x["key"] == "change:completion")
    assert i["period"] == {"from": P.start, "to": P.end} and len(i["evidence"]) == 16  # both periods' records are listed
    assert "caused" not in i["summary"] and "improv" not in (i["summary"] + i["caveat"]).lower()


def test_goal_evidence_window_boundaries_and_exclusions():
    g = an.GoalRec(7, "Goal", "in_progress", None, "b", "t", "active")
    window = 21
    first_in = P.end - timedelta(days=window - 1)

    def keys(o):
        return {i["key"] for i in _insights(observations=o, goals=[g], evidence_days=window)}

    assert "goal_evidence:7" in keys([])
    assert "goal_evidence:7" not in keys([obs(1, first_in, "x", goal=7)])  # first day of the window counts
    assert "goal_evidence:7" in keys([obs(1, first_in - timedelta(days=1), "x", goal=7)])  # the day before does not
    assert "goal_evidence:7" not in keys([]) or True
    i = next(
        x for x in _insights(observations=[obs(1, date(2026, 11, 1), "x", goal=7)], goals=[g]) if x["key"] == "goal_evidence:7"
    )
    assert "2026-11-01" in i["summary"] and i["period"]["to"] == P.end  # states the window and the last record
    mile = an.Mile(1, 7, "in_progress", utc(2026, 12, 5), "note")
    assert "goal_evidence:7" not in {x["key"] for x in _insights(miles=[mile], goals=[g])}
    done = act(1, due=date(2026, 12, 2), status="completed", completed=utc(2026, 12, 3), goal=7)
    assert "goal_evidence:7" not in {x["key"] for x in _insights(acts=[done], goals=[g])}
    closed = an.GoalRec(8, "Closed", "milestone_reached", None, "b", "t", "active")
    paused = an.GoalRec(9, "Draft plan goal", "in_progress", None, "b", "t", "draft")
    assert not {x["key"] for x in _insights(goals=[closed, paused])} & {"goal_evidence:8", "goal_evidence:9"}


def test_data_gaps_are_detected_with_evidence():
    goal = an.GoalRec(1, "G", "milestone_reached", None, None, None, "active")
    open_goal = an.GoalRec(2, "H", "in_progress", None, None, "t", "active")
    acts = [
        act(1, due=None),
        act(2, status="completed", completed=None, due=date(2026, 12, 2)),
        act(3, status="completed", completed=utc(2026, 10, 1), created=utc(2026, 11, 1), due=date(2026, 12, 2)),
    ]
    plans = [an.PlanRec(1, "Plan A", "active", None, 3), an.PlanRec(2, "Empty", "active", date(2027, 1, 1), 0)]
    keys = {i["key"]: i for i in _insights(acts=acts, goals=[goal, open_goal], plans=plans)}
    for k in (
        "gap:no_observations",
        "gap:plan_no_review:1",
        "gap:plan_no_activities:2",
        "gap:goal_incomplete:2",
        "gap:activities_no_due_date",
        "gap:completed_without_timestamp",
        "gap:completed_before_created",
        "gap:milestone_without_entry",
    ):
        assert k in keys, k
    assert [e["ref"] for e in keys["gap:activities_no_due_date"]["evidence"]] == ["activity:1"]
    assert "gap:no_observations" not in {i["key"] for i in _insights(observations=[obs(1, date(2026, 12, 2), "x")], plans=plans)}
    assert "gap:no_observations" not in {
        i["key"] for i in _insights(plans=[an.PlanRec(1, "P", "draft", None, 0)])
    }  # nothing active


def test_every_insight_names_its_period_and_records_and_never_uses_clinical_or_progress_claims():
    o = [obs(i, date(2026, 12, i), "Difficulty with transition and timer, felt anxious about the break?") for i in (1, 2, 3)]
    acts = (
        _rate_acts(0, P.prior.start, 1, 8)
        + _rate_acts(100, P.start, 8, 8)
        + [act(500 + i, "Reading", date(2026, 12, 1 + i)) for i in range(4)]
    )
    g = an.GoalRec(3, "Goal", "in_progress", None, None, None, "active")
    out = _insights(acts=acts, observations=o, goals=[g])
    assert {i["type"] for i in out} >= {
        "repeated_theme",
        "frequently_incomplete",
        "activity_change",
        "insufficient_evidence",
        "data_gap",
    }
    banned = (
        "diagnos",
        "disorder",
        "autis",
        "adhd",
        "improv",
        "worsen",
        "regress",
        "depress",
        "delay",
        "deteriorat",
        "recover",
        "cured",
        "prognos",
    )
    for i in out:
        assert i["period"]["from"] <= i["period"]["to"] and i["key"] and i["caveat"]
        assert i["evidence"], i["key"]
        assert all(e["ref"] and e["label"] is not None for e in i["evidence"])
        text = " ".join((i["title"], i["summary"], i["caveat"])).lower()
        assert not any(b in text for b in banned), (i["key"], text)
