// shared-nav.js — общая навигация, индикатор свежести и утилиты B2BAPP Dashboard
// Подключается на всех страницах: <div id="sidebar-root"></div> + <script src=".../shared-nav.js"></script> + renderSidebar();
(function(){
'use strict';

const NAV = [
  {group:'Обзор', items:[
    {label:'Главная', icon:'🏠', href:'/index.html'},
    {label:'Статус для руководства', icon:'🧾', href:'/pages/status.html'},
  ]},
  {group:'План', items:[
    {label:'Диаграмма Ганта', icon:'📊', href:'/pages/gantt.html'},
    {label:'Ресурсный план', icon:'👥', href:'/pages/resources.html'},
    {label:'График отпусков', icon:'🏖️', href:'/pages/vacations.html'},
  ]},
  {group:'Аналитика', items:[
    {label:'Реестр рисков', icon:'⚠️', href:'/pages/risks.html'},
    {label:'Реестр допущений', icon:'📌', href:'/pages/assumptions.html'},
  ]},
  // Сервис (Виктор 13.11.2026): рабочие инструменты команды и история дашборда
  {group:'Сервис', items:[
    {label:'Аудит задач', icon:'🧹', href:'/pages/audit.html'},
    // метрики процесса для РП (Виктор 02.12.2026): достоверность плана, списания, оценки
    {label:'Здоровье проекта', icon:'🩺', href:'/pages/health.html'},
    {label:'Что нового', icon:'🆕', href:'/pages/changelog.html'},
    // руководство пользователя (Виктор 04.12.2026): что на каждой странице и как проверять
    {label:'Руководство', icon:'📖', href:'/pages/guide.html'},
    // выгрузка главной (весь дашборд) — PDF или HTML; была кнопкой в шапке главной (Виктор 19.11.2026)
    {label:'Выгрузить дашборд', icon:'⬇️', exportMenu:[['pdf','В PDF (печать)'],['html','В HTML (один файл)']]},
  ]},
];
window.NAV = NAV;

// Применяем сохранённое состояние сворачивания СРАЗУ при загрузке скрипта
// (не дожидаясь renderSidebar/DOMContentLoaded), чтобы не было мигания
// развёрнутого сайдбара перед тем, как он схлопнется на уже свёрнутых страницах.
const SIDEBAR_COLLAPSE_KEY = 'b2bapp_sidebar_collapsed';
if(localStorage.getItem(SIDEBAR_COLLAPSE_KEY) === '1'){
  document.body.classList.add('sidebar-hidden');
}

function currentPath(){
  let p = location.pathname;
  if(p===''||p==='/') p='/index.html';
  if(!p.startsWith('/')) p='/'+p;
  return p;
}

function renderSidebar(){
  const mount = document.getElementById('sidebar-root');
  if(!mount) return;
  const cur = currentPath();
  const groupsHtml = NAV.map(g=>`
    <div class="nav-section">${g.group}</div>
    ${g.items.map(it=>{
      if(it.exportMenu) return `<div class="nav-dd"><button type="button" class="nav-link nav-dd-btn" aria-expanded="false"><span class="nav-icon">${it.icon}</span><span class="nav-label">${it.label}</span><span class="nav-dd-chev">▾</span></button>
        <div class="nav-dd-menu" hidden>${it.exportMenu.map(([k,t])=>`<button type="button" class="nav-sub" data-export="${k}">${t}</button>`).join('')}</div></div>`;
      const itPath = it.href.split('#')[0];
      const active = itPath===cur;
      return `<a class="nav-link${active?' active':''}" href="${it.href}"><span class="nav-icon">${it.icon}</span><span class="nav-label">${it.label}</span>${it.wip?'<span class="nav-wip" title="Раздел в разработке">в разработке</span>':''}</a>`;
    }).join('')}
  `).join('');
  const nav = document.createElement('nav');
  nav.className = 'sidebar';
  nav.id = 'sidebar';
  nav.innerHTML = `
    <a class="sidebar-logo" href="/index.html" aria-label="B2BAPP — на главную">
      <img src="/assets/logo-dark.png" class="sidebar-logo-img theme-dark-only" alt="">
      <img src="/assets/logo-light.png" class="sidebar-logo-img theme-light-only" alt="">
      <div><div class="sidebar-logo-text">beeline<br>B2BAPP</div></div>
    </a>
    <div class="sidebar-nav">${groupsHtml}</div>
  `;
  mount.replaceWith(nav);
  // «Выгрузить дашборд»: на главной — сразу, с других страниц — переход на главную с ?export=
  const dd = nav.querySelector('.nav-dd');
  if(dd){
    // стили здесь, а не в shared.css: главная его не подключает
    const st = document.createElement('style');
    st.textContent = '.nav-dd-btn{width:100%;background:none;border-top:0;border-right:0;border-bottom:0;font-family:inherit;text-align:left}'
      + '.nav-dd-chev{margin-left:auto;font-size:10px}.nav-dd-menu{padding:2px 0 4px}'
      + '.nav-sub{display:block;width:100%;background:none;border:0;border-left:2px solid transparent;padding:6px 16px 6px 42px;font-family:inherit;font-size:11px;color:var(--mute);text-align:left;cursor:pointer}'
      + '.nav-sub:hover{color:var(--text);background:rgba(255,255,255,.03);border-left-color:rgba(255,107,61,.4)}'
      + 'body.light-theme .nav-sub{color:#556080}body.light-theme .nav-sub:hover{color:#1a2940}';
    document.head.appendChild(st);
    const btn = dd.querySelector('.nav-dd-btn'), menu = dd.querySelector('.nav-dd-menu');
    btn.onclick = ()=>{ menu.hidden = !menu.hidden; btn.setAttribute('aria-expanded', String(!menu.hidden)); };
    menu.onclick = e=>{
      const k = e.target.closest('[data-export]')?.dataset.export;
      if(!k) return;
      menu.hidden = true; btn.setAttribute('aria-expanded','false');
      if(cur==='/index.html' && typeof window.exportDashboard==='function') window.exportDashboard(k);
      else location.href = '/index.html?export='+k;
    };
  }

  let burger = document.getElementById('sidebarBurger');
  if(!burger){
    burger = document.createElement('button');
    burger.id = 'sidebarBurger';
    burger.className = 'sidebar-burger';
    burger.type = 'button';
    burger.setAttribute('aria-label','Меню');
    burger.textContent = '☰';
    document.body.appendChild(burger);
  }
  burger.onclick = ()=> document.getElementById('sidebar')?.classList.toggle('open');
  document.addEventListener('click', e=>{
    const sb = document.getElementById('sidebar');
    if(!sb || !sb.classList.contains('open')) return;
    if(sb.contains(e.target) || e.target===burger) return;
    sb.classList.remove('open');
  });

  let collapseBtn = document.getElementById('sidebarCollapseBtn');
  if(!collapseBtn){
    collapseBtn = document.createElement('button');
    collapseBtn.id = 'sidebarCollapseBtn';
    collapseBtn.className = 'sidebar-collapse-btn';
    collapseBtn.type = 'button';
    document.body.appendChild(collapseBtn);
  }
  const syncCollapseBtn = ()=>{
    const hidden = document.body.classList.contains('sidebar-hidden');
    collapseBtn.textContent = hidden ? '▸' : '◂';
    collapseBtn.setAttribute('aria-label', hidden ? 'Развернуть меню' : 'Свернуть меню');
    collapseBtn.title = hidden ? 'Развернуть меню' : 'Свернуть меню';
  };
  syncCollapseBtn();
  collapseBtn.onclick = ()=>{
    document.body.classList.toggle('sidebar-hidden');
    localStorage.setItem(SIDEBAR_COLLAPSE_KEY, document.body.classList.contains('sidebar-hidden') ? '1' : '0');
    syncCollapseBtn();
  };
}
window.renderSidebar = renderSidebar;

// ── Вид: размер текста и контраст (Виктор 30.11.2026: «мелкий шрифт, так использовать плохо») ──
// Шрифты на сайте заданы в px в сотнях мест (CSS, страницы, JS-шаблоны, SVG), поэтому
// увеличение одного font-size ломало вёрстку. Здесь масштабируется страница целиком
// (CSS zoom на <html>): текст, отступы и ширины растут вместе — пропорции не едут, а
// ширина по-прежнему подгоняется под окно. На узких экранах (<900px) масштаб не включаем.
// Контраст — более светлый «приглушённый» текст и плотнее шрифт; выбор хранится в браузере.
const VIEW_KEY = 'b2bapp_view';
const VIEW_SIZES = [['m','Обычный',1],['l','Крупный',1.15],['xl','Очень крупный',1.3]];
function readView(){ try{ return Object.assign({size:'m',hc:false}, JSON.parse(localStorage.getItem(VIEW_KEY)||'{}')); }catch(_){ return {size:'m',hc:false}; } }
function applyView(v){
  const root = document.documentElement, s = VIEW_SIZES.find(x=>x[0]===v.size) || VIEW_SIZES[0];
  root.style.setProperty('--ui-z', s[2]);
  root.classList.toggle('ui-hc', !!v.hc);
  const b = document.getElementById('viewBtn');
  if(b) b.classList.toggle('view-on', s[0]!=='m' || !!v.hc);
}
// Текущий масштаб: координаты мыши и getBoundingClientRect — в экранных px, а left/top и
// ширины — в px страницы; при позиционировании подсказок делить на uiZ().
function uiZ(){ return parseFloat(getComputedStyle(document.documentElement).zoom) || 1; }
window.uiZ = uiZ;
(function(){
  const st = document.createElement('style');
  st.textContent =
    '@media screen and (min-width:900px){html{zoom:var(--ui-z,1)}}'
  + 'html.ui-hc body{--text:#ffffff;--mute:#bcc7d8;--line:#3a5272;font-weight:600}'
  + 'html.ui-hc body.light-theme{--text:#0b1524;--mute:#3b4660;--line:#aab7cc}'
  + 'html.ui-hc [style*="color:#6b7a99"],html.ui-hc [style*="color:#556080"],html.ui-hc [style*="color:#8899bb"],html.ui-hc [style*="color:#99aabb"],html.ui-hc [style*="color:#5a6b85"],html.ui-hc [style*="color:#3d5068"],html.ui-hc [style*="color:#9aa6bb"],html.ui-hc [style*="color:#a9b8cc"]{color:var(--mute)!important}'
  + '#viewBtn{font-weight:800;letter-spacing:-.5px;margin-left:8px}#viewBtn.view-on{border-color:var(--yel,#FF6B3D);color:var(--yel,#FF6B3D)}'
  + '.view-pop{position:fixed;z-index:700;min-width:250px;padding:12px 14px;border-radius:12px;background:var(--card,#1a2940);color:var(--text,#e8edf5);border:1px solid var(--line,#253850);box-shadow:0 10px 32px rgba(0,0,0,.45);font-size:13px;font-weight:400}'
  + '.view-pop h4{margin:0 0 6px;font-size:11px;text-transform:uppercase;letter-spacing:.5px;color:var(--mute,#7f8fa6)}'
  + '.view-pop .seg{display:flex;gap:4px;margin-bottom:12px}'
  + '.view-pop .seg button{flex:1;padding:6px 8px;border-radius:8px;border:1px solid var(--line,#253850);background:transparent;color:var(--text,#e8edf5);font:inherit;cursor:pointer;white-space:nowrap}'
  + '.view-pop .seg button.on{background:var(--yel,#FF6B3D);border-color:var(--yel,#FF6B3D);color:#fff;font-weight:700}'
  + '.view-pop .hint{font-size:11px;color:var(--mute,#7f8fa6);line-height:1.4}'
  + '@media print{html{zoom:1!important}}';
  document.head.appendChild(st);
  applyView(readView());
})();
function mountViewControl(){
  if(document.getElementById('viewBtn')) return;
  const theme = document.getElementById('themeBtn');
  const btn = document.createElement('button');
  btn.id = 'viewBtn'; btn.type = 'button'; btn.className = 'pdf-btn'; btn.textContent = 'Aa';
  btn.title = 'Размер текста и контраст';
  if(theme) theme.insertAdjacentElement('beforebegin', btn);
  else { btn.style.cssText = 'position:fixed;right:12px;bottom:12px;z-index:650'; document.body.appendChild(btn); }
  let pop = null;
  const close = ()=>{ if(pop){ pop.remove(); pop = null; } };
  const render = ()=>{
    const v = readView();
    pop.innerHTML = '<h4>Размер текста</h4><div class="seg">'
      + VIEW_SIZES.map(([k,t])=>`<button type="button" data-size="${k}" class="${v.size===k?'on':''}">${t}</button>`).join('')
      + '</div><h4>Контраст</h4><div class="seg">'
      + `<button type="button" data-hc="0" class="${!v.hc?'on':''}">Обычный</button><button type="button" data-hc="1" class="${v.hc?'on':''}">Повышенный</button>`
      + '</div><div class="hint">Запоминается в этом браузере для всех страниц дашборда. Ещё крупнее — Ctrl и «+».</div>';
  };
  const place = ()=>{
    const z = uiZ(), r = btn.getBoundingClientRect(), W = innerWidth/z;
    pop.style.top = (r.bottom/z + 6) + 'px';
    pop.style.left = Math.max(8, Math.min(r.right/z - pop.offsetWidth, W - pop.offsetWidth - 8)) + 'px';
  };
  btn.addEventListener('click', e=>{
    e.stopPropagation();
    if(pop){ close(); return; }
    pop = document.createElement('div'); pop.className = 'view-pop'; pop.setAttribute('data-nolink','');
    render(); document.body.appendChild(pop); place();
    pop.addEventListener('click', ev=>{
      ev.stopPropagation();
      const b = ev.target.closest('button'); if(!b) return;
      const v = readView();
      if(b.dataset.size) v.size = b.dataset.size;
      if(b.dataset.hc) v.hc = b.dataset.hc === '1';
      try{ localStorage.setItem(VIEW_KEY, JSON.stringify(v)); }catch(_){}
      applyView(v); render(); place();
    });
  });
  document.addEventListener('click', close);
  document.addEventListener('keydown', e=>{ if(e.key==='Escape') close(); });
  applyView(readView());
}
window.mountViewControl = mountViewControl;
if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountViewControl);
else setTimeout(mountViewControl, 0);
// другие вкладки дашборда подхватывают выбор сразу
window.addEventListener('storage', e=>{ if(e.key===VIEW_KEY) applyView(readView()); });

// ── jiraLink (C19) ──────────────────────────────────────────────
function jiraLink(key){
  if(!key) return '';
  // draggable="false": браузеры по умолчанию делают <a> перетаскиваемым
  // (drag ссылки/URL) даже без атрибута draggable — это перехватывало
  // кастомный drag&drop строк на странице Гант (если курсор мыши стартовал
  // прямо на этом тексте ключа), не давая сработать dragstart родительской строки.
  return `<a href="https://btask.beeline.ru/browse/${key}" target="_blank" rel="noopener" draggable="false">${key}</a>`;
}
window.jiraLink = jiraLink;

// ── makeSortable (U13) ──────────────────────────────────────────
function makeSortable(table){
  if(!table || table.dataset.sortableInit) return;
  const thead = table.querySelector('thead');
  if(!thead) return;
  table.dataset.sortableInit = '1';
  const ths = Array.from(thead.querySelectorAll('th'));
  ths.forEach((th,idx)=>{
    th.style.cursor = 'pointer';
    th.addEventListener('click', ()=>{
      const tbody = table.querySelector('tbody');
      if(!tbody) return;
      const rows = Array.from(tbody.querySelectorAll('tr'));
      const dir = th.dataset.dir==='asc' ? 'desc' : 'asc';
      ths.forEach(t=>{delete t.dataset.dir; t.classList.remove('sorted-asc','sorted-desc');});
      th.dataset.dir = dir;
      th.classList.add(dir==='asc' ? 'sorted-asc' : 'sorted-desc');
      rows.sort((a,b)=>{
        const av=(a.children[idx]?.textContent||'').trim();
        const bv=(b.children[idx]?.textContent||'').trim();
        const an=parseFloat(av.replace(',','.')), bn=parseFloat(bv.replace(',','.'));
        const bothNumeric = /^-?[\d.,]+%?$/.test(av) && /^-?[\d.,]+%?$/.test(bv) && !isNaN(an) && !isNaN(bn);
        const cmp = bothNumeric ? (an-bn) : av.localeCompare(bv,'ru');
        return dir==='asc' ? cmp : -cmp;
      });
      rows.forEach(r=>tbody.appendChild(r));
    });
  });
}
window.makeSortable = makeSortable;
function makeSortableAll(sel){
  document.querySelectorAll(sel||'.tbl').forEach(makeSortable);
}
window.makeSortableAll = makeSortableAll;

// ── renderFreshness / U7 ─────────────────────────────────────────
function parseDataDate(raw){
  if(!raw) return null;
  try{
    if(/^\d{4}-\d{2}-\d{2}/.test(raw)) return new Date(raw);
    const [dp,tp] = raw.split(' ');
    const [d,m,y] = dp.split('.');
    const [hh,mm] = (tp||'00:00').split(':');
    const dt = new Date(+y,+m-1,+d,+hh||0,+mm||0);
    return isNaN(dt) ? null : dt;
  }catch{ return null; }
}
function renderFreshness(refreshedAt, fallback){
  const dt = parseDataDate(refreshedAt) || parseDataDate(fallback);
  // без цветной плашки — просто дата и время (Виктор 18.11.2026)
  if(!dt) return 'нет данных';
  const dd = String(dt.getDate()).padStart(2,'0'), mo = String(dt.getMonth()+1).padStart(2,'0');
  const hh = String(dt.getHours()).padStart(2,'0'), mi = String(dt.getMinutes()).padStart(2,'0');
  return `${dd}.${mo}.${String(dt.getFullYear()).slice(2)} ${hh}:${mi}`;
}
window.renderFreshness = renderFreshness;
// Единый формат дат на сайте — дд.мм.гг (Виктор 26.10.2026). Принимает
// ISO «2026-10-26», «2026-10-26T18:44…», «26.10.2026» или Date.
// Локальная дата YYYY-MM-DD (toISOString даёт UTC — до 03:00 МСК это «вчера»).
function localISO(d){ return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); }
function fmtDate(v){
  if(!v) return '—';
  if(v instanceof Date) return isNaN(v)?'—':`${String(v.getDate()).padStart(2,'0')}.${String(v.getMonth()+1).padStart(2,'0')}.${String(v.getFullYear()).slice(2)}`;
  const s=String(v);
  let m=s.match(/^(\d{4})-(\d{2})-(\d{2})/); if(m) return `${m[3]}.${m[2]}.${m[1].slice(2)}`;
  m=s.match(/^(\d{2})\.(\d{2})\.(\d{4})/); if(m) return `${m[1]}.${m[2]}.${m[3].slice(2)}`;
  return s;
}
function fmtDateTime(v){
  if(!v) return '—';
  const m=String(v).match(/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})/);
  return m?`${m[3]}.${m[2]}.${m[1].slice(2)} ${m[4]}:${m[5]}`:fmtDate(v);
}
window.fmtDate = fmtDate; window.fmtDateTime = fmtDateTime;
window.localISO = localISO;
// Статус строки реестра рисков/допущений из Confluence («СНЯТ — …», «НОВЫЙ», …):
// первое слово — цветной ярлык, остальное — пояснение мелким шрифтом.
function regStatus(raw){
  const s = String(raw||'').trim();
  if(!s) return '—';
  const m = s.match(/^([^—–]+?)(?:\s+[—–]\s+([\s\S]*))?$/);
  const head = m ? m[1] : s, tail = m && m[2] ? m[2] : '';
  const h = head.toUpperCase();
  const col = /СНЯТ|ВЫПОЛНЕНО|ПОДТВЕРЖДЕНО/.test(h) ? '#2ecc71'
    : /РЕАЛИЗОВАЛСЯ|ПРОСРОЧЕН|НЕ ПОДТВЕРДИЛОСЬ|ОТКРЫТО/.test(h) ? '#e74c3c'
    : /НОВ|ИЗМЕН|УСТАРЕЛО|ЧАСТИЧНО|СНИЖЕН/.test(h) ? '#e67e22' : '#8aa4c8';
  return `<span style="color:${col};font-weight:700">${head}</span>${tail?`<div style="color:var(--mute);margin-top:2px">${tail}</div>`:''}`;
}
window.regStatus = regStatus;
// Список задач этапа: ключи столбиком (кликабельные), статус и название.
// list = jira[stage].list из билдера: [{k, s, t}].
function stageTasksHtml(list){
  if(!list || !list.length) return '<div style="color:var(--mute);margin-top:6px">Задач этапа в Jira нет</div>';
  return '<div style="margin-top:6px;display:flex;flex-direction:column;gap:3px">'+list.map(x=>
    `<div style="display:flex;gap:8px;align-items:baseline;white-space:nowrap"><a href="${JIRA_URL}${encodeURIComponent(x.k)}" target="_blank" rel="noopener" style="font-weight:700;min-width:96px">${x.k}</a>${statusBadge(x.s)}<span style="color:var(--mute);overflow:hidden;text-overflow:ellipsis;max-width:300px">${String(x.t||'').replace(/[<>&]/g,'')}</span></div>`).join('')+'</div>';
}
window.stageTasksHtml = stageTasksHtml;
// Облачко со списком задач (Виктор 11.11.2026): открывается КЛИКОМ по элементу с
// data-pop-html="…"; пока оно открыто, остальная страница заморожена (прозрачная
// подложка гасит наведение, клики и прокрутку). Закрыть: повторный клик по этапу,
// ✕, клик мимо облачка, Esc — или увести курсор из облачка обратно на страницу.
(function initStagePop(){
  let pop=null, veil=null, body=null, entered=false;
  const ensure=()=>{ if(pop) return;
    const st=document.createElement('style');
    st.textContent='.stage-pop strong{display:block;margin-bottom:2px}.stage-pop a{color:var(--blue,#4472C4)}'
      +'.stage-pop-x{position:absolute;top:6px;right:8px;border:1px solid var(--line,#253850);background:transparent;color:var(--text,#e8edf5);border-radius:6px;width:22px;height:22px;line-height:18px;cursor:pointer;font-size:13px;padding:0}'
      +'.stage-pop-x:hover{background:var(--line,#253850)}';
    document.head.appendChild(st);
    veil=document.createElement('div');
    veil.style.cssText='position:fixed;inset:0;z-index:590;display:none;background:rgba(5,10,20,.18);cursor:default';
    veil.addEventListener('click',hide);
    veil.addEventListener('wheel',e=>e.preventDefault(),{passive:false});
    pop=document.createElement('div'); pop.className='stage-pop'; pop.setAttribute('data-nolink','');
    pop.style.cssText='position:fixed;z-index:600;display:none;max-width:560px;max-height:60vh;overflow:auto;padding:12px 36px 12px 14px;border-radius:12px;background:var(--card,#1a2940);color:var(--text,#e8edf5);border:1px solid var(--line,#253850);box-shadow:0 10px 32px rgba(0,0,0,.5);font-size:12px;line-height:1.35';
    pop.innerHTML='<button class="stage-pop-x" title="Закрыть (Esc)" aria-label="Закрыть">✕</button><div></div>';
    body=pop.lastChild;
    pop.firstChild.addEventListener('click',hide);
    pop.addEventListener('mouseenter',()=>{ entered=true; });
    pop.addEventListener('mouseleave',e=>{ if(entered && e.relatedTarget===veil) hide(); });
    document.body.appendChild(veil); document.body.appendChild(pop); };
  function hide(){ if(!pop) return; pop.style.display='none'; veil.style.display='none'; entered=false; }
  function show(el){ ensure(); entered=false;
    body.innerHTML=el.getAttribute('data-pop-html');
    veil.style.display='block'; pop.style.display='block';
    const z=uiZ(), b=el.getBoundingClientRect(), r={left:b.left/z,top:b.top/z,bottom:b.bottom/z}, w=pop.offsetWidth, h=pop.offsetHeight, iw=innerWidth/z, ih=innerHeight/z;
    let x=Math.min(r.left, iw-w-8), y=r.bottom+6; if(y+h>ih-8) y=Math.max(8, r.top-h-6);
    pop.style.left=Math.max(8,x)+'px'; pop.style.top=y+'px'; }
  document.addEventListener('click',e=>{ const el=e.target.closest&&e.target.closest('[data-pop-html]');
    if(el && !(pop&&pop.contains(el))){ e.preventDefault(); show(el); } });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape') hide(); });
})();

