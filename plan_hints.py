"""Подсказки к «Плану ручному» (Confluence 2666206915) — проверки П1–П21 для страницы аудита
и метрики «Здоровья проекта» для РП.

Виктор 30.11.2026: аналитикам трудно вести «План ручной», план расходится с тем, что реально
происходит в Jira. Проверки сравнивают сетку плана (сценарий × спринт → роли) с фактом:
  • журнал работ Jira (кто и когда списал часы — поле wl из fetch_jira_dumps.js);
  • спринты и статусы задач Jira; прогноз ганта (data.json → ganttV2.items); отпуска;
  • еженедельные слепки плана (baselines.json → manualPlan) — история правок.
Проверяется и прошлое (план должен совпадать с тем, что было), и будущее (план должен быть выполнимым).
Работа в спринте — любое списание (даже 1 час, Виктор 30.11.2026). Задачи и работа архитектора [ARC]
относятся к аналитике (Виктор 02.12.2026). В одной клетке могут стоять Бэк, Фронт и QA одновременно —
это нормально, если всё влезает в спринт (Виктор 02.12.2026).

Уровни (Виктор 02.12.2026: «ранжируем правки по мере критичности; неправильные данные в плане —
критические правки»): crit — план показывает неверную картину; high — план нереалистичен или неполон;
low — желательно поправить.
"""
import re
from datetime import date, timedelta

STAGE_NAME = {"AN": "Аналитика", "DS": "Дизайн", "BE": "Бэк", "BE1": "Бэк 1", "BE2": "Бэк 2", "FE": "Фронт", "QA": "QA"}
TESTING = {"ready for testing", "тестирование", "review ready"}
IN_WORK = {"разработка", "в работе", "анализ"}
NOT_STARTED = {"бэклог", "backlog", "ready for dev", "запланирована", "удержание"}
ACT_ROLES = {"BA": "AN", "ARC": "AN", "DS": "DS", "BE": "BE", "FE": "FE", "QA": "QA"}
COMPAT = {"BA": {"BA", "ARC", "ORG"}, "ARC": {"ARC", "BA", "ORG"}, "DS": {"DS"}, "BE": {"BE"}, "FE": {"FE"}, "QA": {"QA"}}
SC_CODE_RE = re.compile(r"\b((?:MD|OB|RB|PL|PK|NAI|B2C|YD|IB|SH)\d*)\b")
SEV = {"П1": "crit", "П2": "crit", "П3": "crit", "П4": "crit", "П5": "crit", "П6": "crit", "П7": "crit", "П8": "crit",
       "П9": "high", "П10": "high", "П11": "low", "П12": "high", "П13": "high", "П14": "high", "П15": "high",
       "П16": "high", "П17": "high", "П18": "high", "П19": "high", "П20": "high", "П21": "high"}
SEV_NAME = {"crit": "Критично", "high": "Важно", "low": "Желательно"}
# проверки, которые Виктор хочет видеть и у себя (страница «Здоровье проекта»)
FOR_PM = {"П6", "П7", "П19", "П20"}

PLAN_LEVELS = [
    ("crit", "Критично", "План показывает неверную картину: расходится с тем, что уже было или есть в Jira. Руководство по "
             "такому плану видит не то, что происходит. Исправить в первую очередь."),
    ("high", "Важно", "План нереалистичен или неполон: перегруз, порядок этапов, этап без задач, прогноз позже плана. "
             "Сейчас картина верная, но план не сбудется."),
    ("low", "Желательно", "Мелкое расхождение, которое стоит поправить при следующем обновлении плана."),
]

