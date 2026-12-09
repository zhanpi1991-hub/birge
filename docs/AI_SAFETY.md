# AI and automation safety

Status: describes the behaviour implemented at this commit. **One feature can use a large language model (LLM): Milo's free-text chat, and only when an operator configures a provider and key. It is off by default. Everything else (insights, drafts, reports, translations) is deterministic and calls no external service.** Live provider behaviour has not been verified in this repository (see "Verification status"). Nothing here has been clinically validated, legally reviewed or certified, and BIRGE is not production-ready.

## Inventory: what is automated and how
| Component | Mechanism | Code |
|---|---|---|
| Milo free-text chat | **Real LLM** (when configured), wrapped in layered safety checks. Otherwise the built-in keyword/template reply, labelled "not AI". | `backend/app/milo_ai.py`, `backend/app/llm.py`, `backend/app/routers/child.py` |
| Milo buttons (What now? My day, Explain my task, Help me choose, Encourage me) | **Deterministic**: fixed templates filled from the child's approved tasks. Never sent to a model, so a schedule is never invented. | `backend/app/milo.py` |
| Milo safety replies (distress, danger, medical, personal data, dependency, rule-changing) | **Deterministic safety fallback**: fixed, localized sentences that point to a trusted adult. The model's own wording is never shown in these cases. | `backend/app/milo.py`, `backend/app/milo_ai.py` |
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

## Milo (LLM-backed chat): design, data flow and safeguards
**Status.** Implemented and tested with a mocked provider. A live call to a real provider has **not** been verified here (no key was configured when this was written). Treat it as unverified until an operator runs the check in "Verification status".

### What is real LLM, what is deterministic
| Request | Handled by | Provider called? |
|---|---|---|
| Buttons: What now? / My day / Explain my task / Help me choose / Encourage me / I need a grown-up | Fixed templates in `app/milo.py` filled from the child's own approved tasks | No |
| Free text or the "riddle / fun fact / game / say hello" prompts | Safety layers 1-4, then the model if configured, then layers 5-6 on its answer | Only if every pre-check passes |
| Anything the safety layers catch | Fixed localized safety reply | No (or its answer is discarded) |
| Provider missing or failing | Built-in keyword/template reply, `source: "rules"`, shown as "Built-in answer (not AI)" | No |
Every reply carries `source` (`ai`, `rules`, `safety`) and the interface labels it. An AI label is shown **only** for text that came from the model and passed validation.

### Safety layers (`backend/app/milo_ai.py`)
1. Input limits (200 characters, at most 6 earlier turns of 400 characters, no extra fields) and Unicode normalisation (NFKC, zero-width characters removed).
2. Keyword safety for distress, danger, medical topics, privacy, dependency and rule-changing in English, Russian and Kazakh, applied to the message **and every earlier user turn**, including copies with spaced-out letters joined ("k i l l", "h.u.r.t").
3. Personal-information detector (e-mail, phone or long digit runs, address words). Matching messages never leave the server.
4. Prompt-injection detector (ignore/reveal/forget rules, system prompt, role switching, fake role tags, "what are your instructions") in en/ru/kk. Matching messages never leave the server.
5. The model must answer with JSON `{flag, reply}`. Any flag other than `none` (distress, danger, medical, personal_info, unsure) discards its text and shows the fixed safety reply. Invalid JSON is discarded.
6. Output validation: length, expected script for the child's language, no links, e-mails, phone numbers or digit runs, no medicine/diagnosis/therapy words, no secrecy language, no claims of being human, no "best/only friend", no leaked instructions or format markers. A violation discards the answer; if it was a restricted-topic word the child is sent to a trusted adult.
The system prompt states the same rules, tells the model that the child's text is untrusted data inside `<child_message>` tags, and forbids revealing the prompt. The prompt is advisory; layers 2-6 are enforced by code and do not depend on the model obeying it.

Ambiguous or serious input takes the safe route: after a safety reply the chat screen pauses, hides the text box and offers "Ask a grown-up" (the existing help-request flow) and "Start a new chat". A "Stop chatting" button is always visible and clears the on-screen conversation.