// Текущий спринт — одно правило на весь сайт и в build_dashboard.py (sprint_index):
// пока активный в Jira спринт не кончился по календарю, текущий — он; иначе
// граничный день отдаём уходящему спринту (03.11 — ещё Спринт 4, 04.11 — Спринт 5).
// Виктор 03.11.2026: «старый спринт 4 ещё идёт, а 5 ещё не начат».
function currentSprintN(sprints, today){
  today = today || localISO(new Date());
  const sp = sprints || [];
  const ja = sp.find(s => (s.jiraState||'').toUpperCase()==='ACTIVE' && s.start<=today && today<=s.end);
  if(ja) return ja.n;
  const started = sp.filter(s => s.start < today);
  return started.length ? started[started.length-1].n : (sp[0] ? sp[0].n : 0);
}
// Состояние спринта на сегодня (а не на момент сборки): closed / active / future.
function sprintStateNow(s, curN){ return s.n < curN ? 'closed' : s.n === curN ? 'active' : 'future'; }
// Вызывать сразу после загрузки data.json: состояния спринтов — на сегодня по правилу выше.
function normalizeSprints(d){
  const sp = d && d.ganttV2 && d.ganttV2.sprints;
  if(!sp || !sp.length) return d;
  const cur = currentSprintN(sp);
  sp.forEach(s => { s.state = sprintStateNow(s, cur); });
  return d;
}
window.currentSprintN = currentSprintN; window.sprintStateNow = sprintStateNow; window.normalizeSprints = normalizeSprints;

