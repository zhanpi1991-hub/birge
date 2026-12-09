"""Report builder: assembles a case report from recorded data, calculated metrics and reviewed insights.

Three kinds of content are kept apart and labelled in every section:
  * ``recorded``       facts exactly as entered by people (observations, milestone entries, goal fields)
  * ``calculated``     numbers produced by the fixed rules in ``analytics.py``
  * ``interpretation`` text written by a specialist (never generated here)

Nothing here is AI-generated and nothing is invented: absent evidence is listed under ``missing``.
"""

import hashlib
import json
from datetime import date

from sqlalchemy import select

from app import analytics as an
from app.models import ChildProfile, Goal, InsightReview, SupportPlan

LIMITATIONS = [
    {
        "code": "recorded_only",
        "text": "Figures are calculated from what was recorded. Activities or sessions that were not recorded are not counted.",
    },
    {
        "code": "not_achievement",
        "text": "Completing tasks is not developmental achievement, and this report makes no claim about development.",
    },
    {
        "code": "observations_moments",
        "text": "Observations are a specialist's notes from particular sessions and describe those moments only.",
    },
    {"code": "no_diagnosis", "text": "This report contains no diagnosis, assessment or treatment recommendation."},
    {"code": "timezone", "text": "All dates are Kazakhstan (UTC+5) calendar dates."},
]
FAMILY_LIMITATIONS = ["recorded_only", "not_achievement", "no_diagnosis"]


def jsonable(x):
    return json.loads(json.dumps(x, default=str))