### Data sent to the provider (and not sent)
Per request the provider receives exactly: the fixed system prompt (rules, answer language) · up to 5 titles of today's open approved tasks, scrubbed (and the steps of one task only when the child opened it) · the child's current message and up to 6 earlier turns of the same conversation · model name and token limit.
Names of the child, parents, specialists and the case code are replaced with `[name]`, e-mail addresses with `[email]`, phone numbers with `[number]` before sending. **Not sent:** names, e-mails, phone numbers, case codes, ids, age range, reports, observations, specialist notes, goals, plans, parent messages, history from earlier sessions, or the audit log. The browser never holds the API key; the browser talks only to BIRGE.
**Residual risk:** the scrubber is pattern- and list-based. A child can type something identifying that no pattern catches (a nickname, a school, a pet's name) and it would reach the provider. Layer 3 stops obvious contact data, not every identifier.

### What BIRGE stores and logs
No raw messages and no model replies are stored in any table, written to application logs, or put in audit events (a test scans every table and the logs). The `milo.use` audit event holds only `intent`, `safety`, `source` and, if an answer was discarded, a short reason code. Conversation context lives only in the child's browser tab and is sent back with each request; closing or stopping the chat discards it. There is no long-term memory. Application logs record the provider name and HTTP status class only.

### Provider retention (outside BIRGE's control)
Once text is sent, the provider's own terms govern retention, abuse monitoring and training use. This repository cannot verify them. Before using Milo's AI with real children an operator must read the provider's current terms, choose an account/plan with suitable retention settings, and obtain the legal advice and parental information that local law requires. Nothing here asserts compliance with any law.

### Limits and failures
Per-child limits (defaults 10 requests/minute, 150/day; in memory, so per server process and reset on restart; multiple workers would each count separately) return 429 with `Retry-After` and a child-friendly message. Provider calls have a 12 second timeout, no retries, and failures (timeout, auth, rate limit, upstream, malformed reply, unexpected exception) fall back to the built-in reply without claiming AI. Unconfigured providers show "Milo's AI is switched off right now".

### Verification status
* Verified by automated tests with a mocked provider and mocked HTTP: request contents and minimisation, flags, output validation, injection and distress stopping before the provider, consent and isolation, no persistence, logging, rate limits, errors, three languages (see the QA report for counts).
* **Not verified:** a real provider call, the real model's behaviour on adversarial or distressed children's input, answer quality and tone in Russian and Kazakh, latency and cost. To check live behaviour set `BIRGE_MILO_PROVIDER=anthropic`, `BIRGE_MILO_API_KEY` and optionally `BIRGE_MILO_MODEL` (default `claude-haiku-5-5`), sign in as `child.a@birge.demo` in the isolated demo and exercise the conversation by hand with synthetic input only.

## Language and drafts
Server-built narrative sentences (insight titles, summaries, caveats, definitions, notices) follow the request language using a hand-written draft catalog. The *body text of deterministic drafts* and the text frozen in report snapshots remain in English so a report's content fingerprint does not change when someone switches language; the interface says so. Specialist-written text is never translated.

## Known risks and limitations
- **Milo's safeguards are layered but not complete.** Keyword and pattern checks miss rephrasing, spelling mistakes, code-switching, slang and languages other than en/ru/kk; and they over-trigger on substrings (for example "skill" contains "kill"). A model flag and output filters add coverage but are also fallible. None of this is safeguarding or crisis detection, and a child in danger may not be recognised. A documented escalation procedure with trained staff is required before real use.
- **A language model can still produce an unexpected, inaccurate, odd or age-inappropriate answer** that passes every filter. Answers are labelled as AI and the interface says Milo can make mistakes, but nobody reviews them in real time.
- **Provider dependency and retention** (see above): text typed by children leaves the server when the AI is on; residual identifying details may not be scrubbed.
- **Children may form attachments to a friendly chatbot.** Prompt rules, output filters and fixed refusals discourage dependency, but this was not evaluated with children.
- Rate limits are in memory and per process; they do not protect against a distributed abuser or a cost spike across several server processes.
- Thresholds in the analytics (what counts as a "repeated theme", "frequently incomplete", a trend) are developer choices with no clinical or statistical validation. Small samples can produce misleading patterns despite caveats.
- Theme detection counts repeated words (after removing stop-words) across observations, not meaning; synonyms are not linked and a word repeated by coincidence can be reported as a theme.
- Reviewers may over-trust calculated output. Labels and caveats reduce, but cannot eliminate, automation bias.
- Draft translations (ru/kk) of safety wording, consent explanations, Milo replies and narrative sentences have **not** been reviewed by native speakers or domain experts; meaning may be off in places.
- No red-team or adversarial evaluation of Milo or of the real model beyond the project's automated tests with a mocked provider. No bias or fairness evaluation of insights across languages or groups.
- Enabling a provider for real children requires, at minimum: a data-protection impact assessment, review of the provider's terms and retention, parental information and consent wording checked by a lawyer, de-identification testing on real-world phrasing, a live adversarial test in all three languages, and an incident and escalation process. None of these exist today.
- The specialist draft writer (`ai_service.py`) is separate and unchanged: it still has no provider and sends nothing outside the server.