// Группы статусов — одна палитра на весь сайт (цвета — --st-* в shared.css).
const STATUS_GROUPS = {
  done:    {label:'Готово',          color:'#2ECC71', css:'st-done',    jira:['Завершена','Waiting for release','Done','Закрыта']},
  test:    {label:'На тестировании', color:'#3D8BFD', css:'st-test',    jira:['Ready for testing','Тестирование','Review ready']},
  wip:     {label:'В работе',        color:'#E2B46C', css:'st-wip',     jira:['Разработка','В работе','Анализ','Development','In Progress']},
  ready:   {label:'Запланировано',   color:'#8FA3BF', css:'st-ready',   jira:['Ready for DEV','Запланирована']},  // проанализирована, ждёт разработки
  backlog: {label:'Бэклог',          color:'#5F6B7A', css:'st-backlog', jira:['Бэклог','Backlog']},
  hold:    {label:'На паузе',        color:'#A569BD', css:'st-hold',    jira:['Удержание','Hold']},
};
const STATUS_ORDER = ['done','test','wip','ready','backlog','hold'];
const _ST_BY_NAME = {};
Object.entries(STATUS_GROUPS).forEach(([g,v]) => v.jira.forEach(n => _ST_BY_NAME[n.toLowerCase()] = g));
// Статус Jira (у задач) или category билдера (у стори/эпиков/сценариев) → группа.
function statusGroup(status, category){
  const g = _ST_BY_NAME[String(status||'').toLowerCase()];
  if(g) return g;
  return category==='done' ? 'done' : category==='in_progress' ? 'wip' : 'backlog';
}
function statusBadge(status, category){
  const g = STATUS_GROUPS[statusGroup(status, category)];
  return `<span class="st-badge ${g.css}" title="${g.label}">${status || g.label}</span>`;
}
// Порядок STATUS_ORDER — от завершённого к не начатому (так же идут сегменты полос).
// arrows=true — легенда цепочкой со стрелками, чтобы порядок читался сразу.
function statusLegendHtml(arrows){
  const item = g => `<span><span class="sw" style="background:${STATUS_GROUPS[g].color}"></span>${STATUS_GROUPS[g].label}</span>`;
  if(!arrows) return STATUS_ORDER.map(item).join('');
  const chain = STATUS_ORDER.filter(g => g!=='hold');
  return chain.map(item).join('<span style="opacity:.6">←</span>') + '<span style="margin-left:8px">отдельно:</span>' + item('hold');
}
window.STATUS_GROUPS = STATUS_GROUPS; window.STATUS_ORDER = STATUS_ORDER;
window.statusGroup = statusGroup; window.statusBadge = statusBadge; window.statusLegendHtml = statusLegendHtml;
// ── Автоссылки (Виктор 09.11.2026: «все ссылки на задачи и страницы Confluence — кликабельные») ──
// Любой текст на странице (статичный и отрисованный из data.json): ключ Jira (B2BAPP-1340,
// PFC-1271, B2BAPP-1340/1341) → btask, id страницы Confluence (2577970643, PRODOM/2681750315)
// → bwiki, голый URL → ссылка. Уже существующие <a>, svg, поля ввода и [data-nolink] не трогаем.
// Работает через MutationObserver — страницам ничего вызывать не нужно.
const JIRA_URL = 'https://btask.beeline.ru/browse/', BWIKI = 'https://bwiki.beeline.ru';
const NOT_JIRA = new Set(['UTF','ISO','SHA','TLS','HTTP','HTTPS','COVID','RFC','GOST','IEC','EN','PDF','TCP','UDP','SSL','API','ID']);
const LINK_RE = /(https?:\/\/[^\s<>"«»]+)|\b([A-Z][A-Z0-9]{1,11})-(\d{1,6})((?:\/\d{1,6})*)\b|(?:\b([A-Z][A-Z0-9]{1,11})\/)?\b([12]\d{9})\b/g;
const LINK_SKIP = 'a,script,style,textarea,input,select,option,button,svg,code,[data-nolink],.auth-gate-overlay';
function linkA(href, text){ const a=document.createElement('a'); a.href=href; a.target='_blank'; a.rel='noopener'; a.className='autolink'; a.textContent=text; return a; }
function linkifyTextNode(node){
  const s = node.nodeValue; LINK_RE.lastIndex = 0;
  if(!LINK_RE.test(s)) return; LINK_RE.lastIndex = 0;
  const frag = document.createDocumentFragment(); let last = 0, m, changed = false;
  while((m = LINK_RE.exec(s))){
    let parts = null;
    if(m[1]){ const url = m[1].replace(/[.,;:!?)\]]+$/,''); parts = [linkA(url, url)]; LINK_RE.lastIndex = m.index + url.length; m[0] = url; }
    else if(m[2]){
      if(NOT_JIRA.has(m[2])) continue;
      parts = [linkA(JIRA_URL+m[2]+'-'+m[3], m[2]+'-'+m[3])];
      (m[4]||'').split('/').filter(Boolean).forEach(n => parts.push(document.createTextNode('/'), linkA(JIRA_URL+m[2]+'-'+n, n)));
    }
    else if(m[6]){ parts = [linkA(m[5] ? `${BWIKI}/spaces/${m[5]}/pages/${m[6]}` : `${BWIKI}/pages/viewpage.action?pageId=${m[6]}`, m[0])]; }
    if(!parts) continue;
    frag.appendChild(document.createTextNode(s.slice(last, m.index))); parts.forEach(p => frag.appendChild(p));
    last = m.index + m[0].length; changed = true;
  }
  if(!changed) return;
  frag.appendChild(document.createTextNode(s.slice(last)));
  node.parentNode.replaceChild(frag, node);
}
function linkifyIn(root){
  if(!root || root.nodeType === 3){ if(root && root.parentElement && !root.parentElement.closest(LINK_SKIP)) linkifyTextNode(root); return; }
  if(root.nodeType !== 1 || root.closest(LINK_SKIP)) return;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {acceptNode: n => n.parentElement && !n.parentElement.closest(LINK_SKIP) && /[A-Z]-\d|\d{10}|https?:/.test(n.nodeValue) ? 1 : 3});
  const list = []; while(w.nextNode()) list.push(w.currentNode);
  list.forEach(linkifyTextNode);
}
window.linkifyIn = linkifyIn;

