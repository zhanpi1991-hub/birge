# AI and automation safety

Status: describes the behaviour implemented at this commit. **No part of BIRGE uses a large language model or any external AI service.** Nothing here has been clinically validated, legally reviewed or certified, and BIRGE is not production-ready.

## Inventory: what is automated and how
| Component | Mechanism | Code |
|---|---|---|
| Milo (child helper) | Keyword lists + fixed templates (rule-based). Not AI. | `backend/app/milo.py` |
| Specialist Intelligence insights (repeated themes, frequently-incomplete activities, activity change, data gaps) | Deterministic counting and thresholds over recorded data. Every insight lists the records it was computed from. | `backend/app/analytics.py` |
| Draft summaries, report sections, review questions | Assembled by fixed rules from the insights ("Calculated draft"). Labelled *not AI-generated*. | `backend/app/ai_service.py` |
| Report builder | Specialist selects goals, observations and insights; a snapshot is stored; a specialist edits and approves it. | `backend/app/routers/reports.py` |
| Translation (ru/kk) | Hand-written draft strings in the repository. No machine-translation service at runtime. | `frontend/src/locales`, `backend/app/narrative_catalog.py` |

`ai_service.ADAPTERS` is intentionally empty and `BIRGE_AI_PROVIDER` defaults to empty, so every draft is deterministic. The provider interface exists only so a future adapter can be added; **no adapter has been written, tested or reviewed**. The Intelligence page states this ("No AI provider is configured…") and the draft label says "Not AI-generated". If an external provider were ever added it must subclass `ExternalProvider`, which passes only a payload with names, case codes, e-mails and phone numbers removed; that scrubbing is a best-effort pattern/term match and has not been independently reviewed.

## Principles enforced in code
1. **Humans decide.** Insights are observations of recorded data, not diagnoses. Every draft has `requires_approval=True`. A report reaches a family only after a specialist approves it, writes a family summary, **and** explicitly shares it.
2. **Evidence.** Each insight carries references to the underlying records and a plain-language caveat. Few records yield a "not enough evidence" insight or an explicit data gap rather than a conclusion. Sparse comparisons are labelled as such.
3. **No clinical claims.** The product avoids diagnosis, prediction, scoring or ranking of children. Reports always include limitation statements (recorded data only; not a measure of achievement; no diagnosis or treatment recommendation; Kazakhstan time zone). Tests assert these appear.
4. **Privacy of source material.** Child-originated data (feelings, help requests, Milo use) and private specialist notes are excluded from insights, drafts, reports and the family view. Tests assert this.
5. **Audit.** Reading intelligence, generating drafts, reviewing insights, creating/editing/approving/sharing/unsharing reports, Milo use and help requests are audited by event name and ids, without copying note content.
6. **Consent gating.** Child Space requires `child_space_access` + `data_processing`; Milo additionally requires `ai_companion`; the Parent Hub requires `parent_portal_access`. Withdrawal takes effect on the next request.

## Milo-specific safety design
See [CHILD_SPACE.md](CHILD_SPACE.md). In short: replies come only from fixed templates and the child's own approved tasks; message text is never stored, echoed or sent anywhere; distress, medical, private-information, dependency and override keywords produce a fixed redirect to a trusted adult; a disclosure ("a computer helper, not a person") accompanies every reply; Milo cannot be switched on without consent.

## Language and drafts
Server-built narrative sentences (insight titles, summaries, caveats, definitions, notices) follow the request language using a hand-written draft catalog. The *body text of deterministic drafts* and the text frozen in report snapshots remain in English so a report's content fingerprint does not change when someone switches language; the interface says so. Specialist-written text is never translated.

## Known risks and limitations
- **Keyword safeguards are weak.** Rephrasing, spelling mistakes, code-switching, slang and languages other than en/ru/kk are not handled. False positives are possible. This must not be presented as safeguarding or crisis detection.
- Thresholds in the analytics (what counts as a "repeated theme", "frequently incomplete", a trend) are developer choices with no clinical or statistical validation. Small samples can produce misleading patterns despite caveats.
- Theme detection counts repeated words (after removing stop-words) across observations, not meaning; synonyms are not linked and a word repeated by coincidence can be reported as a theme.
- Reviewers may over-trust calculated output. Labels and caveats reduce, but cannot eliminate, automation bias.
- Draft translations (ru/kk) of safety wording, consent explanations, Milo replies and narrative sentences have **not** been reviewed by native speakers or domain experts; meaning may be off in places.
- No red-team or adversarial evaluation of Milo beyond the project's automated tests. No bias or fairness evaluation of insights across languages or groups.
- If an external AI provider is added later, a data-protection impact assessment, contractual review, de-identification testing, prompt-injection handling and retention rules are all required first; none exist today.
