"""Подсказки к «Плану ручному» (Confluence 2666206915) — проверки П1–П14 для страницы аудита.

Виктор 30.11.2026: аналитикам трудно вести «План ручной», план расходится с тем, что реально
происходит в Jira. Проверки сравнивают сетку плана (сценарий × спринт → роли) с фактом:
  • журнал работ Jira (кто и когда списал часы — поле wl из fetch_jira_dumps.js);
  • спринты и статусы задач Jira;
  • прогноз ганта (data.json → ganttV2.items) и отпуска.
Проверяется и прошлое (план должен совпадать с тем, что было), и будущее (план должен быть выполнимым).
Работа в спринте — любое списание (даже 1 час, Виктор 30.11.2026).

Вызывается из build_audit.py: plan_hints.run(...) → находки владельцам сценариев (owner["plan"]),
общая таблица загрузки (П8) и описания проверок (PLAN_CHECKS) для вкладки «План ручной».
"""
import re
from datetime import date, timedelta

STAGE_NAME = {"AN": "Аналитика", "DS": "Дизайн", "BE": "Бэк", "BE1": "Бэк 1", "BE2": "Бэк 2", "FE": "Фронт", "QA": "QA"}
TESTING = {"ready for testing", "тестирование", "review ready"}
ACT_ROLES = {"BA": "AN", "DS": "DS", "BE": "BE", "FE": "FE", "QA": "QA"}