// ── Быстрый выбор среза для сравнения: неделя / месяц / квартал / полгода (Виктор 02.12.2026) ──
// periodPresets(select, dateOf): перед выпадающим списком срезов — кнопки; кнопка выбирает срез не позже
// «сегодня − период» (если такого нет — самый ранний) и вызывает обычный onchange списка. Срезы до 21.09.2026
// не берём: тогда считался весь бэклог, а не скоуп MVP, — сравнение с ними вводит в заблуждение.
const PERIOD_MIN_DATE = '2026-09-21';
const PERIOD_PRESETS = [['Неделя', 7], ['Месяц', 30], ['Квартал', 91], ['Полгода', 182]];
function periodPresets(sel, dateOf){
  if(!sel || sel.dataset.presets === '1') return;
  sel.dataset.presets = '1';
  const box = document.createElement('span');
  box.className = 'period-presets';
  box.style.cssText = 'display:inline-flex;gap:3px;margin-right:6px;flex-wrap:wrap';
  PERIOD_PRESETS.forEach(([t, days]) => {
    const b = document.createElement('button');
    b.type = 'button'; b.textContent = t; b.title = 'Сравнить со срезом ' + t.toLowerCase() + ' назад';
    b.style.cssText = 'font:inherit;font-size:11.5px;padding:2px 8px;border:1px solid var(--line);border-radius:7px;background:transparent;color:var(--text);cursor:pointer';
    b.onclick = () => {
      const lim = new Date(); lim.setDate(lim.getDate() - days);
      const limIso = localISO(lim);
      const opts = [...sel.options].filter(o => o.value !== '').map(o => ({o, d: dateOf(o.value)})).filter(x => x.d && x.d >= PERIOD_MIN_DATE);
      if(!opts.length) return;
      const older = opts.filter(x => x.d <= limIso).sort((a, b) => b.d.localeCompare(a.d));
      const pick = older[0] || opts.sort((a, b) => a.d.localeCompare(b.d))[0];
      sel.value = pick.o.value;
      note.textContent = older[0] ? '' : 'срезы MVP есть с 21.09.26 — взят самый ранний';
      box.querySelectorAll('button').forEach(x => { const on = x === b; x.style.background = on ? 'var(--yel)' : 'transparent'; x.style.color = on ? '#fff' : 'var(--text)'; x.style.borderColor = on ? 'var(--yel)' : 'var(--line)'; });
      sel.dispatchEvent(new Event('change'));
    };
    box.appendChild(b);
  });
  const note = document.createElement('span'); note.style.cssText = 'font-size:11px;color:var(--mute);align-self:center';
  box.appendChild(note);
  sel.parentNode.insertBefore(box, sel);
}
window.periodPresets = periodPresets;

