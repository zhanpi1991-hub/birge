"""Localized API messages (en is the source text; ru/kk drafts need native-speaker review)."""

from fastapi import Request

SUPPORTED = ("en", "ru", "kk")

CATALOG: dict[str, dict[str, str]] = {
    "You do not have permission to do this": {"ru": "У вас нет прав на это действие", "kk": "Бұл әрекетке рұқсатыңыз жоқ"},
    "A user with this email already exists": {
        "ru": "Пользователь с таким email уже существует",
        "kk": "Бұл email бойынша пайдаланушы бар",
    },
    "Plan not found": {"ru": "План не найден", "kk": "Жоспар табылмады"},
    "Goal not found": {"ru": "Цель не найдена", "kk": "Мақсат табылмады"},
    "Activity not found": {"ru": "Задание не найдено", "kk": "Тапсырма табылмады"},
    "Task not found": {"ru": "Задание не найдено", "kk": "Тапсырма табылмады"},
    "Case not found": {"ru": "Случай не найден", "kk": "Жағдай табылмады"},
    "User not found": {"ru": "Пользователь не найден", "kk": "Пайдаланушы табылмады"},
    "Request not found": {"ru": "Запрос не найден", "kk": "Сұрау табылмады"},
    "Data-processing consent has not been granted for this case": {
        "ru": "Согласие на обработку данных по этому случаю не дано",
        "kk": "Осы жағдай бойынша деректерді өңдеуге келісім берілмеген",
    },
    "Goal does not belong to this plan": {
        "ru": "Эта цель не относится к данному плану",
        "kk": "Бұл мақсат осы жоспарға жатпайды",
    },
    "You cannot deactivate your own account": {
        "ru": "Нельзя отключить собственную учётную запись",
        "kk": "Өз тіркелгіңізді өшіруге болмайды",
    },
    "Use the complete action to complete an activity": {
        "ru": "Чтобы завершить задание, используйте действие «Завершить»",
        "kk": "Тапсырманы аяқтау үшін «Аяқтау» әрекетін пайдаланыңыз",
    },
    "Too many failed sign-in attempts. Try again later.": {
        "ru": "Слишком много неудачных попыток входа. Повторите позже.",
        "kk": "Кіру әрекеттері тым көп сәтсіз болды. Кейінірек қайталаңыз.",
    },
    "This case is closed": {"ru": "Этот случай закрыт", "kk": "Бұл жағдай жабылған"},
    "This case code is already in use": {"ru": "Этот код случая уже используется", "kk": "Бұл жағдай коды қолданыста"},
    "This case already has an active support plan": {
        "ru": "У этого случая уже есть активный план поддержки",
        "kk": "Бұл жағдайда белсенді қолдау жоспары бар",
    },
    "This case already has a child account": {
        "ru": "У этого случая уже есть учётная запись ребёнка",
        "kk": "Бұл жағдайда баланың тіркелгісі бар",
    },
    "This activity is not assigned to you": {"ru": "Это задание вам не назначено", "kk": "Бұл тапсырма сізге тағайындалмаған"},
    "This account is not set up yet": {"ru": "Эта учётная запись ещё не настроена", "kk": "Бұл тіркелгі әлі бапталмаған"},
    "The support plan is not active": {"ru": "План поддержки не активен", "kk": "Қолдау жоспары белсенді емес"},
    "Session observations are not shared with parents": {
        "ru": "Наблюдения за занятиями не передаются родителям",
        "kk": "Сабақ бақылаулары ата-аналарға берілмейді",
    },
    "Session date cannot be in the future": {
        "ru": "Дата занятия не может быть в будущем",
        "kk": "Сабақ күні болашақта болуы мүмкін емес",
    },
    "Portal access requires granted parent consent": {
        "ru": "Для доступа к порталу нужно согласие родителя",
        "kk": "Порталға кіру үшін ата-ананың келісімі қажет",
    },
    "Plan specialists must be assigned to this case": {
        "ru": "Специалисты плана должны быть назначены на этот случай",
        "kk": "Жоспар мамандары осы жағдайға тағайындалуы керек",
    },
    "Only parents and specialists can leave feedback": {
        "ru": "Оставлять отзывы могут только родители и специалисты",
        "kk": "Пікір қалдыруға тек ата-аналар мен мамандар құқылы",
    },
    "Only assigned specialists can do this": {
        "ru": "Это могут делать только назначенные специалисты",
        "kk": "Мұны тек тағайындалған мамандар жасай алады",
    },
    "Not authenticated": {"ru": "Вход не выполнен", "kk": "Жүйеге кірмеген"},
    "No trusted adult is set up for this choice": {
        "ru": "Для этого выбора не назначен доверенный взрослый",
        "kk": "Бұл таңдау үшін сенімді ересек белгіленбеген",
    },
    "Milo is not switched on for this account": {
        "ru": "Мило не включён для этой учётной записи",
        "kk": "Мило бұл тіркелгі үшін қосылмаған",
    },
    "Incorrect email or password": {"ru": "Неверный email или пароль", "kk": "Email немесе құпия сөз қате"},
    "Choose a button or write a short message": {
        "ru": "Нажми кнопку или напиши короткое сообщение",
        "kk": "Түймені бас немесе қысқа хабар жаз",
    },
    "Child space is not switched on for this account": {
        "ru": "Пространство ребёнка не включено для этой учётной записи",
        "kk": "Бала кеңістігі бұл тіркелгі үшін қосылмаған",
    },
    "Assignee must be a specialist or parent on this case": {
        "ru": "Исполнитель должен быть специалистом или родителем по этому случаю",
        "kk": "Орындаушы осы жағдайдың маманы немесе ата-анасы болуы керек",
    },
    "A cancelled activity cannot be completed": {
        "ru": "Отменённое задание нельзя завершить",
        "kk": "Бас тартылған тапсырманы аяқтауға болмайды",
    },
    "Data-processing consent has not been granted": {
        "ru": "Согласие на обработку данных не дано",
        "kk": "Деректерді өңдеуге келісім берілмеген",
    },
    "Origin not allowed": {"ru": "Источник запроса не разрешён", "kk": "Сұрау көзіне рұқсат жоқ"},
    "Value out of range": {"ru": "Значение вне допустимого диапазона", "kk": "Мән рұқсат етілген ауқымнан тыс"},
    "The change conflicts with existing data": {
        "ru": "Изменение конфликтует с существующими данными",
        "kk": "Өзгеріс бар деректермен қайшы келеді",
    },
    "Internal server error": {"ru": "Внутренняя ошибка сервера", "kk": "Сервердің ішкі қатесі"},
    "Milo needs a rest. Please try again in a little while": {
        "ru": "Мило нужно отдохнуть. Попробуй ещё раз немного позже",
        "kk": "Милоға демалу керек. Сәл кейінірек қайталап көр",
    },
    "Validation failed": {"ru": "Проверка данных не пройдена", "kk": "Деректерді тексеру өтпеді"},
    "All specialist ids must be active specialists in your organization": {
        "ru": "Все выбранные специалисты должны быть активными сотрудниками вашей организации",
        "kk": "Таңдалған барлық мамандар ұйымыңыздағы белсенді қызметкерлер болуы керек",
    },
    "All parent ids must be active parents in your organization": {
        "ru": "Все выбранные родители должны быть активными пользователями вашей организации",
        "kk": "Таңдалған барлық ата-аналар ұйымыңыздағы белсенді пайдаланушылар болуы керек",
    },
    "Some selected observation ids do not belong to this case": {
        "ru": "Некоторые выбранные наблюдения не относятся к этому случаю",
        "kk": "Таңдалған кейбір бақылаулар осы жағдайға жатпайды",
    },
    "Some selected milestone ids do not belong to this case": {
        "ru": "Некоторые выбранные этапы не относятся к этому случаю",
        "kk": "Таңдалған кейбір аралық нәтижелер осы жағдайға жатпайды",
    },
    "Some selected goal ids do not belong to this case": {
        "ru": "Некоторые выбранные цели не относятся к этому случаю",
        "kk": "Таңдалған кейбір мақсаттар осы жағдайға жатпайды",
    },
    "An approved report cannot be deleted": {
        "ru": "Утверждённый отчёт нельзя удалить",
        "kk": "Бекітілген есепті жою мүмкін емес",
    },
    "An approved report cannot be edited": {
        "ru": "Утверждённый отчёт нельзя изменить",
        "kk": "Бекітілген есепті өзгерту мүмкін емес",
    },
    "An approved report cannot be refreshed": {
        "ru": "Утверждённый отчёт нельзя обновить",
        "kk": "Бекітілген есепті жаңарту мүмкін емес",
    },
    "Approval must be confirmed": {"ru": "Утверждение нужно подтвердить", "kk": "Бекітуді растау керек"},
    "Daily message limit reached. Please try again tomorrow": {
        "ru": "Дневной лимит сообщений исчерпан. Попробуйте завтра",
        "kk": "Күнделікті хабарлама шегіне жетті. Ертең қайталап көріңіз",
    },
    "Data-processing consent is needed before the team can receive messages": {
        "ru": "Чтобы команда могла получать сообщения, нужно согласие на обработку данных",
        "kk": "Команда хабарламалар алу үшін деректерді өңдеуге келісім қажет",
    },
    "Goal text can only be written for goals included in the report": {
        "ru": "Текст цели можно писать только для целей, включённых в отчёт",
        "kk": "Мақсат мәтінін тек есепке енгізілген мақсаттар үшін жазуға болады",
    },
    "Insight not found": {"ru": "Вывод не найден", "kk": "Қорытынды табылмады"},
    "Message not found": {"ru": "Сообщение не найдено", "kk": "Хабарлама табылмады"},
    "Not found": {"ru": "Не найдено", "kk": "Табылмады"},
    "Observation not found": {"ru": "Наблюдение не найдено", "kk": "Бақылау табылмады"},
    "Only an approved report can be shared": {
        "ru": "Поделиться можно только утверждённым отчётом",
        "kk": "Тек бекітілген есепті бөлісуге болады",
    },
    "Only insights that a specialist has reviewed can be included": {
        "ru": "Можно включать только выводы, которые проверил специалист",
        "kk": "Тек маман қарап шыққан қорытындыларды енгізуге болады",
    },
    "Records have changed since this draft was generated. Refresh the draft and review it again": {
        "ru": "Записи изменились после создания черновика. Обновите черновик и проверьте его снова",
        "kk": "Жоба жасалғаннан кейін жазбалар өзгерді. Жобаны жаңартып, қайта тексеріңіз",
    },
    "Report not found": {"ru": "Отчёт не найден", "kk": "Есеп табылмады"},
    "Review not found": {"ru": "Проверка не найдена", "kk": "Қарап шығу табылмады"},
    "This report has no family summary to share": {
        "ru": "В этом отчёте нет резюме для семьи, поэтому им нельзя поделиться",
        "kk": "Бұл есепте отбасыға арналған қысқаша мазмұн жоқ, сондықтан бөлісу мүмкін емес",
    },
    "This report is already approved": {"ru": "Этот отчёт уже утверждён", "kk": "Бұл есеп бұрын бекітілген"},
    "Unknown status": {"ru": "Неизвестный статус", "kk": "Белгісіз мәртебе"},
    "Write a summary for the family before sharing": {
        "ru": "Прежде чем поделиться, напишите резюме для семьи",
        "kk": "Бөлісер алдында отбасына арналған қысқаша мазмұн жазыңыз",
    },
}

