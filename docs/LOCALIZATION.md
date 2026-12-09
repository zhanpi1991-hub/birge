# Localization (English, Russian, Kazakh)

Status: all adult pages, the Parent Hub, Child Space and Milo are available in English (`en`), Russian (`ru`) and Kazakh (`kk`). **The Russian and Kazakh texts are draft translations written by the development assistant. No native speaker has reviewed them.** They must be reviewed before any real use. This document makes no claim of translation quality, legal accuracy or production readiness. Adult pages show a visible "draft translation, not yet reviewed by a native speaker" notice whenever the language is not English (the Parent Hub shows its own equivalent notice).

## Architecture
**Frontend**
- Dictionaries: `frontend/src/locales/{en,ru,kk}.ts`, each a typed `Record<Key, string>` where `Key` comes from `en.ts`. `{name}` placeholders are interpolated.
- `frontend/src/lib/translate.ts` holds the pure `translate(lang, key, vars)` function (used by `api.ts` for error text without a circular import). Unknown language falls back to English; the key lookup is type-checked, so a missing key is a compile error.
- `frontend/src/lib/i18n.tsx`: `I18nProvider` / `useI18n()` expose `{ lang, setLang, t }`. The provider remounts its subtree (`<Fragment key={lang}>`) on a language change so no component keeps stale-language state or fetched text.
- `frontend/src/lib/format.ts` maps backend codes (statuses, consent names and states, audit actions) to translation keys through helpers such as `label(t, CASE_STATUS, code)`. An unknown code is shown as-is rather than hidden.
- Dates and numbers: `fmtDate`/`fmtDateTime` and number formatting use the active locale and Asia/Almaty time (`setLocale`).

**Backend**
- `backend/app/i18n.py`: `request_language` reads `Accept-Language` (the frontend sends the current language on every request); `tr(lang, template, **kw)` looks up a fixed English template and returns the ru/kk draft translation, falling back to English. The ru/kk narrative catalog lives in `backend/app/narrative_catalog.py`.
- Localized at read time: dashboard events and review reasons, progress notice, intelligence definitions/notice/AI-status message, insight titles/summaries/caveats, comparison note, and the draft label. Numbers, keys, evidence references and review identifiers are language-independent.
- Child Space replies (Milo) and task text use the **account's** stored language.

## Language preference
- Signed out: the choice is kept in `localStorage` (`LANG_STORAGE_KEY`).
- Signed in: choosing a language saves it to the account (`PATCH /auth/me/language`) and applies it after the save returns. On sign-in the account's saved language wins, unless the person explicitly picked a language on the sign-in page, in which case that choice is saved to the account. A language left in `localStorage` by someone else therefore does not override an account's saved preference.
- Switching language remounts the page and refetches data, so content does not briefly appear in the previous language.

## Milo's AI chat
The interface strings (`milo.*`) and the fixed safety replies are dictionary/template text in all three languages. AI answers are generated in the child's account language by the model on request (`Answer in Russian/Kazakh/English` in the prompt) and are **not** translated or edited by BIRGE. If the model answers in the wrong script the answer is discarded and a built-in reply is shown. Safety keyword and injection patterns cover English, Russian and Kazakh and are always applied regardless of the selected language.

## Deliberately not translated (known limitations)
- Text written by people: goal and plan titles, observations, feedback, family messages, task text (unless a specialist enters a task translation for the child), user names.
- The body of deterministic drafts, and text frozen inside report snapshots (reviewed insight text, dynamic "missing evidence" items, edited sections). Freezing them in English keeps the snapshot fingerprint independent of the viewer's language; the interface shows a note. Static report limitations and section labels are translated on the frontend from codes.
- The HTML page title/metadata in `app/layout.tsx`.
- Server error messages for unexpected failures use a generic translated message; some validation details from the API may remain in English.
- Browser or OS-supplied text (native date pickers, validation bubbles) follows the browser locale, not the app setting.

## Tests that guard localization
- `frontend/src/test/i18n.test.ts`: identical key sets and placeholders across the three languages; interpolation; locale-aware dates.
- `frontend/src/test/adult-localization.test.tsx`: every adult route (dashboard, cases, every case tab, intelligence, report list and builder, activities, people, audit, print summary) renders in ru and kk with no English dictionary sentence leaking onto the page; no ru/kk entry equal to English except an allow-list; every `t("…")` key used in source exists; dynamic key families are complete.
- `frontend/src/test/family-hub.test.tsx`, `child-space.test.tsx`, `language-and-inbox.test.tsx`: Parent Hub and Child Space localization and the language-switch race.
- `backend/tests/test_server_localization.py`: server text follows `Accept-Language`, structure and numbers do not change, the "not AI" draft label survives translation.
The fallback detector is limited to full dictionary sentences of three or more words; it cannot find strings that were never put in a dictionary.

## Items needing native-speaker review
1. All `ru.ts` and `kk.ts` strings (about 880 keys), prioritising: consent and privacy explanations, withdrawal wording, report-sharing and approval dialogs, error messages.
2. `backend/app/narrative_catalog.py` and the templates in `backend/app/i18n.py` (insight titles, caveats, definitions, notices).
3. Milo replies and disclosures in `backend/app/milo.py` (also needs child-development review), Milo's ru/kk keyword and injection patterns, the new `milo.*` chat labels, **and the model-facing system prompt** (`app/milo_ai.py`; it is English and instructs the model to answer in the child's language).
3a. **The language model's own Russian and Kazakh answers cannot be reviewed in advance.** Their quality, grammar, register and appropriateness for children are unverified; the code only checks the script (Cyrillic vs Latin), not the wording. Kazakh in particular needs live evaluation by native speakers before use.
4. Kazakh grammar of interpolated sentences (case endings, plural forms) where a name or number is inserted; templates cannot inflect words.
5. Terminology consistency (case, plan, goal, milestone, observation) across both languages.

## Adding or changing text
Add the key to `en.ts` first, then `ru.ts` and `kk.ts`; the TypeScript build and the parity test fail if one is missing. Do not put literal user-facing strings in components. For server-built sentences add a template and its ru/kk entry to the catalog; do not make report snapshot content depend on the request language.
