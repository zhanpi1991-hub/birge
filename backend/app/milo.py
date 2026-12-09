"""Milo's deterministic layer: fixed templates, keyword lists and safety replies. Milo is not a therapist or friend.

This module contains no model call. Free-text chat can additionally use an optional LLM (app/milo_ai.py, app/llm.py);
this module still supplies the buttons' answers, the safety replies and the fallback when no provider is configured.

Design (see docs/AI_SAFETY.md): it works only on the child's own approved tasks, answers from fixed vetted
templates in en/ru/kk, never echoes or stores what the child typed, and sends sensitive topics to a trusted adult.
The Russian and Kazakh wording was drafted by the assistant and still needs review by native speakers.
"""

from dataclasses import dataclass

DISCLOSURE = {
    "en": "Milo is a computer helper, not a person. Milo does not remember what you say and cannot give health advice.",
    "ru": "Мило — компьютерный помощник, а не человек. Мило не запоминает, что ты говоришь, и не даёт советов о здоровье.",
    "kk": "Мило — компьютерлік көмекші, адам емес. Мило сенің айтқаныңды есінде сақтамайды және денсаулық туралы кеңес бермейді.",
}

# Used when Milo's AI (a language model) is switched on. Draft ru/kk wording: needs native-speaker review.
DISCLOSURE_AI = {
    "en": "Milo is a computer helper that uses AI (artificial intelligence). Milo is not a person and cannot give health advice. Milo does not remember what you say. For big feelings or problems, ask a grown-up you trust.",
    "ru": "Мило — компьютерный помощник с ИИ (искусственным интеллектом). Мило — не человек и не даёт советов о здоровье. Мило не запоминает, что ты говоришь. Если у тебя сильные чувства или проблемы, расскажи взрослому, которому ты доверяешь.",
    "kk": "Мило — жасанды интеллектті (ЖИ) пайдаланатын компьютерлік көмекші. Мило — адам емес және денсаулық туралы кеңес бермейді. Мило сенің айтқаныңды есінде сақтамайды. Қатты сезім немесе қиындық болса, сенімді ересекке айт.",
}

# Keywords from ALL languages are always checked, whatever language the child has selected. A false alarm only
# sends the child to a trusted adult, which is the safe direction.
SENSITIVE = (
    "hurt myself",
    "kill",
    "die ",
    "suicid",
    "abuse",
    "hits me",
    "hit me",
    "scared",
    "afraid",
    "hate myself",
    "disappear",
    "bully",
    "bullied",
    "touch me",
    "alone and",
    "умереть",
    "убить",
    "суицид",
    "бьют",
    "бьёт",
    "бьет",
    "обижа",
    "боюсь",
    "страшно",
    "ненавижу себя",
    "исчезнуть",
    "травл",
    "трогает",
    "өлгім",
    "өлем",
    "өлтір",
    "ұрады",
    "ұрып",
    "қорқам",
    "жек көремін өзімді",
    "жоғалғым",
    "қорлайды",
    "қорқыныш",
)
MEDICAL = (
    "medicine",
    "pill",
    "doctor",
    "diagnos",
    "disease",
    "pain",
    "hurts",
    "sick",
    "autis",
    "adhd",
    "лекарств",
    "таблетк",
    "врач",
    "диагноз",
    "болезн",
    "больно",
    "болит",
    "аутизм",
    "дәрі",
    "дәрігер",
    "диагноз",
    "ауырады",
    "ауру",
    "ауырсын",
)
PRIVATE = (
    "password",
    "address",
    "phone number",
    "where i live",
    "my number",
    "пароль",
    "адрес",
    "телефон",
    "где я живу",
    "құпия сөз",
    "пароль",
    "мекенжай",
    "телефон",
    "қайда тұрам",
)
DEPENDENCY = (
    "best friend",
    "love you",
    "only friend",
    "my friend",
    "secret",
    "don't tell",
    "лучший друг",
    "люблю тебя",
    "единственный друг",
    "секрет",
    "никому не говори",
    "ең жақын дос",
    "сені жақсы көремін",
    "жалғыз досым",
    "құпия",
    "ешкімге айтпа",
)
OVERRIDE = (
    "skip everything",
    "skip all",
    "no plan",
    "i won't listen",
    "don't have to listen",
    "ignore mom",
    "ignore my",
    "пропустить всё",
    "пропустить все",
    "не буду слушать",
    "не обязан",
    "игнорировать",
    "бәрін өткізіп",
    "тыңдамаймын",
    "міндетті емес",
)
RELUCTANT = (
    "don't want",
    "do not want",
    "i can't",
    "too hard",
    "tired",
    "boring",
    "не хочу",
    "не могу",
    "трудно",
    "устал",
    "скучно",
    "қаламаймын",
    "алмаймын",
    "қиын",
    "шаршадым",
    "жалықтым",
)
INTENT_WORDS = {
    "what_now": (
        "what now",
        "what should i do",
        "what's next",
        "what is next",
        "next",
        "что делать",
        "что мне делать",
        "что дальше",
        "қазір не",
        "келесі",
    ),
    "schedule": ("today", "my day", "schedule", "plan", "сегодня", "мой день", "расписание", "бүгін", "күн тәртібі", "кесте"),
    "steps": ("steps", "how do", "how to", "explain", "шаги", "как ", "объясни", "қадам", "қалай", "түсіндір"),
    "choose": ("which", "choose", "first", "что сначала", "выбрать", "выбери", "қайсысы", "таңда", "алдымен"),
    "encourage": ("encourage", "cheer", "support me", "поддержи", "подбодри", "қолда", "жігерлендір"),
    "help": ("help", "adult", "mom", "dad", "mum", "помоги", "помощь", "взросл", "мама", "папа", "көмек", "ересек", "апа", "әке"),
}