# Описания для команды: что проверяем, почему это важно, как исправить (Виктор 30.11.2026: «распиши подробно»)
PLAN_CHECKS = [
    ("П1", "Работа была, а в плане её нет",
     "В спринте (прошедшем или текущем) по задачам сценария списано время ролью, которой в этом спринте в плане нет. "
     "Пример: по [BE]-задаче сценария OB2 Попов списал часы в датах Спринта 5, а в клетке «OB2 × Спринт 5» нет «Бэк 1». "
     "Роль определяется по тому, КТО списал (тестировщик на [BE]-задаче — это QA), а спринт — по дате списания. "
     "Достаточно одного часа.",
     "План — это картина того, где реально шла работа. Если факта нет в плане, руководство видит, что этап «не начинался», "
     "а сравнение плана с фактом и прогноз срока врут.",
     "Добавить роль в клетку сценария в указанном спринте. Если списание ошибочное (не тот сценарий или задача) — "
     "перенести списание в Jira на правильную задачу."),
    ("П2", "В плане есть, а работы не было",
     "В закрытом спринте у сценария в плане стоит роль, но по задачам сценария этой ролью не списано ни часа.",
     "Пустые клетки в прошлом создают ложное ощущение, что этап шёл по плану. Это главная причина, почему план "
     "«расходится с реальностью»: этап на самом деле сдвинулся.",
     "Убрать роль из клетки прошедшего спринта и поставить туда, где работа реально была (см. П1). Если работа была, но "
     "время не списали, — попросить исполнителя списать часы в Jira."),
    ("П3", "Этап уже закрыт, а в плане он ещё идёт",
     "Все задачи роли по сценарию закрыты в Jira (для QA — все [BE]/[FE] закрыты), а в плане роль стоит в текущем "
     "спринте без списаний или в будущих спринтах.",
     "Лишние клетки в будущем занимают ёмкость человека на бумаге: кажется, что он загружен, хотя работа сделана.",
     "Убрать роль из будущих спринтов. Если работа по этапу ещё будет — завести под неё задачу."),
    ("П4", "Задача в спринте Jira, а в плане этого этапа в спринте нет",
     "Незакрытая задача сценария лежит в текущем или будущем спринте Jira, а в плане у сценария в этом спринте такой "
     "роли нет. Задача в «Ready for testing»/«Тестировании» считается работой QA.",
     "Спринт Jira — это обещание команды. Если план говорит другое, неясно, чему верить, а загрузка людей считается неверно.",
     "Либо добавить роль в клетку этого спринта, либо перенести задачу в Jira в тот спринт, где этап стоит в плане."),
    ("П5", "Этапы идут не по порядку",
     "Порядок работы: Аналитика → Дизайн и Бэк (параллельно) → Фронт (не раньше Дизайна и Бэка) → QA. Проверка ловит, "
     "когда в плане Аналитика начинается позже Дизайна/Бэка/Фронта, Фронт — раньше Дизайна или Бэка, QA — раньше "
     "разработки. Один и тот же спринт допустим.",
     "Фронт без макетов и API, разработка без аналитики, тест без кода — это либо ошибка в плане, либо реальный риск "
     "переделок. В обоих случаях лучше увидеть это заранее.",
     "Сдвинуть этапы в плане в правильном порядке. Если так задумано (например, фронт делает каркас до макетов) — "
     "написать об этом РП, проверку можно будет исключить для сценария."),
    ("П6", "Нет обязательного этапа",
     "Обязательные этапы сценария — Аналитика и QA после разработки. Проверка ловит сценарии, где в плане есть "
     "Бэк/Фронт, но нет Аналитики вообще, или нет QA в спринте разработки или позже.",
     "Без QA сценарий нельзя считать готовым, а срок в плане получается оптимистичным на целый спринт.",
     "Добавить Аналитику и/или QA в нужные спринты (QA — в спринт окончания Бэка/Фронта или следующий)."),
    ("П7", "План закончился, а работа осталась",
     "У сценария есть незакрытые задачи, а в плане после текущего спринта у него ничего не стоит.",
     "Работа, которой нет в плане, «невидима»: под неё не держат ёмкость, и она съедает время других сценариев.",
     "Добавить этапы в будущие спринты под оставшиеся задачи или закрыть/убрать неактуальные задачи в Jira."),
    ("П8", "Перегруз человека в спринте",
     "Остаток часов незакрытых задач этапа делится поровну на спринты, где этап стоит в плане (с текущего). По человеку "
     "складываются все сценарии и сравниваются с ёмкостью: рабочие дни спринта × 8 ч минус праздники и отпуска (в текущем "
     "спринте — только оставшиеся дни). QA — 30% оценки [BE]/[FE], разработчик — 70%. Флаг — если план больше ёмкости.",
     "Если на человека в спринте запланировано 140 ч при ёмкости 80, часть сценариев гарантированно не успеет — план "
     "нереалистичен, даже если каждая клетка по отдельности выглядит нормально.",
     "Договориться с другими аналитиками: растянуть этап на больше спринтов, поменять очерёдность сценариев или "
     "перераспределить задачи между людьми одной роли."),
    ("П9", "План расходится с прогнозом ганта",
     "Гант раскладывает задачи по реальной ёмкости людей. Проверка ловит этапы, у которых по расчёту ганта последняя "
     "незакрытая задача попадает в спринт позже, чем последний спринт этапа в плане.",
     "Это ранний сигнал, что этап не успеет: план обещает одно, а очередь исполнителя говорит другое.",
     "Сдвинуть этап в плане до спринта из прогноза или снять нагрузку с исполнителя (П8)."),
    ("П10", "Не тот бэкендер",
     "В плане Бэк 1 (Попов) и Бэк 2 (Григоркин) различаются. Проверка ловит, когда работу по сценарию в спринте делает "
     "(или задачи назначены на) один бэкендер, а в плане стоит другой.",
     "От этого зависит загрузка каждого бэкендера и сроки: перепутанный бэк = неверный перегруз и прогноз.",
     "Поменять в клетке Бэк 1 ↔ Бэк 2 или переназначить задачу в Jira."),
    ("П11", "Сценария нет в плане",
     "По сценарию из реестра MVP идёт работа (есть списания в текущем или прошлом спринте) или есть незакрытые задачи, "
     "а строки в «Плане ручном» нет или она пустая.",
     "Такой сценарий выпадает из всех картинок для руководства и из расчёта загрузки.",
     "Добавить сценарий в «План ручной» с этапами."),
    ("П12", "Этап в плане есть, а задач под него нет",
     "Этап стоит в текущем или будущем спринте, а незакрытых задач этой роли по сценарию в Jira нет. Для текущего спринта "
     "отдельно: задачи есть, но ни одна не положена в текущий спринт Jira.",
     "Этап без задач — пустое обещание: его не видно в спринте, по нему нельзя списать время и посчитать срок.",
     "Завести задачи роли (с оценкой и Part-связью на стори) или убрать этап из плана; для текущего спринта — "
     "положить задачи в спринт Jira."),
    ("П13", "Сценарий завершён, а в плане ещё есть этапы",
     "Все задачи сценария закрыты в Jira (или в реестре MVP статус «Готово/Реализовано»), а в плане у него стоят "
     "текущие или будущие спринты.",
     "Завершённые сценарии с будущими клетками искажают загрузку и картину «что ещё впереди».",
     "Убрать будущие клетки. Если работа ещё будет — завести задачи и поправить статус в реестре."),
    ("П14", "Этап у человека, который в отпуске",
     "Этап стоит в текущем или будущем спринте, а человек этой роли (Дизайн, Фронт, Бэк 1/2, QA, аналитик сценария) "
     "в отпуске 80% рабочих дней спринта или больше (по графику отпусков на дашборде).",
     "Работа в такой клетке физически не будет сделана — план сдвинется.",
     "Перенести этап на другой спринт или договориться, кто подменит."),
]


