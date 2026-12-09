"""Draft ru/kk translations of server-built analytics sentences (English is the source text).

The Russian and Kazakh strings are assistant-written drafts and have not been reviewed by native speakers.
"""

N: dict[str, dict[str, str]] = {
    # ---- data gaps
    "No session observations in this period": {
        "ru": "В этом периоде нет наблюдений за занятиями",
        "kk": "Бұл кезеңде сабақ бақылаулары жоқ",
    },
    "No observation is recorded between these dates, so qualitative information is missing for the period.": {
        "ru": "В эти даты не записано ни одного наблюдения, поэтому качественной информации за период нет.",
        "kk": "Осы күндер аралығында бірде-бір бақылау жазылмаған, сондықтан кезең бойынша сапалық ақпарат жоқ.",
    },
    "Active plan has no review date": {
        "ru": "У активного плана нет даты пересмотра",
        "kk": "Белсенді жоспарда қайта қарау күні жоқ",
    },
    "Plan “{title}” has no review date.": {
        "ru": "У плана «{title}» нет даты пересмотра.",
        "kk": "«{title}» жоспарында қайта қарау күні жоқ.",
    },
    "Active plan has no activities": {"ru": "В активном плане нет заданий", "kk": "Белсенді жоспарда тапсырмалар жоқ"},
    "Plan “{title}” has no activities, so no completion data can exist.": {
        "ru": "В плане «{title}» нет заданий, поэтому данных о выполнении быть не может.",
        "kk": "«{title}» жоспарында тапсырмалар жоқ, сондықтан орындалу деректері болуы мүмкін емес.",
    },
    "Goal is missing information": {"ru": "В цели не хватает информации", "kk": "Мақсатта ақпарат жетіспейді"},
    "Goal “{title}” has no {missing} recorded.": {
        "ru": "Для цели «{title}» не записано: {missing}.",
        "kk": "«{title}» мақсаты үшін жазылмаған: {missing}.",
    },
    "baseline": {"ru": "исходное наблюдение", "kk": "бастапқы бақылау"},
    "target milestone": {"ru": "целевой этап", "kk": "мақсатты кезең"},
    " or ": {"ru": " или ", "kk": " немесе "},
    "Open activities without a due date": {"ru": "Открытые задания без срока", "kk": "Мерзімі жоқ ашық тапсырмалар"},
    "{n} open activities have no due date and cannot be counted as due or overdue.": {
        "ru": "У открытых заданий ({n}) нет срока, поэтому их нельзя считать ни подлежащими выполнению, ни просроченными.",
        "kk": "Ашық тапсырмалардың ({n}) мерзімі жоқ, сондықтан оларды орындалуы тиіс немесе мерзімі өткен деп санауға болмайды.",
    },
    "Completed activities without a completion time": {
        "ru": "Выполненные задания без времени выполнения",
        "kk": "Орындалу уақыты жоқ орындалған тапсырмалар",
    },
    "{n} activities are marked completed but have no completion time, so they cannot be placed in time.": {
        "ru": "Заданий ({n}) отмечены выполненными, но без времени выполнения, поэтому их нельзя разместить во времени.",
        "kk": "Тапсырмалар ({n}) орындалды деп белгіленген, бірақ орындалу уақыты жоқ, сондықтан оларды уақыт бойынша орналастыруға болмайды.",
    },
    "Completion recorded before creation": {
        "ru": "Выполнение записано раньше создания",
        "kk": "Орындалу құрылудан бұрын жазылған",
    },
    "{n} activities have a completion time earlier than their creation time.": {
        "ru": "У заданий ({n}) время выполнения раньше времени создания.",
        "kk": "Тапсырмалардың ({n}) орындалу уақыты құрылу уақытынан ертерек.",
    },
    "Milestone reached without a documented entry": {
        "ru": "Этап достигнут без записи в журнале",
        "kk": "Кезеңге жетті деп белгіленген, бірақ жазба жоқ",
    },
    "{n} goals have the status “milestone reached” but no milestone entry explaining it.": {
        "ru": "У целей ({n}) статус «этап достигнут», но нет записи об этапе с пояснением.",
        "kk": "Мақсаттардың ({n}) мәртебесі «кезеңге жетті», бірақ оны түсіндіретін кезең жазбасы жоқ.",
    },
    # ---- insights
    "“{term}” appears in {n} of {of} observations": {
        "ru": "«{term}» встречается в {n} из {of} наблюдений",
        "kk": "«{term}» {of} бақылаудың {n} ішінде кездеседі",
    },
    "The word “{term}” appears in {n} different observations between {first} and {last}. This counts wording in the notes; it does not say what the wording means.": {
        "ru": "Слово «{term}» встречается в {n} разных наблюдениях с {first} по {last}. Это подсчёт формулировок в заметках; он не говорит о том, что они означают.",
        "kk": "«{term}» сөзі {first} және {last} аралығындағы {n} түрлі бақылауда кездеседі. Бұл жазбалардағы сөздерді санау; ол сөздердің мағынасын айтпайды.",
    },
    "A recurring word is a prompt to re-read the notes, not a finding.": {
        "ru": "Повторяющееся слово — повод перечитать заметки, а не вывод.",
        "kk": "Қайталанатын сөз — жазбаларды қайта оқуға түрткі, тұжырым емес.",
    },
    "“{title}” was completed {done} of {n} times": {
        "ru": "«{title}»: выполнено {done} из {n}",
        "kk": "«{title}»: {n} реттің {done} орындалды",
    },
    "{n} entries of this activity were due between {start} and {end}; {done} are recorded as completed.": {
        "ru": "Записей этого задания со сроком с {start} по {end}: {n}; отмечено выполненными: {done}.",
        "kk": "Осы тапсырманың {start} – {end} аралығындағы мерзімі бар жазбалары: {n}; орындалды деп белгіленгені: {done}.",
    },
    "Recorded completion depends on who recorded it and when. It does not explain why an entry is open.": {
        "ru": "Записанное выполнение зависит от того, кто и когда его записал. Оно не объясняет, почему запись остаётся открытой.",
        "kk": "Жазылған орындалу оны кім және қашан жазғанына байланысты. Ол жазбаның неге ашық қалғанын түсіндірмейді.",
    },
    "Recorded completion differs between periods ({a}% vs {b}%)": {
        "ru": "Записанное выполнение различается между периодами ({a}% и {b}%)",
        "kk": "Жазылған орындалу кезеңдер арасында ерекшеленеді ({a}% және {b}%)",
    },
    "{c} of {d} activities due {s}–{e} are recorded as completed, compared with {pc} of {pd} in {ps}–{pe} ({diff} percentage points).": {
        "ru": "Выполненными записаны {c} из {d} заданий со сроком {s}–{e}, а в {ps}–{pe} — {pc} из {pd} ({diff} п.п.).",
        "kk": "{s}–{e} мерзімді {d} тапсырманың {c} орындалды деп жазылған, ал {ps}–{pe} аралығында {pd} тапсырманың {pc} ({diff} пайыздық тармақ).",
    },
    "This describes recorded activity only. It does not show why the records differ, and it is not a measure of development.": {
        "ru": "Это описывает только записанную активность. Оно не показывает, почему записи различаются, и не является мерой развития.",
        "kk": "Бұл тек жазылған белсенділікті сипаттайды. Ол жазбалардың неге ерекшеленетінін көрсетпейді және даму өлшемі емес.",
    },
    "No recent records for goal “{title}”": {
        "ru": "Нет недавних записей по цели «{title}»",
        "kk": "«{title}» мақсаты бойынша соңғы жазбалар жоқ",
    },
    "No observation, milestone entry or completed linked activity is recorded for this goal between {start} and {end}. Last record: {last}.": {
        "ru": "По этой цели с {start} по {end} не записано ни наблюдения, ни записи об этапе, ни выполненного связанного задания. Последняя запись: {last}.",
        "kk": "Осы мақсат бойынша {start} – {end} аралығында бақылау, кезең жазбасы немесе орындалған байланысты тапсырма жазылмаған. Соңғы жазба: {last}.",
    },
    "never": {"ru": "никогда", "kk": "ешқашан"},
    "Missing records may mean work was not documented, not that no work happened.": {
        "ru": "Отсутствие записей может означать, что работа не была задокументирована, а не что её не было.",
        "kk": "Жазбалардың болмауы жұмыстың құжатталмағанын білдіруі мүмкін, жұмыстың болмағанын емес.",
    },
    "Data gaps limit what the charts can show; fixing them is a recording task.": {
        "ru": "Пробелы в данных ограничивают то, что могут показать графики; их устранение — задача записи данных.",
        "kk": "Деректердегі олқылықтар графиктер көрсете алатынды шектейді; оларды жою — деректерді жазу тапсырмасы.",
    },
    "A difference between two periods describes what was recorded. It does not explain why, and it is not a measure of development.": {
        "ru": "Разница между двумя периодами описывает то, что было записано. Она не объясняет причины и не является мерой развития.",
        "kk": "Екі кезең арасындағы айырмашылық жазылғанды сипаттайды. Ол себебін түсіндірмейді және даму өлшемі емес.",
    },
    "due {date}": {"ru": "срок {date}", "kk": "мерзімі {date}"},
    "no due date": {"ru": "без срока", "kk": "мерзімі жоқ"},
    # ---- static page text
    "Activities with a due date inside the period (cancelled ones excluded).": {
        "ru": "Задания со сроком внутри периода (отменённые не учитываются).",
        "kk": "Мерзімі кезең ішінде болатын тапсырмалар (бас тартылғандар есептелмейді).",
    },
    "Due activities recorded as completed on or before the last day of the period.": {
        "ru": "Задания со сроком в периоде, отмеченные выполненными не позднее последнего дня периода.",
        "kk": "Кезеңнің соңғы күніне дейін орындалды деп белгіленген мерзімді тапсырмалар.",
    },
    "completed ÷ due. Shown only when at least one activity was due.": {
        "ru": "выполнено ÷ срок в периоде. Показывается, только если было хотя бы одно задание со сроком.",
        "kk": "орындалды ÷ мерзімді. Кемінде бір мерзімді тапсырма болғанда ғана көрсетіледі.",
    },
    "Open activities whose due date has passed, as of today.": {
        "ru": "Открытые задания, срок которых прошёл, на сегодня.",
        "kk": "Мерзімі өткен ашық тапсырмалар (бүгінгі күнге).",
    },
    "The period is compared with the immediately preceding period of the same length.": {
        "ru": "Период сравнивается с непосредственно предыдущим периодом такой же длины.",
        "kk": "Кезең дәл алдындағы сондай ұзындықтағы кезеңмен салыстырылады.",
    },
    "A goal has 'recent evidence' if an observation, a milestone entry or a completed linked activity is recorded inside this many days before the period end.": {
        "ru": "У цели есть «недавние данные», если наблюдение, запись об этапе или выполненное связанное задание записаны за это число дней до конца периода.",
        "kk": "Кезең соңына дейінгі осы күн санында бақылау, кезең жазбасы немесе орындалған байланысты тапсырма жазылса, мақсатта «соңғы деректер» бар.",
    },
    "All dates are Kazakhstan (UTC+5) calendar dates.": {
        "ru": "Все даты — календарные даты Казахстана (UTC+5).",
        "kk": "Барлық күндер — Қазақстанның (UTC+5) күнтізбелік күндері.",
    },
    "Calculated from recorded data. Task completion is not developmental achievement, and nothing on this page is a diagnosis, an assessment or a prediction. Insights are prompts for a specialist to review.": {
        "ru": "Рассчитано по записанным данным. Выполнение заданий — не достижение в развитии, и ничто на этой странице не является диагнозом, оценкой или прогнозом. Выводы — это подсказки для проверки специалистом.",
        "kk": "Жазылған деректер бойынша есептелген. Тапсырмаларды орындау — даму жетістігі емес, және осы беттегі ештеңе диагноз, баға немесе болжам емес. Тұжырымдар — маманның қарауына арналған кеңестер.",
    },
    "No AI provider is configured. Drafts are assembled by fixed rules from your records.": {
        "ru": "Поставщик ИИ не настроен. Черновики собираются по фиксированным правилам из ваших записей.",
        "kk": "ЖИ провайдері бапталмаған. Жобалар жазбаларыңыздан тұрақты ережелер бойынша құрастырылады.",
    },
    "Educational support summary generated from recorded data. Task completion is not developmental achievement. This report is not a medical or psychological assessment.": {
        "ru": "Образовательная сводка поддержки, составленная по записанным данным. Выполнение заданий — не достижение в развитии. Этот отчёт не является медицинской или психологической оценкой.",
        "kk": "Жазылған деректер бойынша жасалған білім беру қолдауы қорытындысы. Тапсырмаларды орындау — даму жетістігі емес. Бұл есеп медициналық немесе психологиялық баға емес.",
    },
    # ---- report limitations
    "Figures are calculated from what was recorded. Activities or sessions that were not recorded are not counted.": {
        "ru": "Цифры рассчитаны по записанному. Задания и занятия, которые не были записаны, не учитываются.",
        "kk": "Сандар жазылған деректер бойынша есептелген. Жазылмаған тапсырмалар мен сабақтар есепке алынбайды.",
    },
    "Completing tasks is not developmental achievement, and this report makes no claim about development.": {
        "ru": "Выполнение заданий — не достижение в развитии, и этот отчёт не делает выводов о развитии.",
        "kk": "Тапсырмаларды орындау — даму жетістігі емес, және бұл есеп даму туралы тұжырым жасамайды.",
    },
    "Observations are a specialist's notes from particular sessions and describe those moments only.": {
        "ru": "Наблюдения — это заметки специалиста о конкретных занятиях, и они описывают только эти моменты.",
        "kk": "Бақылаулар — маманның нақты сабақтар туралы жазбалары, олар тек сол сәттерді сипаттайды.",
    },
    "This report contains no diagnosis, assessment or treatment recommendation.": {
        "ru": "В этом отчёте нет диагноза, оценки или рекомендаций по лечению.",
        "kk": "Бұл есепте диагноз, баға немесе емдеу ұсынымы жоқ.",
    },
    "Calculated draft — assembled by fixed rules from recorded data. Not AI-generated. Review and edit before use.": {
        "ru": "Расчётный черновик — собран по фиксированным правилам из записанных данных. Не создан ИИ. Проверьте и отредактируйте перед использованием.",
        "kk": "Есептелген жоба — жазылған деректерден тұрақты ережелер бойынша құрастырылған. ЖИ жасамаған. Қолданар алдында тексеріп, өңдеңіз.",
    },
    "AI draft — generated by an external model from de-identified data. Review and edit before use.": {
        "ru": "Черновик ИИ — создан внешней моделью по обезличенным данным. Проверьте и отредактируйте перед использованием.",
        "kk": "ЖИ жобасы — сыртқы модель дербестендірілмеген деректерден жасаған. Қолданар алдында тексеріп, өңдеңіз.",
    },
}