VALIDATION: dict[str, dict[str, str]] = {
    "missing": {"ru": "Обязательное поле", "kk": "Міндетті өріс"},
    "string_too_short": {"ru": "Слишком короткое значение", "kk": "Мән тым қысқа"},
    "string_too_long": {"ru": "Слишком длинное значение", "kk": "Мән тым ұзын"},
    "too_long": {"ru": "Слишком много элементов", "kk": "Элементтер тым көп"},
    "greater_than_equal": {"ru": "Значение слишком мало", "kk": "Мән тым аз"},
    "less_than_equal": {"ru": "Значение слишком велико", "kk": "Мән тым үлкен"},
    "literal_error": {"ru": "Недопустимый выбор", "kk": "Жарамсыз таңдау"},
    "enum": {"ru": "Недопустимый выбор", "kk": "Жарамсыз таңдау"},
    "extra_forbidden": {"ru": "Лишнее поле", "kk": "Артық өріс"},
    "date_from_datetime_parsing": {"ru": "Неверная дата", "kk": "Күн қате"},
    "date_parsing": {"ru": "Неверная дата", "kk": "Күн қате"},
    "int_parsing": {"ru": "Нужно целое число", "kk": "Бүтін сан керек"},
    "value_error": {"ru": "Недопустимое значение", "kk": "Жарамсыз мән"},
}
CONTROL_CHARS = {"ru": "Управляющие символы не допускаются", "kk": "Басқару таңбаларына рұқсат жоқ"}
GENERIC_INVALID = {"ru": "Недопустимое значение", "kk": "Жарамсыз мән"}