// ── Сортировка любой таблицы по клику на заголовок (Виктор 02.12.2026: «у всех таблиц должна быть сортировка») ──
// Работает на всех страницах без подключения: клик по ячейке первой строки заголовка сортирует строки
// (числа, часы, проценты, даты дд.мм.гг — как числа; остальное — по алфавиту), повторный клик — в обратную сторону.
// Не сортируем таблицы с объединёнными ячейками в теле (группы строк) и с атрибутом data-nosort.
function sortKey(txt){
  const t = (txt || '').replace(/ /g, ' ').trim();
  if(!t || t === '—' || t === '-') return {e:1};
  let m = t.match(/^(\d{1,2})\.(\d{1,2})\.(\d{2}|\d{4})\b/);
  if(m){ const y = m[3].length === 2 ? 2000 + +m[3] : +m[3]; return {n: y * 10000 + +m[2] * 100 + +m[1]}; }
  m = t.match(/^[+−-]?\d[\d\s]*([.,]\d+)?/);
  if(m && !/^[A-ZА-Я]{2,}-\d/.test(t)){ const v = parseFloat(m[0].replace(/\s/g, '').replace(',', '.').replace('−', '-')); if(!isNaN(v)) return {n: v}; }
  return {s: t.toLowerCase()};
}
function cmpKey(a, b){
  if(a.e || b.e) return (a.e ? 1 : 0) - (b.e ? 1 : 0);
  if(a.n != null && b.n != null) return a.n - b.n;
  if(a.n != null) return -1; if(b.n != null) return 1;
  return a.s.localeCompare(b.s, 'ru', {numeric: true});
}
document.addEventListener('click', e => {
  const th = e.target.closest && e.target.closest('th');
  if(!th || e.target.closest('input,select,button,a,summary,textarea')) return;
  const table = th.closest('table');
  if(!table || table.hasAttribute('data-nosort')) return;
  const head = table.tHead ? table.tHead.rows[0] : table.rows[0];
  if(th.parentElement !== head) return;
  let col = 0;
  for(const c of head.cells){ if(c === th) break; col += c.colSpan || 1; }
  const bodies = [...table.tBodies];
  const groups = bodies.map(b => [...b.rows].filter(r => r !== head));
  if(groups.some(rs => rs.some(r => [...r.cells].some(c => c.colSpan > 1 || c.rowSpan > 1)))) return;
  const dir = th.dataset.sortDir === 'asc' ? 'desc' : 'asc';
  head.querySelectorAll('.th-sort').forEach(x => x.remove());
  [...head.cells].forEach(c => { if(c !== th) delete c.dataset.sortDir; });
  th.dataset.sortDir = dir;
  const ind = document.createElement('span'); ind.className = 'th-sort'; ind.textContent = dir === 'asc' ? ' ▲' : ' ▼';
  th.appendChild(ind);
  groups.forEach((rs, i) => {
    const keyed = rs.map((r, k) => ({r, k, key: sortKey(r.cells[col] ? r.cells[col].textContent : '')}));
    keyed.sort((a, b) => { const c = cmpKey(a.key, b.key); return (dir === 'asc' ? c : -c) || a.k - b.k; });
    keyed.forEach(x => bodies[i].appendChild(x.r));
  });
});
(function(){
  const st = document.createElement('style');
  st.textContent = 'table:not([data-nosort]) thead tr:first-child th,table:not([data-nosort]) > tbody:first-child > tr:first-child > th{cursor:pointer;user-select:none}'
    + '.th-sort{font-size:9px;opacity:.8}';
  document.head.appendChild(st);
})();
function startAutoLinks(){
  linkifyIn(document.body);
  new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(linkifyIn))).observe(document.body, {childList:true, subtree:true});
}
if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startAutoLinks); else startAutoLinks();