def run(*, gv, data, iss, by_key, parent_stories, sc, scen_of_labels, role_of, own, owner, out_of_mvp, closed,
        fallback, today, cur, done_reg, sprint_label):
    today_d = date.fromisoformat(today)
    mp = gv.get("manualPlan") or {}
    rows = [r for r in mp.get("rows") or []]
    sprints = sorted(gv.get("sprints") or [], key=lambda s: s["n"])
    holidays = set((data.get("workCalendar") or {}).get("holidays") or [])
    be_res = {"BE1": "Попов", "BE2": "Григоркин"}
    be_res.update(mp.get("beResources") or {})
    res = gv.get("resources") or []
    team_role = {r["username"]: r["role"] for r in res if r.get("username")}
    team_fte = {r["username"]: r.get("fte") or 1 for r in res if r.get("username")}
    stage_person = {}
    for r in res:
        u = r.get("username") or ""
        if r["role"] == "DS": stage_person.setdefault("DS", u)
        if r["role"] == "FE": stage_person.setdefault("FE", u)
        if r["role"] == "QA": stage_person.setdefault("QA", u)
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
        s = next((x for x in sprints if x["n"] == n), None)
        if not s:
            return []
        d, e, out = date.fromisoformat(max(s["start"], frm or s["start"])), date.fromisoformat(s["end"]), []
        while d < e:
            if d.weekday() < 5 and d.isoformat() not in holidays:
                out.append(d.isoformat())
            d += timedelta(days=1)
        return out

    def capacity(person, n):
        days = workdays(n, today if n == cur else None)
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
        if r == "BA": return "AN"
        if r == "ARC": return "AN" if trole == "BA" else None
        if r in ("DS", "FE"): return r
        if r in ("ORG", "DVO"): return None
        return {"BE": "BE"}.get(trole, ACT_ROLES.get(trole))

    def task_stage(t):
        """Этап незакрытой задачи сейчас: в тестировании — QA, иначе по роли (бэк — по исполнителю)."""
        r = role_of(t["summary"])
        if r in ("BE", "FE") and (t.get("status") or "").strip().lower() in TESTING:
            return "QA"
        if r == "BE":
            return be_of(t.get("assignee")) or "BE"
        return ACT_ROLES.get(r)

    is_closed = lambda t: (t.get("status") or "").strip().lower() in closed

    # ── задачи и факт по сценариям ──
    scen_tasks, fact = {}, {}
    for t in iss:
        if t["type"] == "10500":
            continue
        if t["type"] == "10600":
            scens = {sc.get(t["key"])} - {None}
            trole = "BA"
        else:
            scens = {sc.get(p) for p in parent_stories(t)} | {scen_of_labels(t)}
            scens -= {None}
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

    def ev_of(code, stage, ns):
        out = []
        for n in ns:
            keys = [(code, stage, n)] if stage not in ("BE",) else [(code, x, n) for x in ("BE", "BE1", "BE2")]
            for k in keys:
                for e in (fact.get(k) or {}).get("ev", {}).values():
                    out.append({"key": e["key"], "summary": e["summary"], "status": e["status"], "sprint": n,
                                "h": round(e["h"], 1), "who": ", ".join(sorted(e["who"]))})
        return out

    def stage_tasks(code, stage):
        ts = scen_tasks.get(code, [])
        if stage == "QA":
            return [t for t in ts if role_of(t["summary"]) in ("BE", "FE", "QA")]
        if stage == "AN":
            return [t for t in ts if role_of(t["summary"]) == "BA"]
        if stage in ("BE", "BE1", "BE2"):
            bs = [t for t in ts if role_of(t["summary"]) == "BE"]
            return bs if stage == "BE" else [t for t in bs if be_of(t.get("assignee")) in (stage, None)]
        return [t for t in ts if role_of(t["summary"]) == stage]

    def stage_closed(code, stage):
        ts = stage_tasks(code, "BE" if stage in ("BE1", "BE2") else stage)
        return bool(ts) and all(is_closed(t) for t in ts)

    tinfo = lambda t, **kw: dict({"key": t["key"], "summary": t["summary"], "status": t["status"]}, **kw)
    findings, total = [], 0

    def add(code, check, stage, sprints_, action, evidence=None, oname=None):
        nonlocal total
        r = rowmap.get(code) or {}
        owner(oname or own.get(code, fallback))["plan"].append({
            "check": check, "scenario": code, "name": r.get("name") or "", "stage": STAGE_NAME.get(stage, stage or ""),
            "sprints": sorted(set(sprints_ or [])), "action": action, "evidence": evidence or []})
        total += 1

    rowmap = {r["code"].upper(): r for r in rows}
    plan_load = {}   # (person, n) -> {"h":…, "by": {code: h}}

    for code, r in rowmap.items():
        cells = {int(n): set(v) for n, v in (r.get("cells") or {}).items()}
        if not cells:
            continue
        cell = lambda n: cells.get(n, set())
        ts = scen_tasks.get(code, [])
        open_ts = [t for t in ts if not is_closed(t) and role_of(t["summary"]) in ACT_ROLES]
        all_done = bool(ts) and not open_ts
        reg_done = bool(done_reg.match(r.get("registryStatus") or ""))
        future_cells = sorted(n for n in cells if n > cur or (n == cur and not any(k[0] == code and k[2] == cur for k in fact)))
        # П13: сценарий завершён — остальные проверки будущего не нужны
        if (all_done or reg_done or r.get("completed")) and future_cells:
            add(code, "П13", None, future_cells,
                f"сценарий завершён ({'все задачи в Jira закрыты' if all_done else 'в реестре — ' + (r.get('registryStatus') or 'готово')}), "
                f"а в плане стоят спринты {', '.join(map(str, future_cells))} — убрать будущие клетки или завести задачи на оставшуюся работу")
        done_scen = all_done or reg_done or r.get("completed")
        stages_in_plan = {("BE" if s in ("BE1", "BE2") else s) for v in cells.values() for s in v}

        # П1 / П10 (факт): работа была, а в плане нет
        miss = {}
        for (s, stg, n), f in fact.items():
            if s != code or n > cur or covered(cell(n), stg):
                continue
            other = {"BE1": "BE2", "BE2": "BE1"}.get(stg)
            if other and other in cell(n):
                add(code, "П10", stg, [n], f"Спринт {n}: в плане «{STAGE_NAME[other]}», а работал {STAGE_NAME[stg]} "
                    f"({stage_person.get(stg, '')}) — поменять в клетке {STAGE_NAME[other]} → {STAGE_NAME[stg]}", ev_of(code, stg, [n]))
            else:
                miss.setdefault(stg, []).append(n)
        for stg, ns in miss.items():
            ns = sorted(ns)
            hrs = round(sum(fact[(code, stg, n)]["h"] for n in ns), 1)
            add(code, "П1", stg, ns, f"добавить «{STAGE_NAME[stg]}» в спринт{'ы' if len(ns) > 1 else ''} {', '.join(map(str, ns))} — "
                f"в {'них' if len(ns) > 1 else 'нём'} списано {hrs} ч", ev_of(code, stg, ns))

        # П2: план без работы в закрытых спринтах
        empty = {}
        for n, v in cells.items():
            if n >= cur:
                continue
            for sid in v:
                if not fact_has(code, sid, n):
                    empty.setdefault(sid, []).append(n)
        for sid, ns in empty.items():
            ns = sorted(ns)
            elsewhere = sorted({k[2] for k in fact if k[0] == code and (k[1] == sid or (sid in ("BE", "BE1", "BE2") and k[1].startswith("BE")))})
            add(code, "П2", sid, ns, f"в спринт{'ах' if len(ns) > 1 else 'е'} {', '.join(map(str, ns))} «{STAGE_NAME[sid]}» стоит, а списаний нет — "
                f"убрать из клетки" + (f" (по факту работа была в спринтах {', '.join(map(str, elsewhere))})" if elsewhere else "")
                + "; если работа была, но часы не списаны — попросить исполнителя списать")

        if done_scen:
            continue

        # П3: этап закрыт, а в плане ещё идёт
        for sid in {s for n in future_cells for s in cell(n)}:
            if stage_closed(code, sid):
                ns = [n for n in future_cells if sid in cell(n)]
                add(code, "П3", sid, ns, f"все задачи «{STAGE_NAME[sid]}» закрыты в Jira, а в плане этап стоит в спринт{'ах' if len(ns) > 1 else 'е'} "
                    f"{', '.join(map(str, ns))} — убрать", [tinfo(t) for t in stage_tasks(code, 'BE' if sid.startswith('BE') else sid)][:8])

        # П4 / П10: задача в спринте Jira, а этапа в этом спринте нет
        p4 = {}
        for t in open_ts:
            spn = sprint_label(t.get("sprints"))
            if not spn or not spn[0]:
                continue
            m, stg = spn[0], task_stage(t)
            if not stg or covered(cell(m), stg):
                continue
            other = {"BE1": "BE2", "BE2": "BE1"}.get(stg)
            if other and other in cell(m):
                add(code, "П10", stg, [m], f"Спринт {m}: задача {t['key']} у {t.get('assignee')} ({STAGE_NAME[stg]}), а в плане «{STAGE_NAME[other]}» — "
                    f"поменять в клетке или переназначить задачу", [tinfo(t, sprint=m)])
                continue
            p4.setdefault((stg, m), []).append(tinfo(t, sprint=m, who=t.get("assignee") or ""))
        for (stg, m), ev in sorted(p4.items(), key=lambda x: (x[0][1], x[0][0])):
            add(code, "П4", stg, [m], f"в Спринте {m} Jira {len(ev)} задач{'а' if len(ev) == 1 else ''} «{STAGE_NAME[stg]}», а в плане в спринте {m} этапа нет — "
                f"добавить «{STAGE_NAME[stg]}» в клетку спринта {m} или перенести задачи в спринт, где этап стоит в плане", ev)

        # П5: порядок этапов (по первому спринту этапа в плане)
        first = {}
        last = {}
        for n, v in cells.items():
            for s in v:
                g = "BE" if s in ("BE1", "BE2") else s
                first[g] = min(first.get(g, 99), n); last[g] = max(last.get(g, -1), n)
        dev = [first[g] for g in ("DS", "BE", "FE") if g in first]
        if "AN" in first and dev and first["AN"] > min(dev):
            add(code, "П5", "AN", [first["AN"]], f"Аналитика начинается в спринте {first['AN']}, а Дизайн/Бэк/Фронт — уже в спринте {min(dev)}: "
                f"аналитику поставить раньше или сдвинуть разработку")
        for g in ("DS", "BE"):
            if "FE" in first and g in first and first["FE"] < first[g]:
                add(code, "П5", "FE", [first["FE"]], f"Фронт начинается в спринте {first['FE']}, а {STAGE_NAME[g]} — только в спринте {first[g]}: "
                    f"фронт идёт после дизайна и бэка — сдвинуть фронт или подтянуть {STAGE_NAME[g].lower()}")
        devf = [first[g] for g in ("BE", "FE") if g in first]
        if "QA" in first and devf and first["QA"] < min(devf):
            add(code, "П5", "QA", [first["QA"]], f"QA стоит в спринте {first['QA']}, раньше разработки (спринт {min(devf)}) — сдвинуть QA")

        # П6: обязательные этапы
        devl = [last[g] for g in ("BE", "FE") if g in last]
        if devl and "AN" not in first and not stage_closed(code, "AN"):
            add(code, "П6", "AN", [], "в плане есть разработка, но нет Аналитики — добавить этап аналитики")
        if devl and last.get("QA", -1) < max(devl):
            add(code, "П6", "QA", [max(devl)], f"разработка в плане идёт до спринта {max(devl)}, а QA после неё нет"
                + (f" (последний QA — спринт {last['QA']})" if "QA" in last else "") + f" — добавить QA в спринт {max(devl)} или {max(devl) + 1}")

        # П7: план закончился, а работа осталась
        if open_ts and max(cells) < cur:
            add(code, "П7", None, [max(cells)], f"последний спринт в плане — {max(cells)}, а в Jira открыто {len(open_ts)} задач — "
                "добавить этапы в будущие спринты или закрыть неактуальные задачи", [tinfo(t) for t in open_ts[:10]])

        # П12: этап в плане без задач
        for n in sorted(x for x in cells if x >= cur):
            for sid in cell(n):
                if stage_closed(code, sid):
                    continue
                st_open = [t for t in stage_tasks(code, "BE" if sid.startswith("BE") else sid) if not is_closed(t)]
                if not st_open:
                    add(code, "П12", sid, [n], f"в спринте {n} стоит «{STAGE_NAME[sid]}», а незакрытых задач этой роли по сценарию нет — "
                        f"завести задачи (оценка, Part-связь на стори) или убрать этап")
                elif n == cur:
                    in_sp = [t for t in st_open if (sprint_label(t.get("sprints")) or (None, None))[1] == "ACTIVE"]
                    if not in_sp and not fact_has(code, sid, n):
                        add(code, "П12", sid, [n], f"текущий спринт {n}: «{STAGE_NAME[sid]}» в плане есть, но ни одна задача не в спринте Jira — "
                            f"положить задачи в текущий спринт или сдвинуть этап", [tinfo(t) for t in st_open[:8]])

        # П10 (будущее): задачи бэка назначены не на того бэкендера
        be_future = {s for n in cells if n >= cur for s in cell(n) if s in ("BE1", "BE2")}
        if be_future:
            for t in open_ts:
                b = be_of(t.get("assignee")) if role_of(t["summary"]) == "BE" else None
                if b and b not in be_future and not (sprint_label(t.get("sprints")) or [None])[0]:
                    other = next(iter(be_future))
                    add(code, "П10", b, [n for n in cells if n >= cur and other in cell(n)],
                        f"задача {t['key']} у {t.get('assignee')} ({STAGE_NAME[b]}), а в будущих спринтах плана только «{STAGE_NAME[other]}» — "
                        f"поменять бэк в плане или переназначить задачу", [tinfo(t, who=t.get('assignee') or '')])

        # П9: прогноз ганта позже плана
        g_last = {}
        for it in gv.get("items") or []:
            if it.get("type") != "task" or it.get("category") == "done":
                continue
            if code not in {it.get("scenario")} | set(it.get("alsoScenarios") or []):
                continue
            stg = {"BA": "AN", "DS": "DS", "FE": "FE", "BE": "BE"}.get(it.get("role"))
            if stg and it.get("sprint") is not None:
                g_last.setdefault(stg, []).append(it)
        for stg, its in g_last.items():
            if stg not in last:
                continue
            gmax = max(i["sprint"] for i in its)
            if gmax > last[stg] and gmax >= cur:
                late = [i for i in its if i["sprint"] > last[stg]]
                add(code, "П9", stg, [last[stg], gmax], f"в плане «{STAGE_NAME[stg]}» до спринта {last[stg]}, а по расчёту ганта "
                    f"последние задачи попадают в спринт {gmax} — сдвинуть этап в плане или снять нагрузку с исполнителя",
                    [{"key": i["key"], "summary": i.get("summary") or "", "status": i.get("status") or "", "sprint": i["sprint"],
                      "who": i.get("resource") or ""} for i in late[:8]])

        # П14: этап у человека в отпуске
        an_person = own.get(code) if own.get(code) in team_role else None
        for n in sorted(x for x in cells if x >= cur):
            for sid in cell(n):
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

        # П8: нагрузка по плану (собираем, флаги — ниже по людям)
        # Бэк 1 и Бэк 2 — одной группой: задача грузит своего исполнителя (без исполнителя — бэк из плана),
        # часы раскладываются на все будущие спринты, где в плане стоит бэк
        groups = {}
        # только будущие спринты: текущий уже идёт, остаток работы ляжет на следующие (Виктор 30.11.2026)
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
                testing = (t.get("status") or "").strip().lower() in TESTING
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
                        p = a_ if team_role.get(a_) == "BA" else an_person
                    else:
                        p = a_ if team_role.get(a_) == grp else stage_person.get(grp)
                if p and h:
                    per[p] = per.get(p, 0) + h
            for p, h in per.items():
                for n in ns:
                    x = plan_load.setdefault((p, n), {"h": 0, "by": {}})
                    x["h"] += h / len(ns); x["by"][code] = x["by"].get(code, 0) + h / len(ns)

    # П11: сценарии реестра с работой, которых нет в плане
    plan_codes = {c for c, r in rowmap.items() if r.get("cells")}
    for code in sorted(set(own) | set(scen_tasks)):
        if code in plan_codes or code in ("SH",) or not code:
            continue
        open_ts = [t for t in scen_tasks.get(code, []) if not is_closed(t) and role_of(t["summary"]) in ACT_ROLES]
        recent = sorted({k[2] for k in fact if k[0] == code and k[2] >= cur - 1})
        if open_ts or recent:
            add(code, "П11", None, recent, f"сценария нет в «Плане ручном», а " + ", ".join(x for x in [
                f"открыто {len(open_ts)} задач" if open_ts else "", f"списания в спринтах {', '.join(map(str, recent))}" if recent else ""] if x)
                + " — добавить строку сценария с этапами", [tinfo(t) for t in open_ts[:8]])

    # П8: перегруз — таблица и находки ответственным
    def nonlocal_add_p8(oname, codes, n, action):
        nonlocal total
        owner(oname)["plan"].append({"check": "П8", "scenario": ", ".join(sorted(codes)), "name": "", "stage": "",
                                     "sprints": [n], "action": action, "evidence": []})
        total += 1
    load_rows = []
    for (p, n), x in sorted(plan_load.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        cap, wd, off = capacity(p, n)
        pct = round(100 * x["h"] / cap) if cap else None
        load_rows.append({"person": p, "role": team_role.get(p, ""), "sprint": n, "h": round(x["h"]), "cap": cap, "pct": pct,
                          "vacDays": off, "by": sorted(({"scenario": c, "h": round(h)} for c, h in x["by"].items()), key=lambda y: -y["h"])})
        if (cap and x["h"] > cap) or (not cap and x["h"] > 0):
            top = ", ".join(f"{c} {round(h)} ч" for c, h in sorted(x["by"].items(), key=lambda kv: -kv[1]))
            # одна находка на человека и спринт каждому ответственному (его сценарии — в колонке «Сценарий»)
            by_owner = {}
            for c in x["by"]:
                by_owner.setdefault(own.get(c, fallback), []).append(c)
            for oname, codes in by_owner.items():
                nonlocal_add_p8(oname, codes, n, f"Спринт {n}, {p}: по плану ~{round(x['h'])} ч при ёмкости {cap} ч ({pct if pct is not None else '∞'}%"
                    + (f", отпуск {off} дн." if off else "") + f") — все сценарии этого человека в спринте: {top}. "
                    "Растянуть этап на другие спринты, поменять очерёдность сценариев или перераспределить задачи")
    return {"total": total, "load": load_rows}
