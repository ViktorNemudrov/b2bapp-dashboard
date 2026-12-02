"""Аудит задач по аналитикам → public/data/audit.json (страница pages/audit.html).

Спецификация — Cowork, 11.11.2026 («Spec audit page for dashboard»): правки
оформления Jira (S4–S6, T1–T12) по ответственным аналитикам + этапы сценариев,
отстающие от «Плана ручного» (P4). Страница только рисует этот JSON.

P4 берётся из уже посчитанного дашборда (data.json → ganttV2.manualPlan), по
тому же правилу, что штриховка на виде «Этапы по сценариям», — число находок
P4 совпадает с числом заштрихованных этапов. К каждой незакрытой задаче этапа
добавлено, стоит ли она в текущем/будущем спринте Jira (Виктор 11.11.2026:
этап в прошлом → его задачи должны быть закрыты либо запланированы вперёд).

Проверки оформления — по всему проекту (jira_full_dump.json: эпики, стори,
задачи всех эпиков, без вакантных).

    python build_audit.py --jira-full jira_full_dump.json --data public/data/data.json \
        --registry cf/cf_registry_ДДММ.json --out public/data/audit.json
"""
import argparse
import glob
import json
import os
import re
from datetime import date

import plan_hints

T_EPIC, T_STORY, T_TASK, T_DEV = "10500", "10600", "3", "20600"
CLOSED = {"завершена", "отклонена", "waiting for release", "ready for release"}
SERVICE_STORIES = {"B2BAPP-2", "B2BAPP-4", "B2BAPP-7", "B2BAPP-8", "B2BAPP-55", "B2BAPP-193", "B2BAPP-12"}
EXEMPT_EPIC = "B2BAPP-1"
ROLE_RE = re.compile(r"^\s*(?:\d+[.:]\s*)?\[([A-Za-zА-Яа-я]+)\]")
ROLES = {"BA", "ARC", "DS", "BE", "FE", "QA", "DVO", "ORG"}
SC_LABEL_RE = re.compile(r"^(MD|OB|RB|PL|PK|NAI|B2C|YD|IB|SH)\d*$", re.I)
SC_PREFIX_RE = re.compile(r"^\s*((?:MD|OB|RB|PL|PK|NAI|B2C|YD|IB|SH)\d*)\s*[.:]", re.I)
# Вне MVP (Виктор 12.11.2026): договоры/счета/платежи — метка сценария SH, всё дерево
# эпика B2BAPP-23 — метка «вне_MVP»; такие задачи и задачи эпиков вне 10 MVP-эпиков
# аудит не проверяет совсем.
OUT_LABEL, OUT_SCENARIO = "вне_MVP", "SH"
# Ответственные за сценарии вне реестра MVP (Виктор 23.11.2026: «всё, что SH, — аналитик Шевченко»)
OUT_OWNERS = {"SH": "Шевченко Константин"}
VACANT_EPIC = "B2BAPP-135"
STAGE_NAME = {"AN": "Аналитика", "DS": "Дизайн", "BE": "Бек", "BE1": "Бек", "BE2": "Бек", "FE": "Фронт", "QA": "QA"}
STAGE_ROLES = {"AN": "[BA]/[ARC]", "DS": "[DS]", "BE": "[BE]", "BE1": "[BE]", "BE2": "[BE]", "FE": "[FE]", "QA": "[FE]/[BE]/[QA]"}
# Ответственный за сценарий — колонка «Владелец» реестра MVP v.2. С 12.11.2026 там один
# человек на сценарий, упоминанием @пользователь (не обязательно аналитик: PL5 — Алпатов).
# Без сценария или вне реестра — РП (на разбор).
FALLBACK = "Немудров Виктор"
# вкладки аудита — полными именами (Виктор 18.11.2026: «не Аня, а Анна, не Костя, а Константин»)
SHORT = {}
# Задача длиннее 2 рабочих дней — разбить (Виктор 12.11.2026). Синхрон с аналитиками
# 12.11.2026: только ещё не взятые в работу — «Бэклог» и «Ready for DEV» (Виктор 13.11.2026:
# в остальных статусах проверка не нужна).
MAX_TASK_H = 16
SPLIT_STATUSES = {"бэклог", "backlog", "ready for dev"}
# Не начата: для S7/S8 (порядок ролей в стори) работа в этих статусах ещё не идёт.
NOT_STARTED = {"бэклог", "backlog", "ready for dev", "запланирована", "удержание"}
# Стори, где разработка не требуется — S6 не проверяем (Виктор 13.11.2026).
NO_DEV_STORIES = {"B2BAPP-924", "B2BAPP-1188"}
DONE_REG = re.compile(r"^\s*(готово|реализовано)", re.I)
# На что влияет каждая ошибка (Виктор 02.12.2026: «чтобы ребята понимали не только ошибку, но и на что она
# влияет и какая ценность»). Показывается в Глоссарии и в каждом разделе страницы аналитика.
IMPACT = {
    "S4": "Стори без эпика выпадает из 10 MVP-эпиков: её нет на ганте, в готовности эпиков на главной и в итоговых актах (вид работ CAPEX/OPEX определяет эпик).",
    "S5": "Без метки сценария стори и её задачи не попадают в сценарий: «План ручной», статус сценария для руководства и проверки плана их не видят.",
    "S6": "Сценарий выглядит почти готовым: разработка не заведена и не оценена, поэтому срок по ганту занижен.",
    "S7": "Разработка по неутверждённым требованиям — риск переделок; этап аналитики на статусе красится «пройден», хотя не закрыт.",
    "S8": "Фронт по незакрытому дизайну — риск переделок экранов и сдвига этапа QA.",
    "S9": "Гант не знает, что задача ждёт другую команду: прогноз оптимистичен, блокер не виден руководству.",
    "S10": "Разработчик и тестировщик работают без ссылки на требования; проверка аналитики по шаблону (A1) не может проверить страницу.",
    "S11": "Стори «в работе», но гант её не планирует — работа невидима для сроков и загрузки.",
    "S12": "Стори и эпик выглядят не начатыми, дата начала неверна: на ганте и на статусе для руководства этап начинается позже факта.",
    "S13": "Стори в спринте завышает объём спринта: доска и статистика спринтов («Здоровье проекта» → «Спринты») искажены.",
    "T1": "Без префикса роль не определить: гант не знает исполнителя, задача выпадает из этапов плана и из загрузки людей.",
    "T3": "Тип задачи не той роли — неверный вид работ в итоговых актах и неверная классификация CAPEX/OPEX.",
    "T4": "Задача-сирота: не попадает в стори и сценарий, гант ставит её без зависимостей, этапы плана её не видят.",
    "T6": "Без оценки гант даёт задаче нулевую длительность: прогноз срока и загрузка людей занижены.",
    "T7": "Крупную задачу нельзя разложить по спринтам и отследить прогресс; такие оценки обычно неточные.",
    "T11": "Бар на ганте начинается не с факта — этап на ганте и в статусе начинается позже, чем был.",
    "T12": "Задача не попадает в спринт закрытия: статистика спринтов и точность оценок считаются неверно.",
    "T13": "Часы уходят в вакантную задачу: работы не видно ни в сценарии, ни в плане, ни в итоговом акте.",
    "T14": "Задачи в работе нет в спринте: план спринта и статистика выполнения спринтов неполны.",
    "T15": "Часы списываются на чужой эпик: искажаются итоговые акты (CAPEX/OPEX) и готовность эпиков.",
    "V1": "Списанные часы и закрытая работа теряются для фактов спринта и итоговых актов.",
    "V2": "При переиспользовании вакантная попадёт в чужой сценарий или выпадет из MVP.",
    "J1": "Статус «Отклонена» ломает статусы и статистику: задача теряется из сценария и спринтов.",
    "J2": "Подзадачи не видят гант и аудит, их часы не учитываются в этапах и загрузке.",
    "SC1": "Руководство считает сценарий готовым, а работа ещё идёт.",
    "SC2": "Сценарий не красится зелёным на статусе для руководства и выглядит незавершённым, хотя работа сделана.",
    "SC3": "Сценарий числится готовым, а задачи открыты — картина готовности неверна.",
    "P4": "На «Этапах по сценариям» этап заштрихован как отстающий — руководство видит отставание.",
    "D1": "Jira не сгенерирует бизнес-описание для итогового акта; команде непонятно, что и зачем делаем.",
    "F1": "Задача не попадёт в итоговый акт ВК-ИТ: часы не будут закрыты актом, возможна блокировка списаний.",
    "F2": "Финансы вернут акт на доработку — срыв сроков квартального акта.",
    "F3": "Jira помечает задачу и удаляет новые списания — часы команды теряются.",
    "F4": "Списания в задачу заблокированы — работать в ней дальше нельзя.",
    "A1": "Требования неполные или их трудно найти: переделки у разработки и тестирования, вопросы на демо.",
    "ВНЕ MVP": "Не влияет на срок MVP, но та же ошибка в данных портит итоговые акты и общую картину проекта.",
}
GLOSSARY = [
    ("S4", "стори без привязки к эпику (Epic Link)"),
    ("S5", "у стори нет метки сценария (OB1, PL9, NAI…) — метка обязательна, префикса в названии мало: проставить метку"),
    ("S6", "в стори только аналитик [BA], нет задач разработки"),
    ("S11", "стори в «Разработке», а задач в ней нет — завести задачи (с Part-связью на стори) или вернуть стори в «Бэклог»"),
    ("S13", "стори положена в спринт Jira — в спринт кладём только задачи, стори в спринте искажает объём спринта и доску; "
            "убрать стори из спринта (Виктор 02.12.2026)"),
    ("T1", "у задачи нет префикса роли ([BE]/[FE]/[BA]…)"),
    ("T3", "тип задачи не совпадает с ролью в префиксе"),
    ("T4", "у задачи нет Part-связи со стори"),
    ("T6", "у задачи нет оценки"),
    ("T7", f"оценка больше {MAX_TASK_H} ч (2 рабочих дня) — разбить на задачи меньше; только в статусах "
           "«Бэклог» и «Ready for DEV»"),
    ("T15", "эпик задачи не совпадает с эпиком её стори (правило проекта: эпик задачи = эпик стори) — поставить эпик "
            "стори; если по задаче есть списания, Jira ночью вернёт старый эпик — тогда задача появится в блоке «Для Тимура»"),
    ("S7", "разработка ([BE]/[FE]) уже идёт, а аналитика ([BA]) стори не закрыта — закрыть аналитику "
           "(или объяснить, почему разработка начата раньше)"),
    ("S8", "фронт ([FE]) уже идёт, а дизайн ([DS]) стори не закрыт — закрыть дизайн или вернуть фронт в бэклог"),
    ("S9", "похоже, стори зависит от задачи другой команды, а связи в Jira нет — поставить связь «is blocked by» "
           "с указанной внешней задачей на стори или её задачу; если не зависит — сказать Виктору (уберём из проверки). "
           "Список внешних зависимостей — external_deps.json"),
    ("S10", "стори в работе (разработка, дизайн или тест уже идут), а ссылки на аналитику в Confluence нет — ни в описании "
            "и «Ссылках» стори, ни у её задач [BA]: добавить страницу аналитики в «Ссылки» стори"),
    ("A1", "аналитика стори в Confluence не по шаблону («Шаблон аналитики» — 13 разделов с подразделами, все обязательны; "
           "страницы BC-/BI- — «Шаблон Use Case»): нет раздела, раздел под другим номером или пустой. Нет данных по разделу — "
           "оставить его и написать «Не применимо»; дополнительные разделы можно, но сверх обязательных"),
    ("T13", "задача лежит в вакантной стори/эпике, но по ней работают (списано время или статус не «Бэклог») — "
            "привязать к рабочей стори и эпику"),
    ("V1", "в вакантные переведена задача/стори, по которой уже списано время или которая была закрыта "
           "(Завершена / Waiting for release / Ready for release) — так нельзя: вернуть прежние данные по истории "
           "изменений; вакантить можно только не начатое и без списаний"),
    ("T14", "задача не в «Бэклоге», а спринт в Jira не указан — всё, что берём в работу (и закрываем), "
            "обязательно привязано к спринту: поставить спринт, в котором задача делается или была закрыта"),
    ("J1", "в проекте не должно быть статуса «Отклонена»: ненужное — в вакантные (если работы не было), "
           "начатое — довести или закрыть; находка ответственному аналитику сценария (кто отклонил — в описании)"),
    ("J2", "в проекте не должно быть подзадач (Sub-task): работа оформляется задачей с префиксом роли "
           "и Part-связью со стори; находка ответственному аналитику сценария (кто создал — в описании)"),
    ("T11", "задача начата, но без даты начала"),
    ("T12", "задача закрыта без даты решения"),
    ("SC1", "в реестре MVP v.2 сценарий отмечен «Готово/Реализовано», а в Jira есть незакрытые задачи — "
            "поправить статус в реестре (Confluence) или закрыть задачи"),
    ("SC2", "все задачи сценария закрыты, а стори нет — закрыть стори (Waiting for release): по закрытым стори "
            "сценарий красится зелёным на «Статусе для руководства»"),
    ("SC3", "стори сценария закрыты, а задачи — нет: закрыть задачи или вернуть стори в работу"),
    ("P4", "этап сценария отстаёт от «Плана ручного»: последний спринт этапа прошёл, а в Jira он не закрыт — "
           "задачи надо закрыть или запланировать в будущий спринт (заштрихован на «Этапах по сценариям»)"),
    ("S12", "стори (или эпик) в «Бэклоге», а её задачи уже в работе или закрыты — перевести стори в «Разработку» "
            "(эпик — в «В работе») и поставить «Дату начала» = самая ранняя дата начала начатых задач (правило 11.10.2026); "
            "то же, если дата начала стори пустая или позже, чем у задач"),
    ("D1", "у задачи, взятой в работу или закрытой, пустое поле «Описание» — написать, что делаем и зачем, ссылку на "
           "аналитику. По «Описанию» и «Теме» Jira генерирует бизнес-описание для итогового акта (кнопка «Сгенерировать»)"),
    ("F1", "Итоговые акты ВК-ИТ (Jira Framework 2): задача/стори закрыта («Завершена»), по ней списано время, а поля "
           "бизнес-описания пустые — заполнить «Действие» и «Бизнес-описание» (по-русски, существительными: «Разработка…», "
           "не «Разработать…», от 50 символов, без фамилий и встреч, аббревиатуры расшифровать). Обязательно у ВСЕХ "
           "закрытых задач со списаниями: галочка «Не добавлять описание бизнес-ценности» не освобождает — финансы всё "
           "равно выставляют такие задачи в акт (Виктор 21.11.2026; письмо «Итоговый акт Q3» от 18.11.2026)"),
    ("F2", "бизнес-описание не проходит требования к актам: короче 50 символов, начинается с глагола («Создать…» вместо "
           "«Создание…»), написано латиницей, с фамилиями или отсылками к встречам/запросам — переписать"),
    ("F3", "задача со списаниями в CAPEX-эпике, не закрыта, а в названии — признак операционной работы («управление "
           "проектом», «проработка архитектуры», «обработка инцидентов», «командные встречи»…): с 18.11.2026 Jira помечает "
           "такие задачи и удаляет новые списания. Переименовать по сути (что разрабатываем) или закрыть и продолжить в "
           "задаче под OPEX-эпиком (страница JF «Аудит. Валидация корректности выбора вида работ»)"),
    ("V2", "метки и вакантные: у вакантной остались метки (сценарий, приоритет, «вне_MVP») — снять, иначе при "
           "переиспользовании задача уйдёт в чужой сценарий или выпадет из MVP; или метка «вне_MVP» у элемента, чей "
           "сценарий стоит в «Плане ручном» с этапами, — снять метку или убрать сценарий из плана. Находки — РП"),
    ("ВНЕ MVP", "элементы с меткой «вне_MVP», сценарием SH или в эпиках вне 10 MVP-эпиков проверяются теми же "
                "проверками, находки с пометкой «вне MVP» — у РП, кроме: сценарий SH — у Шевченко; стори ведёт аналитик — у него (Виктор 23.11.2026)"),
    ("F4", "Jira уже пометила задачу (поле «Checks»: некорректная классификация CAPEX/OPEX) — списания в неё блокируются: "
           "закрыть и завести новую задачу под эпиком с правильным видом работ"),
]
# Финансовые поля (F1–F4, Виктор 21.11.2026): письмо «Итоговый акт Q3» (Финансы ВК ИТ, 18.11.2026), страницы
# BRIT «Итоговые акты», JF «Данные для квартальных актов», JF «Аудит. Валидация корректности выбора вида работ».
# Проверяются все задачи проекта (и вне MVP — акт по всей системе), кроме вакантных.
FIN_DONE = "завершена"
OPEX_KW = ("управление проектом", "управление командой", "решение инцидентов", "обработка инцидентов", "командные встречи",
           "организационные задачи", "задачи администрирования", "управление развитием", "проработка архитектуры",
           "управление продуктом", "тестирование продуктов", "разработка документации")