function mountFreshness(elId, refreshedAt, fallback){
  const el = document.getElementById(elId);
  if(el) el.innerHTML = renderFreshness(refreshedAt, fallback);
  // В шапке одно значение «Данные на дд.мм.гг чч:мм» (Виктор 13.11.2026): дата без времени (#upd) не нужна.
  const u = document.getElementById('upd');
  if(el && u && parseDataDate(refreshedAt)) u.style.display = 'none';
}
window.mountFreshness = mountFreshness;

// ── renderEmptyState ──────────────────────────────────────────────
function renderEmptyState(msg){
  return `<div class="empty">${msg || 'Нет данных, запустите обновление'}</div>`;
}
window.renderEmptyState = renderEmptyState;

// ── showFetchError: главный fetch data.json на странице не отвечает.catch() —
// без этого страница молча зависает на "Загрузка..." без объяснения причины ──
function showFetchError(err){
  console.error('data.json fetch failed:', err);
  const content = document.querySelector('.content');
  if(!content) return;
  const banner = document.createElement('div');
  banner.className = 'empty';
  banner.style.cssText = 'margin-bottom:14px;border-color:#e74c3c;color:#e74c3c';
  banner.textContent = 'Не удалось загрузить данные. Проверьте соединение и обновите страницу.';
  content.prepend(banner);
}
window.showFetchError = showFetchError;