# Описания для команды: что проверяем, почему это важно, как исправить (Виктор 30.11.2026: «распиши подробно»)
PLAN_CHECKS = [
    ("П1", "Работа есть — роли в клетке нет",
     "В спринте по сценарию есть работа роли, которой в клетке этого спринта нет. Работа — любое из трёх: списание времени "
     "(даже 1 час; спринт — по дате списания, роль — по тому, кто списал: тестировщик на [BE]-задаче = QA, архитектор = "
     "аналитика); задача роли лежит в спринте Jira (текущем или будущем); задача [BE]/[FE] сейчас в «Ready for testing» / "
     "«Тестировании» — значит, в текущем спринте работает QA.",
     "План — это картина того, где реально идёт работа. Если факта нет в плане, руководство видит, что этап «не начинался» или "
     "«не запланирован», а сравнение плана с фактом и прогноз срока врут.",
     "Добавить роль в клетку указанного спринта. Если задача положена в спринт Jira ошибочно — перенести задачу. Если списание "
     "ошибочное — перенести его на правильную задачу."),
    ("П2", "Роль в клетке — работы не было",
     "В закрытом спринте у сценария в плане стоит роль, но по задачам сценария этой ролью не списано ни часа.",
     "Пустые клетки в прошлом создают впечатление, что этап шёл по плану, хотя он сдвинулся. Главная причина, почему план "
     "«расходится с реальностью».",
     "Убрать роль из клетки и поставить туда, где работа реально была (см. П1). Если работа была, но время не списали, — "
     "попросить исполнителя списать часы."),
    ("П3", "Закрыто в Jira — в плане ещё есть будущее",
     "Все задачи роли по сценарию закрыты (для QA — все [BE]/[FE]), а роль стоит в текущем спринте без работы или в будущих. "
     "Уровень сценария: сценарий завершён (все задачи закрыты, в реестре «Готово» или РП отметил его выполненным), а в плане у "
     "него остались текущие или будущие клетки.",
     "Лишние клетки в будущем занимают ёмкость людей на бумаге: кажется, что человек загружен, хотя работа сделана.",
     "Убрать роль (или все будущие клетки сценария). Если работа ещё будет — завести под неё задачу."),
    ("П4", "Сценария нет в плане",
     "По сценарию из реестра MVP идёт работа (списания в текущем или прошлом спринте) или есть незакрытые задачи, а строки в "
     "«Плане ручном» нет или она пустая.",
     "Такой сценарий выпадает из всех картинок для руководства и из расчёта загрузки.",
     "Добавить сценарий в «План ручной» с этапами."),
    ("П5", "План закончился — работа осталась",
     "У сценария есть незакрытые задачи, а в плане после текущего спринта у него ничего не стоит.",
     "Работа, которой нет в плане, «невидима»: под неё не держат ёмкость, и она съедает время других сценариев.",
     "Добавить этапы в будущие спринты под оставшиеся задачи или закрыть неактуальные задачи в Jira."),
    ("П6", "Реестр расходится с фактом",
     "Статус сценария в реестре MVP не совпадает с Jira: «Готово», а задачи открыты или по сценарию списывают время в "
     "последние два спринта; или «В работе», а все задачи закрыты и в плане ничего впереди нет; или РП отметил сценарий "
     "выполненным, а в реестре он ещё «В работе».",
     "Реестр — первое, что смотрит руководство как статус сценариев; на нём держатся остальные проверки «сценарий завершён».",
     "Обновить статус в реестре или закрыть/переоткрыть задачи в Jira."),
    ("П7", "Правка прошлого расходится с фактом",
     "Сравниваем еженедельные слепки плана: в уже закрытом спринте клетку поменяли так, что план разошёлся с фактом, — убрали "
     "роль, которая там работала (есть списания), или добавили роль, которой там не было (списаний нет). Правки прошлого, "
     "которые приближают план к факту (по П1 и П2), — нормальны и сюда не попадают.",
     "Подгонка прошлого под желаемое — самое опасное искажение: руководство перестаёт видеть, где этапы реально сдвигались.",
     "Вернуть клетку к факту. Отклонения от плана отражать в текущем и будущих спринтах."),
    ("П8", "Не тот бэкендер",
     "В плане Бэк 1 (Попов) и Бэк 2 (Григоркин) различаются. Работу по сценарию в спринте делает (или задачи назначены на) "
     "один бэкендер, а в клетке стоит другой.",
     "От этого зависит загрузка каждого бэкендера и сроки: перепутанный бэк = неверный перегруз и прогноз.",
     "Поменять в клетке Бэк 1 ↔ Бэк 2 или переназначить задачу в Jira."),
    ("П9", "Конвейер сценария нарушен",
     "Порядок: Аналитика → Дизайн и Бэк (параллельно) → Фронт → QA; обязательны Аналитика и QA после разработки. Один и тот же "
     "спринт для этапов допустим — Бэк, Фронт и QA могут стоять в одной клетке, если влезают в спринт. Нарушение — когда "
     "следующий этап начинается раньше предыдущего (Аналитика позже разработки, Фронт раньше Дизайна или Бэка, QA раньше "
     "разработки), нет Аналитики или нет QA в последнем спринте разработки или позже. Все нарушения сценария — одной подсказкой.",
     "Фронт без макетов и API, разработка без аналитики, сценарий без тестирования — либо ошибка в плане, либо риск "
     "переделок и сдвига срока.",
     "Сдвинуть этапы в правильном порядке, добавить недостающие. Если так задумано — сказать РП."),
    ("П10", "Этап без задач",
     "Этап стоит в текущем или будущем спринте, а незакрытых задач этой роли по сценарию в Jira нет вообще.",
     "Этап без задач — пустое обещание: его не видно в спринте, по нему нельзя списать время и посчитать срок.",
     "Завести задачи роли (оценка, Part-связь на стори) или убрать этап из плана."),
    ("П11", "Задачи этапа не в текущем спринте",
     "Этап стоит в текущем спринте, задачи роли есть, но ни одна не положена в текущий спринт Jira и работы по ним ещё не было.",
     "Команда работает по спринту Jira: задача вне спринта, скорее всего, в этом спринте сделана не будет.",
     "Положить задачи в текущий спринт Jira или сдвинуть этап в плане."),
    ("П12", "Перегруз человека в спринте",
     "Остаток часов незакрытых задач этапа делится поровну на будущие спринты, где этап стоит в плане. По человеку "
     "складываются все сценарии и сравниваются с ёмкостью: рабочие дни × 8 ч минус праздники и отпуска. QA — 30% оценки "
     "[BE]/[FE], разработчик — 70%. Флаг — если план больше ёмкости.",
     "Если на человека в спринте запланировано 140 ч при ёмкости 80, часть сценариев гарантированно не успеет.",
     "Растянуть этап на другие спринты, поменять очерёдность сценариев или перераспределить задачи."),
    ("П13", "Прогноз ганта расходится с планом",
     "Гант раскладывает задачи по реальной ёмкости людей. «Позже» (Важно): последняя незакрытая задача этапа по расчёту "
     "попадает в спринт позже, чем этап кончается в плане. «Раньше» (Желательно): по расчёту этап закончится на 2+ спринта "
     "раньше плана.",
     "«Позже» — ранний сигнал, что этап не успеет. «Раньше» — план держит лишний запас и прячет свободную ёмкость.",
     "Сдвинуть этап в плане к прогнозу или снять нагрузку с исполнителя (П12)."),
    ("П14", "Этап у человека в отпуске",
     "Этап стоит в текущем или будущем спринте, а человек этой роли (Дизайн, Фронт, Бэк 1/2, QA, аналитик сценария) "
     "в отпуске 80% рабочих дней спринта или больше.",
     "Работа в такой клетке физически не будет сделана — план сдвинется.",
     "Перенести этап или договориться о замене."),
    ("П15", "Хронический перенос",
     "По еженедельным слепкам: окончание этапа уезжает вправо две недели подряд и больше (например, Фронт: спринт 5 → 6 → 7).",
     "Один перенос — норма, систематический — сигнал, что оценки или зависимости неверны и дальше будет так же.",
     "Разобрать причину: пересмотреть оценку и декомпозицию, снять блокер, честно поставить реальный срок."),
    ("П16", "Сдвиг не дотянут до следующих этапов",
     "Между слепками этап сдвинули позже, а зависящий от него этап остался на месте и теперь начинается раньше, чем "
     "заканчивается сдвинутый (например, Бэк уехал на спринт 8, а Фронт так и стоит с 6-го).",
     "Самая частая ошибка ручного редактирования: план становится внутренне противоречивым и нереально сжатым.",
     "Сдвинуть зависящие этапы вслед за сдвинутым."),
    ("П17", "Два бэкендера в клетке — задачи у одного",
     "В клетке ближайших спринтов стоят и Бэк 1, и Бэк 2, а все незакрытые задачи [BE] сценария назначены на одного.",
     "План бронирует двоих: руководство видит обоих занятыми, а второй на самом деле свободен (или первый перегружен).",
     "Оставить в клетке одного бэкендера или распределить задачи."),
    ("П18", "Задача без исполнителя в ближайшем спринте",
     "Незакрытая задача сценария лежит в текущем или следующем спринте Jira, а исполнителя у неё нет.",
     "Без исполнителя гант раскладывает задачу по умолчанию, загрузка и прогноз неверны, а в спринте её никто не возьмёт.",
     "Назначить исполнителя или убрать задачу из спринта."),
    ("П19", "Работу роли делает человек другой роли",
     "Задача [R] назначена человеку другой роли (например, [FE] — бэкендеру) или в текущем/прошлом спринте человек другой роли "
     "списывает на задачи [R]. Тестировщик на [BE]/[FE] и архитектор на аналитике — норма.",
     "Клетка FE в плане означает ёмкость фронтендера; если работу делает другой человек, загрузка и прогноз считаются не для того.",
     "Переназначить задачу, поправить префикс роли или клетку плана."),
    ("П20", "Аналитику ведёт не владелец сценария",
     "В реестре владелец сценария один, а задачи [BA]/[ARC] и списания по аналитике сценария в последние два спринта — "
     "у другого аналитика, у владельца их нет.",
     "Подсказки и вопросы руководства уходят не тому человеку, ответственность размыта.",
     "Поменять владельца в реестре или вернуть аналитику владельцу."),
    ("П21", "Задача зависла в закрытом спринте",
     "Задача взята в работу (не «Бэклог»), не закрыта, а её последний спринт Jira уже закрыт и в текущий/будущий её не перенесли.",
     "Работа идёт вне спринта: её не видно в спринте, сравнение плана со спринтами Jira даёт ложные расхождения.",
     "Перенести задачу в текущий спринт или вернуть в бэклог."),
]