BIZ_MIN = 50
BIZ_INF_RE = re.compile(r"^\W*([А-Яа-яЁё]+(?:ть|ться|ти))\b")
BIZ_EVENT_RE = re.compile(r"проведены встречи|встреч[аи] с командами|регулярных встреч|по запросу|архитектурн\w+ комитет", re.I)


def biz_problems(text, surnames):
    """Нарушения требований к бизнес-описанию (страница JF «Данные для квартальных актов»)."""
    t = (text or "").strip()
    out = []
    if len(t) < BIZ_MIN:
        out.append(f"короче {BIZ_MIN} символов ({len(t)})")
    m = BIZ_INF_RE.match(t)
    if m:
        out.append(f"начинается с глагола «{m.group(1)}» — нужно существительное")
    if len(re.findall(r"[A-Za-z]", t)) > len(re.findall(r"[А-Яа-яЁё]", t)):
        out.append("латиницей — нужно по-русски")
    fam = [s for s in surnames if re.search(r"\b" + re.escape(s), t, re.I)]
    if fam:
        out.append("фамилии: " + ", ".join(fam))
    if BIZ_EVENT_RE.search(t):
        out.append("отсылка к встречам/запросам")
    return out


def fmt_d(s):
    return f"{s[8:10]}.{s[5:7]}.{s[2:4]}" if s and len(s) >= 10 else "пусто"