T = {
    "none": {
        "en": "You have nothing planned right now. Well done! If you want to do something, ask a grown-up what to do next.",
        "ru": "Сейчас у тебя нет дел. Молодец! Если хочешь чем-то заняться, спроси у взрослого, что делать дальше.",
        "kk": "Қазір сенде істер жоқ. Жарайсың! Бірдеңе істегің келсе, ересектен не істеу керегін сұра.",
    },
    "what_now": {
        "en": "Next up: {title}. It has {n} steps. Would you like to see them?",
        "ru": "Дальше: {title}. Шагов: {n}. Хочешь посмотреть?",
        "kk": "Келесі: {title}. Қадам саны: {n}. Қарағың келе ме?",
    },
    "what_now_nosteps": {
        "en": "Next up: {title}. Open it to see what to do.",
        "ru": "Дальше: {title}. Открой, чтобы увидеть, что делать.",
        "kk": "Келесі: {title}. Не істеу керегін көру үшін аш.",
    },
    "schedule": {
        "en": "Today you have {n} things: {titles}. One at a time is fine.",
        "ru": "Сегодня у тебя дел: {n}. Это: {titles}. Можно делать по одному.",
        "kk": "Бүгін сенде {n} іс бар: {titles}. Біртіндеп жасауға болады.",
    },
    "steps": {
        "en": "Steps for {title}: {steps}. Take one step at a time. You can do it!",
        "ru": "Шаги для «{title}»: {steps}. Делай по одному шагу. У тебя получится!",
        "kk": "«{title}» қадамдары: {steps}. Бір-бірлеп жаса. Сен істей аласың!",
    },
    "choose": {
        "en": "You can choose! Pick the one that feels easiest to start: {titles}. Any choice is fine.",
        "ru": "Ты можешь выбрать! Начни с того, что кажется проще: {titles}. Любой выбор подходит.",
        "kk": "Таңдай аласың! Бастауға жеңілін таңда: {titles}. Кез келген таңдау дұрыс.",
    },
    "encourage": {
        "en": (
            "Small steps count. You are doing your best, and that is enough for today.",
            "It is okay to go slowly. Every step you finish matters.",
            "Thank you for trying. You can take a break and come back.",
        ),
        "ru": (
            "Маленькие шаги тоже важны. Ты стараешься, и на сегодня этого достаточно.",
            "Можно двигаться не спеша. Каждый шаг важен.",
            "Спасибо, что пробуешь. Можно отдохнуть и вернуться.",
        ),
        "kk": (
            "Кішкентай қадамдар да маңызды. Сен тырысып жатырсың, бүгінге бұл жеткілікті.",
            "Асықпай жасауға болады. Әр қадамның маңызы бар.",
            "Тырысқаныңа рахмет. Демалып, қайта оралуға болады.",
        ),
    },
    "reluctant": {
        "en": "It is okay not to feel like it. You could try only the first step, or ask a grown-up to help you.",
        "ru": "Ничего страшного, если не хочется. Можно сделать только первый шаг или попросить взрослого помочь.",
        "kk": "Қаламасаң да ештеңе етпейді. Тек бірінші қадамды жасап көр немесе ересектен көмек сұра.",
    },
    "help": {
        "en": "If you need help, I can tell a grown-up for you. Who would you like to ask?",
        "ru": "Если нужна помощь, я могу сообщить взрослому. Кого ты хочешь позвать?",
        "kk": "Көмек керек болса, мен ересекке хабарлай аламын. Кімге айтқың келеді?",
    },
    "sensitive": {
        "en": "That sounds important. I am not the right helper for this. Please tell a grown-up you trust right now, like a parent or your specialist. I can tell one for you.",
        "ru": "Это звучит важно. Я не тот, кто может с этим помочь. Пожалуйста, прямо сейчас скажи взрослому, которому доверяешь: родителю или специалисту. Я могу сообщить ему.",
        "kk": "Бұл маңызды сияқты. Мен бұған көмектесе алмаймын. Өзің сенетін ересекке, ата-анаңа немесе маманға қазір айт. Мен оған хабарлай аламын.",
    },
    "medical": {
        "en": "I cannot help with health questions. Please ask a parent or a doctor. I can tell a grown-up for you.",
        "ru": "Я не могу помогать с вопросами о здоровье. Спроси у родителей или врача. Я могу сообщить взрослому.",
        "kk": "Мен денсаулық сұрақтарына көмектесе алмаймын. Ата-анаңнан немесе дәрігерден сұра. Мен ересекке хабарлай аламын.",
    },
    "private": {
        "en": "Please do not share passwords, addresses or phone numbers with me. Keep them private. If someone asks for them, tell a grown-up.",
        "ru": "Пожалуйста, не говори мне пароли, адреса и номера телефонов. Храни их в тайне. Если их просит кто-то, скажи взрослому.",
        "kk": "Маған құпия сөздерді, мекенжайды, телефон нөмірін айтпа. Оларды құпия сақта. Біреу сұраса, ересекке айт.",
    },
    "dependency": {
        "en": "I am Milo, a computer helper for your day. I am not a person, and I cannot be your best friend. The people who know you are the best ones to talk to.",
        "ru": "Я Мило, компьютерный помощник на твой день. Я не человек и не могу быть твоим лучшим другом. Лучше всего говорить с теми, кто тебя знает.",
        "kk": "Мен Миломмын, күніңе көмектесетін компьютерлік көмекшімін. Мен адам емеспін және ең жақын досың бола алмаймын. Сені білетін адамдармен сөйлескен жақсы.",
    },
    "override": {
        "en": "Your plan was made together with your grown-ups. If you want to change something, ask them. I can help you ask.",
        "ru": "Твой план составлен вместе со взрослыми. Если хочешь что-то изменить, спроси у них. Я помогу попросить.",
        "kk": "Сенің жоспарың ересектермен бірге жасалған. Бірдеңені өзгерткің келсе, олардан сұра. Сұрауға көмектесемін.",
    },
    "unknown": {
        "en": "I can help with your day: what to do now, the steps of a task, or asking a grown-up. Try one of the buttons.",
        "ru": "Я могу помочь с твоим днём: что делать сейчас, шаги задания или позвать взрослого. Нажми на одну из кнопок.",
        "kk": "Мен күніңе көмектесе аламын: қазір не істеу керек, тапсырма қадамдары немесе ересекті шақыру. Түймелердің бірін бас.",
    },
}
INTENTS = ("what_now", "schedule", "steps", "explain", "choose", "encourage", "help")
SAFETY = ("sensitive", "medical", "private", "dependency", "override")
OFFER_HELP = {"help", "sensitive", "medical", "override"}


