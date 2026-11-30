// Выгрузка Jira для дашборда — вставить в консоль (или javascript_tool) на залогиненной
// вкладке https://btask.beeline.ru. Только чтение. Работает в фоне (дольше 45 с):
// результат в window.__FULL, ошибка в window.__FERR; затем dl() скачивает два файла:
//   jira_full_dump.json — весь проект (для build_audit.py): + rem (остаток), cf (есть ссылка на Confluence),
//     epicHist (история смен эпика, если был ночной откат), linkedBy
//     (кто последним менял привязку задачи без рабочей стори), vacatedBy (кто отправил
//     задачу в вакантные — переименовал в «Вакантная» / перенёс в эпик B2BAPP-135); vacantBad —
//     вакантная со списаниями или бывшая закрытая (+ vacatedAt, vacatedFrom, statusBeforeVacant);
//   jira_dump.json — 10 MVP-эпиков, их стори и задачи с оценкой (для build_dashboard.py).
window.__FULL = null; window.__FERR = null;
(async () => { try {
  const EPIC_KEYS = ['B2BAPP-134','B2BAPP-21','B2BAPP-491','B2BAPP-27','B2BAPP-22','B2BAPP-1242','B2BAPP-484','B2BAPP-465','B2BAPP-25','B2BAPP-1241'];
  // + финансовые поля Jira Framework 2 для итоговых актов (Виктор 21.11.2026): 22107 «Бизнес-описание»,
  // 17300 «Действие», 44500 «Объект», 48100 «Опционально» (= «Не добавлять описание бизнес-ценности»),
  // 59405 «Checks» (служебная отметка аудита CAPEX/OPEX), 17301 «Script» (TypeOfWork), 32528 «Вид работ» (у эпика)
  const F = 'summary,status,issuetype,customfield_10901,customfield_18100,customfield_10905,timetracking,labels,issuelinks,created,resolutiondate,updated,assignee,description'
    + ',customfield_22107,customfield_17300,customfield_44500,customfield_48100,customfield_59405,customfield_17301,customfield_32528';
  const optv = v => v == null ? null : Array.isArray(v) ? v.map(x => (x && x.value) || String(x)) : (v.value || String(v));
  const tow = (f) => { const v = f.customfield_17301; if (!v) return null;
    try { return (typeof v === 'string' ? JSON.parse(v) : v).TypeOfWork || null; } catch (e) { const m = String(v).match(/"TypeOfWork"\s*:\s*"([^"]+)"/); return m ? m[1] : null; } };
  let all = [], s = 0;
  while (true) {
    const j = await (await fetch('/rest/api/2/search?jql=' + encodeURIComponent('project=B2BAPP AND issuetype in (10500,10600,3,20600) ORDER BY key DESC') + '&maxResults=200&startAt=' + s + '&fields=' + F)).json();
    all = all.concat(j.issues); s += j.issues.length;
    if (!j.issues.length || s >= j.total) break;
  }
  const d10 = x => x ? String(x).slice(0, 10) : null;
  const parseSp = arr => (arr || []).map(x => {
    if (typeof x === 'object') return {id: x.id, name: x.name, state: x.state, startDate: d10(x.startDate), endDate: d10(x.endDate), completeDate: d10(x.completeDate)};
    const g = k => { const m = String(x).match(new RegExp(k + '=([^,\\]]*)')); return m && m[1] !== '<null>' ? m[1] : null; };
    return {id: +g('id'), name: g('name'), state: g('state'), startDate: d10(g('startDate')), endDate: d10(g('endDate')), completeDate: d10(g('completeDate'))};
  });
  const nm = a => a ? a.displayName.trim().split(/\s+/).slice(0, 2).join(' ') : null;
  const vac = new Set(all.filter(i => /акантн/.test(i.fields.summary)).map(i => i.key));
  const full = all.map(i => { const f = i.fields, tt = f.timetracking || {}; return {
    key: i.key, type: f.issuetype.id, summary: f.summary, status: f.status.name, epic: f.customfield_10901 || null,
    start: f.customfield_18100 || null, resolved: d10(f.resolutiondate), created: d10(f.created),
    est: tt.originalEstimateSeconds || 0, spent: tt.timeSpentSeconds || 0, rem: tt.remainingEstimateSeconds ?? null,
    cf: /bwiki\.beeline\.ru|confluence/i.test(f.description || ''),
    cfUrls: [...new Set(((f.description || '').match(/https?:\/\/bwiki\.beeline\.ru[^\s|\]\[)"']+/g) || []))],
    descLen: (f.description || '').trim().length,
    biz: (f.customfield_22107 || '').trim() || null, bizAction: optv(f.customfield_17300), bizObject: optv(f.customfield_44500),
    noBiz: (optv(f.customfield_48100) || []).some(x => /не добавлять/i.test(x)), jfChecks: optv(f.customfield_59405) || [],
    typeOfWork: optv(f.customfield_32528) || tow(f),
    labels: f.labels || [], assignee: nm(f.assignee), sprints: parseSp(f.customfield_10905).map(({completeDate, ...r}) => r),
    links: (f.issuelinks || []).map(l => ({type: l.type.name, in: l.inwardIssue ? l.inwardIssue.key : null, out: l.outwardIssue ? l.outwardIssue.key : null,
      inType: l.inwardIssue ? l.inwardIssue.fields.issuetype.id : null, outType: l.outwardIssue ? l.outwardIssue.fields.issuetype.id : null}))}; });
  const need = full.filter(t => (t.type === '3' || t.type === '20600') && !/акантн/.test(t.summary) && (t.epic === 'B2BAPP-135'
    || !t.links.some(l => l.type === 'Part' && l.in && l.inType === '10600' && !vac.has(l.in)) || t.links.some(l => l.type === 'Part' && vac.has(l.in))));
  for (const t of need) {
    const h = ((await (await fetch('/rest/api/2/issue/' + t.key + '?fields=summary&expand=changelog')).json()).changelog.histories || []);
    const lk = h.filter(x => x.items.some(i => ['Link', 'Epic Link'].includes(i.field))).pop();
    const vc = h.filter(x => x.items.some(i => (i.field === 'summary' && /акантн/.test(i.toString || '')) || (i.field === 'Epic Link' && i.toString === 'B2BAPP-135'))).pop();
    if (lk) t.linkedBy = nm(lk.author);
    if (vc) t.vacatedBy = nm(vc.author);
  }
  // Ссылка на аналитику в Confluence (проверки S10 и A1–A3, Виктор 17–18.11.2026): в описании или во вкладке «Ссылки» —
  // у незакрытых стори и задач [BA]
  const cfNeed = full.filter(x => (x.type === '10600' || /^\s*(?:\d+[.:]\s*)?\[BA\]/i.test(x.summary))
    && !['Завершена', 'Waiting for release', 'Ready for release', 'Отклонена'].includes(x.status));
  for (let k = 0; k < cfNeed.length; k += 8) await Promise.all(cfNeed.slice(k, k + 8).map(async t => {
    const r = await (await fetch('/rest/api/2/issue/' + t.key + '/remotelink')).json();
    for (const x of (r || [])) if (/bwiki\.beeline\.ru|confluence/i.test(((x.object || {}).url || '') + ((x.application || {}).type || ''))) {
      t.cf = true; if ((x.object || {}).url) t.cfUrls.push(x.object.url);
    }
  }));
  // Ночной откат Epic Link: учётка «Jira ServiceManager» возвращает эпик, на который списывали часы
  // (Виктор 17.11.2026) — история смен эпика у элементов со списаниями для блока «Для Тимура» в build_audit.py.
  const sp = full.filter(x => x.spent > 0);
  for (let k = 0; k < sp.length; k += 8) await Promise.all(sp.slice(k, k + 8).map(async t => {
    const h = ((await (await fetch('/rest/api/2/issue/' + t.key + '?fields=summary&expand=changelog')).json()).changelog.histories || []);
    const ev = [];
    for (const x of h) for (const i of x.items) if (i.field === 'Epic Link')
      ev.push({at: x.created.slice(0, 16), by: nm(x.author), sys: /ServiceManager/i.test((x.author || {}).displayName || ''), from: i.fromString || null, to: i.toString || null});
    if (ev.some(e => e.sys)) t.epicHist = ev;
  }));
  // Журнал работ (Виктор 30.11.2026, подсказки к «Плану ручному» П1–П14): у всех элементов со списаниями —
  // wl = [[дата, кто, часы], …], чтобы понять, в каком спринте и какая роль реально работала по сценарию.
  for (let k = 0; k < sp.length; k += 8) await Promise.all(sp.slice(k, k + 8).map(async t => {
    const r = await (await fetch('/rest/api/2/issue/' + t.key + '/worklog?maxResults=1000')).json();
    t.wl = (r.worklogs || []).map(w => [d10(w.started), nm(w.author), Math.round(w.timeSpentSeconds / 360) / 10]);
  }));
  // Вакантить нельзя задачу/стори со списаниями или уже закрытую (Виктор 13.11.2026): такие вакантные —
  // vacantBad + кто, когда, из какого названия и статуса перевёл (проверка V1 в build_audit.py).
  const badQ = 'project=B2BAPP AND summary~"Вакантная" AND (timespent > 0 OR status WAS IN ("Завершена","Waiting for release","Ready for release"))';
  const bad = ((await (await fetch('/rest/api/2/search?maxResults=500&fields=summary&jql=' + encodeURIComponent(badQ))).json()).issues || []);
  for (const b of bad) {
    const t = full.find(x => x.key === b.key); if (!t) continue;
    const h = ((await (await fetch('/rest/api/2/issue/' + t.key + '?fields=summary&expand=changelog')).json()).changelog.histories || []);
    const vc = h.filter(x => x.items.some(i => i.field === 'summary' && /акантн/.test(i.toString || '') && !/акантн/.test(i.fromString || ''))).pop();
    t.vacantBad = true;
    if (vc) {
      let st = null; for (const x of h) { if (x.created > vc.created) break; for (const i of x.items) if (i.field === 'status') st = i.toString; }
      Object.assign(t, {vacatedBy: nm(vc.author), vacatedAt: d10(vc.created), vacatedFrom: (vc.items.find(i => i.field === 'summary') || {}).fromString || null, statusBeforeVacant: st});
    }
  }
  // Подзадачи и статус «Отклонена» в проекте запрещены (Виктор 13.11.2026) — список с автором
  // (кто создал / кто отклонил) для проверок J1/J2 в build_audit.py.
  const spQ = 'project=B2BAPP AND (issuetype in subTaskIssueTypes() OR status in ("Отклонена","Отклонено","Rejected"))';
  const special = [];
  for (const i of ((await (await fetch('/rest/api/2/search?maxResults=500&fields=summary,status,issuetype,creator,assignee,parent&jql=' + encodeURIComponent(spQ))).json()).issues || [])) {
    const f = i.fields; let rej = null, rejAt = null;
    if (/тклон|reject/i.test(f.status.name)) {
      const h = ((await (await fetch('/rest/api/2/issue/' + i.key + '?fields=summary&expand=changelog')).json()).changelog.histories || []);
      const x = h.filter(x => x.items.some(it => it.field === 'status' && /тклон|reject/i.test(it.toString || ''))).pop();
      if (x) { rej = nm(x.author); rejAt = d10(x.created); }
    }
    special.push({key: i.key, typeName: f.issuetype.name, subtask: !!f.issuetype.subtask, status: f.status.name, summary: f.summary,
      parent: (f.parent || {}).key || null, creator: nm(f.creator), assignee: nm(f.assignee), rejectedBy: rej, rejectedAt: rejAt});
  }
  const bs = await (await fetch('/rest/agile/1.0/board/23111/sprint?maxResults=100')).json();
  const sprints = (bs.values || []).map(x => ({id: x.id, name: x.name, state: (x.state || '').toUpperCase(), startDate: d10(x.startDate), endDate: d10(x.endDate), completeDate: d10(x.completeDate)}));
  const now = new Date().toISOString();
  const raw = i => { const f = i.fields; return {key: i.key, fields: {
    issuetype: {id: f.issuetype.id, name: f.issuetype.name}, summary: f.summary, status: {name: f.status.name},
    created: d10(f.created), resolutiondate: d10(f.resolutiondate), updated: d10(f.updated), labels: f.labels || [],
    timetracking: f.timetracking && f.timetracking.originalEstimateSeconds != null ? {originalEstimateSeconds: f.timetracking.originalEstimateSeconds, timeSpentSeconds: f.timetracking.timeSpentSeconds || 0} : {},
    customfield_10901: f.customfield_10901 || null, customfield_18100: f.customfield_18100 || null, sprints: parseSp(f.customfield_10905),
    issuelinks: (f.issuelinks || []).map(l => ({type: {name: l.type.name, inward: l.type.inward}, ...(l.inwardIssue ? {inwardIssue: {key: l.inwardIssue.key}} : {}), ...(l.outwardIssue ? {outwardIssue: {key: l.outwardIssue.key}} : {})})),
    assignee: f.assignee ? {displayName: nm(f.assignee)} : null}}; };
  const ep = all.filter(i => i.fields.issuetype.id === '10500' && EPIC_KEYS.includes(i.key));
  const st = all.filter(i => i.fields.issuetype.id === '10600' && EPIC_KEYS.includes(i.fields.customfield_10901));
  const tk = all.filter(i => ['3', '20600'].includes(i.fields.issuetype.id) && EPIC_KEYS.includes(i.fields.customfield_10901) && (i.fields.timetracking || {}).originalEstimateSeconds > 0);
  window.__FULL = {
    full: JSON.stringify({collectedAt: now, jql: 'project=B2BAPP AND issuetype in (10500,10600,3,20600)', total: full.length, issues: full, special}),
    gd: JSON.stringify({_meta: {collectedAt: now, source: 'Jira B2BAPP REST', epics: ep.length, stories: st.length, tasks: tk.length}, sprints, issues: [...ep, ...st, ...tk].map(raw)}),
    n: [full.length, ep.length, st.length, tk.length, need.length, sprints.length]};
} catch (e) { window.__FERR = String(e.stack || e); } })();

function dl(s, n) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([s], {type: 'application/json'})); a.download = n; document.body.appendChild(a); a.click(); a.remove(); }
// когда window.__FULL готов: dl(window.__FULL.full, 'jira_full_dump.json'); dl(window.__FULL.gd, 'jira_dump.json');