// ── Theme (для подстраниц, у которых своего JS темы нет) ─────────
function applyTheme(theme){
  if(theme==='light') document.body.classList.add('light-theme');
  else document.body.classList.remove('light-theme');
  const btn = document.getElementById('themeBtn');
  if(btn) btn.textContent = theme==='light' ? '☀️' : '🌙';
}
window.applyTheme = applyTheme;
function detectSystemTheme(){
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}
function toggleTheme(){
  const cur = document.body.classList.contains('light-theme') ? 'light' : 'dark';
  const next = cur==='light' ? 'dark' : 'light';
  sessionStorage.setItem('b2bapp_theme', next);
  applyTheme(next);
}
window.toggleTheme = toggleTheme;
function initTheme(){
  const saved = sessionStorage.getItem('b2bapp_theme');
  applyTheme(saved || detectSystemTheme());
  window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', e=>{
    if(!sessionStorage.getItem('b2bapp_theme')) applyTheme(e.matches ? 'light' : 'dark');
  });
}
window.initTheme = initTheme;

// ── AUTH GATE ─────────────────────────────────────────────────────
// Client-side password gate: hides page content behind a full-screen prompt
// until the correct password is entered (once per browser tab session).
// NOTE: this does not protect data.json itself — the file is still fetchable
// directly by URL. Real protection would need Vercel-level access control.
const AUTH_HASH = 'b2923ea2a38d0dae65ce2975b473add6aa82'; // sha256("10122026").slice(0,36)
async function hashPass(p){
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(p));
  return Array.from(new Uint8Array(buf)).map(b=>b.toString(16).padStart(2,'0')).join('').slice(0,36);
}
function checkAuth(){
  return new Promise(resolve=>{
    if(sessionStorage.getItem('b2bapp_auth')==='1'){ resolve(); return; }
    // Локальный предпросмотр (python -m http.server из public/) — без пароля:
    // Claude Code проверяет вёрстку до/после пуша (Виктор 09.11.2026). На проде гейт как был.
    if(['localhost','127.0.0.1'].includes(location.hostname)){ resolve(); return; }
    document.body.classList.add('auth-locked');
    const overlay = document.createElement('div');
    overlay.className = 'auth-gate-overlay';
    overlay.innerHTML = `<div class="auth-card">
      <div class="auth-title">B2BAPP Dashboard</div>
      <div class="auth-sub">Введите пароль для доступа</div>
      <input type="password" class="auth-input" id="authPassInput" placeholder="Пароль">
      <button class="auth-btn" id="authSubmitBtn">Войти</button>
      <div class="auth-err" id="authErr"></div>
    </div>`;
    document.body.appendChild(overlay);
    const input = document.getElementById('authPassInput');
    const err = document.getElementById('authErr');
    async function tryLogin(){
      const h = await hashPass(input.value);
      if(h===AUTH_HASH){
        sessionStorage.setItem('b2bapp_auth','1');
        overlay.remove();
        document.body.classList.remove('auth-locked');
        resolve();
      } else {
        err.textContent = 'Неверный пароль';
        input.value='';
        input.focus();
      }
    }
    document.getElementById('authSubmitBtn').onclick = tryLogin;
    input.addEventListener('keydown', e=>{ if(e.key==='Enter') tryLogin(); });
    setTimeout(()=>input.focus(), 0);
  });
}
window.checkAuth = checkAuth;
window.AUTH_READY = checkAuth();

})();