def request_language(request: Request) -> str:
    header = request.headers.get("accept-language", "")
    first = header.split(",")[0].strip().lower()[:2] if header else ""
    return first if first in SUPPORTED else "en"


def translate(detail: str, lang: str) -> str:
    return CATALOG.get(detail, {}).get(lang, detail) if lang != "en" else detail


def validation_message(err: dict, lang: str) -> str:
    msg = err["msg"].removeprefix("Value error, ")
    if lang == "en":
        return msg
    if "Control characters" in msg:
        return CONTROL_CHARS[lang]
    return VALIDATION.get(err.get("type", ""), GENERIC_INVALID).get(lang) or GENERIC_INVALID[lang]


# Sentences with {placeholders}, built on the server (dashboard and progress timelines).
# English is the source; ru/kk are draft translations that need native-speaker review.
TEMPLATES: dict[str, dict[str, str]] = {
    "Milestone documented: {title}": {"ru": "Отмечен этап: {title}", "kk": "Кезең белгіленді: {title}"},
    "Activity completed: {title}": {"ru": "Задание выполнено: {title}", "kk": "Тапсырма орындалды: {title}"},
    "Feedback from {name} on: {title}": {"ru": "Отзыв от {name} о задании: {title}", "kk": "{name} пікірі, тапсырма: {title}"},
    "Feedback from {name}: {title}": {"ru": "Отзыв от {name}: {title}", "kk": "{name} пікірі: {title}"},
    "Session observation recorded ({date})": {
        "ru": "Записано наблюдение за занятием ({date})",
        "kk": "Сабақ бақылауы жазылды ({date})",
    },
    "Milestone documented for '{title}'": {
        "ru": "Отмечен этап по цели «{title}»",
        "kk": "«{title}» мақсаты бойынша кезең белгіленді",
    },
    "Plan review overdue {date}": {"ru": "Пересмотр плана просрочен: {date}", "kk": "Жоспарды қайта қарау мерзімі өтті: {date}"},
    "Plan review due {date}": {"ru": "Пересмотр плана к {date}", "kk": "Жоспарды қайта қарау мерзімі: {date}"},
    "Goal '{title}': {reason}": {"ru": "Цель «{title}»: {reason}", "kk": "Мақсат «{title}»: {reason}"},
    (
        "Task completion shows what has been done. Milestone status reflects only what a "
        "specialist has documented. Neither is a clinical assessment."
    ): {
        "ru": "Выполнение заданий показывает, что сделано. Статус этапа отражает только то, что задокументировал специалист. Ни то, ни другое не является клинической оценкой.",
        "kk": "Тапсырмалардың орындалуы не істелгенін көрсетеді. Кезең мәртебесі тек маман құжаттағанын көрсетеді. Екеуі де клиникалық баға емес.",
    },
    "Flagged for review by specialist": {"ru": "Специалист отметил для пересмотра", "kk": "Маман қайта қарауға белгіледі"},
    "Review date reached": {"ru": "Наступила дата пересмотра", "kk": "Қайта қарау күні келді"},
}


from app.narrative_catalog import N as _N  # noqa: E402

TEMPLATES.update(_N)


def tr(lang: str, template: str, **kw: object) -> str:
    text = TEMPLATES.get(template, {}).get(lang, template) if lang != "en" else template
    return text.format(**kw)
