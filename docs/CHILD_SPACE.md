# Child Space

Status: implemented prototype with synthetic data. It has **not** been clinically validated, legally reviewed, or tested with real children. Russian and Kazakh text is a draft awaiting native-speaker review (see [LOCALIZATION.md](LOCALIZATION.md)).

## What it is
A simplified, calm view for a child who has their own login. It shows only the activities a specialist has explicitly marked *visible to the child*, in the child's language. Code: `backend/app/routers/child.py`, `backend/app/childspace.py`, `backend/app/milo.py`; UI: `frontend/src/app/(child)/child/*`, `frontend/src/components/child/*`.

## What a child can do
| Feature | Behaviour |
|---|---|
| Today's schedule | Open tasks due today or in the last 3 days, plus tasks finished today, ordered morning → afternoon → evening. Older open tasks stay visible to adults only. Later tasks are only counted. |
| Task detail | Title, icon and up to 8 short steps (the activity's instructions if there are no steps). Localized when the specialist supplied a translation, otherwise the original text. |
| Complete a task | Sets the activity to completed and records the child as the completer. Audited (`activity.complete`, `by: child`). |
| Reminders | Up to 3 in-page reminders ("now", "waiting", "later") computed from time of day and due date. No push notifications. |
| Feelings check-in | One of five fixed feelings. Stored with a timestamp; no free text. Audited without content. |
| Ask for help | Choose a recipient (parent or specialist) and optionally a task. **No free text.** Creates a help request visible to the adults; a second request to the same recipient while one is open returns the existing one. Fails with 409 if no trusted adult is linked. |
| Stars and badges | Derived from completed activities (totals and day streak). No leaderboards or comparison with other children. |
| Milo | See below. |

## Permissions and consent
- Only users with role `child` linked to a `ChildAccount` can reach `/child/*`. Every route depends on `get_child_context` (`backend/app/access.py`): the child sees **only their own profile**; other roles get 403.
- Access requires both `child_space_access` **and** `data_processing` consent to be currently *granted* for that child, the child's case must not be closed, and the account must belong to the same organization. If either consent is withdrawn the child's API calls return 403 immediately.
- Milo additionally requires `ai_companion` consent; without it `POST /child/milo` returns 403 and the home page reports Milo as disabled, and no provider call is made. (`ai_companion` now means exactly what it says: consent to the AI helper. With the provider off, Milo still needs it.)
- Consent history is append-only: each change is a new record. Admins and the linked parent can record consent; the child cannot.
- Task lookups return the same 404 whether a task does not exist, belongs to someone else, or is not approved for the child.
- Only an administrator can create a child account (`POST /children/{id}/child-account`); a child cannot self-register.

## Milo (AI helper with rule-based safeguards)
Milo is a chat helper in `backend/app/milo.py` (fixed templates and keyword lists), `backend/app/milo_ai.py` (safety layers and prompt) and `backend/app/llm.py` (provider interface). Full design, data flow and risks: [AI_SAFETY.md](AI_SAFETY.md).
- **Two kinds of answers.** Buttons (What now?, My day, Explain my task, Help me choose, Encourage me) are **deterministic templates** filled with the child's own approved tasks; no model is involved. Free-text messages and the prompts "riddle / fun fact / game / say hello" go to a **language model only when an operator has configured one** (`BIRGE_MILO_PROVIDER`, `BIRGE_MILO_API_KEY`). Otherwise they get the older keyword-and-template reply.
- **Honest labelling.** Every Milo message is labelled in the chat: "AI answer", "Built-in answer (not AI)" or "Safety message". A badge and a short note say Milo is an AI helper, not a person, can make mistakes and does not remember the chat; when no provider is configured the page says Milo's AI is switched off.
- **Safety first.** Distress, danger, medical, personal-information, dependency and rule-changing messages are caught before the model is called and get a fixed localized reply pointing to a trusted adult. After such a reply the chat pauses and offers "Ask a grown-up" (the existing help flow). The model must also self-flag; its output is validated and may be discarded. "Ask a grown-up" and "Stop chatting" are always visible.
- **Consent.** Requires `child_space_access`, `data_processing` and `ai_companion`; withdrawing any of them stops Milo on the next request. Without a provider, withdrawing consent still has the same effect.
- **Privacy.** The message, earlier turns of the same open chat (at most 6) and up to 5 scrubbed task titles may be sent to the provider; no names, e-mails, case codes, reports, notes or parent messages. Nothing the child writes and nothing Milo says is stored or logged by BIRGE (audit keeps intent, safety flag, source). The conversation exists only in the browser tab. See AI_SAFETY.md for what the provider may retain.
- **Limits.** 200 characters per message; 10 requests/minute and 150/day per child by default (429 with a friendly message); 12 second provider timeout, with fallback to the built-in reply on any failure.
- Milo can suggest riddles, small word games and facts, explain simple things and help pick or break down a task. It does not diagnose, give health or medication advice, do schoolwork for the child, decide about plans or goals, ask for personal details or encourage secrecy; these are prompt rules **and** code checks.
- Languages: English, Russian, Kazakh (the child's account language). The Russian and Kazakh interface text, templates and prompts are drafts awaiting native review; the real model's Russian and Kazakh quality is unverified.

## What adults see
- Specialists and parents see help requests in an inbox (acknowledge / resolve) and the feelings check-in history for assigned or linked children.
- Specialists control which activities are child-visible; the child never sees goals, observations, reports, insights or notes.

## Limitations and known risks
- Keyword matching in the safety layers is crude: it will miss rephrased or misspelled distress, and it will falsely trigger on innocent words. It is **not a safeguarding system** and must never be relied on to detect harm. Real deployment needs a documented escalation procedure with trained staff.
- Help requests are not monitored in real time; nobody is paged. An adult must open the inbox.
- Reminders only appear while the page is open.
- Russian and Kazakh Milo, UI and task-translation wording is a machine/assistant draft, not reviewed by native speakers or child-development specialists. Reading level was not tested with children.
- No accessibility testing with assistive-technology users beyond automated and manual checks by the developer; no age-banded design validation.
- Task translations are entered by specialists; untranslated tasks display in their original language.
- Authentication for children uses an email and password in this prototype; a production design would need an age-appropriate sign-in approach.
- Not evaluated for legal compliance (e.g. children's data protection rules, parental consent law) in any jurisdiction.
- Data is synthetic; no real child data should be entered until the production prerequisites in the QA report are met.