def run(*, gv, data, iss, by_key, parent_stories, sc, scen_of_labels, role_of, own, owner, out_of_mvp, closed,
        fallback, today, cur, done_reg, sprint_label, baselines=None, manual_done=()):
    today_d = date.fromisoformat(today)
    mp = gv.get("manualPlan") or {}
    rows = [r for r in mp.get("rows") or []]
    sprints = sorted(gv.get("sprints") or [], key=lambda s: s["n"])
    sp_by = {s["n"]: s for s in sprints}
    holidays = set((data.get("workCalendar") or {}).get("holidays") or [])
    be_res = {"BE1": "Попов", "BE2": "Григоркин"}
    be_res.update(mp.get("beResources") or {})
    res = gv.get("resources") or []
    team_role = {r["username"]: r["role"] for r in res if r.get("username")}
    team_fte = {r["username"]: r.get("fte") or 1 for r in res if r.get("username")}
    stage_person = {}
    for r in res:
        u = r.get("username") or ""
        for role in ("DS", "FE", "QA"):
            if r["role"] == role:
                stage_person.setdefault(role, u)
        for sid, sur in be_res.items():
            if u.split()[0] == sur:
                stage_person[sid] = u
    vac = {}
    for p in (data.get("vacations") or {}).get("people") or []:
        days = set()
        for a, b in p.get("periods") or []:
            d = date.fromisoformat(a)
            while d <= date.fromisoformat(b):
                days.add(d.isoformat()); d += timedelta(days=1)
        vac[" ".join(p["name"].split()[:2])] = days

    def be_of(name):
        sur = (name or "").split()[0] if name else ""
        return next((sid for sid, s in be_res.items() if s == sur), None)

    def sprint_of(d):
        n = 0
        for s in sprints:
            if s["start"] <= d:
                n = s["n"]
        return n

    def workdays(n, frm=None):
        s = sp_by.get(n)
        if not s:
            return []
        d, e, out = date.fromisoformat(max(s["start"], frm or s["start"])), date.fromisoformat(s["end"]), []
        while d < e:
            if d.weekday() < 5 and d.isoformat() not in holidays:
                out.append(d.isoformat())
            d += timedelta(days=1)
        return out

    def capacity(person, n, frm=None):
        days = workdays(n, frm)
        free = [d for d in days if d not in vac.get(person, set())]
        return round(len(free) * 8 * team_fte.get(person, 1)), len(days), len(days) - len(free)

    def covered(cell, stage):
        if stage == "BE":
            return bool(cell & {"BE", "BE1", "BE2"})
        if stage in ("BE1", "BE2"):
            return stage in cell or "BE" in cell
        return stage in cell

    def stage_of_work(author, trole):
        r = team_role.get(author)
        if r == "QA": return "QA"
        if r == "BE": return be_of(author) or "BE"
        if r in ("BA", "ARC"): return "AN"          # архитектор — аналитика (Виктор 02.12.2026)
        if r in ("DS", "FE"): return r
        if r in ("ORG", "DVO"): return None
        return ACT_ROLES.get(trole)

    def task_stage(t):
        r = role_of(t["summary"])
        if r in ("BE", "FE") and (t.get("status") or "").strip().lower() in TESTING:
            return "QA"
        if r == "BE":
            return be_of(t.get("assignee")) or "BE"
        return ACT_ROLES.get(r)

    def sp_num(s):
        m = re.search(r"Спринт\s*(\d+)", s.get("name") or "")
        return int(m.group(1)) if m else None

    is_closed = lambda t: (t.get("status") or "").strip().lower() in closed
    st_low = lambda t: (t.get("status") or "").strip().lower()

    # ── задачи и факт по сценариям ──
    scen_tasks, fact = {}, {}
    for t in iss:
        if t["type"] == "10500":
            continue
        if t["type"] == "10600":
            scens = {sc.get(t["key"])} - {None}
            trole = "BA"
        else:
            scens = ({sc.get(p) for p in parent_stories(t)} | {scen_of_labels(t)}) - {None}
            trole = role_of(t["summary"])
            st = by_key.get(parent_stories(t)[0]) if parent_stories(t) else None
            if out_of_mvp(t, st):
                continue
            for s in scens:
                scen_tasks.setdefault(s, []).append(t)
        for w in t.get("wl") or []:
            d, who, h = w
            stg = stage_of_work(who, trole)
            if not stg or not d:
                continue
            n = sprint_of(d)
            for s in scens:
                f = fact.setdefault((s, stg, n), {"h": 0, "ev": {}})
                f["h"] += h
                e = f["ev"].setdefault(t["key"], {"key": t["key"], "summary": t["summary"], "status": t["status"], "h": 0, "who": set()})
                e["h"] += h; e["who"].add(who)

    def fact_has(code, stage, n):
        if stage == "BE":
            return any((code, x, n) in fact for x in ("BE", "BE1", "BE2"))
        if stage in ("BE1", "BE2"):
            return (code, stage, n) in fact or (code, "BE", n) in fact
        return (code, stage, n) in fact

    def fact_h(code, stage, n):
        ks = [(code, x, n) for x in ("BE", "BE1", "BE2")] if stage in ("BE", "BE1", "BE2") else [(code, stage, n)]
        return round(sum((fact.get(k) or {}).get("h", 0) for k in ks), 1)

    def ev_of(code, stage, ns):
        out = []
        for n in ns:
            keys = [(code, stage, n)] if stage != "BE" else [(code, x, n) for x in ("BE", "BE1", "BE2")]
            for k in keys:
                for e in (fact.get(k) or {}).get("ev", {}).values():
                    out.append({"key": e["key"], "summary": e["summary"], "status": e["status"], "sprint": n,
                                "h": round(e["h"], 1), "who": ", ".join(sorted(e["who"])), "kind": "списано"})
        return out

    def stage_tasks(code, stage):
        ts = scen_tasks.get(code, [])
        if stage == "QA":
            return [t for t in ts if role_of(t["summary"]) in ("BE", "FE", "QA")]
        if stage == "AN":
            return [t for t in ts if role_of(t["summary"]) in ("BA", "ARC")]
        if stage in ("BE", "BE1", "BE2"):
            return [t for t in ts if role_of(t["summary"]) == "BE"]
        return [t for t in ts if role_of(t["summary"]) == stage]

    def stage_closed(code, stage):
        ts = stage_tasks(code, stage)
        return bool(ts) and all(is_closed(t) for t in ts)

    tinfo = lambda t, **kw: dict({"key": t["key"], "summary": t["summary"], "status": t["status"]}, **kw)
    total = 0
    rowmap = {r["code"].upper(): r for r in rows}

    def add(code, check, stage, sprints_, action, evidence=None, oname=None, sev=None, name=None):
        nonlocal total
        r = rowmap.get(code) or {}
        owner(oname or own.get(code, fallback))["plan"].append({
            "check": check, "sev": sev or SEV[check], "scenario": code, "name": name if name is not None else (r.get("name") or ""),
            "stage": STAGE_NAME.get(stage, stage or ""), "sprints": sorted(set(sprints_ or [])), "action": action,
            "evidence": evidence or []})
        total += 1

    # ── слепки плана: по одному на неделю, последний в неделе (для П7, П15, П16) ──
    snaps = []
    for b in (baselines or []):
        if "manualPlan" not in b:
            continue
        d = (b.get("ts") or b.get("id", "")[3:])[:10]
        snaps.append((d, {c: {int(n): set(v) for n, v in (x.get("cells") or {}).items()} for c, x in b["manualPlan"].items()}))
    snaps.sort(key=lambda x: x[0])
    cur_cells = {c: {int(n): set(v) for n, v in (r.get("cells") or {}).items()} for c, r in rowmap.items()}
    if not snaps or snaps[-1][1] != cur_cells:
        snaps.append((today, cur_cells))
    weekly = {}
    for d, cells in snaps:
        weekly[date.fromisoformat(d).isocalendar()[:2]] = (d, cells)
    weekly = [weekly[k] for k in sorted(weekly)]

    def grp_last(cells, sid):
        ns = [n for n, v in cells.items() if covered(v, sid)]
        return max(ns) if ns else None

    def grp_first(cells, sid):
        ns = [n for n, v in cells.items() if covered(v, sid)]
        return min(ns) if ns else None

    plan_load = {}

    for code, r in rowmap.items():
        cells = cur_cells.get(code) or {}
        if not cells:
            continue
        cell = lambda n: cells.get(n, set())
        ts = scen_tasks.get(code, [])
        open_ts = [t for t in ts if not is_closed(t) and role_of(t["summary"]) in ACT_ROLES]
        all_done = bool(ts) and not open_ts
        reg_st = r.get("registryStatus") or ""
        reg_done = bool(done_reg.match(reg_st))
        man_done = code in manual_done
        done_scen = all_done or reg_done or bool(r.get("completed")) or man_done
        cur_fact = any(k[0] == code and k[2] == cur for k in fact)
        future_cells = sorted(n for n in cells if n > cur or (n == cur and not cur_fact))

        # П3 (сценарий) — завершён, а в плане есть текущие/будущие клетки
        if done_scen and future_cells:
            why = ("все задачи в Jira закрыты" if all_done else "РП отметил сценарий выполненным" if man_done
                   else "все стори закрыты" if r.get("completed") else "в реестре — " + reg_st)
            add(code, "П3", None, future_cells, f"сценарий завершён ({why}), а в плане стоят спринты "
                f"{', '.join(map(str, future_cells))} — убрать будущие клетки или завести задачи на оставшуюся работу")

        # П6 — реестр против факта
        recent_wl = sorted({k[2] for k in fact if k[0] == code and k[2] >= cur - 1})
        if reg_done and (open_ts or recent_wl):
            add(code, "П6", None, recent_wl, f"в реестре «{reg_st[:40]}», а " + ", ".join(x for x in [
                f"открытых задач: {len(open_ts)}" if open_ts else "", f"списывают время в спринтах {', '.join(map(str, recent_wl))}" if recent_wl else ""] if x)
                + " — вернуть статус «В работе» или закрыть задачи", [tinfo(t) for t in open_ts[:8]])
        elif not reg_done and man_done:
            add(code, "П6", None, [], f"РП отметил сценарий выполненным, а в реестре статус «{reg_st[:60] or '—'}» — обновить статус в реестре")
        elif not reg_done and reg_st and all_done and not future_cells:
            add(code, "П6", None, [], f"все задачи закрыты и в плане ничего впереди, а в реестре «{reg_st[:40]}» — перевести в «Готово» или запланировать работу")

        # П1 / П8: работа есть — роли нет (списания до текущего спринта, задачи в спринтах Jira, тестирование сейчас)
        work = {}   # (stage, n) -> evidence
        for (s, stg, n), f in fact.items():
            if s == code and n <= cur:
                work.setdefault((stg, n), []).extend(
                    {"key": e["key"], "summary": e["summary"], "status": e["status"], "sprint": n, "h": round(e["h"], 1),
                     "who": ", ".join(sorted(e["who"])), "kind": "списано"} for e in f["ev"].values())
        for t in open_ts:
            stg = task_stage(t)
            if not stg:
                continue
            spn = sprint_label(t.get("sprints"))
            if st_low(t) in TESTING:
                work.setdefault(("QA", cur), []).append(tinfo(t, sprint=cur, who=t.get("assignee") or "", kind="в тестировании"))
            elif spn and spn[0] is not None and spn[0] >= cur:
                work.setdefault((stg, spn[0]), []).append(tinfo(t, sprint=spn[0], who=t.get("assignee") or "",
                                                                  kind=f"в Спринте {spn[0]} Jira"))
        miss = {}
        for (stg, n), ev in work.items():
            if covered(cell(n), stg):
                continue
            other = {"BE1": "BE2", "BE2": "BE1"}.get(stg)
            if other and other in cell(n):
                add(code, "П8", stg, [n], f"Спринт {n}: в клетке «{STAGE_NAME[other]}», а работает {STAGE_NAME[stg]} "
                    f"({stage_person.get(stg, '')}) — поменять в клетке {STAGE_NAME[other]} → {STAGE_NAME[stg]} или переназначить задачи", ev)
            else:
                miss.setdefault(stg, {})[n] = ev
        for stg, by_n in miss.items():
            ns = sorted(by_n)
            ev = [e for n in ns for e in by_n[n]]
            kinds = sorted({e.get("kind", "") for e in ev})
            hrs = round(sum(e.get("h") or 0 for e in ev if e.get("kind") == "списано"), 1)
            add(code, "П1", stg, ns, f"добавить «{STAGE_NAME[stg]}» в спринт{'ы' if len(ns) > 1 else ''} {', '.join(map(str, ns))} — "
                + "; ".join(x for x in [f"списано {hrs} ч" if hrs else "", "задачи в спринте Jira" if any(k.startswith("в Спринте") for k in kinds) else "",
                                         "задачи в тестировании" if "в тестировании" in kinds else ""] if x), ev)

        # П2: роль в клетке закрытого спринта — работы не было
        empty = {}
        for n, v in cells.items():
            if n >= cur:
                continue
            for sid in v:
                if not fact_has(code, sid, n):
                    empty.setdefault(sid, []).append(n)
        for sid, ns in empty.items():
            ns = sorted(ns)
            elsewhere = sorted({k[2] for k in fact if k[0] == code and (k[1] == sid or (sid.startswith("BE") and k[1] == "BE")
                                                                     or (sid == "BE" and k[1].startswith("BE")))})
            add(code, "П2", sid, ns, f"в спринт{'ах' if len(ns) > 1 else 'е'} {', '.join(map(str, ns))} «{STAGE_NAME[sid]}» стоит, а списаний нет — "
                f"убрать из клетки" + (f" (работа по факту была в спринтах {', '.join(map(str, elsewhere))})" if elsewhere else "")
                + "; если работа была, но часы не списаны — попросить исполнителя списать")

        # П7: правка прошлого расходится с фактом (между соседними недельными слепками, за 4 недели)
        for (d0, c0), (d1, c1) in zip(weekly, weekly[1:]):
            if (today_d - date.fromisoformat(d1)).days > 28:
                continue
            closed_n = sprint_of(d0)
            a, b = c0.get(code) or {}, c1.get(code) or {}
            for n in sorted(set(a) | set(b)):
                if n >= closed_n:
                    continue
                for sid in sorted(a.get(n, set()) - b.get(n, set())):
                    if fact_has(code, sid, n):
                        add(code, "П7", sid, [n], f"между слепками {d0[8:10]}.{d0[5:7]} и {d1[8:10]}.{d1[5:7]} из закрытого спринта {n} убрали "
                            f"«{STAGE_NAME[sid]}», а работа там была (списано {fact_h(code, sid, n)} ч) — вернуть клетку", ev_of(code, "BE" if sid.startswith("BE") else sid, [n]))
                for sid in sorted(b.get(n, set()) - a.get(n, set())):
                    if not fact_has(code, sid, n):
                        add(code, "П7", sid, [n], f"между слепками {d0[8:10]}.{d0[5:7]} и {d1[8:10]}.{d1[5:7]} в закрытый спринт {n} добавили "
                            f"«{STAGE_NAME[sid]}», а работы там не было (списаний нет) — убрать")

        if done_scen:
            continue

        # П3 (этап): закрыт в Jira, а в плане ещё идёт
        for sid in sorted({s for n in future_cells for s in cell(n)}):
            if stage_closed(code, sid):
                ns = [n for n in future_cells if sid in cell(n)]
                add(code, "П3", sid, ns, f"все задачи «{STAGE_NAME[sid]}» закрыты в Jira, а в плане этап стоит в спринт{'ах' if len(ns) > 1 else 'е'} "
                    f"{', '.join(map(str, ns))} — убрать", [tinfo(t) for t in stage_tasks(code, sid)][:8])

        # П5: план закончился, а работа осталась
        if open_ts and max(cells) < cur:
            add(code, "П5", None, [max(cells)], f"последний спринт в плане — {max(cells)}, а в Jira открытых задач: {len(open_ts)} — "
                "добавить этапы в будущие спринты или закрыть неактуальные задачи", [tinfo(t) for t in open_ts[:10]])

        # П9: конвейер — порядок и обязательные этапы (одна подсказка на сценарий; один спринт — допустимо)
        first, last = {}, {}
        for n, v in cells.items():
            for s in v:
                g = "BE" if s in ("BE1", "BE2") else s
                first[g] = min(first.get(g, 99), n); last[g] = max(last.get(g, -1), n)
        viol, vs = [], []
        dev = [first[g] for g in ("DS", "BE", "FE") if g in first]
        if "AN" in first and dev and first["AN"] > min(dev):
            viol.append(f"Аналитика начинается в спринте {first['AN']}, а Дизайн/Бэк/Фронт — уже в {min(dev)}"); vs.append(first["AN"])
        for g in ("DS", "BE"):
            if "FE" in first and g in first and first["FE"] < first[g]:
                viol.append(f"Фронт начинается в спринте {first['FE']}, а {STAGE_NAME[g]} — только в {first[g]}"); vs.append(first["FE"])
        devf = [first[g] for g in ("BE", "FE") if g in first]
        if "QA" in first and devf and first["QA"] < min(devf):
            viol.append(f"QA стоит в спринте {first['QA']}, раньше разработки (спринт {min(devf)})"); vs.append(first["QA"])
        devl = [last[g] for g in ("BE", "FE") if g in last]
        if devl and "AN" not in first and not stage_closed(code, "AN"):
            viol.append("в плане есть разработка, но нет Аналитики")
        if devl and last.get("QA", -1) < max(devl):
            viol.append(f"разработка идёт до спринта {max(devl)}, а QA в этом спринте или позже нет"
                        + (f" (последний QA — спринт {last['QA']})" if "QA" in last else "")); vs.append(max(devl))
        if viol:
            add(code, "П9", None, vs, "; ".join(viol) + " — сдвинуть этапы по порядку и добавить недостающие")

        # П10 / П11: этап без задач / задачи не в текущем спринте
        for n in sorted(x for x in cells if x >= cur):
            for sid in sorted(cell(n)):
                if stage_closed(code, sid):
                    continue
                st_open = [t for t in stage_tasks(code, sid) if not is_closed(t)]
                if not st_open:
                    add(code, "П10", sid, [n], f"в спринте {n} стоит «{STAGE_NAME[sid]}», а незакрытых задач этой роли по сценарию нет — "
                        "завести задачи (оценка, Part-связь на стори) или убрать этап")
                elif n == cur:
                    in_sp = [t for t in st_open if (sprint_label(t.get("sprints")) or (None, None))[1] == "ACTIVE"]
                    if not in_sp and not fact_has(code, sid, n) and not (sid == "QA" and any(st_low(t) in TESTING for t in st_open)):
                        add(code, "П11", sid, [n], f"текущий спринт {n}: «{STAGE_NAME[sid]}» в плане есть, но ни одна задача не в спринте Jira — "
                            "положить задачи в текущий спринт или сдвинуть этап", [tinfo(t) for t in st_open[:8]])

        # П17: два бэкендера в клетке ближайших спринтов, а задачи у одного
        for n in range(cur, cur + 3):
            if {"BE1", "BE2"} <= cell(n):
                bs = {be_of(t.get("assignee")) for t in open_ts if role_of(t["summary"]) == "BE" and st_low(t) not in TESTING} - {None}
                if len(bs) == 1:
                    one = next(iter(bs)); two = "BE2" if one == "BE1" else "BE1"
                    add(code, "П17", None, [n], f"в спринте {n} стоят Бэк 1 и Бэк 2, а все задачи [BE] у {STAGE_NAME[one]} "
                        f"({stage_person.get(one, '')}) — убрать {STAGE_NAME[two]} из клетки или распределить задачи")
                break

        # П13: прогноз ганта позже / раньше плана
        g_last = {}
        for it in gv.get("items") or []:
            if it.get("type") != "task" or it.get("category") == "done":
                continue
            if code not in {it.get("scenario")} | set(it.get("alsoScenarios") or []):
                continue
            stg = {"BA": "AN", "ARC": "AN", "DS": "DS", "FE": "FE", "BE": "BE"}.get(it.get("role"))
            if stg and it.get("sprint") is not None:
                g_last.setdefault(stg, []).append(it)
        for stg, its in g_last.items():
            if stg not in last:
                continue
            gmax = max(i["sprint"] for i in its)
            if gmax > last[stg] and gmax >= cur:
                late = [i for i in its if i["sprint"] > last[stg]]
                add(code, "П13", stg, [last[stg], gmax], f"позже плана: в плане «{STAGE_NAME[stg]}» до спринта {last[stg]}, а по расчёту ганта "
                    f"последние задачи попадают в спринт {gmax} — сдвинуть этап или снять нагрузку с исполнителя",
                    [{"key": i["key"], "summary": i.get("summary") or "", "status": i.get("status") or "", "sprint": i["sprint"],
                      "who": i.get("resource") or ""} for i in late[:8]])
            elif gmax <= last[stg] - 2 and last[stg] > cur:
                add(code, "П13", stg, [gmax, last[stg]], f"раньше плана: по расчёту ганта «{STAGE_NAME[stg]}» закончится в спринте {gmax}, "
                    f"а в плане этап стоит до {last[stg]} — освободить лишние клетки", sev="low")

        # П14: этап у человека в отпуске
        an_person = own.get(code) if own.get(code) in team_role else None
        for n in sorted(x for x in cells if x >= cur):
            for sid in sorted(cell(n)):
                p = an_person if sid == "AN" else stage_person.get(sid)
                if not p:
                    continue
                days = workdays(n, today if n == cur else None)
                if not days:
                    continue
                off = sum(1 for d in days if d in vac.get(p, set()))
                if off >= 0.8 * len(days):
                    add(code, "П14", sid, [n], f"в спринте {n} «{STAGE_NAME[sid]}» ({p}), а он в отпуске {off} из {len(days)} рабочих дней — "
                        "перенести этап или договориться о замене")

        # П15: хронический перенос — окончание этапа уезжает вправо 2 недели подряд и больше
        for sid in ("AN", "DS", "BE", "FE", "QA"):
            hist = [(d, grp_last(c.get(code) or {}, sid)) for d, c in weekly]
            hist = [(d, v) for d, v in hist if v is not None]
            if len(hist) >= 3 and hist[-1][1] >= cur and not stage_closed(code, sid):
                tail = hist[-3:]
                if tail[0][1] < tail[1][1] < tail[2][1]:
                    add(code, "П15", sid, [v for _, v in tail], f"окончание «{STAGE_NAME[sid]}» уезжает вправо: "
                        + " → ".join(f"спринт {v} ({d[8:10]}.{d[5:7]})" for d, v in tail)
                        + " — разобрать причину и поставить реальный срок")

        # П16: сдвиг не дотянут до зависящих этапов (между прошлым недельным слепком и текущим планом)
        if len(weekly) >= 2:
            old = weekly[-2][1].get(code) or {}
            for a_, b_ in (("AN", "DS"), ("AN", "BE"), ("DS", "FE"), ("BE", "FE"), ("BE", "QA"), ("FE", "QA")):
                la0, la1 = grp_last(old, a_), grp_last(cells, a_)
                fb0, fb1 = grp_first(old, b_), grp_first(cells, b_)
                if None in (la0, la1, fb0, fb1) or la1 < cur:
                    continue
                if la1 > la0 and fb1 == fb0 and fb1 < la1 and fb0 >= la0:
                    add(code, "П16", b_, [fb1, la1], f"«{STAGE_NAME[a_]}» сдвинули: окончание спринт {la0} → {la1}, а «{STAGE_NAME[b_]}» "
                        f"по-прежнему начинается в спринте {fb1} — сдвинуть «{STAGE_NAME[b_]}» вслед")

        # П12: нагрузка по плану — только будущие спринты (текущий уже идёт)
        groups = {}
        for n in cells:
            if n <= cur:
                continue
            for s in cell(n):
                groups.setdefault("BE" if s in ("BE1", "BE2") else s, set()).add(n)
        for grp, nset in groups.items():
            ns = sorted(nset)
            plan_be = sorted(s for n in ns for s in cell(n) if s in ("BE1", "BE2"))
            per = {}
            for t in [t for t in stage_tasks(code, grp) if not is_closed(t)]:
                rem = max((t.get("est") or 0) - (t.get("spent") or 0), 0) / 3600
                r_ = role_of(t["summary"])
                testing = st_low(t) in TESTING
                a_ = t.get("assignee")
                if grp == "QA":
                    h = rem if testing else rem * 0.3 if r_ in ("BE", "FE") else rem
                    p = stage_person.get("QA")
                else:
                    if testing:
                        continue
                    h = rem * 0.7 if r_ in ("BE", "FE") else rem
                    if grp == "BE":
                        p = stage_person.get(be_of(a_) or (plan_be[0] if plan_be else "BE1"))
                    elif grp == "AN":
                        p = a_ if team_role.get(a_) in ("BA", "ARC", "ORG") else an_person
                    else:
                        p = a_ if team_role.get(a_) == grp else stage_person.get(grp)
                if p and h:
                    per[p] = per.get(p, 0) + h
            for p, h in per.items():
                for n in ns:
                    x = plan_load.setdefault((p, n), {"h": 0, "by": {}})
                    x["h"] += h / len(ns); x["by"][code] = x["by"].get(code, 0) + h / len(ns)

    # ── по задачам сценариев: П18 (без исполнителя), П19 (не та роль), П20 (владелец), П21 (закрытый спринт) ──
    for code, ts in scen_tasks.items():
        r = rowmap.get(code) or {}
        if code == "SH" or not code:
            continue
        open_ts = [t for t in ts if not is_closed(t)]
        noass = [t for t in open_ts if not t.get("assignee") and (sprint_label(t.get("sprints")) or [None])[0] in (cur, cur + 1)]
        if noass:
            add(code, "П18", None, sorted({sprint_label(t["sprints"])[0] for t in noass}), f"задач в ближайших спринтах Jira без исполнителя: {len(noass)} — "
                "назначить исполнителя или убрать из спринта", [tinfo(t, sprint=sprint_label(t["sprints"])[0]) for t in noass[:10]])
        wrong = []
        for t in open_ts:
            tr, a_ = role_of(t["summary"]), t.get("assignee")
            ar = team_role.get(a_)
            if not tr or not ar or tr not in COMPAT:
                continue
            if ar == "QA" and st_low(t) in TESTING:
                continue
            if ar not in COMPAT[tr]:
                wrong.append(tinfo(t, who=f"{a_} ({ar})", kind="назначена"))
        for t in ts:
            tr = role_of(t["summary"])
            if not tr or tr not in COMPAT:
                continue
            hrs = {}
            for d, who, h in t.get("wl") or []:
                ar = team_role.get(who)
                if not ar or ar in ("ORG", "DVO") or sprint_of(d) < cur - 1:
                    continue
                if ar == "QA" and tr in ("BE", "FE"):
                    continue
                if ar not in COMPAT[tr]:
                    hrs[f"{who} ({ar})"] = hrs.get(f"{who} ({ar})", 0) + h
            for who, h in hrs.items():
                wrong.append(tinfo(t, who=who, h=round(h, 1), kind="списывает"))
        if wrong:
            add(code, "П19", None, [], f"случаев: {len(wrong)} — задачи роли делает человек другой роли — переназначить, поправить префикс "
                "или клетку плана", wrong[:10])
        o = own.get(code)
        if o and o != fallback and o in team_role:
            an_people = {}
            for t in ts:
                if role_of(t["summary"]) not in ("BA", "ARC"):
                    continue
                if not is_closed(t) and t.get("assignee"):
                    an_people[t["assignee"]] = an_people.get(t["assignee"], 0)
                for d, who, h in t.get("wl") or []:
                    if sprint_of(d) >= cur - 1 and team_role.get(who) in ("BA", "ARC"):
                        an_people[who] = an_people.get(who, 0) + h
            others = {p: h for p, h in an_people.items() if p != o and team_role.get(p) == "BA"}
            if others and o not in an_people:
                add(code, "П20", "AN", [], f"владелец в реестре — {o}, а аналитику последние два спринта ведёт "
                    + ", ".join(f"{p} ({round(h)} ч)" for p, h in others.items())
                    + " — поменять владельца в реестре или вернуть аналитику владельцу")
        stuck = []
        for t in open_ts:
            sps = t.get("sprints") or []
            if not sps or st_low(t) in NOT_STARTED:
                continue
            if any((s.get("state") or "").upper() in ("ACTIVE", "FUTURE") for s in sps):
                continue
            stuck.append(tinfo(t, sprint=max((sp_num(s) or 0) for s in sps)))
        if stuck:
            add(code, "П21", None, sorted({x["sprint"] for x in stuck}), f"задач в работе висят в закрытом спринте: {len(stuck)} — "
                "перенести в текущий спринт или вернуть в бэклог", stuck[:10])

    # П4: сценарии реестра с работой, которых нет в плане
    plan_codes = {c for c, r in rowmap.items() if r.get("cells")}
    for code in sorted(set(own) | set(scen_tasks)):
        if code in plan_codes or code in ("SH",) or not code:
            continue
        open_ts = [t for t in scen_tasks.get(code, []) if not is_closed(t) and role_of(t["summary"]) in ACT_ROLES]
        recent = sorted({k[2] for k in fact if k[0] == code and k[2] >= cur - 1})
        if open_ts or recent:
            add(code, "П4", None, recent, "сценария нет в «Плане ручном», а " + ", ".join(x for x in [
                f"открытых задач: {len(open_ts)}" if open_ts else "", f"списания в спринтах {', '.join(map(str, recent))}" if recent else ""] if x)
                + " — добавить строку сценария с этапами", [tinfo(t) for t in open_ts[:8]])

    # П12: перегруз — таблица и находки ответственным (одна на человека и спринт)
    load_rows = []
    for (p, n), x in sorted(plan_load.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        cap, wd, off = capacity(p, n)
        pct = round(100 * x["h"] / cap) if cap else None
        load_rows.append({"person": p, "role": team_role.get(p, ""), "sprint": n, "h": round(x["h"]), "cap": cap, "pct": pct,
                          "vacDays": off, "by": sorted(({"scenario": c, "h": round(h)} for c, h in x["by"].items()), key=lambda y: -y["h"])})
        if (cap and x["h"] > cap) or (not cap and x["h"] > 0):
            top = ", ".join(f"{c} {round(h)} ч" for c, h in sorted(x["by"].items(), key=lambda kv: -kv[1]))
            by_owner = {}
            for c in x["by"]:
                by_owner.setdefault(own.get(c, fallback), []).append(c)
            for oname, codes in by_owner.items():
                owner(oname)["plan"].append({"check": "П12", "sev": SEV["П12"], "scenario": ", ".join(sorted(codes)), "name": "", "stage": "",
                    "sprints": [n], "evidence": [], "action": f"Спринт {n}, {p}: по плану ~{round(x['h'])} ч при ёмкости {cap} ч "
                    f"({pct if pct is not None else '∞'}%" + (f", отпуск {off} дн." if off else "") + f") — все сценарии этого человека в спринте: {top}. "
                    "Растянуть этап на другие спринты, поменять очерёдность сценариев или перераспределить задачи"})
                total += 1

    ctx = {"fact": fact, "fact_has": fact_has, "sprint_of": sprint_of, "workdays": workdays, "capacity": capacity,
           "team_role": team_role, "vac": vac, "scen_tasks": scen_tasks, "stage_tasks": stage_tasks, "covered": covered,
           "task_stage": task_stage, "sp_num": sp_num, "rowmap": rowmap, "cur_cells": cur_cells, "sp_by": sp_by}
    return {"total": total, "load": load_rows, "ctx": ctx}


def health(*, ctx, gv, data, full_issues, today, cur, closed, role_of, sprint_label, owners):
    """«Здоровье проекта» для РП (Виктор 02.12.2026): метрики и списки, за которые аналитики не отвечают
    (списания, оценки, процесс ведения плана), + сводка проверок, которые РП хочет видеть у себя."""
    today_d = date.fromisoformat(today)
    fact_has, sprint_of, workdays, capacity = ctx["fact_has"], ctx["sprint_of"], ctx["workdays"], ctx["capacity"]
    team_role, vac, rowmap, cur_cells, sp_by = ctx["team_role"], ctx["vac"], ctx["rowmap"], ctx["cur_cells"], ctx["sp_by"]
    stage_tasks, covered, task_stage, sp_num = ctx["stage_tasks"], ctx["covered"], ctx["task_stage"], ctx["sp_num"]
    is_closed = lambda t: (t.get("status") or "").strip().lower() in closed
    st_low = lambda t: (t.get("status") or "").strip().lower()
    tasks = [t for t in full_issues if t["type"] in ("3", "20600") and "акантн" not in (t.get("summary") or "")]
    out = {}

    # Р5: доля клеток плана, подтверждённых фактом
    def confirmed(code, sid, n):
        if fact_has(code, sid, n):
            return True
        for t in stage_tasks(code, sid):
            if any(sp_num(s) == n for s in t.get("sprints") or []):
                return True
            if sid == "QA" and n == cur and st_low(t) in TESTING:
                return True
        return False
    conf = {}
    for label, n in (("last", cur - 1), ("cur", cur), ("next", cur + 1)):
        cells = [(c, sid) for c, cs in cur_cells.items() if not (rowmap.get(c) or {}).get("completed") for sid in cs.get(n, set())]
        ok = [x for x in cells if confirmed(x[0], x[1], n)]
        conf[label] = {"sprint": n, "cells": len(cells), "confirmed": len(ok),
                       "pct": round(100 * len(ok) / len(cells)) if cells else None,
                       "unconfirmed": [f"{c} · {STAGE_NAME.get(s, s)}" for c, s in cells if (c, s) not in ok][:40]}
    out["confirm"] = conf

    # Н1: часы не там
    anom = []
    per_day = {}
    for t in tasks:
        sps = {sp_num(s) for s in t.get("sprints") or []} - {None}
        for d, who, h in t.get("wl") or []:
            per_day[(who, d)] = per_day.get((who, d), 0) + h
            if t.get("resolved") and d > t["resolved"] and is_closed(t):
                anom.append({"key": t["key"], "summary": t["summary"], "who": who, "date": d, "h": h, "why": f"после закрытия ({t['resolved']})"})
            elif sps and d >= (sp_by.get(1) or {}).get("start", "9999") and sprint_of(d) not in sps:
                anom.append({"key": t["key"], "summary": t["summary"], "who": who, "date": d, "h": h,
                             "why": f"в спринте {sprint_of(d)}, а задача в спринтах {', '.join(map(str, sorted(sps)))}"})
            if d in vac.get(who, set()):
                anom.append({"key": t["key"], "summary": t["summary"], "who": who, "date": d, "h": h, "why": "в день отпуска"})
    for (who, d), h in per_day.items():
        if h > 12:
            anom.append({"key": "", "summary": "", "who": who, "date": d, "h": round(h, 1), "why": "больше 12 ч за день"})
    out["worklogAnomalies"] = sorted(anom, key=lambda x: x["date"], reverse=True)[:150]
    out["worklogAnomaliesTotal"] = len(anom)

    # Н2: закрытые без списаний и недосписание за последний закрытый спринт
    L = cur - 1
    s = sp_by.get(L)
    if s:
        closed_L = [t for t in tasks if is_closed(t) and t.get("resolved") and s["start"] <= t["resolved"] < s["end"] and (t.get("est") or 0) > 3600]
        nospent = [t for t in closed_L if not t.get("spent")]
        logged = {}
        for t in tasks:
            for d, who, h in t.get("wl") or []:
                if s["start"] <= d < s["end"]:
                    logged[who] = logged.get(who, 0) + h
        people = []
        for p, role in team_role.items():
            if role in ("ORG",):
                continue
            cap, _, _ = capacity(p, L)
            h = round(logged.get(p, 0))
            people.append({"person": p, "role": role, "logged": h, "cap": cap, "pct": round(100 * h / cap) if cap else None})
        out["logging"] = {"sprint": L, "closed": len(closed_L), "closedNoSpent": len(nospent),
                          "pct": round(100 * len(nospent) / len(closed_L)) if closed_L else None,
                          "list": [{"key": t["key"], "summary": t["summary"], "who": t.get("assignee") or "", "est": round(t["est"] / 3600)} for t in nospent[:40]],
                          "people": sorted(people, key=lambda x: x["pct"] if x["pct"] is not None else 999)}

    # Н4: остаток ≤ 0 у открытой задачи (гант считает её почти готовой)
    zero = [t for t in tasks if not is_closed(t) and (t.get("est") or 0) > 0 and (t.get("spent") or 0) >= t["est"] and st_low(t) not in TESTING]
    out["zeroRemaining"] = [{"key": t["key"], "summary": t["summary"], "who": t.get("assignee") or "", "status": t["status"],
                             "est": round(t["est"] / 3600, 1), "spent": round(t["spent"] / 3600, 1)} for t in
                            sorted(zero, key=lambda t: -(t["spent"] - t["est"]))][:60]

    # Н5: в работе, а списаний нет 5+ рабочих дней
    def wd_between(a, b):
        d, n = date.fromisoformat(a), 0
        while d < b:
            d += timedelta(days=1)
            if d.weekday() < 5:
                n += 1
        return n
    stale = []
    for t in tasks:
        if st_low(t) not in IN_WORK:
            continue
        last = max([w[0] for w in t.get("wl") or []] or [t.get("start") or t.get("created") or today])
        n = wd_between(last, today_d)
        if n >= 5:
            stale.append({"key": t["key"], "summary": t["summary"], "who": t.get("assignee") or "", "status": t["status"], "last": last, "days": n})
    out["stale"] = sorted(stale, key=lambda x: -x["days"])[:60]

    # Н13: план не обновлялся, а в Jira закрывают задачи
    src = (gv.get("manualPlan") or {}).get("source") or {}
    when = (src.get("when") or "")[:10]
    if when:
        closed_since = [t for t in tasks if is_closed(t) and (t.get("resolved") or "") > when]
        days = (today_d - date.fromisoformat(when)).days
        out["planFreshness"] = {"version": src.get("version"), "when": when, "days": days, "closedSince": len(closed_since),
                                "flag": days >= 7 and len(closed_since) >= 5}

    # Н14: цели спринта против плана
    goals = {g["n"]: g for g in ((gv.get("statusPage") or {}).get("sprintGoals") or {}).get("sprints") or []}
    gp = []
    for n in (cur, cur + 1):
        g = goals.get(n)
        if not g:
            continue
        text = " ".join([g.get("intro") or ""] + [x.get("text") or "" for x in g.get("goals") or []])
        in_goals = set(SC_CODE_RE.findall(text))
        in_plan = {c for c, cs in cur_cells.items() if cs.get(n) and not (rowmap.get(c) or {}).get("completed")}
        if in_goals:
            gp.append({"sprint": n, "goalsNotInPlan": sorted(in_goals - in_plan - {"SH"}), "planNotInGoals": sorted(in_plan - in_goals)})
    out["goalsVsPlan"] = gp

    # Н15: горизонт плана
    active = [c for c, r in rowmap.items() if r.get("cells") and not r.get("completed")]
    L_ = max([n for c in active for n in cur_cells.get(c, {})] or [cur])
    # Спринты после последнего заведённого в Jira ещё не созданы (Виктор 02.12.2026: «Спринт 8 — не конец, заведу
    # ещё») — план, дошедший до последнего спринта Jira, считаем нормой.
    last_jira = max([n for n, x in sp_by.items() if x.get("jiraId")] or [cur])
    out["horizon"] = {"lastSprint": L_, "current": cur, "ahead": L_ - cur, "openScenarios": len(active), "lastJiraSprint": last_jira,
                      "flag": L_ - cur < 3 and len(active) >= 3 and L_ < last_jira,
                      "lastSprintDates": [sp_by.get(L_, {}).get("start"), sp_by.get(L_, {}).get("end")]}

    # Н18: смещение оценок по ролям за последние 6 закрытых спринтов
    a0, a1 = (sp_by.get(max(cur - 6, 0)) or {}).get("start"), (sp_by.get(cur - 1) or {}).get("end")
    bias = []
    if a0 and a1:
        by = {}
        for t in tasks:
            r = role_of(t["summary"])
            if r and is_closed(t) and (t.get("est") or 0) > 0 and a0 <= (t.get("resolved") or "") < a1:
                x = by.setdefault(r, [0, 0, 0]); x[0] += t.get("spent") or 0; x[1] += t["est"]; x[2] += 1
        for r, (sp, es, n) in sorted(by.items()):
            ratio = round(sp / es, 2) if es else None
            bias.append({"role": r, "tasks": n, "estH": round(es / 3600), "spentH": round(sp / 3600), "ratio": ratio,
                         "flag": n >= 10 and ratio is not None and (ratio > 1.25 or ratio < 0.75)})
    out["estimateBias"] = {"from": a0, "to": a1, "rows": bias}

    # Спринты: план и факт (Виктор 02.12.2026) — сколько задач было в спринте, сколько сделали, перенесли, сняли,
    # отменили; часы по ролям: остаток оценки задач спринта на его старт против фактически списанного и ёмкости.
    ROLE_NM = {"BA": "Аналитика", "ARC": "Архитектура", "DS": "Дизайн", "BE": "Бэк", "FE": "Фронт", "QA": "QA",
               "DVO": "DevOps", "ORG": "РП"}
    all_tasks = [t for t in full_issues if t["type"] in ("3", "20600")]
    cancelled = lambda t: "акантн" in (t.get("summary") or "") or "отклон" in st_low(t)
    sprint_stats = []
    for n in sorted(sp_by):
        s = sp_by[n]
        if n < 1 or s["start"] > today:
            continue
        end_incl = s["end"]
        inS = [t for t in all_tasks if n in {sp_num(x) for x in t.get("sprints") or []}]
        cnt = {"done": 0, "moved": 0, "backlog": 0, "cancelled": 0, "open": 0, "closedLater": 0}
        lists = {k: [] for k in cnt}
        added = 0
        for t in inS:
            later = any((sp_num(x) or -1) > n for x in t.get("sprints") or [])
            res = t.get("resolved") or ""
            if cancelled(t):
                k = "cancelled"
            elif is_closed(t) and res and res <= end_incl:
                k = "done"
            elif later:
                k = "moved"
            elif n == cur and not is_closed(t):
                k = "open"
            elif is_closed(t):
                k = "closedLater"
            else:
                k = "backlog"
            cnt[k] += 1
            lists[k].append({"key": t["key"], "summary": (t.get("summary") or "")[:90], "status": t["status"], "who": t.get("assignee") or ""})
            if (t.get("created") or "") > s["start"]:
                added += 1
        roles = {}
        for t in inS:
            if cancelled(t):
                continue
            r = role_of(t["summary"]) or "—"
            before = sum(h for d, w, h in t.get("wl") or [] if d < s["start"]) * 3600
            rem = max((t.get("est") or 0) - before, 0) / 3600
            if r in ("BE", "FE"):
                roles.setdefault(r, {"planH": 0})["planH"] += rem * 0.7
                roles.setdefault("QA", {"planH": 0})["planH"] += rem * 0.3
            else:
                roles.setdefault(r, {"planH": 0})["planH"] += rem
        in_keys = {t["key"] for t in inS}
        for t in all_tasks:
            for d, who, h in t.get("wl") or []:
                if s["start"] <= d < s["end"]:
                    r = team_role.get(who) or "другие"
                    x = roles.setdefault(r, {"planH": 0})
                    x["loggedH"] = x.get("loggedH", 0) + h
                    if t["key"] in in_keys:
                        x["loggedSprintH"] = x.get("loggedSprintH", 0) + h
        cap_by = {}
        for p, r in team_role.items():
            cap_by[r] = cap_by.get(r, 0) + capacity(p, n)[0]
        role_rows = [{"role": r, "name": ROLE_NM.get(r, r), "planH": round(x.get("planH", 0)), "loggedH": round(x.get("loggedH", 0)),
                      "loggedSprintH": round(x.get("loggedSprintH", 0)), "capH": cap_by.get(r)}
                     for r, x in sorted(roles.items(), key=lambda kv: list(ROLE_NM).index(kv[0]) if kv[0] in ROLE_NM else 99)]
        sprint_stats.append({"n": n, "start": s["start"], "end": s["end"], "state": "active" if n == cur else "closed",
                             "total": len(inS), "added": added, "counts": cnt, "lists": lists, "roles": role_rows})
    out["sprintStats"] = sprint_stats

    # Точность оценок в % (Виктор 02.12.2026): закрытые задачи, спринт — по дате закрытия; отклонение = (списано − оценка) / оценка.
    def acc_rows(ts):
        by = {}
        for t in ts:
            by.setdefault(role_of(t["summary"]) or "—", []).append(t)
        rows = []
        for r, lst in sorted(by.items(), key=lambda kv: list(ROLE_NM).index(kv[0]) if kv[0] in ROLE_NM else 99):
            devs = [100 * ((t.get("spent") or 0) - t["est"]) / t["est"] for t in lst]
            es, sp = sum(t["est"] for t in lst), sum(t.get("spent") or 0 for t in lst)
            over = [d for d in devs if d > 20]; under = [d for d in devs if d < -20]
            rows.append({"role": r, "name": ROLE_NM.get(r, r), "tasks": len(lst), "estH": round(es / 3600), "spentH": round(sp / 3600),
                         "devPct": round(100 * (sp - es) / es) if es else None,
                         "over": len(over), "under": len(under), "within": len(lst) - len(over) - len(under),
                         "avgOverPct": round(sum(over) / len(over)) if over else None,
                         "avgUnderPct": round(sum(under) / len(under)) if under else None})
        return rows
    acc_tasks = [t for t in all_tasks if is_closed(t) and not cancelled(t) and (t.get("est") or 0) > 0 and t.get("resolved")]
    by_sp = {}
    for t in acc_tasks:
        n = sprint_of(t["resolved"])
        if n >= 1:
            by_sp.setdefault(n, []).append(t)
    out["estimateAcc"] = {"all": acc_rows([t for n, ts in by_sp.items() for t in ts]),
                          "bySprint": {str(n): acc_rows(ts) for n, ts in sorted(by_sp.items())}}

    # Сводка проверок плана, которые РП смотрит у себя (П6, П7, П19, П20) + счётчики по всем
    cnt = {}
    pm = []
    for o in owners:
        for x in o.get("plan") or []:
            k = (x["check"], x["sev"])
            cnt[k] = cnt.get(k, 0) + 1
            if x["check"] in FOR_PM:
                pm.append(dict(x, owner=o["name"]))
    out["planCounts"] = [{"check": c, "sev": s, "n": n} for (c, s), n in sorted(cnt.items(), key=lambda kv: int(kv[0][0][1:]))]
    out["planForPm"] = pm
    return out