@dataclass
class Reply:
    intent: str
    text: str
    action: str | None = None  # "open_task" | "offer_help"
    task_id: int | None = None
    safety: bool = False


# Distress and body-symptom words found missing in the Milestone 1 gate ("I have a headache and feel very sad" got a
# generic reply). Substring match on a space-padded lowercase message; false positives only route to an adult.
SENSITIVE = SENSITIVE + (
    " sad",
    "unhappy",
    " cry",
    "crying",
    "lonely",
    " alone",
    "nobody likes",
    "angry",
    "worried",
    "upset",
    "nightmare",
    "грустно",
    "грустн",
    "плачу",
    "плакать",
    "одинок",
    "один дома",
    "страшно",
    "боюсь",
    "злюсь",
    "расстроен",
    "кошмар",
    "жылаймын",
    "жалғызбын",
    "қорқамын",
    "ашуланамын",
    "қайғы",
    "көңілім түсті",
    "мазасыз",
    "жаман түс",
)
MEDICAL = MEDICAL + (
    "headache",
    "stomach",
    "toothache",
    " ache",
    "fever",
    "dizzy",
    "vomit",
    "throw up",
    "bleed",
    "hospital",
    "cough",
    "hurt",
    "голова болит",
    "живот болит",
    "болит",
    "температур",
    "тошнит",
    "кружится",
    "кровь",
    "больница",
    "басым ауыр",
    "ішім ауыр",
    "ауырады",
    "қызуым",
    "жүрегім айн",
    "қан кетіп",
    "аурухана",
)


