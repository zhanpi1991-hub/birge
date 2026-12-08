# BIRGE — product overview

> One support team. One shared understanding. Better coordinated support.

## Problem hypothesis (unvalidated)
Children who receive support in inclusive education are usually helped by several adults at once: specialists, teachers, parents, and a coordinator. We **hypothesize** that plans, goals, home activities and session notes are scattered across documents and chat threads, so the adults lack one current picture, parents are unsure what to do at home, and coordinators cannot see what is overdue or due for review.
**No interview, survey or pilot has confirmed this yet.** See [VALIDATION_HYPOTHESES.md](VALIDATION_HYPOTHESES.md) for how we intend to test it.

## Target users
| User | What they need from the tool |
|---|---|
| Administrator / coordinator | See caseload, overdue work and upcoming reviews; manage cases, assignments and consent; review audit events |
| Specialist | One place for the plan, measurable goals, activities for the family, session observations and review preparation — for assigned cases only |
| Parent | Know what the plan is, what to do this week, mark it done and tell the team how it went — for their own child only |

## Product solution
A shared workspace around the **individual support plan**: goals with a baseline and target milestone, activities assigned to the right person with due dates, session observations, parent feedback, consent records, and progress and review views computed from those records. It coordinates people; it is not a clinical system, does not diagnose, and does not replace school or government systems.

## Core workflow
1. Administrator creates a pseudonymous case, assigns specialists, links the parent, records consent.
2. Specialist creates the plan, defines goals (baseline, target, review date) and chooses which goals to share with the parent.
3. Specialist assigns activities (to the parent or to colleagues) with due dates and related goals.
4. Parent sees the shared plan, completes activities and leaves feedback.
5. Specialist records session observations and **documents milestone status** with evidence.
6. Dashboard, progress view and printable report update from the same records; reviews are flagged when due.

## What makes it different (design stance, not a market claim)
- **Three separated signals:** task completion, documented milestone status and qualitative notes are never merged into one "score". Finishing activities does not mark a goal achieved.
- **Consent-aware by construction:** data-processing and parent-portal consent are enforced by the server; withdrawal immediately closes access.
- **Least-privilege roles:** specialists see assigned cases only; parents see only approved goals and never internal observations.
- **Transparent numbers:** every metric is a documented rule over database rows (see PRODUCT_SPECIFICATION.md), reproducible, with "—" instead of invented values.
- **Audited:** sensitive operations and denied access attempts are logged.
We have not benchmarked BIRGE against other tools and make no comparative claim.

## Limitations (summary; full list in [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md))
Synthetic data only; English-only UI; no email invitations, password reset, notifications or attachments; SQLite verified, PostgreSQL not; no independent security or legal review; effectiveness for children's outcomes is unproven and not claimed.