def prev_quarter_start(d):
    q0 = date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)
    return date(q0.year - 1, 10, 1) if q0.month == 1 else date(q0.year, q0.month - 3, 1)


def person(cell, team):
    """«Фамилия Имя» первого человека в ячейке «Владелец». Упоминания в выгрузке уже
    заменены на ФИО; старый текстовый формат («Шевченок/Самойло») сопоставляется с
    командой по первым 3 буквам фамилии (в реестре бывают опечатки)."""
    first = re.split(r"\s*[/(,+]\s*", (cell or "").strip())[0].strip()
    if not first:
        return None
    words = first.split()
    if len(words) >= 2:
        return " ".join(words[:2])
    key = words[0][:3].lower()
    for full in team:
        if full.lower().startswith(key):
            return full
    return words[0]


def load_owner_map(path, team):
    reg = json.load(open(path, encoding="utf-8"))
    m = {}
    for t in reg.get("tables", []):
        if not t or "Владелец" not in t[0] or "№" not in t[0]:
            continue
        ci, co = t[0].index("№"), t[0].index("Владелец")
        for r in t[1:]:
            if len(r) > max(ci, co) and r[ci].strip():
                who = person(r[co], team)
                if who:
                    m[r[ci].strip().upper()] = who
    return m


def load_reg_status(path):
    """Колонка «Статус» реестра MVP v.2: код сценария → текст статуса."""
    reg = json.load(open(path, encoding="utf-8"))
    m = {}
    for t in reg.get("tables", []):
        if t and "Статус" in t[0] and "№" in t[0]:
            ci, cs = t[0].index("№"), t[0].index("Статус")
            for r in t[1:]:
                if len(r) > max(ci, cs) and r[ci].strip():
                    m[r[ci].strip().upper()] = r[cs].strip()
    return m


# ── A1: аналитика в Confluence по шаблону (Виктор 18.11.2026) ──
# Шаблоны: «Шаблон аналитики» 1880429609 (13 разделов + подразделы, все обязательны; нет данных —
# раздел остаётся с «Не применимо»), «Шаблон Use Case» 1863053585 (страница с разделом «UC-0»).
ANALYTICS_TITLE_RE = re.compile(r"^\s*(Аналитика\s*:|(PL|OB|MD|RB|PK|NAI|IB|YD|SH)\d*[.\s])", re.I)
ANALYTICS_TITLE_RE2 = re.compile(r"^\s*BC-\d", re.I)   # BC-NN.N написаны по шаблону аналитики; BI-NN — паспорта доменов, не проверяем
SKIP_TITLE_RE = re.compile(r"неактуал|постановка на дизайн|для дизайна", re.I)
H_RE = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.S)
NUM_RE = re.compile(r"^\s*((?:UC-)?\d+(?:\.\d+)*)\.?\s*")


def head_num(t):
    m = NUM_RE.match(t)
    return m.group(1) if m else ""


SYN = {"бэкенд": "backend", "бекенд": "backend", "бэк": "backend", "бек": "backend", "фронтенд": "frontend",
       "фронт": "frontend", "приемки": "приемки", "приёмки": "приемки", "иб": "безопасность"}


def head_words(t):
    t = NUM_RE.sub("", t).lower().replace("ё", "е")
    t = re.sub(r"—\s*обязательно", " ", t)
    return {SYN.get(w, w) for w in re.findall(r"[a-zа-я0-9]+", t) if len(w) > 2 or w in ("ui", "ux", "иб", "api")}


def template_heads(storage, skip_h1=True):
    out = []
    for lvl, h in H_RE.findall(storage):
        t = re.sub(r"<[^>]+>", "", h).replace("&nbsp;", " ").strip()
        if skip_h1 and lvl == "1" or not t:
            continue
        out.append({"lvl": int(lvl), "text": t, "num": head_num(t), "words": head_words(t)})
    return out


def check_page(tmpl, page):
    """Сравнить заголовки страницы с шаблоном: нет раздела / не тот номер / пустой.
    Сначала разделы верхнего уровня шаблона — по всей странице, потом подразделы — только
    внутри найденного раздела. Заголовок страницы идёт не больше чем в один раздел шаблона."""
    heads = [dict(h, num=head_num(h["text"]), words=head_words(h["text"])) for h in page.get("headings") or []]
    for j, h in enumerate(heads):
        h["kids"] = j + 1 < len(heads) and heads[j + 1]["lvl"] > h["lvl"]
        end = next((k for k in range(j + 1, len(heads)) if heads[k]["lvl"] <= h["lvl"]), len(heads))
        h["desc"] = range(j + 1, end)
    top_lvl = min((t["lvl"] for t in tmpl), default=2)

    def score(t, h, need):
        if not t["words"] or not h["words"]:
            return 0
        cover = len(t["words"] & h["words"]) / len(t["words"])
        if cover < need and not (t["num"] and h["num"] == t["num"] and cover > 0):
            return 0
        return cover + 0.2 * len(t["words"] & h["words"]) / len(h["words"]) + (0.3 if t["num"] and h["num"] == t["num"] else 0)

    match, used = {}, set()
    tops = [i for i, t in enumerate(tmpl) if t["lvl"] == top_lvl]
    top_h = min((h["lvl"] for h in heads), default=1)
    # верхний раздел шаблона — к верхнему заголовку страницы («Backend» из критериев приёмки — не раздел 5)
    pairs = sorted(((score(tmpl[i], h, 0.6) and score(tmpl[i], h, 0.6) + (0.25 if h["lvl"] == top_h else 0), i, j)
                    for i in tops for j, h in enumerate(heads)), reverse=True)
    for sc, i, j in pairs:
        if sc and i not in match and j not in used:
            match[i] = j
            used.add(j)
    parent = None
    for i, t in enumerate(tmpl):
        if t["lvl"] == top_lvl:
            parent = i
            continue
        pool = list(heads[match[parent]]["desc"]) if parent in match else range(len(heads))
        cands = sorted(((score(t, heads[j], 0.5 if parent in match else 0.6), j) for j in pool if j not in used), reverse=True)
        if cands and cands[0][0]:
            match[i] = cands[0][1]
            used.add(cands[0][1])
    missing, renum, empty = [], [], []
    for i, t in enumerate(tmpl):
        if i not in match:
            missing.append(t["text"])
            continue
        h = heads[match[i]]
        if t["num"] and h["num"] != t["num"]:
            renum.append(f"«{h['text']}» → «{t['text']}»")
        has_sub = i + 1 < len(tmpl) and tmpl[i + 1]["lvl"] > t["lvl"]
        if not has_sub and not h["kids"] and h.get("len", 0) < 8:
            empty.append(t["text"])
    return missing, renum, empty


