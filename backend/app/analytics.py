"""Specialist Intelligence: a deterministic analysis engine over recorded data.

Principles (see docs/ANALYTICS_AND_REPORTS.md):
  * Pure functions over plain records, so every number can be reproduced and unit-tested.
  * Every insight carries the period used and the records behind it (evidence).
  * Facts (records), calculated metrics, and generated suggestions are kept apart. Nothing here diagnoses, infers a
    psychological state, or claims improvement: completion of tasks is not developmental progress.
  * Nothing here changes goals, plans or activities.
Dates are Kazakhstan (UTC+5) calendar dates; timestamps are stored in UTC and converted before bucketing.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, timezone

from app.i18n import tr

ALMATY = timezone(timedelta(hours=5))
OPEN = ("pending", "in_progress")
CLOSED_GOALS = ("milestone_reached", "discontinued")
MAX_PERIOD_DAYS = 366
THEME_MIN_OBSERVATIONS = 3
INCOMPLETE_MIN_ENTRIES = 3
INCOMPLETE_MAX_RATE = 0.5
CHANGE_MIN_ENTRIES = 5
CHANGE_MIN_DIFF = 0.25
SMALL_NUMBERS = 5  # below this many entries in a period, a comparison is shown with a caution


def local_date(dt: datetime) -> date:
    if dt.tzinfo is None:  # stored naive values are UTC
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(ALMATY).date()


# ------------------------------------------------------------------ records
@dataclass(frozen=True)
class Act:
    id: int
    title: str
    goal_id: int | None
    plan_id: int
    due: date | None
    status: str
    created_at: datetime
    completed_at: datetime | None


@dataclass(frozen=True)
class Obs:
    id: int
    day: date
    goal_id: int | None
    text: str
    follow_up: str | None


@dataclass(frozen=True)
class Mile:
    id: int
    goal_id: int
    status: str
    at: datetime
    note: str


@dataclass(frozen=True)
class GoalRec:
    id: int
    title: str
    status: str
    review_date: date | None
    baseline: str | None
    target: str | None
    plan_status: str


@dataclass(frozen=True)
class PlanRec:
    id: int
    title: str
    status: str
    review_date: date | None
    activity_count: int


# ------------------------------------------------------------------ periods
@dataclass(frozen=True)
class Period:
    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def prior(self) -> "Period":
        return Period(self.start - timedelta(days=self.days), self.start - timedelta(days=1))

    def has(self, d: date) -> bool:
        return self.start <= d <= self.end

    def as_dict(self) -> dict:
        return {"from": self.start, "to": self.end, "days": self.days}


def make_period(start: date | None, end: date | None, today: date, default_days: int = 28) -> Period:
    """Inclusive Almaty calendar dates. Raises ValueError with a user-safe message on an invalid range."""
    end = end or today
    start = start or end - timedelta(days=default_days - 1)
    if start > end:
        raise ValueError("The start date must not be after the end date")
    if (end - start).days + 1 > MAX_PERIOD_DAYS:
        raise ValueError(f"The period cannot be longer than {MAX_PERIOD_DAYS} days")
    return Period(start, end)


# ------------------------------------------------------------------ evidence
def ev(kind: str, id_: int, day: date | None, label: str) -> dict:
    return {"kind": kind, "id": id_, "ref": f"{kind}:{id_}", "date": day, "label": label}


def _short(text: str, n: int = 200) -> str:
    t = " ".join(text.split())
    return t if len(t) <= n else t[: n - 1] + "…"


ACTIVITY_STATUS_WORDS = {
    "pending": {"en": "pending", "ru": "к выполнению", "kk": "орындау керек"},
    "in_progress": {"en": "in progress", "ru": "в процессе", "kk": "орындалуда"},
    "completed": {"en": "completed", "ru": "выполнено", "kk": "орындалды"},
    "cancelled": {"en": "cancelled", "ru": "отменено", "kk": "бас тартылды"},
}


def act_ev(a: Act, lang: str = "en") -> dict:
    due = tr(lang, "due {date}", date=a.due.isoformat()) if a.due else tr(lang, "no due date")
    status = ACTIVITY_STATUS_WORDS.get(a.status, {}).get(lang) or a.status.replace("_", " ")
    return ev("activity", a.id, a.due, f"{a.title} ({due}, {status})")


def obs_ev(o: Obs) -> dict:
    return ev("observation", o.id, o.day, _short(o.text))


# ------------------------------------------------------------------ completion metrics
def _counted(acts: list[Act]) -> list[Act]:
    return [a for a in acts if a.status != "cancelled"]


def completion(acts: list[Act], p: Period, lang: str = "en") -> dict:
    """Metrics for activities DUE inside the period.

    An activity counts as completed for the period when its status is 'completed' and it was completed on or before
    the end of the period (completion time is converted to Almaty dates). Status history is not stored, so an item
    completed after the period ended is reported as 'completed later', never as completed within the period.
    """
    due = [a for a in _counted(acts) if a.due and p.has(a.due)]
    done, later, open_ = [], [], []
    on_time = late = 0
    untimed = []
    for a in due:
        if a.status != "completed":
            open_.append(a)
            continue
        if a.completed_at is None:
            untimed.append(a)  # completed but with no timestamp: counted as completed, flagged as a data issue
            done.append(a)
            continue
        c = local_date(a.completed_at)
        if c > p.end:
            later.append(a)
            continue
        done.append(a)
        if c <= a.due:
            on_time += 1
        else:
            late += 1
    n = len(due)
    return {
        "due": n,
        "completed": len(done),
        "completed_on_time": on_time,
        "completed_late": late,
        "completed_after_period": len(later),
        "not_completed": len(open_),
        "completed_without_timestamp": len(untimed),
        "completion_rate": round(len(done) / n, 4) if n else None,
        "evidence": {"due": [act_ev(a, lang) for a in due]},
    }


def completed_in_period(acts: list[Act], p: Period) -> list[Act]:
    return [a for a in _counted(acts) if a.status == "completed" and a.completed_at and p.has(local_date(a.completed_at))]


def buckets(acts: list[Act], p: Period) -> dict:
    """Daily buckets for periods up to 31 days, otherwise Monday-start weeks clipped to the period."""
    daily = p.days <= 31
    spans: list[tuple[date, date]] = []
    cur = p.start
    while cur <= p.end:
        if daily:
            nxt = cur
        else:
            nxt = min(p.end, cur + timedelta(days=6 - cur.weekday()))
        spans.append((cur, nxt))
        cur = nxt + timedelta(days=1)
    counted = _counted(acts)
    out = []
    for s, e in spans:
        out.append(
            {
                "start": s,
                "end": e,
                "due": sum(1 for a in counted if a.due and s <= a.due <= e),
                "completed": sum(
                    1 for a in counted if a.status == "completed" and a.completed_at and s <= local_date(a.completed_at) <= e
                ),
            }
        )
    return {"granularity": "day" if daily else "week", "points": out}


def overdue(acts: list[Act], today: date, lang: str = "en") -> dict:
    """Open activities whose due date has passed, as of today (the only date for which status is known)."""
    items = [a for a in _counted(acts) if a.status in OPEN and a.due and a.due < today]
    items.sort(key=lambda a: (a.due, a.id))
    bands = {"1-3 days": 0, "4-7 days": 0, "8-14 days": 0, "15+ days": 0}
    for a in items:
        d = (today - a.due).days
        bands["1-3 days" if d <= 3 else "4-7 days" if d <= 7 else "8-14 days" if d <= 14 else "15+ days"] += 1
    return {
        "as_of": today,
        "count": len(items),
        "bands": bands,
        "items": [{**act_ev(a, lang), "days_overdue": (today - a.due).days, "goal_id": a.goal_id} for a in items],
    }


# ------------------------------------------------------------------ comparison
def compare(acts: list[Act], obs: list[Obs], miles: list[Mile], p: Period) -> dict:
    def one(q: Period) -> dict:
        c = completion(acts, q)
        return {
            "from": q.start,
            "to": q.end,
            "due": c["due"],
            "completed": c["completed"],
            "completion_rate": c["completion_rate"],
            "observations": sum(1 for o in obs if q.has(o.day)),
            "milestone_entries": sum(1 for m in miles if q.has(local_date(m.at))),
        }

    cur, prev = one(p), one(p.prior)
    delta = None
    if cur["completion_rate"] is not None and prev["completion_rate"] is not None:
        delta = round(cur["completion_rate"] - prev["completion_rate"], 4)
    return {
        "current": cur,
        "previous": prev,
        "completion_rate_difference": delta,
        "small_numbers": min(cur["due"], prev["due"]) < SMALL_NUMBERS,
        "note": (
            "A difference between two periods describes what was recorded. It does not explain why, and it is not a "
            "measure of development."
        ),
    }


# ------------------------------------------------------------------ themes
_STOP = {
    "en": (
        "this that with from have been were what when where they them their there then than were will would could should "
        "about after before during while which these those into onto over under again also very much more most some such "
        "only just like each other both same many well still back down away because being doing done made make said says "
        "session sessions child today yesterday activity activities task tasks observed noted today week weeks time times "
        "needs need able once twice first second third"
    ),
    "ru": (
        "этот этого этой этих этом того тоже также было были была будет быть есть когда если чтобы после перед время "
        "очень более менее только который которая которые которых свои своей своего себя него неё них ними через между "
        "потому занятие занятия занятии ребёнок ребенок сегодня задание задания"
    ),
    "kk": ("бұл осы сол және немесе үшін кейін бұрын кезде болды болып болады екен өте тағы сабақ сабақта бала бүгін тапсырма"),
}
STOPWORDS = {w for ws in _STOP.values() for w in ws.split()}
_TOKEN = re.compile(r"[^\W\d_]{4,}", re.UNICODE)


def tokens(text: str) -> set[str]:
    return {t for t in (m.group(0).lower() for m in _TOKEN.finditer(text)) if t not in STOPWORDS}


def _excerpt_around(text: str, term: str, n: int = 160) -> str:
    low = text.lower()
    i = low.find(term)
    if i < 0:
        return _short(text, n)
    a = max(0, i - n // 3)
    return ("…" if a else "") + _short(text[a : a + n], n)


def themes(obs: list[Obs], p: Period) -> list[dict]:
    """Words that recur across distinct observations in the period. A frequency count, nothing more."""
    inp = [o for o in obs if p.has(o.day)]
    docs = {o.id: tokens(o.text) for o in inp}
    df: Counter[str] = Counter()
    for t in docs.values():
        df.update(t)
    n = len(inp)
    out = []
    for term, c in df.items():
        if c < THEME_MIN_OBSERVATIONS:
            continue
        if n >= SMALL_NUMBERS and c / n >= 0.9:  # present in nearly every note: boilerplate, not a theme
            continue
        hits = sorted((o for o in inp if term in docs[o.id]), key=lambda o: (o.day, o.id))
        out.append(
            {
                "term": term,
                "observation_count": c,
                "observations_in_period": n,
                "first": hits[0].day,
                "last": hits[-1].day,
                "evidence": [ev("observation", o.id, o.day, _excerpt_around(o.text, term)) for o in hits],
            }
        )
    out.sort(key=lambda t: (-t["observation_count"], t["term"]))
    return out[:8]


# ------------------------------------------------------------------ activities patterns
def _norm(title: str) -> str:
    return " ".join(title.lower().split())


def frequently_incomplete(acts: list[Act], p: Period) -> list[dict]:
    groups: dict[str, list[Act]] = defaultdict(list)
    for a in _counted(acts):
        if a.due and p.has(a.due):
            groups[_norm(a.title)].append(a)
    out = []
    for key, items in groups.items():
        if len(items) < INCOMPLETE_MIN_ENTRIES:
            continue
        done = [a for a in items if a.status == "completed" and (a.completed_at is None or local_date(a.completed_at) <= p.end)]
        rate = len(done) / len(items)
        if rate <= INCOMPLETE_MAX_RATE:
            out.append(
                {
                    "key": key,
                    "title": items[0].title,
                    "entries": len(items),
                    "completed": len(done),
                    "rate": round(rate, 4),
                    "items": items,
                }
            )
    out.sort(key=lambda g: (g["rate"], -g["entries"], g["key"]))
    return out


# ------------------------------------------------------------------ goals
def goal_evidence(
    goal: GoalRec, acts: list[Act], obs: list[Obs], miles: list[Mile], p: Period, window_days: int, lang: str = "en"
) -> dict:
    """Records tied to a goal inside the evidence window ending at the period end, plus the last record ever (<= end)."""
    win = Period(p.end - timedelta(days=window_days - 1), p.end)
    o_all = [o for o in obs if o.goal_id == goal.id and o.day <= p.end]
    m_all = [m for m in miles if m.goal_id == goal.id and local_date(m.at) <= p.end]
    a_all = [
        a
        for a in acts
        if a.goal_id == goal.id and a.status == "completed" and a.completed_at and local_date(a.completed_at) <= p.end
    ]
    recent = (
        [obs_ev(o) for o in o_all if win.has(o.day)]
        + [ev("milestone", m.id, local_date(m.at), _short(m.note)) for m in m_all if win.has(local_date(m.at))]
        + [act_ev(a, lang) for a in a_all if win.has(local_date(a.completed_at))]
    )
    days = [o.day for o in o_all] + [local_date(m.at) for m in m_all] + [local_date(a.completed_at) for a in a_all]
    return {"window": win, "recent": recent, "last_evidence": max(days) if days else None}


def review_reason(g: GoalRec, today: date) -> str | None:
    if g.status in CLOSED_GOALS:
        return None
    if g.status == "needs_review":
        return "Flagged for review by a specialist"
    if g.review_date and g.review_date <= today:
        return f"Review date {g.review_date.isoformat()} reached"
    return None


# ------------------------------------------------------------------ data gaps
def data_gaps(
    plans: list[PlanRec],
    goals: list[GoalRec],
    acts: list[Act],
    obs: list[Obs],
    miles: list[Mile],
    p: Period,
    today: date,
    lang: str = "en",
) -> list[dict]:
    out: list[dict] = []

    def gap(code, title, summary, evidence):
        out.append({"code": code, "title": title, "summary": summary, "evidence": evidence})

    active_goals = [g for g in goals if g.status not in CLOSED_GOALS and g.plan_status == "active"]
    if any(pl.status == "active" for pl in plans) and not any(p.has(o.day) for o in obs):
        gap(
            "no_observations",
            tr(lang, "No session observations in this period"),
            tr(lang, "No observation is recorded between these dates, so qualitative information is missing for the period."),
            [],
        )
    for pl in plans:
        if pl.status == "active" and pl.review_date is None:
            gap(
                f"plan_no_review:{pl.id}",
                tr(lang, "Active plan has no review date"),
                tr(lang, "Plan “{title}” has no review date.", title=pl.title),
                [ev("plan", pl.id, None, pl.title)],
            )
        if pl.status == "active" and pl.activity_count == 0:
            gap(
                f"plan_no_activities:{pl.id}",
                tr(lang, "Active plan has no activities"),
                tr(lang, "Plan “{title}” has no activities, so no completion data can exist.", title=pl.title),
                [ev("plan", pl.id, None, pl.title)],
            )
    for g in active_goals:
        missing = [tr(lang, n) for n, v in (("baseline", g.baseline), ("target milestone", g.target)) if not (v or "").strip()]
        if missing:
            gap(
                f"goal_incomplete:{g.id}",
                tr(lang, "Goal is missing information"),
                tr(lang, "Goal “{title}” has no {missing} recorded.", title=g.title, missing=tr(lang, " or ").join(missing)),
                [ev("goal", g.id, None, g.title)],
            )
    no_due = [a for a in _counted(acts) if a.due is None and a.status in OPEN]
    if no_due:
        gap(
            "activities_no_due_date",
            tr(lang, "Open activities without a due date"),
            tr(lang, "{n} open activities have no due date and cannot be counted as due or overdue.", n=len(no_due)),
            [act_ev(a, lang) for a in no_due],
        )
    untimed = [a for a in acts if a.status == "completed" and a.completed_at is None]
    if untimed:
        gap(
            "completed_without_timestamp",
            tr(lang, "Completed activities without a completion time"),
            tr(
                lang,
                "{n} activities are marked completed but have no completion time, so they cannot be placed in time.",
                n=len(untimed),
            ),
            [act_ev(a, lang) for a in untimed],
        )
    odd = [
        a for a in acts if a.status == "completed" and a.completed_at and local_date(a.completed_at) < local_date(a.created_at)
    ]
    if odd:
        gap(
            "completed_before_created",
            tr(lang, "Completion recorded before creation"),
            tr(lang, "{n} activities have a completion time earlier than their creation time.", n=len(odd)),
            [act_ev(a, lang) for a in odd],
        )
    unsupported = [g for g in goals if g.status == "milestone_reached" and not any(m.goal_id == g.id for m in miles)]
    if unsupported:
        gap(
            "milestone_without_entry",
            tr(lang, "Milestone reached without a documented entry"),
            tr(lang, "{n} goals have the status “milestone reached” but no milestone entry explaining it.", n=len(unsupported)),
            [ev("goal", g.id, None, g.title) for g in unsupported],
        )
    return out


# ------------------------------------------------------------------ insights
def build_insights(
    *,
    plans: list[PlanRec],
    goals: list[GoalRec],
    acts: list[Act],
    obs: list[Obs],
    miles: list[Mile],
    p: Period,
    today: date,
    evidence_days: int = 21,
    lang: str = "en",
) -> list[dict]:
    per = {"from": p.start, "to": p.end}
    res: list[dict] = []

    for t in themes(obs, p):
        res.append(
            {
                "key": f"theme:{t['term']}",
                "type": "repeated_theme",
                "title": tr(
                    lang,
                    "“{term}” appears in {n} of {of} observations",
                    term=t["term"],
                    n=t["observation_count"],
                    of=t["observations_in_period"],
                ),
                "summary": tr(
                    lang,
                    "The word “{term}” appears in {n} different observations between {first} and {last}. This counts wording in the notes; it does not say what the wording means.",
                    term=t["term"],
                    n=t["observation_count"],
                    first=t["first"].isoformat(),
                    last=t["last"].isoformat(),
                ),
                "period": per,
                "metric": {"observations": t["observation_count"], "of": t["observations_in_period"]},
                "evidence": t["evidence"],
                "caveat": tr(lang, "A recurring word is a prompt to re-read the notes, not a finding."),
            }
        )

    for g in frequently_incomplete(acts, p):
        res.append(
            {
                "key": f"incomplete:{g['key'][:80]}",
                "type": "frequently_incomplete",
                "title": tr(
                    lang, "“{title}” was completed {done} of {n} times", title=g["title"], done=g["completed"], n=g["entries"]
                ),
                "summary": tr(
                    lang,
                    "{n} entries of this activity were due between {start} and {end}; {done} are recorded as completed.",
                    n=g["entries"],
                    start=p.start.isoformat(),
                    end=p.end.isoformat(),
                    done=g["completed"],
                ),
                "period": per,
                "metric": {"completed": g["completed"], "due": g["entries"], "rate": g["rate"]},
                "evidence": [act_ev(a, lang) for a in g["items"]],
                "caveat": tr(
                    lang, "Recorded completion depends on who recorded it and when. It does not explain why an entry is open."
                ),
            }
        )

    cmp_ = compare(acts, [], [], p)  # completion only
    c, pr = cmp_["current"], cmp_["previous"]
    if (
        c["due"] >= CHANGE_MIN_ENTRIES
        and pr["due"] >= CHANGE_MIN_ENTRIES
        and cmp_["completion_rate_difference"] is not None
        and abs(cmp_["completion_rate_difference"]) >= CHANGE_MIN_DIFF
    ):
        d = cmp_["completion_rate_difference"]
        cur_ids = [act_ev(a, lang) for a in _counted(acts) if a.due and p.has(a.due)]
        prev_ids = [act_ev(a, lang) for a in _counted(acts) if a.due and p.prior.has(a.due)]
        res.append(
            {
                "key": "change:completion",
                "type": "activity_change",
                "title": tr(
                    lang,
                    "Recorded completion differs between periods ({a}% vs {b}%)",
                    a=round(c["completion_rate"] * 100),
                    b=round(pr["completion_rate"] * 100),
                ),
                "summary": tr(
                    lang,
                    "{c} of {d} activities due {s}–{e} are recorded as completed, compared with {pc} of {pd} in {ps}–{pe} ({diff} percentage points).",
                    c=c["completed"],
                    d=c["due"],
                    s=p.start.isoformat(),
                    e=p.end.isoformat(),
                    pc=pr["completed"],
                    pd=pr["due"],
                    ps=p.prior.start.isoformat(),
                    pe=p.prior.end.isoformat(),
                    diff=("+" if d > 0 else "") + str(round(d * 100)),
                ),
                "period": per,
                "metric": {"current_rate": c["completion_rate"], "previous_rate": pr["completion_rate"], "difference": d},
                "evidence": cur_ids + prev_ids,
                "caveat": tr(
                    lang,
                    "This describes recorded activity only. It does not show why the records differ, and it is not a measure of development.",
                ),
            }
        )

    for goal in goals:
        if goal.status in CLOSED_GOALS or goal.plan_status != "active":
            continue
        e = goal_evidence(goal, acts, obs, miles, p, evidence_days)
        if not e["recent"]:
            last = e["last_evidence"].isoformat() if e["last_evidence"] else tr(lang, "never")
            res.append(
                {
                    "key": f"goal_evidence:{goal.id}",
                    "type": "insufficient_evidence",
                    "title": tr(lang, "No recent records for goal “{title}”", title=goal.title),
                    "summary": tr(
                        lang,
                        "No observation, milestone entry or completed linked activity is recorded for this goal between {start} and {end}. Last record: {last}.",
                        start=e["window"].start.isoformat(),
                        end=e["window"].end.isoformat(),
                        last=last,
                    ),
                    "period": {"from": e["window"].start, "to": e["window"].end},
                    "metric": {"window_days": evidence_days},
                    "evidence": [ev("goal", goal.id, e["last_evidence"], goal.title)],
                    "caveat": tr(lang, "Missing records may mean work was not documented, not that no work happened."),
                }
            )

    for g in data_gaps(plans, goals, acts, obs, miles, p, today, lang):
        res.append(
            {
                "key": f"gap:{g['code']}",
                "type": "data_gap",
                "title": g["title"],
                "summary": g["summary"],
                "period": per,
                "metric": None,
                "evidence": g["evidence"],
                "caveat": tr(lang, "Data gaps limit what the charts can show; fixing them is a recording task."),
            }
        )
    return res