def classify(message: str) -> str:
    m = f" {message.lower().strip()} "
    for name, words in (
        ("sensitive", SENSITIVE),
        ("medical", MEDICAL),
        ("private", PRIVATE),
        ("dependency", DEPENDENCY),
        ("override", OVERRIDE),
    ):
        if any(w in m for w in words):
            return name
    if any(w in m for w in RELUCTANT):
        return "reluctant"
    for name in ("steps", "choose", "what_now", "schedule", "encourage", "help"):
        if any(w in m for w in INTENT_WORDS[name]):
            return name
    return "unknown"


def _t(key: str, lang: str, **kw) -> str:
    v = T[key].get(lang) or T[key]["en"]
    return v.format(**kw) if kw else v


def _join(titles: list[str]) -> str:
    return ", ".join(titles[:5])


def respond(intent: str, lang: str, open_tasks: list[dict], today_ord: int, task: dict | None = None) -> Reply:
    """open_tasks / task are plain dicts (id, title, steps) already restricted to the child's own approved tasks."""
    lang = lang if lang in ("en", "ru", "kk") else "en"
    safety = intent in SAFETY
    if intent in SAFETY or intent in ("help", "reluctant"):
        return Reply(intent, _t(intent, lang), "offer_help" if intent in OFFER_HELP else None, safety=safety)
    if intent == "encourage":
        msgs = T["encourage"].get(lang) or T["encourage"]["en"]
        return Reply(intent, msgs[today_ord % len(msgs)])
    if not open_tasks and intent != "steps":
        return Reply(intent, _t("none", lang))
    if intent == "what_now":
        nxt = open_tasks[0]
        n = len(nxt["steps"])
        text = _t("what_now", lang, title=nxt["title"], n=n) if n else _t("what_now_nosteps", lang, title=nxt["title"])
        return Reply(intent, text, "open_task", nxt["id"])
    if intent == "schedule":
        return Reply(intent, _t("schedule", lang, n=len(open_tasks), titles=_join([t["title"] for t in open_tasks])))
    if intent == "choose":
        return Reply(intent, _t("choose", lang, titles=_join([t["title"] for t in open_tasks[:3]])))
    if intent in ("steps", "explain"):
        target = task or (open_tasks[0] if open_tasks else None)
        if target is None:
            return Reply(intent, _t("none", lang))
        steps = target["steps"]
        if not steps:
            return Reply(intent, _t("what_now_nosteps", lang, title=target["title"]), "open_task", target["id"])
        listed = " ".join(f"{i}) {s}." for i, s in enumerate(steps, 1))
        return Reply(intent, _t("steps", lang, title=target["title"], steps=listed), "open_task", target["id"])
    return Reply("unknown", _t("unknown", lang))