def page_key(u):
    m = re.search(r"pageId=(\d+)", u) or re.search(r"/pages/(\d+)", u)
    if m:
        return m.group(1)
    m = re.search(r"/x/([\w-]+)", u)
    return "x:" + m.group(1) if m else u


def scenario_of(story):
    for lb in story.get("labels") or []:
        if SC_LABEL_RE.match(lb):
            return lb.upper()
    m = SC_PREFIX_RE.match(story.get("summary") or "")
    return m.group(1).upper() if m else None


def role_of(summary):
    m = ROLE_RE.match(summary or "")
    r = m.group(1).upper() if m else None
    return r if r in ROLES else None


def sprint_label(sprints):
    """Самый поздний открытый (активный/будущий) спринт задачи в Jira или None."""
    best = None
    for s in sprints or []:
        st = (s.get("state") or "").upper()
        if st in ("ACTIVE", "FUTURE"):
            m = re.search(r"Спринт\s*(\d+)", s.get("name") or "")
            n = int(m.group(1)) if m else None
            if best is None or (n or 0) > (best[0] or 0):
                best = (n, st)
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jira-full", default="jira_full_dump.json")
    ap.add_argument("--data", default="public/data/data.json")
    ap.add_argument("--registry", default=None, help="выгрузка реестра MVP v.2 (cf/cf_registry_*.json), по умолчанию самая свежая")
    ap.add_argument("--out", default="public/data/audit.json")
    ap.add_argument("--deps", default="external_deps.json", help="внешние зависимости для S9")
    ap.add_argument("--analytics", default=None, help="страницы аналитики (cf/cf_analytics_*.json), по умолчанию самая свежая")
    ap.add_argument("--cf-all", default=None, help="выгрузка Confluence с шаблонами (cf/cf_all_*.json), по умолчанию самая свежая")
    a = ap.parse_args()
    reg_path = a.registry or max(glob.glob("cf/cf_registry_*.json"), key=os.path.getmtime)
    full = json.load(open(a.jira_full, encoding="utf-8"))
    data = json.load(open(a.data, encoding="utf-8"))
    team = [" ".join(m["name"].split()[:2]) for m in (data.get("teamConfluence") or {}).get("members", [])
            if m.get("status") != "vacant"]
    own = load_owner_map(reg_path, team)
    gv = data.get("ganttV2") or {}
    today = date.today().isoformat()

    iss = [i for i in full["issues"] if "акантн" not in (i.get("summary") or "")]
    vacant = {i["key"] for i in full["issues"] if "акантн" in (i.get("summary") or "")}
    by_key = {i["key"]: i for i in iss}
    stories = [i for i in iss if i["type"] == T_STORY]
    tasks = [i for i in iss if i["type"] in (T_TASK, T_DEV)]
    epics = [i for i in iss if i["type"] == T_EPIC]

    def parent_stories(t):
        return [l["in"] for l in t.get("links") or []
                if l["type"] == "Part" and l.get("in") and l.get("inType") == T_STORY and l["in"] in by_key]

    def parent_story(t):
        ps = parent_stories(t)
        return ps[0] if ps else None

    def in_vacant(t):
        return t.get("epic") == VACANT_EPIC or any(
            l["type"] == "Part" and l.get("in") in vacant for l in t.get("links") or [])

    sc = {s["key"]: scenario_of(s) for s in stories}
    story_tasks = {}
    for t in tasks:
        for p in parent_stories(t):      # одна задача на несколько стори — во всех
            story_tasks.setdefault(p, []).append(t)

    deps = json.load(open(a.deps, encoding="utf-8"))["deps"] if os.path.exists(a.deps) else []
    # ночной откат Epic Link уже в блоке «Для Тимура» — T15 их не дублирует
    reverted = {i["key"] for i in full["issues"] if (i.get("epicHist") or [{}])[-1].get("sys")}
    tag = lambda t: f"{t['key']} «{t['status']}»"

    owners = {}

    def owner(name):
        name = name or FALLBACK
        if name not in owners:
            owners[name] = {"id": f"o{len(owners) + 1}", "name": name, "short": SHORT.get(name, name.split()[-1]),
                            "fallback": name == FALLBACK, "scenarios": [], "issues": [], "p4": [], "unlabeled_stories": [],
                            "scenario_checks": [], "analytics": [], "finance": [], "plan": []}
        return owners[name]

    for code, name in own.items():
        owner(name)["scenarios"].append(code)
    owner(FALLBACK)

    mvp_epics = {e["epicKey"] for e in data.get("epicProgress") or []}
    excluded = {"stories": 0, "tasks": 0}

    def out_of_mvp(i, story=None):
        """Вне MVP — не проверяем: метка «вне_MVP» (у задачи или её стори), сценарий SH,
        эпик вне 10 MVP-эпиков. Без эпика, вакантный эпик и B2BAPP-1 — проверяем."""
        if OUT_LABEL in (i.get("labels") or []) or (story and OUT_LABEL in (story.get("labels") or [])):
            return True
        if story and sc.get(story["key"]) == OUT_SCENARIO or sc.get(i["key"]) == OUT_SCENARIO:
            return True
        ep = i.get("epic") or (story or {}).get("epic")
        return bool(mvp_epics) and ep and ep not in mvp_epics and ep not in (EXEMPT_EPIC, VACANT_EPIC)

    # Кто разбирает находку (Виктор 12.11.2026): владелец сценария по реестру; если сценарий
    # за РП или его нет — аналитик-исполнитель задачи, иначе аналитик, который последним
    # отправил её в вакантные (vacatedBy) или последним менял привязку (linkedBy из выгрузки),
    # иначе исполнитель стори; иначе — РП.
    analysts = {n for n in own.values() if n != FALLBACK}

    def resp(scen, *cands):
        o = own.get(scen) if scen else None
        if o and o != FALLBACK:
            return o
        for c in cands:
            c = " ".join((c or "").split()[:2])
            if c in analysts:
                return c
        return o or FALLBACK

    def out_owner(scen, story_assignee=None):
        """Вне MVP — РП (Виктор 21.11.2026), кроме (Виктор 23.11.2026): сценарий SH целиком — Шевченко;
        стори ведёт аналитик (исполнитель стори) — всё по ней к нему."""
        if scen in OUT_OWNERS:
            return OUT_OWNERS[scen]
        c = " ".join((story_assignee or "").split()[:2])
        return c if c in analysts else FALLBACK

    def add(oname, key, scen, check, action, outside=False, story_assignee=None):
        it = {"key": key, "scenario": scen or "—", "check": check, "action": action}
        if outside:   # вне MVP — с пометкой, ответственный по out_owner()
            it["outside_mvp"] = True
            it["action"] = "вне MVP: " + action
        owner(out_owner(scen, story_assignee) if outside else oname)["issues"].append(it)

    # ── Стори ──
    for s in stories:
        k = s["key"]
        if k in SERVICE_STORIES:
            continue
        oos = out_of_mvp(s)   # вне MVP — проверяем так же, находки РП (Виктор 21.11.2026)
        if oos:
            excluded["stories"] += 1
        scen = sc[k]
        kid_assignees = sorted((t.get("assignee") for t in story_tasks.get(k, []) if t.get("assignee")),
                               key=lambda a: -sum(1 for t in story_tasks.get(k, []) if t.get("assignee") == a))
        oid = resp(scen, s.get("assignee"), *kid_assignees)
        checks, acts = [], []
        if not s.get("epic"):
            checks.append("S4"); acts.append("привязать к эпику (Epic Link)")
        if not scen and s.get("epic") != EXEMPT_EPIC:
            # вопрос — исполнителю стори, не РП (Виктор 12.11.2026)
            owner(out_owner(scen, s.get("assignee")) if oos else oid)["unlabeled_stories"].append(k)
        roles = {role_of(t["summary"]) for t in story_tasks.get(k, [])}
        if roles and roles <= {"BA"} and k not in NO_DEV_STORIES:
            checks.append("S6"); acts.append("только [BA] — добавить задачи разработки")
        ts = story_tasks.get(k, [])
        if not ts and (s.get("status") or "").strip().lower() == "разработка":   # Виктор 18.11.2026
            checks.append("S11"); acts.append("в «Разработке», а задач нет — завести задачи или вернуть стори в «Бэклог»")
        in_sp = [x.get("name") for x in s.get("sprints") or [] if (x.get("state") or "").upper() in ("ACTIVE", "FUTURE")]
        if in_sp:   # Виктор 02.12.2026: «проверка, что в спринте нет сторей»
            checks.append("S13"); acts.append(f"стори в спринте Jira ({', '.join(in_sp)}) — убрать стори из спринта, в спринте только задачи")
        if (s.get("status") or "").strip().lower() not in CLOSED:
            by_role = lambda rs: [t for t in ts if role_of(t["summary"]) in rs]
            going = lambda rs: [t for t in by_role(rs) if (t.get("status") or "").strip().lower() not in NOT_STARTED]
            open_ = lambda rs: [t for t in by_role(rs) if (t.get("status") or "").strip().lower() not in CLOSED]
            dev, ba = going(("BE", "FE")), open_(("BA",))
            if dev and ba:
                checks.append("S7"); acts.append(f"разработка идёт ({', '.join(map(tag, dev[:3]))}), аналитика не закрыта: "
                                                 f"{', '.join(map(tag, ba))}")
            fe, dsn = going(("FE",)), open_(("DS",))
            if fe and dsn:
                checks.append("S8"); acts.append(f"фронт идёт ({', '.join(map(tag, fe[:3]))}), дизайн не закрыт: "
                                                 f"{', '.join(map(tag, dsn))}")
            # S10: стори в работе — ссылка на аналитику в Confluence (в описании / «Ссылках» стори или её задачи [BA]);
            # поле cf пишет выгрузка с 17.11.2026, в старых выгрузках его нет — тогда не проверяем
            if "cf" in s and going(("BE", "FE", "DS", "QA")) and not (s.get("cf") or any(t.get("cf") for t in by_role(("BA",)))):
                checks.append("S10"); acts.append("нет ссылки на аналитику в Confluence — добавить страницу аналитики "
                                                  "в «Ссылки» стори (или в описание)")
            # S9: внешние зависимости (Виктор 17.11.2026) — назвать, с какой внешней задачей, по-нашему, нет связи,
            # и на какую нашу задачу её лучше повесить
            linked = {x for i in [s, *ts] for l in i.get("links") or [] for x in (l.get("in"), l.get("out")) if x}
            for d in deps:
                if k in d.get("notFor", []):
                    continue
                hit = scen in d.get("scenarios", []) or (d.get("match") and re.search(d["match"], s["summary"], re.I))
                if not hit or linked & {d["key"], *d.get("aliases", [])}:
                    continue
                dev_open = [t for t in ts if role_of(t["summary"]) in ("BE", "FE") and (t.get("status") or "").strip().lower() not in CLOSED]
                cand = [t for t in dev_open if d.get("taskMatch") and re.search(d["taskMatch"], t["summary"], re.I)] or dev_open
                checks.append("S9")
                acts.append(f"нет связи с {d['key']} — {d['title']} ({d['team']})"
                            + (f"; поставить «is blocked by» {d['key']}, например на {cand[0]['key']} «{cand[0]['summary'][:60]}»" if cand
                               else f"; поставить «is blocked by» {d['key']} на стори"))
        # S12: стори в «Бэклоге», а задачи начаты; дата начала стори = самая ранняя у начатых задач (правило 11.10.2026,
        # Виктор 21.11.2026 — в аудит, а не только правкой check_jira_rollup)
        started = [t for t in ts if (t.get("status") or "").strip().lower() not in ("бэклог", "backlog")]
        if started:
            first = min((t for t in started if t.get("start")), key=lambda t: t["start"], default=None)
            fix = []
            if (s.get("status") or "").strip().lower() in ("бэклог", "backlog"):
                fix.append("перевести в «Разработку»")
            if first and (not s.get("start") or s["start"] > first["start"]):
                fix.append(f"«Дата начала» {fmt_d(s.get('start'))} → {fmt_d(first['start'])} (по {first['key']})")
            if fix:
                checks.append("S12"); acts.append(f"задачи уже начаты ({', '.join(map(tag, started[:3]))}): " + ", ".join(fix))
        # Метка сценария обязательна (Виктор 13.11.2026): префикс «PL1.» в названии её не заменяет.
        if s.get("epic") != EXEMPT_EPIC and not any(SC_LABEL_RE.match(lb) for lb in s.get("labels") or []):
            checks.insert(0, "S5"); acts.insert(0, f"проставить метку {scen}" if scen else "определить сценарий и проставить метку")
        if checks:
            add(oid, k, scen, ", ".join(dict.fromkeys(checks)), "; ".join(acts), oos, s.get("assignee"))

    # ── Задачи ──
    for t in tasks:
        k, st = t["key"], (t.get("status") or "").strip()
        p = parent_story(t)
        oos = out_of_mvp(t, by_key.get(p))
        if oos:
            excluded["tasks"] += 1
        scen = sc.get(p) if p else None
        oid = resp(scen, t.get("assignee"), t.get("vacatedBy"), t.get("linkedBy"), (by_key.get(p) or {}).get("assignee"))
        exempt = t.get("epic") == EXEMPT_EPIC or (p and by_key[p].get("epic") == EXEMPT_EPIC)
        role = role_of(t["summary"])
        checks, acts = [], []
        if not role and not exempt:
            checks.append("T1"); acts.append("добавить префикс роли")
        if role:
            want = T_DEV if role in ("BE", "FE") else T_TASK
            if t["type"] != want:
                checks.append("T3"); acts.append(f"тип [{role}] → {'Development' if want == T_DEV else 'Задача'}")
        if in_vacant(t) and (t.get("spent") or st.lower() not in ("бэклог", "backlog")):
            checks.append("T13"); acts.append(f"в вакантной, а списано {round((t.get('spent') or 0) / 3600, 1)} ч / статус «{st}» — "
                                              "привязать к рабочей стори и эпику")
        elif not p:
            checks.append("T4"); acts.append("привязать Part к стори")
        else:
            st_eps = {by_key[x]["epic"]: x for x in parent_stories(t) if by_key[x].get("epic")}
            if st_eps and t.get("epic") not in st_eps and k not in reverted and not exempt:
                e, x = next(iter(st_eps.items()))
                checks.append("T15"); acts.append(f"эпик {t.get('epic') or '—'}, а у стори {x} — {e}: поставить {e}")
        if not t.get("est") and st.lower() not in CLOSED:
            checks.append("T6"); acts.append("проставить оценку")
        if t.get("est", 0) > MAX_TASK_H * 3600 and st.lower() in SPLIT_STATUSES:
            checks.append("T7"); acts.append(f"оценка {round(t['est'] / 3600)} ч > {MAX_TASK_H} ч — разбить на задачи до 2 дней")
        if st.lower() not in ("бэклог", "backlog", "отклонена") and not t.get("sprints"):
            checks.append("T14"); acts.append(f"статус «{st}», а спринта нет — привязать к спринту"
                                              + (f" (закрыта {t['resolved'][8:10]}.{t['resolved'][5:7]})" if t.get("resolved") else ""))
        if st.lower() != "бэклог" and not t.get("start"):
            checks.append("T11"); acts.append("проставить «Дату начала»")
        if st.lower() == "завершена" and not t.get("resolved"):
            checks.append("T12"); acts.append("закрыта без даты решения — переоткрыть и закрыть заново")
        # D1 (Виктор 21.11.2026): у взятой в работу/закрытой задачи должно быть «Описание»; поле descLen пишет выгрузка с 21.11
        if "descLen" in t and not t["descLen"] and st.lower() not in ("бэклог", "backlog", "отклонена"):
            checks.append("D1"); acts.append(f"пустое «Описание» (статус «{st}»"
                                             + (f", исполнитель {t['assignee']}" if t.get("assignee") else "") + ") — заполнить")
        if checks:
            add(oid, k, scen, ", ".join(checks), "; ".join(acts), oos, (by_key.get(p) or {}).get("assignee"))

    # ── S12 для эпиков: эпик в «Бэклоге», а стори/задачи начаты → «В работе» и дата начала (на РП) ──
    for e in epics:
        if (e.get("status") or "").strip().lower() not in ("бэклог", "backlog"):
            continue
        kids = [x for x in iss if x.get("epic") == e["key"] and x["type"] in (T_STORY, T_TASK, T_DEV)
                and (x.get("status") or "").strip().lower() not in ("бэклог", "backlog")]
        if kids:
            first = min((x for x in kids if x.get("start")), key=lambda x: x["start"], default=None)
            add(FALLBACK, e["key"], "—", "S12", f"эпик в «Бэклоге», а работа идёт ({', '.join(map(tag, kids[:3]))}): "
                f"перевести в «В работе»" + (f", «Дата начала» {fmt_d(first['start'])}" if first else ""), bool(out_of_mvp(e)))

    # ── F1–F4: финансовые поля для итоговых актов ВК-ИТ (Виктор 21.11.2026) — по всему проекту, и вне MVP тоже ──
    fin_from = prev_quarter_start(date.today()).isoformat()
    surnames = sorted({n.split()[0] for n in team} | {(i.get("assignee") or "").split()[0] for i in iss if i.get("assignee")} - {""})
    n_fin = 0
    for t in iss:
        if t["type"] not in (T_STORY, T_TASK, T_DEV) or "biz" not in t or t["key"] in SERVICE_STORIES:
            continue
        st = (t.get("status") or "").strip()
        p = parent_story(t) if t["type"] != T_STORY else t["key"]
        scen = sc.get(p) if p else None
        oid = resp(scen, t.get("assignee"), t.get("vacatedBy"), t.get("linkedBy"), (by_key.get(p) or {}).get("assignee"))
        found = []
        spent_h = round((t.get("spent") or 0) / 3600, 1)
        # Виктор 21.11.2026: галочка «Не добавлять описание бизнес-ценности» административно не работает — финансы
        # всё равно выставляют такие задачи в акт; бизнес-описание обязательно у ВСЕХ закрытых задач со списаниями.
        if st.lower() == FIN_DONE and t.get("spent"):
            if not t.get("biz"):
                found.append(("F1", f"закрыта {fmt_d(t.get('resolved'))}, списано {spent_h} ч, бизнес-описания нет"
                                    + (" (стоит галочка «Не добавлять описание» — она не освобождает)" if t.get("noBiz") else "")
                                    + " — заполнить «Действие» и «Бизнес-описание»"))
            elif not t.get("bizAction"):
                found.append(("F1", "бизнес-описание есть, а «Действие» не выбрано — выбрать из справочника"))
        if t.get("biz"):
            pr = biz_problems(t["biz"], surnames)
            if pr:
                found.append(("F2", "; ".join(pr) + f" — сейчас: «{t['biz'][:90]}{'…' if len(t['biz']) > 90 else ''}»"))
        low = (t.get("summary") or "").lower()
        kw = [k for k in OPEX_KW if k in low]
        if kw and t.get("spent") and st.lower() != FIN_DONE and "OPEX" not in (t.get("typeOfWork") or ""):
            found.append(("F3", f"в названии «{kw[0]}», списано {spent_h} ч, статус «{st}» — Jira может заблокировать "
                                "списания: переименовать по сути работы или закрыть и продолжить под OPEX-эпиком"))
        if t.get("jfChecks"):
            found.append(("F4", f"Jira пометила: {', '.join(t['jfChecks'])} — закрыть и завести новую задачу под правильным эпиком"))
        oos = bool(out_of_mvp(t, by_key.get(p) if p else None))
        for code, act in found:
            n_fin += 1
            owner(out_owner(scen, (by_key.get(p) or {}).get("assignee")) if oos else oid)["finance"].append({
                "key": t["key"], "scenario": scen or "—", "check": code, "action": ("вне MVP: " if oos else "") + act,
                "assignee": t.get("assignee"), "summary": (t.get("summary") or "")[:90], "outside_mvp": oos})

    # ── V2: метки и вакантные (Виктор 21.11.2026) — РП ──
    # V2a: у вакантной остались метки (сценарий, приоритет, «вне_MVP»…) — при переиспользовании задача утащит их с собой.
    # V2b: метка «вне_MVP», а сценарий элемента стоит в «Плане ручном» с этапами или стори уже в работе — противоречие.
    plan_codes = {r["code"] for r in (gv.get("manualPlan") or {}).get("rows", []) if r.get("cells")}
    for i in full["issues"]:
        if "акантн" in (i.get("summary") or "") and i.get("labels"):
            add(FALLBACK, i["key"], "—", "V2", f"вакантная с метками {', '.join(i['labels'])} — снять все метки: при "
                "переиспользовании задача уйдёт в чужой сценарий" + (" и выпадет из MVP" if OUT_LABEL in i["labels"] else ""))
    for i in iss:
        lb = i.get("labels") or []
        if OUT_LABEL not in lb:
            continue
        codes = [x for x in lb if x.upper() in plan_codes]
        if i["type"] == T_STORY:
            codes = codes or ([sc[i["key"]]] if sc.get(i["key"]) in plan_codes else [])
        going = (i.get("status") or "").strip().lower() not in ("бэклог", "backlog") and i["type"] == T_STORY
        if codes:
            add(FALLBACK, i["key"], codes[0], "V2", f"метка «вне_MVP», а сценарий {codes[0]} стоит в «Плане ручном» с этапами"
                + (f", стори в «{i['status']}»" if going else "") + " — снять метку или убрать сценарий из плана", True)

    # ── J1/J2: «Отклонена» и подзадачи в проекте запрещены (Виктор 13.11.2026) — на конкретного человека ──
    for x in full.get("special") or []:
        checks, acts = [], []
        if re.search(r"тклон|reject", x.get("status") or "", re.I):
            checks.append("J1")
            acts.append(f"статус «{x['status']}»" + (f" (отклонил(а) {x['rejectedBy']} {x['rejectedAt'][8:10]}.{x['rejectedAt'][5:7]})" if x.get("rejectedBy") and x.get("rejectedAt") else ""))
        if x.get("subtask"):
            checks.append("J2")
            acts.append(f"подзадача «{x['typeName']}» задачи {x.get('parent') or '—'} (создал(а) {x.get('creator') or '—'}) — "
                        "переоформить отдельной задачей с префиксом роли или перенести работу в родительскую задачу")
        if not checks:
            continue
        # Разбирает ответственный аналитик сценария стори (Виктор 13.11.2026), не автор:
        # владелец сценария по реестру → аналитик-исполнитель задачи/стори → РП.
        par = by_key.get(x.get("parent") or "") or by_key.get(x["key"]) or {}
        ps = parent_story(par) if par.get("type") in (T_TASK, T_DEV) else (x["key"] if par.get("type") == T_STORY else None)
        scen = sc.get(ps)
        add(resp(scen, par.get("assignee"), (by_key.get(ps) or {}).get("assignee")), x["key"], scen or "—",
            ", ".join(checks), "; ".join(acts))

    # ── V1: неправильно завакантили (Виктор 13.11.2026) — находка тому, кто перевёл в вакантные ──
    for t in full["issues"]:
        if not t.get("vacantBad"):
            continue
        who = " ".join((t.get("vacatedBy") or "").split()[:2])
        why = []
        if t.get("spent"):
            why.append(f"списано {round(t['spent'] / 3600, 1)} ч")
        if (t.get("statusBeforeVacant") or "").strip().lower() in CLOSED | {"done"}:
            why.append(f"была в статусе «{t['statusBeforeVacant']}»")
        elif t.get("statusBeforeVacant") and t["statusBeforeVacant"].strip().lower() not in ("бэклог", "backlog"):
            why.append(f"была в работе («{t['statusBeforeVacant']}»)")
        va = t.get("vacatedAt") or ""
        va = f"{va[8:10]}.{va[5:7]}.{va[2:4]}" if len(va) == 10 else va
        m = SC_PREFIX_RE.match(t.get("vacatedFrom") or "")
        add(who if who in analysts else FALLBACK, t["key"], m.group(1).upper() if m else "—", "V1",
            f"переведена в вакантные {va} ({who or 'автор не найден'}): {', '.join(why) or 'закрывалась'} — "
            f"вернуть «{(t.get('vacatedFrom') or '')[:60]}», эпик, связи и статус по истории изменений")

    # ── Сценарии: отметка о завершении и закрытие стори (синхрон 12.11.2026) ──
    reg_status = load_reg_status(reg_path)
    for code in sorted(set(own) | set(reg_status)):
        ss = [x for x in stories if sc.get(x["key"]) == code and x["key"] not in SERVICE_STORIES and not out_of_mvp(x)]
        ts = {t["key"]: t for x in ss for t in story_tasks.get(x["key"], [])}
        if not ss:
            continue
        open_t = sorted((k for k, t in ts.items() if (t.get("status") or "").strip().lower() not in CLOSED),
                        key=lambda k: int(k.split("-")[1]))
        open_s = sorted((x["key"] for x in ss if (x.get("status") or "").strip().lower() not in CLOSED),
                        key=lambda k: int(k.split("-")[1]))
        o = owner(own.get(code, FALLBACK))
        if DONE_REG.match(reg_status.get(code) or "") and (open_t or open_s):
            o["scenario_checks"].append({"scenario": code, "check": "SC1", "keys": open_t or open_s,
                "action": f"в реестре «{reg_status[code][:40]}», а в Jira незакрыто: задач {len(open_t)}, стори {len(open_s)} — "
                          "поправить статус в реестре или закрыть задачи"})
        if ts and not open_t and open_s:
            o["scenario_checks"].append({"scenario": code, "check": "SC2", "keys": open_s,
                "action": "все задачи закрыты — закрыть стори (Waiting for release), если трек завершён"})
        if open_t and not open_s:
            o["scenario_checks"].append({"scenario": code, "check": "SC3", "keys": open_t,
                "action": f"все стори закрыты, а {len(open_t)} задач открыто — закрыть задачи или вернуть стори в работу"})

    # ── P4: отстающие этапы — по данным дашборда (то же правило, что штриховка) ──
    mp = gv.get("manualPlan") or {}
    sp_end = {s["n"]: s.get("end") for s in (mp.get("sprints") or [])}
    for s in gv.get("sprints") or []:
        sp_end[s["n"]] = s.get("end")
    cur = next((s["n"] for s in sorted(gv.get("sprints") or [], key=lambda s: s["n"])
                if (s.get("start") or "") <= today <= (s.get("end") or "")), None) or \
        ((gv.get("statusPage") or {}).get("currentSprint") or 0)
    n_p4 = 0
    for r in mp.get("rows") or []:
        if r.get("completed"):
            continue
        cells = {int(n): v for n, v in (r.get("cells") or {}).items()}
        state, jira = r.get("state") or {}, r.get("jira") or {}
        seen = set()
        for sid in ("AN", "DS", "BE", "BE1", "BE2", "FE", "QA"):
            ns = sorted(n for n, v in cells.items() if sid in v)
            runs, cur_run = [], []
            for n in ns:
                if cur_run and n != cur_run[-1] + 1:
                    runs.append(cur_run); cur_run = []
                cur_run.append(n)
            if cur_run:
                runs.append(cur_run)
            for run in runs:
                end = sp_end.get(run[-1])
                green = run[-1] <= (cur or 99) and state.get(sid) in ("done", "passed")
                if green or not end or end > today:
                    continue
                stage = STAGE_NAME[sid]
                dkey = (stage, run[0], run[-1])
                if dkey in seen:          # Бек 1 и Бек 2 в плане — одна проверка по всем [BE]
                    continue
                seen.add(dkey)
                j = jira.get(sid) or (jira.get("BE") if sid in ("BE1", "BE2") else None) or {}
                # статусы — из свежей выгрузки Jira (data.json мог собираться раньше); этап, где всё
                # закрыто (у Бека/Фронта — и в тестировании), уже не отстаёт
                lst = [dict(x, s=(by_key.get(x["k"]) or {}).get("status") or x["s"]) for x in (j.get("list") or [])]
                done = CLOSED | ({"ready for testing", "тестирование"} if sid in ("BE", "BE1", "BE2", "FE") else set())
                if lst and all(x["s"].strip().lower() in done for x in lst):
                    continue
                open_t = [x for x in lst if x["s"].strip().lower() not in CLOSED]
                rows = []
                for x in open_t:
                    spn = sprint_label((by_key.get(x["k"]) or {}).get("sprints"))
                    plan = (f"в Спринте {spn[0]}" + (" (текущий)" if spn[1] == "ACTIVE" else " (будущий)")) if spn else None
                    rows.append({"key": x["k"], "status": x["s"], "summary": x["t"], "sprint": plan})
                in_sprint = sum(1 for x in rows if x["sprint"])
                if not lst:
                    kind, action = "нет", f"завести задачи {STAGE_ROLES[sid]} или убрать этап из «Плана ручного»"
                elif in_sprint == len(rows):
                    kind, action = "открыт", "задачи запланированы в спринт — перенести этап в «Плане ручном» на этот спринт"
                else:
                    kind, action = "открыт", "задачи без спринта: закрыть или запланировать в будущий спринт"
                owner(own.get(r["code"].upper(), FALLBACK))["p4"].append({
                    "scenario": r["code"], "name": r.get("name"), "stage": stage,
                    "plan": "Спринт " + ",".join(str(n) for n in run),
                    "planEnd": end, "kind": kind, "jira": rows,
                    "closed": len(lst) - len(open_t), "total": len(lst), "action": action})
                n_p4 += 1

    # ── П1–П21: подсказки к «Плану ручному» (Виктор 30.11 и 02.12.2026) — сетка плана против факта Jira ──
    has_wl = any("wl" in i for i in full["issues"])
    bl_path = os.path.join(os.path.dirname(a.data), "baselines.json")
    baselines = json.load(open(bl_path, encoding="utf-8")).get("baselines", []) if os.path.exists(bl_path) else []
    sc_reg = json.load(open("scenarios.json", encoding="utf-8")) if os.path.exists("scenarios.json") else {}
    ph = plan_hints.run(gv=gv, data=data, iss=iss, by_key=by_key, parent_stories=parent_stories, sc=sc,
                        scen_of_labels=scenario_of, role_of=role_of, own=own, owner=owner, out_of_mvp=out_of_mvp,
                        closed=CLOSED, fallback=FALLBACK, today=today, cur=cur, done_reg=DONE_REG,
                        sprint_label=sprint_label, baselines=baselines,
                        manual_done=set(sc_reg.get("completedScenarios") or []))
    if not has_wl:
        print("ВНИМАНИЕ: в выгрузке Jira нет журнала работ (wl) — П1/П2/П10 по факту не посчитаны; "
              "перевыгрузить fetch_jira_dumps.js")

    # ── A1: аналитика стори в Confluence не по шаблону ──
    an_path = a.analytics or max(glob.glob("cf/cf_analytics_*.json") or [""], key=lambda x: os.path.getmtime(x) if x else 0)
    cf_path = a.cf_all or max(glob.glob("cf/cf_all_*.json") or [""], key=lambda x: os.path.getmtime(x) if x else 0)
    n_a1 = 0
    tmpl_src = {}
    if an_path and cf_path:
        pages_raw = json.load(open(an_path, encoding="utf-8"))
        tpl = json.load(open(cf_path, encoding="utf-8")).get("templates") or {}
        tmpl = {k: template_heads(v["storage"]) for k, v in tpl.items()}
        tmpl_src = {k: {"id": v["id"], "title": v["title"], "version": v["version"]} for k, v in tpl.items()}
        pages = {}
        for u, v in pages_raw.items():
            if v.get("id"):
                pages[page_key(u)] = v
                pages[str(v["id"])] = v
        seen = set()
        for st in stories:
            k = st["key"]
            if k in SERVICE_STORIES or out_of_mvp(st) or (st.get("status") or "").strip().lower() in CLOSED:
                continue
            srcs = [st] + [t for t in story_tasks.get(k, []) if role_of(t["summary"]) == "BA"]
            for x in srcs:
                for u in x.get("cfUrls") or []:
                    pg = pages.get(page_key(u))
                    if not pg or pg.get("space") != "B2BAPP" or SKIP_TITLE_RE.search(pg["title"]):
                        continue
                    if not (ANALYTICS_TITLE_RE.match(pg["title"]) or ANALYTICS_TITLE_RE2.match(pg["title"])):
                        continue
                    # шаблон Use Case — если на странице есть «UC-0» (так он начинается), иначе шаблон аналитики
                    kind = "uc" if any(re.match(r"\s*UC-0", h["text"]) for h in pg.get("headings") or []) else "analytics"
                    if not kind or kind not in tmpl:
                        continue
                    scen = sc.get(k)
                    oid = resp(scen, st.get("assignee"), pg.get("by"))
                    if (oid, pg["id"]) in seen:
                        for it in owner(oid)["analytics"]:
                            if it["id"] == pg["id"] and k not in it["stories"]:
                                it["stories"].append(k)
                        continue
                    seen.add((oid, pg["id"]))
                    missing, renum, empty = check_page(tmpl[kind], pg)
                    if not (missing or renum or empty):
                        continue
                    owner(oid)["analytics"].append({
                        "id": pg["id"], "title": pg["title"], "url": f"https://bwiki.beeline.ru/pages/viewpage.action?pageId={pg['id']}",
                        "version": pg.get("version"), "updated": (pg.get("when") or "")[:10], "by": pg.get("by"),
                        "template": kind, "stories": [k], "scenario": scen or "—",
                        "missing": missing, "renumbered": renum, "empty": empty})
                    n_a1 += 1

    for o in owners.values():
        o["scenarios"].sort(key=lambda c: (re.sub(r"\d+", "", c), int(re.sub(r"\D", "", c) or 0)))
        o["issues"].sort(key=lambda x: (x["check"], int(x["key"].split("-")[1])))
        o["unlabeled_stories"].sort(key=lambda k: int(k.split("-")[1]))

    # ── Для Тимура (поддержка Jira, Виктор 17.11.2026): учётка «Jira ServiceManager» по ночам возвращает Epic Link,
    # если по элементу есть списания (GSD-142836). Список — что вернуть руками, пока скрипт не поправили: последняя
    # смена эпика — системный откат, а эпик не тот, что нужен. Нужный: у задачи — эпик её истории, иначе (история,
    # задача без истории, истории в разных эпиках) — последний эпик, поставленный командой.
    all_by = {i["key"]: i for i in full["issues"]}
    dmy = lambda s: f"{s[8:10]}.{s[5:7]}.{s[2:4]}" if s else ""
    timur = []
    for i in full["issues"]:
        h = i.get("epicHist") or []
        if not h or not h[-1]["sys"]:
            continue
        team_ev = [e for e in h if not e["sys"]]
        team_to = team_ev[-1]["to"] if team_ev else None
        need, why, unsure = None, [], False
        if i["type"] in (T_TASK, T_DEV):
            st_eps = {}
            for l in i.get("links") or []:
                if l["type"] == "Part" and l.get("in") and l.get("inType") == T_STORY and (all_by.get(l["in"]) or {}).get("epic"):
                    st_eps.setdefault(all_by[l["in"]]["epic"], []).append(l["in"])
            if len(st_eps) == 1:
                need = next(iter(st_eps))
                why.append("эпик истории " + ", ".join(st_eps[need]))
            elif st_eps:
                if i.get("epic") in st_eps:   # уже в эпике одной из своих историй — допустимо
                    continue
                unsure = True
                need = team_to if team_to in st_eps else None
                why.append("истории в разных эпиках: " + "; ".join(f"{', '.join(v)} → {e}" for e, v in st_eps.items()))
        if need is None and team_to and (all_by.get(team_to) or {}).get("type") == T_EPIC:
            need = team_to
            why.append(f"последний эпик от команды ({team_ev[-1]['by']}, {dmy(team_ev[-1]['at'])})")
        if need is None:
            unsure = True
        if need == i.get("epic"):
            continue
        sys_ev = [e for e in h if e["sys"]]
        timur.append({"key": i["key"], "kind": {T_STORY: "история", T_EPIC: "эпик"}.get(i["type"], "задача"),
                      "status": i["status"], "summary": i.get("summary"), "now": i.get("epic"), "need": need,
                      "why": "; ".join(why) or "нужный эпик не определить — уточнить у РП", "unsure": unsure,
                      "reverts": len(sys_ev), "lastRevert": sys_ev[-1]["at"][:10], "spentH": round((i.get("spent") or 0) / 3600, 1)})
    timur.sort(key=lambda x: int(x["key"].split("-")[1]))

    out = {
        "generated_at": today,
        "jira_collected_at": (full.get("collectedAt") or "")[:10],
        "current_sprint": cur,
        "scope": {"stories": len(stories) - excluded["stories"], "tasks": len(tasks) - excluded["tasks"], "epics": len(epics),
                  "excluded_stories": excluded["stories"], "excluded_tasks": excluded["tasks"]},
        "sprint_calendar": {str(n): e for n, e in sorted(sp_end.items())},
        "registry": os.path.basename(reg_path),
        "manual_plan": (mp.get("source") or {}),
        "glossary": [{"code": c, "text": t, "impact": IMPACT.get(c, "")} for c, t in GLOSSARY],
        # РП («на разбор») — последним; остальные — по числу сценариев
        "owners": sorted(owners.values(), key=lambda o: (o["fallback"], -len(o["scenarios"]), o["name"])),
        "deadline_note": "правки в Jira и Confluence — до конца пятницы (МСК): срез дашборда снимается вечером пятницы",
        "max_task_h": MAX_TASK_H,
        "p4_total": n_p4,
        "plan_checks": [{"code": c, "title": t, "what": w, "why": y, "fix": f, "sev": plan_hints.SEV[c]}
                        for c, t, w, y, f in plan_hints.PLAN_CHECKS],
        "plan_levels": [{"sev": k, "name": n, "text": t} for k, n, t in plan_hints.PLAN_LEVELS],
        "plan_load": ph["load"],
        "plan_total": ph["total"],
        "plan_has_worklogs": has_wl,
        "timur": {"ticket": "GSD-142836", "items": timur},
        "templates": tmpl_src,
        "a1_total": n_a1,
        "finance_from": fin_from,
        "finance_total": n_fin,
    }
    # «Здоровье проекта» для РП (Виктор 02.12.2026) — метрики, за которые аналитики не отвечают, + история доли
    # подтверждённых фактом клеток плана (health_history.json рядом с audit.json, точка на дату)
    hl = plan_hints.health(ctx=ph["ctx"], gv=gv, data=data, full_issues=full["issues"], today=today, cur=cur,
                           closed=CLOSED, role_of=role_of, sprint_label=sprint_label, owners=out["owners"])
    hl["generated_at"] = today
    hl["jira_collected_at"] = out["jira_collected_at"]
    out["health"] = hl
    hp = os.path.join(os.path.dirname(a.out), "health_history.json")
    hist = json.load(open(hp, encoding="utf-8")) if os.path.exists(hp) else {"points": []}
    pt = {"date": today, "sprint": cur, **{k: v.get("pct") for k, v in hl["confirm"].items()},
          "plan": ph["total"], "crit": sum(1 for o in out["owners"] for x in o["plan"] if x["sev"] == "crit")}
    hist["points"] = [x for x in hist["points"] if x["date"] != today] + [pt]
    json.dump(hist, open(hp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"OK {a.out}: стори {len(stories)}, задач {len(tasks)}, эпиков {len(epics)}; "
          + "; ".join(f"{o['short']}: {len(o['issues'])} правок, P4 {len(o['p4'])}" for o in out["owners"])
          + f"; без метки {sum(len(o['unlabeled_stories']) for o in owners.values())}; P4 всего {n_p4}; "
          + f"план П1–П21 {ph['total']}; "
          + f"Тимуру {len(timur)}; A1 (аналитика не по шаблону) {n_a1}; итоговые акты F1–F4 {n_fin} (закрытые с {fin_from}); "
          + f"вне MVP пропущено стори {excluded['stories']}, задач {excluded['tasks']} (реестр {out['registry']})")


if __name__ == "__main__":
    main()
