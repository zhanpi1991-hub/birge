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
- Milo additionally requires `ai_companion` consent; without it `POST /child/milo` returns 403 and the home page reports Milo as disabled. (The consent is named `ai_companion` for historical reasons; Milo does not use AI, see below.)
- Consent history is append-only: each change is a new record. Admins and the linked parent can record consent; the child cannot.
- Task lookups return the same 404 whether a task does not exist, belongs to someone else, or is not approved for the child.
- Only an administrator can create a child account (`POST /children/{id}/child-account`); a child cannot self-register.

## Milo (rule-based, not an AI model)
Milo is a small keyword-and-template helper in `backend/app/milo.py`.
- **No language model, no external service, no network call.** Intent is chosen either from a button or by matching keyword lists (`classify`). Replies are fixed, hand-written templates in English, Russian and Kazakh filled with the child's own approved task titles and steps.
- Intents: what now, schedule, steps, explain, choose, encourage, help. Safety intents: sensitive, medical, private, dependency, override.
- Sensitive, medical, private-information, dependency and "override" messages return a fixed reply that points to a trusted adult and offers the help button. Keywords of all three languages are checked whatever language the child selected. A false alarm only redirects to an adult.
- Milo does not echo or store what the child typed (messages are limited to 200 characters). The audit entry `milo.use` stores only the intent label and a safety flag.
- A disclosure that Milo is a computer helper, not a person, and cannot give health advice, is returned with every reply.
- Unknown messages get a fixed "I can't help with that, try a button or ask an adult" reply.

## What adults see
- Specialists and parents see help requests in an inbox (acknowledge / resolve) and the feelings check-in history for assigned or linked children.
- Specialists control which activities are child-visible; the child never sees goals, observations, reports, insights or notes.

## Limitations and known risks
- Keyword matching is crude: it will miss rephrased or misspelled distress, and it will falsely trigger on innocent words. It is **not a safeguarding system** and must never be relied on to detect harm. Real deployment needs a documented escalation procedure with trained staff.
- Help requests are not monitored in real time; nobody is paged. An adult must open the inbox.
- Reminders only appear while the page is open.
- Russian and Kazakh Milo, UI and task-translation wording is a machine/assistant draft, not reviewed by native speakers or child-development specialists. Reading level was not tested with children.
- No accessibility testing with assistive-technology users beyond automated and manual checks by the developer; no age-banded design validation.
- Task translations are entered by specialists; untranslated tasks display in their original language.
- Authentication for children uses an email and password in this prototype; a production design would need an age-appropriate sign-in approach.
- Not evaluated for legal compliance (e.g. children's data protection rules, parental consent law) in any jurisdiction.
- Data is synthetic; no real child data should be entered until the production prerequisites in the QA report are met.