def fingerprint(snapshot: dict) -> str:
    body = {k: v for k, v in snapshot.items() if k not in ("generated_at", "fingerprint")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()[:16]


def family_goal_ids(db, child: ChildProfile) -> set[int]:
    """Goals a parent may see: approved for parents, on a plan that is not a draft or archived."""
    return set(
        db.scalars(
            select(Goal.id)
            .join(SupportPlan, SupportPlan.id == Goal.plan_id)
            .where(
                SupportPlan.child_id == child.id,
                SupportPlan.status.notin_(("draft", "archived")),
                Goal.approved_for_parent.is_(True),
            )
        )
    )


def default_selection(rec, per: an.Period, goal_ids: list[int] | None = None) -> dict:
    """Everything in the period for the chosen goals (all goals when none are chosen), plus unlinked observations."""
    if goal_ids is None:
        goal_ids = [g.id for g in rec.goals if g.plan_status != "archived"]
    return {
        "goal_ids": goal_ids,
        "observation_ids": [o.id for o in rec.obs if per.has(o.day) and (o.goal_id is None or o.goal_id in goal_ids)],
        "milestone_ids": [m.id for m in rec.miles if per.has(an.local_date(m.at)) and m.goal_id in goal_ids],
    }


def build_snapshot(
    *,
    rec,
    per: an.Period,
    evidence_days: int,
    selection: dict,
    insights: list[dict],
    reviews: dict[str, InsightReview],
    today: date,
    visible_goals: set[int],
    generated_at,
) -> dict:
    goal_ids = set(selection["goal_ids"])
    obs_ids = set(selection["observation_ids"])
    mile_ids = set(selection["milestone_ids"])
    goals_sel = [g for g in rec.goals if g.id in goal_ids]
    # Activities counted in the report: those tied to a selected goal, plus those tied to no goal.
    acts = [a for a in rec.acts if a.goal_id is None or a.goal_id in goal_ids]
    comp = an.completion(acts, per)
    comp.pop("evidence", None)

    incomplete = [an.act_ev(a) for a in acts if a.due and per.has(a.due) and a.status in ("pending", "in_progress")]
    overdue = an.overdue(acts, today)
    activity = {
        "basis": "calculated",
        "completion": comp,
        "overdue_count": overdue["count"],
        "overdue_as_of": today,
        "incomplete_in_period": incomplete,  # recorded statuses of due activities not completed
        "comparison": an.compare(acts, rec.obs, rec.miles, per),
    }

    goals_out, missing = [], []
    for g in goals_sel:
        e = an.goal_evidence(g, rec.acts, rec.obs, rec.miles, per, evidence_days)
        due_g = [a for a in acts if a.goal_id == g.id and a.due and per.has(a.due) and a.status != "cancelled"]
        done_g = [a for a in due_g if a.status == "completed"]
        goals_out.append(
            {
                "id": g.id,
                "title": g.title,
                "status": g.status,  # recorded
                "baseline": g.baseline,
                "target": g.target,
                "review_date": g.review_date,
                "review_reason": an.review_reason(g, today),  # calculated
                "recent_evidence": len(e["recent"]),  # calculated
                "last_evidence": e["last_evidence"],
                "activities_due": len(due_g),  # calculated
                "activities_completed": len(done_g),
            }
        )
        if not e["recent"]:
            missing.append(
                {
                    "code": "goal_no_recent_evidence",
                    "title": f"No recent records for goal “{g.title}”",
                    "summary": f"No observation, milestone entry or completed activity is recorded for this goal in the {evidence_days} days up to {per.end.isoformat()}."
                    + (
                        f" The last record is dated {e['last_evidence'].isoformat()}."
                        if e["last_evidence"]
                        else " There is no record at all."
                    ),
                    "evidence": [],
                }
            )
        if not g.baseline or not g.target:
            missing.append(
                {
                    "code": "goal_missing_baseline_or_target",
                    "title": f"Goal “{g.title}” has no " + ("baseline" if not g.baseline else "target"),
                    "summary": "Without both a baseline and a target, a change in this goal cannot be described from the records.",
                    "evidence": [],
                }
            )

    observations = [
        {"id": o.id, "ref": f"observation:{o.id}", "date": o.day, "goal_id": o.goal_id, "text": o.text, "follow_up": o.follow_up}
        for o in sorted(rec.obs, key=lambda x: (x.day, x.id))
        if o.id in obs_ids and per.has(o.day)
    ]
    milestones = [
        {
            "id": m.id,
            "ref": f"milestone:{m.id}",
            "date": an.local_date(m.at),
            "goal_id": m.goal_id,
            "status": m.status,
            "note": m.note,
        }
        for m in sorted(rec.miles, key=lambda x: (x.at, x.id))
        if m.id in mile_ids and per.has(an.local_date(m.at))
    ]
    if not observations:
        missing.append(
            {
                "code": "no_observations_selected",
                "title": "No observations are included",
                "summary": "No session observation is selected or recorded in this period, so the report has no observation evidence.",
                "evidence": [],
            }
        )
    if comp["due"] == 0:
        missing.append(
            {
                "code": "no_activities_due",
                "title": "No activities were due in this period",
                "summary": "No completion rate is shown because there is nothing to divide by.",
                "evidence": [],
            }
        )
    for gap in an.data_gaps(rec.plans, rec.goals, rec.acts, rec.obs, rec.miles, per, today):
        if gap["code"] != "no_observations":
            missing.append({k: gap[k] for k in ("code", "title", "summary", "evidence")})

    reviewed = [i for i in insights if i["key"] in reviews and i["key"] in set(selection.get("insight_keys") or [])]
    unreviewed = sum(1 for i in insights if i["key"] not in reviews)
    insights_out = []
    for i in reviewed:
        r = reviews[i["key"]]
        insights_out.append(
            {
                "key": i["key"],
                "type": i["type"],
                "title": i["title"],
                "summary": i["summary"],  # calculated
                "caveat": i["caveat"],
                "evidence": i["evidence"],
                "review": {  # specialist interpretation
                    "reviewed_by": r.reviewed_by.full_name,
                    "reviewed_at": r.created_at,
                    "interpretation": r.interpretation,
                    "follow_up": r.follow_up,
                    "follow_up_due": r.follow_up_due,
                    "follow_up_done": r.follow_up_done_at is not None,
                    "changed_since_review": set(r.evidence_ids) != {e["ref"] for e in i["evidence"]},
                },
            }
        )

    fam_ids = visible_goals & goal_ids
    fam_acts = [a for a in rec.acts if a.goal_id is None or a.goal_id in visible_goals]
    fam_comp = an.completion(fam_acts, per)
    fam_comp.pop("evidence", None)
    snap = {
        "generated_at": generated_at,
        "period": per.as_dict(),
        "evidence_days": evidence_days,
        "activity": activity,
        "goals": goals_out,
        "observations": observations,
        "milestones": milestones,
        "insights": insights_out,
        "unreviewed_insight_count": unreviewed,
        "missing": missing,
        "limitations": LIMITATIONS,
        "family_stats": {
            "completion": fam_comp,
            "goal_ids": sorted(fam_ids),
            "goal_activities": {
                str(g["id"]): {"due": g["activities_due"], "completed": g["activities_completed"]}
                for g in goals_out
                if g["id"] in fam_ids
            },
        },
    }
    snap["fingerprint"] = fingerprint(jsonable(snap))
    return jsonable(snap)


def build_family_content(*, snapshot: dict, edits: dict, title: str, approved_at, approved_by: str) -> dict:
    """The only content a parent can read. Built from an explicit allow-list; internal text is never copied in."""
    fam = snapshot["family_stats"]
    allowed = set(fam["goal_ids"])
    texts = edits.get("goal_texts") or {}
    goals = []
    for g in snapshot["goals"]:
        if g["id"] not in allowed:
            continue
        counts = fam["goal_activities"].get(str(g["id"]), {"due": 0, "completed": 0})
        goals.append(
            {
                "id": g["id"],
                "title": g["title"],
                "status": g["status"],
                "activities_due": counts["due"],
                "activities_completed": counts["completed"],
                "summary": ((texts.get(str(g["id"])) or {}).get("family") or None),
            }
        )
    comp = fam["completion"]
    return jsonable(
        {
            "title": title,
            "period": snapshot["period"],
            "approved_at": approved_at,
            "approved_by": approved_by,
            "summary": edits.get("family_summary") or None,
            "activity": {
                "due": comp["due"],
                "completed": comp["completed"],
                "completion_rate": comp["completion_rate"],
            },
            "goals": goals,
            "follow_ups": [
                {"text": f["text"], "due": f.get("due")} for f in (edits.get("follow_ups") or []) if f.get("family_visible")
            ],
            "limitations": FAMILY_LIMITATIONS,
        }
    )
