/* FolioArc · 研序 3.0.0 — Original Workbench Controller */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

  let DATA = JSON.parse($('workbench-data').textContent);
  window.raCurrentHash = DATA.manuscripts?.[0]?.content_hash || '';

  const state = {
    view: 'review',
    msIdx: 0,
    raSourceView: false,
    tocOpen: window.innerWidth > 1080,
    drawerOpen: window.innerWidth > 900,
    drawerTab: 'comments',
    focus: false,
    comments: [],
    resultsMap: {},
    commentRevision: 0,
    cmtFilter: 'all',
    currentSecId: '',
    draftTarget: null,
    draftIntent: '',
    savingDraft: false,
    syncInFlight: false,
    syncPending: false,
    syncError: false,
    liveRevToken: DATA.live?.rev_token || '',
    pollInFlight: false,
    activeFigIdx: 0,
    searchHits: [],
    searchIdx: -1,
    pendingSel: null,
  };

  function currentMs() {
    return DATA.manuscripts?.[state.msIdx] || DATA.manuscripts?.[0] || null;
  }
  window.raReadingSource = () => currentMs();

  function isMarkdownDoc(ms = currentMs()) {
    return ms?.reader_mode === 'markdown' || /\.md$/i.test(ms?.curr_rel || '');
  }
  function isReadingMode(ms = currentMs()) {
    return !!(ms && ms.reading_ready && !ms.is_readonly && !state.raSourceView);
  }
  function secDisplayHeading(ms, sec) {
    if (isReadingMode(ms) && !isMarkdownDoc(ms)) {
      return (sec.reading_heading || sec.heading || '').replace(/--/g, '–');
    }
    return sec.heading || '';
  }

  /* ---------------- Toast ---------------- */
  let toastTimer = null;
  function showToast(msg, actionLabel, actionFn, ms = 4200) {
    const box = $('fl-toast');
    if (!box) return;
    clearTimeout(toastTimer);
    box.replaceChildren();
    const span = document.createElement('span');
    span.textContent = msg;
    box.append(span);
    if (actionLabel && typeof actionFn === 'function') {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = actionLabel;
      b.onclick = () => { box.hidden = true; actionFn(); };
      box.append(b);
    }
    box.hidden = false;
    toastTimer = setTimeout(() => { box.hidden = true; }, ms);
  }
  window.folioToast = showToast;

  /* ---------------- Theme & Typography ---------------- */
  const THEMES = ['day', 'sepia', 'night'];
  const THEME_LABELS = { day: '白天纸感', sepia: '护眼暖米黄', night: '夜晚深炭' };
  const THEME_ICONS = {
    day: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
    sepia: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/>',
    night: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
  };

  function getTheme() {
    return document.documentElement.getAttribute('data-theme') || 'day';
  }
  function setTheme(next) {
    if (!THEMES.includes(next)) next = 'day';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('foliolab-theme', next); } catch (e) {}
    const icon = $('fl-theme-icon');
    if (icon) icon.innerHTML = THEME_ICONS[next];
    const btn = $('fl-btn-theme');
    if (btn) btn.title = '当前主题：' + THEME_LABELS[next] + '（点击切换）';
    syncTypePopover();
  }
  function cycleTheme() {
    const idx = THEMES.indexOf(getTheme());
    const next = THEMES[(idx + 1) % THEMES.length];
    setTheme(next);
    showToast('已切换至 ' + THEME_LABELS[next], null, null, 1800);
  }

  function getFontSize() {
    const raw = getComputedStyle(document.documentElement).getPropertyValue('--fl-body-fs');
    const n = parseInt(raw, 10);
    return Number.isFinite(n) ? n : 17;
  }
  function setFontSize(n) {
    const clamped = Math.max(13, Math.min(24, n));
    document.documentElement.style.setProperty('--fl-body-fs', clamped + 'px');
    document.documentElement.style.setProperty('--reader-fs', (clamped - 2) + 'px');
    try { localStorage.setItem('foliolab-fs', String(clamped)); } catch (e) {}
    syncTypePopover();
  }
  function syncTypePopover() {
    const theme = getTheme();
    document.querySelectorAll('#fl-pop-theme button').forEach((b) => b.classList.toggle('is-active', b.dataset.setTheme === theme));
    const font = document.documentElement.getAttribute('data-body-font') || 'serif';
    document.querySelectorAll('#fl-pop-font button').forEach((b) => b.classList.toggle('is-active', b.dataset.setFont === font));
    const dens = document.documentElement.getAttribute('data-density') || 'normal';
    document.querySelectorAll('#fl-pop-density button').forEach((b) => b.classList.toggle('is-active', b.dataset.setDensity === dens));
    const meas = document.documentElement.getAttribute('data-measure') || 'normal';
    document.querySelectorAll('#fl-pop-measure button').forEach((b) => b.classList.toggle('is-active', b.dataset.setMeasure === meas));
    const val = $('fl-fs-val');
    if (val) val.textContent = getFontSize() + 'px';
  }

  /* ---------------- View & Drawer State ---------------- */
  function switchView(name) {
    state.view = name;
    document.querySelectorAll('.fl-view').forEach((v) => v.classList.toggle('is-active', v.id === 'view-' + name));
    document.querySelectorAll('.fl-rail-btn[data-view]').forEach((b) => b.classList.toggle('is-active', b.dataset.view === name));
    if (name === 'figures') renderFiguresView();
    if (name === 'history') renderHistoryView();
    document.body.classList.toggle('fa-files-on',name==='files');
    if (name === 'files') {renderFilesView();window.dispatchEvent(new Event('folio-files'))}
  }

  function setTocOpen(open) {
    state.tocOpen = !!open;
    const toc = $('outline-rail');
    if (toc) {
      if (window.innerWidth <= 1080) {
        toc.classList.toggle('is-mobile-open', state.tocOpen);
        toc.hidden = false;
      } else {
        toc.classList.remove('is-mobile-open');
        toc.hidden = !state.tocOpen;
      }
    }
    $('fl-btn-toc')?.setAttribute('aria-pressed', String(state.tocOpen));
  }

  function setDrawerOpen(open) {
    state.drawerOpen = !!open;
    $('fl-drawer')?.classList.toggle('is-collapsed', !state.drawerOpen);
    $('fl-resizer').hidden = !state.drawerOpen;
    $('btn-toggle-rail')?.setAttribute('aria-pressed', String(state.drawerOpen));
  }

  function selectDrawerTab(tab, openDrawer = true) {
    state.drawerTab = tab;
    if (openDrawer && !state.drawerOpen) setDrawerOpen(true);
    document.querySelectorAll('.fl-drawer-tab').forEach((b) => {
      const on = b.dataset.drawerTab === tab;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-selected', String(on));
    });
    document.querySelectorAll('.fl-drawer-pane').forEach((p) => {
      p.classList.toggle('is-active', p.id === 'folio-pane-' + tab);
    });
    if (tab === 'ai') {
      const ra = $('ra-panel');
      if (ra) ra.hidden = false;
      const tog = $('ra-toggle');
      if (tog) tog.setAttribute('aria-expanded','true');
    } else if (tab === 'todo') {
      renderTodoSummary();
    } else if (tab === 'version') {
      refreshVersionPane();
    }
  }
  window.folioDrawer = { open: setDrawerOpen, select: selectDrawerTab };

  function setFocusMode(on) {
    state.focus = !!on;
    $('view-review')?.classList.toggle('ra-focus-on', state.focus);
    $('fl-btn-focus')?.setAttribute('aria-pressed', String(state.focus));
  }

  /* ---------------- Resizable Right Drawer ---------------- */
  (function initResizer() {
    const bar = $('fl-resizer');
    if (!bar) return;
    try {
      const savedW = Number(localStorage.getItem('foliolab-drawer-w'));
      if (savedW >= 300 && savedW <= 560) {
        document.documentElement.style.setProperty('--fl-drawer-w', savedW + 'px');
      }
    } catch (e) {}
    let dragging = false;
    bar.addEventListener('mousedown', (e) => {
      e.preventDefault();
      dragging = true;
      bar.classList.add('is-dragging');
    });
    window.addEventListener('mousemove', (e) => {
      if (!dragging) return;
      const w = Math.max(300, Math.min(560, window.innerWidth - e.clientX));
      document.documentElement.style.setProperty('--fl-drawer-w', w + 'px');
    });
    window.addEventListener('mouseup', () => {
      if (!dragging) return;
      dragging = false;
      bar.classList.remove('is-dragging');
      const cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--fl-drawer-w'), 10);
      if (cur >= 300 && cur <= 560) {
        try { localStorage.setItem('foliolab-drawer-w', String(cur)); } catch (e) {}
      }
    });
  })();

  /* ---------------- Anchor & Reading Render ---------------- */
  function figMap() {
    const map = {};
    for (const f of DATA.figures || []) {
      if (f.label) map[f.label] = f;
    }
    return map;
  }

  function renderOutline() {
    const ms = currentMs();
    const list = $('fl-toc-list');
    if (!ms || !list) return;
    const cmtBySec = {};
    for (const c of state.comments) {
      if (c.section_id) cmtBySec[c.section_id] = (cmtBySec[c.section_id] || 0) + 1;
    }
    const meta = $('fl-toc-meta');
    if (meta) meta.textContent = (ms.sections?.length || 0) + ' 节';
    list.innerHTML = (ms.sections || []).map((s) => {
      const cnt = cmtBySec[s.id] || 0;
      const cls = 'outline-item' + (s.subheading ? ' is-sub' : '') + (s.id === state.currentSecId ? ' is-current' : '');
      return '<button type="button" class="' + cls + '" data-toc-sec="' + esc(s.id) + '">'
        + '<span class="outline-title">' + esc(secDisplayHeading(ms, s)) + '</span>'
        + (cnt ? '<span class="outline-badge">' + cnt + '</span>' : '')
        + '</button>';
    }).join('');
  }

  function renderPaperStream() {
    const ms = currentMs();
    const stream = $('paper-stream');
    if (!ms || !stream) return;
    const viewEl = $('view-review');
    const reading = isReadingMode(ms) && !isMarkdownDoc(ms);
    viewEl?.classList.toggle('ra-body-view', reading);

    const figs = figMap();
    const cmtByPara = new Set(
      state.comments
        .filter((c) => c.target_type === 'paragraph' && c.section_id != null && c.para_index != null)
        .map((c) => c.section_id + ':' + c.para_index)
    );

    const htmlParts = [];
    for (const sec of ms.sections || []) {
      const isFront = sec.heading === '题头';
      const isSub = !!sec.subheading;
      const secCls = 'sec-block' + (reading ? (isSub ? ' ra-sub' : isFront ? ' ra-front' : '') : '');
      const paraParts = [];
      for (const p of sec.paragraphs || []) {
        const rp = reading ? p.reading : null;
        if (rp && rp.kind === 'skip') continue;
        const canAnnotate = !ms.is_readonly && p.kind !== 'delete' && p.target_idx != null;
        const hasCmt = cmtByPara.has(sec.id + ':' + p.idx);
        let embedHtml = '';
        const figKey = rp ? rp.fig : p.embed_fig;
        if (figKey && figs[figKey]) {
          const ef = figs[figKey];
          const src = ef.full_src || ef.thumb_src || '';
          if (src) {
            embedHtml = '<div class="inline-fig">'
              + '<div class="inline-fig-bar"><span>' + esc(ef.label) + '</span>'
              + '<button type="button" data-open-fig="' + esc(ef.label) + '">查看大图</button></div>'
              + '<img src="' + esc(src) + '" alt="' + esc(ef.label) + '" loading="eager">'
              + '</div>';
          }
        }
        let inner = '';
        if (rp) {
          inner = '<div class="para-body ra-reading ra-part-' + esc(rp.kind) + '">' + rp.html + '</div>';
        } else if (state.raSourceView && p.reading && !isMarkdownDoc(ms)) {
          inner = '<div class="para-body ra-tex">' + esc(p.reading.tex || p.plain || '') + '</div>';
        } else if (isMarkdownDoc(ms)) {
          const clsBody = p.kind === 'delete'
            ? 'para-body para-body--del'
            : p.kind === 'insert'
              ? 'para-body para-body--ins ra-reading ra-part-text'
              : 'para-body ra-reading ra-part-text';
          inner = '<div class="' + clsBody + '">' + (p.clean_html || p.diff_html || esc(p.plain || '')) + '</div>';
        } else {
          const clsBody = p.kind === 'delete'
            ? 'para-body para-body--del'
            : p.kind === 'insert'
              ? 'para-body para-body--ins'
              : 'para-body';
          inner = '<p class="' + clsBody + '">' + (p.clean_html || p.diff_html || esc(p.plain || '')) + '</p>';
        }
        const tools = !ms.is_readonly
          ? '<div class="scope-tools">'
            + (canAnnotate ? '<button type="button" data-scope="gap" data-sec="' + esc(sec.id) + '" data-pidx="' + p.idx + '">段后插入</button>'
              + '<button type="button" data-scope="linked" data-sec="' + esc(sec.id) + '" data-pidx="' + p.idx + '">关联</button>' : '')
            + '</div>'
          : '';
        const addBtn = canAnnotate
          ? '<button type="button" class="para-add-btn" title="批注本段" data-add-para="' + esc(sec.id) + ':' + p.idx + '">+</button>'
          : '';
        const targetAttr = canAnnotate ? ' data-target-idx="' + p.target_idx + '"' : '';
        paraParts.push(
          '<div class="para-wrap' + (hasCmt ? ' has-comment' : '') + '" data-sec-id="' + esc(sec.id)
          + '" data-sec-key="' + esc(sec.key || '') + '" data-para-idx="' + p.idx
          + '" data-para-kind="' + esc(p.kind || 'equal') + '"' + targetAttr + '>'
          + embedHtml + inner + tools + addBtn + '</div>'
        );
      }
      const secTools = !ms.is_readonly
        ? '<div class="scope-tools">'
          + '<button type="button" data-scope="' + (isFront ? 'title' : 'heading') + '" data-sec="' + esc(sec.id) + '">' + (isFront ? '批注论文标题' : '批注标题') + '</button>'
          + '<button type="button" data-scope="section" data-sec="' + esc(sec.id) + '">批注本节</button>'
          + '<button type="button" data-scope="gap" data-sec="' + esc(sec.id) + '" data-pidx="0">节首插入</button>'
          + '</div>'
        : '';
      htmlParts.push(
        '<article class="' + secCls + '" id="block-' + esc(sec.id) + '" data-sec-block="' + esc(sec.id) + '">'
        + '<div class="sec-head"><h2 class="sec-h-title">' + esc(secDisplayHeading(ms, sec)) + '</h2>' + secTools + '</div>'
        + paraParts.join('')
        + '</article>'
      );
    }
    stream.innerHTML = htmlParts.join('');
    updateDocHeader();
  }

  function updateDocHeader() {
    const ms = currentMs();
    if (!ms) return;
    const titleEl = $('tb-name');
    if (titleEl) titleEl.textContent = ms.curr_name || DATA.project_name || document.title;
    const badgeFigs = $('fl-badge-figs');
    if (badgeFigs) badgeFigs.textContent = (DATA.figures?.length || 0) ? String(DATA.figures.length) : '';
    const texBtn = $('fl-menu-tex');
    const pdfLink = $('fl-menu-pdf');
    const mdBtn = $('fl-menu-md-edit');
    const sepDoc = $('fl-menu-sep-doc');
    const showTex = !isMarkdownDoc(ms) && !!ms.reading_ready;
    const showPdf = !!ms.reading_pdf;
    const showMd = isMarkdownDoc(ms);
    if (texBtn) {
      texBtn.hidden = !showTex;
      texBtn.firstElementChild.textContent = state.raSourceView ? '切换回排版阅读' : '切换到 TeX 源码';
    }
    if (pdfLink) {
      pdfLink.hidden = !showPdf;
      pdfLink.classList.add('ra-pdf-link');
      let top = $('fl-pdf-top');
      if (!top && showPdf) {
        top = document.createElement('a');
        top.className = 'fl-text-btn ra-pdf-link';
        top.id='fl-pdf-top';
        top.textContent = 'PDF';
        top.title = '查看编译后的 PDF 校样';
        top.href = pdfLink.href;
        top.style.textDecoration='none';
        $('fl-btn-search')?.before(top);
      }
      if(top)top.hidden=!showPdf;
    }
    if (mdBtn) mdBtn.hidden = !showMd;
    if (sepDoc) sepDoc.hidden = !(showTex || showPdf || showMd);
  }

  /* ---------------- Comments & Drafts ---------------- */
  function makeTarget(ms, sec, targetType, para) {
    const t = {
      target_type: targetType,
      file: ms.curr_rel,
      content_hash: ms.content_hash,
      section_id: sec ? sec.id : '',
      section_key: sec ? (sec.key || '') : '',
      section_heading: sec ? sec.heading : '',
      quote: '',
    };
    if (para) {
      t.para_index = para.target_idx != null ? para.target_idx : para.idx;
      t.char_start = 0;
      t.char_end = 0;
      t.prefix = '';
      t.suffix = '';
      const raw = para.reading?.html ? (() => { const d = document.createElement('div'); d.innerHTML = para.reading.html; return d.textContent.trim(); })() : (para.plain || '');
      t.quote = raw.slice(0, 240);
    }
    return t;
  }

  function staleAnchor(c, ms) {
    if (!ms || !c) return true;
    if (c.target_type === 'figure') return false;
    if (c.file && c.file !== ms.curr_rel) return true;
    if (c.section_id && !(ms.sections || []).some((s) => s.id === c.section_id)) return true;
    return false;
  }

  function beginScope(target) {
    state.draftTarget = target;
    selectDrawerTab('comments', true);
    renderComposer();
    $('cmt-input')?.focus({ preventScroll: true });
  }

  function renderComposer() {
    const titleEl = $('fl-composer-title');
    const quoteEl = $('fl-composer-quote');
    const t = state.draftTarget;
    if (!t) {
      titleEl.textContent = '全文总评';
      quoteEl.hidden = true;
      quoteEl.textContent = '';
    } else {
      const labelMap = {
        document: '全文总评', title: '批注论文标题', heading: '批注章节标题',
        section: '批注本节 · ' + (t.section_heading || ''),
        gap: '插入位置 · ' + (t.section_heading || ''),
        paragraph: (t.section_heading || '正文') + ' · 第 ' + ((t.para_index || 0) + 1) + ' 段',
        linked: '关联批注（' + (t.points?.length || 1) + ' 处）',
        range: '连续多段批注',
        figure: '图件批注 · ' + (t.figure || ''),
      };
      titleEl.textContent = labelMap[t.target_type] || '批注';
      const q = (t.target_type==='linked'?'':t.quote) || (t.points || []).map((p) => p.quote).filter(Boolean).join('\n—\n');
      const dupFig = t.target_type === 'figure' && q.trim() === (t.figure || '').trim();
      if (q && !dupFig) {
        quoteEl.hidden = false;
        quoteEl.textContent = q;
      } else {
        quoteEl.hidden = true;
      }
    }
    document.querySelectorAll('#fl-intent-row button').forEach((b) => {
      b.classList.toggle('is-active', b.dataset.intent === state.draftIntent);
    });
  }

  function goToAnchor(c, pointIdx = 0) {
    if (!c) return;
    if (c.target_type === 'figure') {
      const idx = (DATA.figures || []).findIndex((f) => f.label === c.figure || f.rel_path === c.file);
      if (idx >= 0) { state.activeFigIdx = idx; switchView('figures'); }
      return;
    }
    if (state.view !== 'review') switchView('review');
    const pt = Array.isArray(c.points) && c.points[pointIdx] ? c.points[pointIdx] : c;
    const block = $('block-' + pt.section_id);
    if (!block) return;
    let targetEl = block;
    if (pt.para_index != null) {
      targetEl = block.querySelector('.para-wrap[data-target-idx="' + pt.para_index + '"]')
        || block.querySelector('.para-wrap[data-para-idx="' + pt.para_index + '"]')
        || block;
    }
    document.querySelectorAll('.para-wrap.is-focused').forEach((n) => n.classList.remove('is-focused'));
    if (targetEl.classList.contains('para-wrap')) targetEl.classList.add('is-focused');
    targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  function renderCommentsList() {
    const listEl = $('fl-cmt-list');
    const cntEl = $('fl-cnt-comments');
    if (cntEl) cntEl.textContent = String(state.comments.length);
    if (!listEl) return;
    const ms = currentMs();
    const resMap = state.resultsMap || {};
    const filtered = state.comments.filter((c) => {
      const res = resMap[c.comment_id];
      if (state.cmtFilter === 'doc') return c.target_type === 'document';
      if (state.cmtFilter === 'section') return c.section_id === state.currentSecId;
      if (state.cmtFilter === 'chapter') return c.section_id && state.currentSecId && c.section_id.split('-')[0] === state.currentSecId.split('-')[0];
      if (state.cmtFilter === 'applied') return res?.resolution === 'applied';
      return true;
    });
    if (!filtered.length) {
      listEl.innerHTML = '<div class="fl-empty">暂无符合条件的批注。在正文划选文字或点击段尾「+」即可新建。</div>';
      return;
    }
    const resLabels = { applied: '已执行', partial: '部分完成', needs_confirm: '待确认', rejected: '已退回' };
    listEl.innerHTML = filtered.slice().reverse().map((c) => {
      const res = resMap[c.comment_id];
      const badge = res?.resolution ? (resLabels[res.resolution] || res.resolution) : '';
      const stale = staleAnchor(c, ms) && res?.resolution !== 'applied';
      return '<article class="fl-cmt-card' + (res?.resolution === 'applied' ? ' is-applied' : '') + '" data-cid="' + esc(c.comment_id) + '">'
        + '<div class="fl-cmt-meta"><span>' + esc(c.section_heading || (c.target_type === 'figure' ? c.figure : '全文'))
        + (c.intent ? ' · ' + esc(c.intent) : '') + '</span>'
        + '<span>' + esc(badge || (stale ? '位置待核对' : (c.created_at || '').slice(5, 16).replace('T', ' '))) + '</span></div>'
        + (c.quote ? '<div class="fl-cmt-quote">' + esc(c.quote.slice(0, 180)) + (c.quote.length > 180 ? '…' : '') + '</div>' : '')
        + '<div class="fl-cmt-body">' + esc(c.body) + '</div>'
        + '<div class="fl-cmt-actions">'
        + (c.target_type !== 'document' ? '<button type="button" class="fl-btn-ghost" data-cmt-loc="' + esc(c.comment_id) + '">定位</button>' : '')
        + '<button type="button" class="fl-btn-ghost" data-cmt-del="' + esc(c.comment_id) + '">删除</button>'
        + '</div></article>';
    }).join('');
  }

  async function apiFetch(url, opt) {
    const fn = window.spvBoardFetch || window.fetch.bind(window);
    return fn(url, opt);
  }

  async function loadLiveComments() {
    state.syncInFlight = true;
    try {
      const res = await apiFetch('/api/comments', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      state.comments = Array.isArray(data.comments) ? data.comments : [];
      state.commentRevision = data.revision || 0;
      state.resultsMap = {};
      for (const r of data.results || []) {
        if (r.comment_id) state.resultsMap[r.comment_id] = r;
      }
      state.syncError = false;
      renderCommentsList();
      renderOutline();
      window.dispatchEvent(new Event('spv-saved-list'));
    } catch (e) {
      state.syncError = true;
    } finally {
      state.syncInFlight = false;
    }
  }

  async function saveCommentsToDisk(nextComments) {
    state.savingDraft = true;
    const statusEl = $('fl-draft-state');
    if (statusEl) statusEl.textContent = '正在保存…';
    try {
      const res = await apiFetch('/api/comments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-SPV-Token': DATA.live.csrf_token },
        body: JSON.stringify({ base_revision: state.commentRevision, comments: nextComments }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || '保存失败');
      state.comments = Array.isArray(data.comments) ? data.comments : nextComments;
      state.commentRevision = data.revision || (state.commentRevision + 1);
      renderCommentsList();
      renderOutline();
      if (!$('paper-stream').dataset.layout || $('paper-stream').dataset.layout==='read') renderPaperStream();
      if (statusEl) statusEl.textContent = '已保存至本机收件箱';
      window.dispatchEvent(new Event('spv-saved-list'));
      return true;
    } catch (e) {
      showToast('保存批注失败：' + e.message, null, null, 4500);
      if (statusEl) statusEl.textContent = '保存失败';
      return false;
    } finally {
      state.savingDraft = false;
    }
  }

  async function submitNewComment() {
    const input = $('cmt-input');
    const body = (input?.value || '').trim();
    if (!body) { showToast('请先输入批注意见', null, null, 2000); input?.focus(); return; }
    const ms = currentMs();
    const base = state.draftTarget || { target_type: 'document', file: ms?.curr_rel || '', content_hash: ms?.content_hash || '' };
    const item = Object.assign({
      comment_id: 'cmt-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6),
      body,
      intent: state.draftIntent || '',
      created_at: new Date().toISOString().slice(0, 19),
    }, base);
    if(item.target_type==='linked'&&item.points?.length===1)Object.assign(item,item.points[0],{target_type:'paragraph',points:undefined})
    const selected=item.points||[item]
    if(selected.some(p=>p.reviewSource)||item.reviewSource){
      item.body='【视图选文 · 仅分析】\n'+body+'\n\n'+selected.map(p=>p.quote).join('\n\n')
      item.quote=selected.map(p=>p.quote).join('\n\n')
    }
    const ok = await saveCommentsToDisk(state.comments.concat([item]));
    if (ok) {
      input.value = '';
      state.draftIntent = '';
      state.draftTarget = null;
      renderComposer();
      showToast('批注已保存', null, null, 2200);
    }
  }

  /* ---------------- Selection Bridge for selection_comments.js & suggestions.js ---------------- */
  window.spvSelection = {
    points(range) {
      const ms = currentMs();
      if (!ms || ms.is_readonly || state.view !== 'review') return [];
      const pieces=window.flPieces?.(range)||[]
      const result = [];
      const secs = new Map((ms.sections || []).map((s) => [s.id, s]));
      if(pieces.some(x=>x.origin)){
        for(const {wrap:w,value,origin} of pieces){
          const sec=secs.get(w.dataset.secId),p=sec?.paragraphs?.find(o=>o.idx===Number(w.dataset.paraIdx))
          if(!p)continue
          const t=makeTarget(ms,sec,'paragraph',p)
          result.push({...t,quote:'【'+(origin||'原文')+'】'+value,reviewSource:origin||'原文',char_start:0,char_end:0})
        }
        return result
      }
      for (const n of document.querySelectorAll('#paper-stream .ra-reading, #paper-stream .ra-tex, #paper-stream .para-body')) {
        if (!range.intersectsNode(n) || n.closest('.para-body--del')) continue;
        const w = n.closest('.para-wrap');
        if (!w) continue;
        const s = secs.get(w.dataset.secId);
        const para = s?.paragraphs?.find((p) => p.idx === Number(w.dataset.paraIdx));
        if (!para || para.kind === 'delete' || para.target_idx == null) continue;
        const frag = document.createRange();
        frag.selectNodeContents(n);
        if (n.contains(range.startContainer)) frag.setStart(range.startContainer, range.startOffset);
        if (n.contains(range.endContainer)) frag.setEnd(range.endContainer, range.endOffset);
        const text = frag.toString();
        const quote = text.trim();
        if (!quote) continue;
        const pre = document.createRange();
        pre.selectNodeContents(n);
        pre.setEnd(frag.startContainer, frag.startOffset);
        const a = pre.toString().length + text.indexOf(quote);
        const b = a + quote.length;
        const full = n.textContent;
        const pt = makeTarget(ms, s, 'paragraph', para);
        Object.assign(pt, {
          quote,
          char_start: a,
          char_end: b,
          prefix: full.slice(Math.max(0, a - 24), a),
          suffix: full.slice(b, b + 24),
        });
        result.push(pt);
      }
      return result;
    },
    open(points, link) {
      if (!points.length) return;
      const first = points[0];
      if (link) {
        const d = state.draftTarget;
        if (d && ['paragraph','range','linked'].includes(d.target_type)) {
          const all = d.points ? d.points.slice() : [{ ...d }];
          for (const p of points) all.push(p);
          d.points = all;
          d.target_type = 'linked';
          beginScope(d);
        } else {
          beginScope(Object.assign({}, first, { target_type: 'linked', points }));
        }
      } else if(points.length>1&&points.some(x=>x.reviewSource)){
        beginScope({...first,target_type:'linked',points})
      } else if (points.length === 1) {
        beginScope(first);
      } else {
        beginScope(Object.assign({}, first, {
          target_type: 'range',
          points: [first, points[points.length - 1]],
          quote: points.map((p) => p.quote).join('\n\n'),
          char_start: 0,
          char_end: 0,
        }));
      }
    },
  };

  window.spvTodoBridge = {
    sync: () => loadLiveComments(),
    ready: () => !(state.syncInFlight || state.syncPending || state.syncError || state.savingDraft),
    revision: () => state.commentRevision,
    content: () => currentMs()?.content_hash,
    locate: (id, point = 0) => {
      const c = state.comments.find((z) => z.comment_id === id);
      if (!c) return false;
      goToAnchor(c, point);
      return true;
    },
  };

  /* ---------------- Secondary Views: Figures, History, Files ---------------- */
  function renderFiguresView() {
    const figs = DATA.figures || [];
    const list = $('fl-fig-list');
    const stage = $('fl-fig-stage');
    const meta = $('fl-figs-meta');
    if (meta) meta.textContent = '共 ' + figs.length + ' 幅图件';
    if (!figs.length) {
      list.innerHTML = '';
      stage.innerHTML = '<div class="fl-empty">当前项目未检测到图件。</div>';
      return;
    }
    if (state.activeFigIdx >= figs.length) state.activeFigIdx = 0;
    list.innerHTML = figs.map((f, i) =>
      '<button type="button" class="fl-fig-item' + (i === state.activeFigIdx ? ' is-active' : '') + '" data-fig-idx="' + i + '">'
      + esc(f.label || f.name) + '</button>'
    ).join('');
    const cur = figs[state.activeFigIdx];
    const src = cur.full_src || cur.thumb_src || '';
    stage.innerHTML = '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;gap:8px;flex-wrap:wrap">'
      + '<div><strong>' + esc(cur.label || cur.name) + '</strong><div style="font-size:12px;color:var(--fl-muted)">' + esc(cur.rel_path || '') + '</div></div>'
      + '<button type="button" class="fl-btn" id="fl-fig-cmt-btn">批注此图</button></div>'
      + (src ? '<img class="fl-fig-img" src="' + esc(src) + '" alt="' + esc(cur.label || cur.name) + '">' : '<div class="fl-empty">该图件暂不可预览。</div>');
    $('fl-fig-cmt-btn')?.addEventListener('click', () => {
      switchView('review');
      beginScope({ target_type: 'figure', file: cur.rel_path || '', figure: cur.label || cur.name, quote: cur.label || cur.name });
    });
  }

  function renderHistoryView() {
    const body = $('fl-history-body');
    const hist = DATA.history?.entries || DATA.timeline || [];
    if (!hist.length) {
      body.textContent='正在读取历史版本…';
      window.spvPost22('reader-catalog').then(c=>{
       body.replaceChildren();const btn=document.createElement('button');btn.className='fl-btn';btn.textContent='查看版本与候选路线';btn.onclick=()=>{switchView('review');window.spvReaderMode('history')};body.append(btn)
       for(let v of c.versions.filter(x=>x.major||x.id===c.version).reverse()){const row=document.createElement('p');row.className='fl-timeline-item';row.textContent=v.tag+(v.id===c.version?' · 当前版':'')+(v.parent?' · 来自 '+c.versions[v.parent-1].tag:'')+' · '+v.label+'　'+v.at;body.append(row)}
       for(let x of c.options){let r=document.createElement('p');r.textContent=(x.reference?'只读基线 · ':'候选 · ')+x.title;body.append(r)}
      }).catch(e=>body.textContent=e.message);
      return;
    }
    body.innerHTML = hist.slice().reverse().map((h) =>
      '<div class="fl-timeline-item"><strong>' + esc(h.title || h.version || h.id || '历史版本') + '</strong>'
      + '<div style="font-size:12px;color:var(--fl-muted);margin:3px 0">' + esc(h.date || h.at || '') + '</div>'
      + '<div style="font-size:13px">' + esc(h.summary || h.note || '') + '</div></div>'
    ).join('');
  }

  function renderFilesView() {
    const body = $('fl-files-body');
    const files = DATA.files || DATA.inventory || [];
    if (!files.length) {
      body.textContent='正在读取工作文件…';
      window.spvPost22('reader-catalog').then(c=>{
       body.innerHTML='<h3>版本管理中的文件</h3><table class="fl-table"><tbody>'+Object.values(c.files).map(n=>'<tr><td>'+esc(n)+'</td><td>V'+esc(c.version)+'</td></tr>').join('')+'</tbody></table>'
      }).catch(e=>body.textContent=e.message);
      return;
    }
    body.innerHTML = '<table class="fl-table"><thead><tr><th>文件</th><th>类别</th><th>大小</th><th>状态</th></tr></thead><tbody>'
      + files.slice(0, 200).map((f) =>
        '<tr><td>' + esc(f.rel_path || f.name || '') + '</td><td>' + esc(f.category || f.role || '-') + '</td><td>'
        + esc(f.size_human || f.size || '-') + '</td><td>' + esc(f.status || (f.active ? '主源' : '常规')) + '</td></tr>'
      ).join('') + '</tbody></table>';
  }

  /* ---------------- Todo & Version Drawer Panes ---------------- */
  function renderTodoSummary() {
    const box = $('fl-todo-summary');
    if (!box) return;
    const open = state.comments.filter((c) => state.resultsMap[c.comment_id]?.resolution !== 'applied');
    const cntEl = $('fl-cnt-todo');
    if (cntEl) cntEl.textContent = open.length ? String(open.length) : '';
    if (!open.length) {
      box.innerHTML = '<div class="fl-empty">当前没有未执行的待办批注。</div>';
      return;
    }
    box.innerHTML = open.map((c) =>
      '<div class="fl-cmt-card"><div class="fl-cmt-meta"><span>' + esc(c.section_heading || '全文') + '</span>'
      + '<button type="button" class="fl-btn-ghost" data-cmt-loc="' + esc(c.comment_id) + '">定位</button></div>'
      + '<div class="fl-cmt-body">' + esc(c.body) + '</div></div>'
    ).join('');
  }

  async function refreshVersionPane() {
    const box = $('fl-version-list');
    if (!box || !window.spvPost22) return;
    try {
      const cat = await window.spvPost22('reader-catalog');
      const vers = cat.versions || [];
      if (!vers.length) {
        box.innerHTML = '<div class="fl-empty">当前仅初版。采纳修改或保存后将自动生成版本脉络。</div>';
        return;
      }
      box.innerHTML = vers.slice().reverse().map((v) => {
        const isCur = v.id === cat.version;
        const sub = (v.parent ? '来自 V' + esc(v.parent) + ' · ' : '') + esc((v.at || '').slice(5, 16));
        return '<button type="button" class="fl-ver-row' + (isCur ? ' is-current' : '') + '" data-ver-open="' + esc(v.id) + '">'
          + '<span class="fl-ver-dot"></span>'
          + '<span class="fl-ver-main"><span class="fl-ver-title">' + esc(v.tag || ('V' + v.id)) + ' · ' + esc(v.label || '')
          + (isCur ? '<span class="fl-ver-now">当前</span>' : '') + '</span>'
          + '<span class="fl-ver-time">' + sub + '</span></span></button>';
      }).join('');
      box.onclick = (e) => {
        if (e.target.closest('[data-ver-open]')) window.spvReaderMode?.('history');
      };
    } catch (e) {
      box.innerHTML = '<div class="fl-empty">点击上方「打开历史版本」查看完整修订历史与恢复。</div>';
    }
  }

  /* ---------------- Full-Text Search ---------------- */
  function runSearch(q) {
    document.querySelectorAll('#paper-stream .para-wrap.is-search-hit').forEach((n) => n.classList.remove('is-search-hit'));
    state.searchHits = [];
    state.searchIdx = -1;
    const term = (q || '').trim().toLowerCase();
    const cnt = $('fl-search-cnt');
    if (!term) { if (cnt) cnt.textContent = ''; return; }
    for (const w of document.querySelectorAll('#paper-stream .para-wrap')) {
      if (w.textContent.toLowerCase().includes(term)) {
        w.classList.add('is-search-hit');
        state.searchHits.push(w);
      }
    }
    if (cnt) cnt.textContent = state.searchHits.length ? ('1 / ' + state.searchHits.length) : '0 处';
    if (state.searchHits.length) jumpSearch(0);
  }
  function jumpSearch(delta) {
    if (!state.searchHits.length) return;
    state.searchIdx = (state.searchIdx + delta + state.searchHits.length) % state.searchHits.length;
    const el = state.searchHits[state.searchIdx];
    el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    const cnt = $('fl-search-cnt');
    if (cnt) cnt.textContent = (state.searchIdx + 1) + ' / ' + state.searchHits.length;
  }

  /* ---------------- Ctrl+K Command Palette ---------------- */
  function buildCommands() {
    const ms = currentMs();
    const cmds = [
      { label: '切换到 白天纸感 主题', cat: '主题', run: () => setTheme('day') },
      { label: '切换到 护眼暖米黄 主题', cat: '主题', run: () => setTheme('sepia') },
      { label: '切换到 夜晚深炭 主题', cat: '主题', run: () => setTheme('night') },
      { label: '切换 专注阅读模式', cat: '视图', run: () => setFocusMode(!state.focus) },
      { label: '打开 批注栏', cat: '右侧栏', run: () => selectDrawerTab('comments', true) },
      { label: '打开 AI 改稿建议', cat: '右侧栏', run: () => selectDrawerTab('ai', true) },
      { label: '打开 待办批注批量分发', cat: '右侧栏', run: () => $('ra-todo')?.click() },
      { label: '打开 历史版本', cat: '版本', run: () => window.spvReaderMode?.('history') },
      { label: '打开 批量任务（全文翻译 / 引用体检）', cat: '任务', run: () => $('spv-batch')?.click() },
      { label: '查看 正文审阅', cat: '导航', run: () => switchView('review') },
      { label: '查看 图件演进', cat: '导航', run: () => switchView('figures') },
      { label: '查看 历代脉络', cat: '导航', run: () => switchView('history') },
      { label: '多文件审阅与归档', cat: '导航', run: () => switchView('files') },
      { label: '全文检索', cat: '工具', run: () => setSearch(true) },
      { label: '导出批注与智能体指令', cat: '导出', run: () => openExportDialog() },
    ];
    if (!isMarkdownDoc(ms) && ms?.reading_ready) {
      cmds.push({ label: state.raSourceView ? '切回 排版阅读' : '切至 TeX 源码视图', cat: '阅读', run: () => toggleTeXMode() });
    }
    if (isMarkdownDoc(ms)) {
      cmds.push({ label: '打开 Markdown 全文编辑', cat: '编辑', run: () => $('ra-md-edit')?.click() });
    }
    for (const s of (ms?.sections || [])) {
      cmds.push({
        label: '跳转章节：' + secDisplayHeading(ms, s),
        cat: '目录',
        run: () => { switchView('review'); $('block-' + s.id)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); },
      });
    }
    return cmds;
  }

  function setSearch(open) {
    const bar=$('fl-search-bar'), field=$('fl-search-input'), scroll=$('reader-scroll');
    if(open) {
      if(bar.hidden)state.searchStart=scroll.scrollTop;
      bar.hidden=false;field.focus({preventScroll:true});
    }else{
      field.value='';runSearch('');bar.hidden=true;
      if(state.searchStart!=null)scroll.scrollTo({top:state.searchStart,behavior:'instant'});
      state.searchStart=null;
      $('fl-btn-search').focus({preventScroll:true});
    }
    $('fl-btn-search').setAttribute('aria-pressed',String(open));
  }

  function openCmdPalette() {
    const dlg = $('fl-cmd-dialog');
    const inp = $('fl-cmd-input');
    const list = $('fl-cmd-list');
    if (!dlg || !inp || !list) return;
    $('fl-cmd-exit').onclick=()=>dlg.close();
    dlg.onclick=e=>{
      if(e.target!==dlg)return;
      const r=dlg.getBoundingClientRect();
      if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)dlg.close();
    };
    const all = buildCommands();
    let activeIdx = 0;
    let shown = all;
    function draw() {
      const q = inp.value.trim().toLowerCase();
      shown = q ? all.filter((c) => (c.label + ' ' + c.cat).toLowerCase().includes(q)) : all;
      if (activeIdx >= shown.length) activeIdx = 0;
      list.innerHTML = shown.map((c, i) =>
        '<button type="button" class="fl-cmd-item' + (i === activeIdx ? ' is-selected' : '') + '" data-cmd-idx="' + i + '">'
        + '<span>' + esc(c.label) + '</span><span class="fl-cmd-cat">' + esc(c.cat) + '</span></button>'
      ).join('') || '<div class="fl-empty">未找到匹配命令</div>';
    }
    inp.value = '';
    draw();
    inp.oninput = () => { activeIdx = 0; draw(); };
    inp.onkeydown = (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); activeIdx = (activeIdx + 1) % Math.max(1, shown.length); draw(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); activeIdx = (activeIdx - 1 + Math.max(1, shown.length)) % Math.max(1, shown.length); draw(); }
      else if (e.key === 'Enter' && shown[activeIdx]) { e.preventDefault(); dlg.close(); shown[activeIdx].run(); }
    };
    list.onclick = (e) => {
      const b = e.target.closest('[data-cmd-idx]');
      if (!b) return;
      const item = shown[Number(b.dataset.cmdIdx)];
      dlg.close();
      item?.run();
    };
    if (!dlg.open) dlg.showModal();
    inp.focus();
  }

  function toggleTeXMode() {
    state.raSourceView = !state.raSourceView;
    renderOutline();
    renderPaperStream();
    showToast(state.raSourceView ? '已切换至 TeX 源码视图' : '已切换回学术排版视图', null, null, 1800);
  }

  function openExportDialog() {
    const dlg = $('fl-export-dialog');
    const pre = $('fl-export-preview');
    const jsonStr = JSON.stringify({ revision: state.commentRevision, comments: state.comments }, null, 2);
    if (pre) pre.textContent = jsonStr;
    if (dlg && !dlg.open) dlg.showModal();
  }

  /* ---------------- Live Polling & Quiet Queue/MD-Sync Status ---------------- */
  async function poll23() {
    if (state.pollInFlight || document.hidden) return;
    state.pollInFlight = true;
    try {
      const res = await fetch('/api/ping', { cache: 'no-store' });
      if (res.ok) {
        const d = await res.json();
        if (d.rev_token && d.rev_token !== state.liveRevToken) {

          const stRes = await fetch('/api/state', { cache: 'no-store' });
          if (stRes.ok) {
            const fresh = await stRes.json();
            state.liveRevToken=d.rev_token;
            DATA = fresh;
            window.flReadHead?.();
            if(state.drawerTab==='version')refreshVersionPane();
            window.raCurrentHash = fresh.manuscripts?.[0]?.content_hash || '';
            renderOutline();
            renderPaperStream();
            renderCommentsList();
          }
        }
      }
      // Quiet status pill check (AI queue + MD auto-sync)
      const qRes = await fetch('/api/ai', { cache: 'no-store' });
      if (qRes.ok) {
        const ai = await qRes.json();
        window.flCheckSequence?.(ai.cursorSeq);
        const openAi = (ai.items || []).filter((x) => x.status === 'open').length;
        const aiCnt = $('fl-cnt-ai');
        if (aiCnt) aiCnt.textContent = openAi ? String(openAi) : '';
        const pill = $('fl-live-pill');
        const txt = $('fl-live-text');
        const running = ai.queue?.running || 0;
        const pending = ai.queue?.pending || 0;
        if (running || pending) {
          pill?.classList.add('is-busy');
          pill?.classList.remove('is-err');
          if (txt) txt.textContent = '生成中 ' + running + (pending ? ' · 排队 ' + pending : '');
        } else if (ai.md_sync?.pending) {
          pill?.classList.add('is-busy');
          if (txt) txt.textContent = '同步 MD…';
        } else {
          pill?.classList.remove('is-busy', 'is-err');
          if (txt) txt.textContent = '实时';
        }
      }
    } catch (e) {
      $('fl-live-pill')?.classList.add('is-err');
      const txt = $('fl-live-text');
      if (txt) txt.textContent = '重连中';
    } finally {
      state.pollInFlight = false;
    }
  }
  window.spvRefresh23 = async function () {
    while (state.pollInFlight) await new Promise((r) => setTimeout(r, 50));
    state.liveRevToken = '';
    await poll23();
  };

  /* ---------------- Popover Helpers ---------------- */
  function togglePopover(popId, anchorBtn) {
    const pop = $(popId);
    if (!pop) return;
    const willOpen = pop.hidden;
    document.querySelectorAll('.fl-popover').forEach((p) => { p.hidden = true; });
    if (!willOpen) return;
    const r = anchorBtn.getBoundingClientRect();
    pop.style.top = (r.bottom + 6) + 'px';
    pop.style.right = Math.max(8, window.innerWidth - r.right) + 'px';
    pop.style.left = 'auto';
    pop.hidden = false;
  }

  /* ---------------- Wire Events ---------------- */
  function bindEvents() {
    setTheme(getTheme());
    setTocOpen(state.tocOpen);
    setDrawerOpen(state.drawerOpen);

    // Rail navigation
    document.querySelectorAll('.fl-rail-btn[data-view]').forEach((b) => {
      b.addEventListener('click', () => switchView(b.dataset.view));
    });
    $('fl-btn-toc')?.addEventListener('click', () => setTocOpen(!state.tocOpen));
    $('fl-btn-theme')?.addEventListener('click', cycleTheme);
    $('fl-btn-focus')?.addEventListener('click', () => setFocusMode(!state.focus));

    // Topbar actions
    $('fl-btn-search')?.addEventListener('click',()=>setSearch($('fl-search-bar').hidden));
    window.addEventListener('keydown',e=>{
      if(e.key!=='Escape'||e.isComposing||e.keyCode===229)return;
      const dlg=$('fl-cmd-dialog');
      if(dlg.open){e.preventDefault();e.stopImmediatePropagation();dlg.close();return}
      if(document.querySelector('dialog[open],.fl-popover:not([hidden])'))return;
      if(!$('fl-search-bar').hidden){e.preventDefault();e.stopImmediatePropagation();setSearch(false)}
    },true);
    $('fl-search-input')?.addEventListener('input', (e) => runSearch(e.target.value));
    $('fl-search-prev')?.addEventListener('click', () => jumpSearch(-1));
    $('fl-search-next')?.addEventListener('click', () => jumpSearch(1));
    $('fl-search-close')?.addEventListener('click',()=>setSearch(false));
    $('fl-btn-type')?.addEventListener('click', (e) => {
      e.stopPropagation();
      syncTypePopover();
      togglePopover('fl-type-popover', e.currentTarget);
    });
    $('fl-btn-more')?.addEventListener('click', (e) => {
      e.stopPropagation();
      togglePopover('fl-more-popover', e.currentTarget);
    });
    $('fl-btn-cmd')?.addEventListener('click', openCmdPalette);
    $('btn-toggle-rail')?.addEventListener('click', () => setDrawerOpen(!state.drawerOpen));
    $('fl-live-pill')?.addEventListener('click', () => selectDrawerTab('ai', true));

    // Typography popover controls
    $('fl-pop-theme')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-set-theme]');
      if (b) setTheme(b.dataset.setTheme);
    });
    $('fl-fs-dec')?.addEventListener('click', () => setFontSize(getFontSize() - 1));
    $('fl-fs-inc')?.addEventListener('click', () => setFontSize(getFontSize() + 1));
    $('fl-pop-font')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-set-font]');
      if (!b) return;
      document.documentElement.setAttribute('data-body-font', b.dataset.setFont);
      try { localStorage.setItem('foliolab-font', b.dataset.setFont); } catch (ex) {}
      syncTypePopover();
    });
    $('fl-pop-density')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-set-density]');
      if (!b) return;
      if (b.dataset.setDensity === 'normal') document.documentElement.removeAttribute('data-density');
      else document.documentElement.setAttribute('data-density', b.dataset.setDensity);
      try { localStorage.setItem('foliolab-density', b.dataset.setDensity); } catch (ex) {}
      syncTypePopover();
    });
    $('fl-pop-measure')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-set-measure]');
      if (!b) return;
      if (b.dataset.setMeasure === 'normal') document.documentElement.removeAttribute('data-measure');
      else document.documentElement.setAttribute('data-measure', 'wide');
      try { localStorage.setItem('foliolab-measure', b.dataset.setMeasure); } catch (ex) {}
      syncTypePopover();
    });

    // Overflow menu actions
    $('fl-menu-tex')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; toggleTeXMode(); });
    $('fl-menu-md-edit')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; $('ra-md-edit')?.click(); });
    $('fl-menu-batch')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; $('spv-batch')?.click(); });
    $('fl-menu-history')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; window.spvReaderMode?.('history'); });
    $('fl-menu-todo')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; $('ra-todo')?.click(); });
    $('fl-menu-export')?.addEventListener('click', () => { $('fl-more-popover').hidden = true; openExportDialog(); });
    $('fl-menu-refresh')?.addEventListener('click', async () => { $('fl-more-popover').hidden = true; await window.spvRefresh23(); showToast('已同步最新磁盘文稿', null, null, 1800); });

    // Close popovers on outside click
    document.addEventListener('click', (e) => {
      if (!e.target.closest('.fl-popover, #fl-btn-type, #fl-btn-more')) {
        document.querySelectorAll('.fl-popover').forEach((p) => { p.hidden = true; });
      }
    });

    // Right drawer tabs
    document.querySelectorAll('.fl-drawer-tab').forEach((b) => {
      b.addEventListener('click', () => selectDrawerTab(b.dataset.drawerTab, true));
    });
    $('fl-open-todo-modal')?.addEventListener('click', () => $('ra-todo')?.click());
    $('fl-ver-open-history')?.addEventListener('click', () => window.spvReaderMode?.('history'));
    $('fl-ver-open-batch')?.addEventListener('click', () => $('spv-batch')?.click());

    // TOC click
    $('fl-toc-list')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-toc-sec]');
      if (!b) return;
      state.currentSecId = b.dataset.tocSec;
      renderOutline();
      $('block-' + b.dataset.tocSec)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      if (window.innerWidth <= 1080) setTocOpen(false);
    });

    // Paper stream clicks (add para comment, scope tools, open figure)
    $('paper-stream')?.addEventListener('click', (e) => {
      const figBtn = e.target.closest('[data-open-fig]');
      if (figBtn) {
        const idx = (DATA.figures || []).findIndex((f) => f.label === figBtn.dataset.openFig);
        if (idx >= 0) { state.activeFigIdx = idx; switchView('figures'); }
        return;
      }
      const ms = currentMs();
      if (!ms) return;
      const add = e.target.closest('[data-add-para]');
      if (add) {
        const [sid, pidx] = add.dataset.addPara.split(':');
        const sec = (ms.sections || []).find((s) => s.id === sid);
        const para = sec?.paragraphs?.find((p) => p.idx === Number(pidx));
        if (sec && para) beginScope(makeTarget(ms, sec, 'paragraph', para));
        return;
      }
      const sc = e.target.closest('[data-scope]');
      if (sc) {
        const sec = (ms.sections || []).find((s) => s.id === sc.dataset.sec);
        const para = sc.dataset.pidx != null ? sec?.paragraphs?.find((p) => p.idx === Number(sc.dataset.pidx)) : null;
        if (sec) {
          const t = makeTarget(ms, sec, sc.dataset.scope, para);
          if (sc.dataset.scope === 'linked' && para) {
            window.spvSelection.open([t], true);
          } else {
            beginScope(t);
          }
        }
      }
    });

    // Selection pill clicks (comments & link)
    $('sel-pill')?.addEventListener('mousedown', (e) => {
      const b = e.target.closest('button');
      if (!b || b.id === 'ra-selection' || b.id === 'fl-tr-pick') return;
      e.preventDefault();
      e.stopPropagation();
      const s = window.getSelection();
      if (!s?.rangeCount || s.isCollapsed) return;
      const pts = window.spvSelection.points(s.getRangeAt(0));
      $('sel-pill').style.display = 'none';
      if (pts.length) window.spvSelection.open(pts, b.id === 'link-selection');
    });

    // Annotation filters & composer
    $('fl-cmt-filters')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-cmt-filter]');
      if (!b) return;
      state.cmtFilter = b.dataset.cmtFilter;
      document.querySelectorAll('#fl-cmt-filters [data-cmt-filter]').forEach((x) => x.classList.toggle('is-active', x === b));
      renderCommentsList();
    });
    $('fl-btn-doc-cmt')?.addEventListener('click', () => {
      const ms = currentMs();
      beginScope({ target_type: 'document', file: ms?.curr_rel || '', content_hash: ms?.content_hash || '' });
    });
    $('fl-composer-reset')?.addEventListener('click', () => {
      state.draftTarget = null;
      state.draftIntent = '';
      renderComposer();
    });
    $('fl-intent-row')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-intent]');
      if (!b) return;
      state.draftIntent = state.draftIntent === b.dataset.intent ? '' : b.dataset.intent;
      renderComposer();
    });
    $('fl-btn-save-cmt')?.addEventListener('click', submitNewComment);
    $('cmt-input')?.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); submitNewComment(); }
    });
    $('fl-cmt-list')?.addEventListener('click', async (e) => {
      const loc = e.target.closest('[data-cmt-loc]');
      if (loc) {
        const c = state.comments.find((z) => z.comment_id === loc.dataset.cmtLoc);
        goToAnchor(c);
        return;
      }
      const del = e.target.closest('[data-cmt-del]');
      if (del) {
        const next = state.comments.filter((z) => z.comment_id !== del.dataset.cmtDel);
        await saveCommentsToDisk(next);
      }
    });
    $('fl-todo-summary')?.addEventListener('click', (e) => {
      const loc = e.target.closest('[data-cmt-loc]');
      if (loc) {
        const c = state.comments.find((z) => z.comment_id === loc.dataset.cmtLoc);
        goToAnchor(c);
      }
    });

    // Figures list click
    $('fl-fig-list')?.addEventListener('click', (e) => {
      const b = e.target.closest('[data-fig-idx]');
      if (!b) return;
      state.activeFigIdx = Number(b.dataset.figIdx);
      renderFiguresView();
    });

    // Export modal controls
    $('fl-export-close')?.addEventListener('click', () => $('fl-export-dialog')?.close());
    $('fl-copy-json')?.addEventListener('click', async () => {
      await navigator.clipboard.writeText($('fl-export-preview').textContent);
      showToast('已复制批注 JSON', null, null, 2000);
    });
    $('fl-copy-prompt')?.addEventListener('click', async () => {
      const msg = '请读取本机批注收件箱（版本 ' + state.commentRevision + '，共 ' + state.comments.length + ' 条），按批注逐条提出修改建议并在看板提交候选。';
      await navigator.clipboard.writeText(msg);
      showToast('已复制智能体指令', null, null, 2200);
    });
    $('fl-dl-json')?.addEventListener('click', () => {
      const blob = new Blob([$('fl-export-preview').textContent], { type: 'application/json' });
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'foliolab_comments.json';
      a.click();
    });

    // Scroll progress & active section tracking
    const scrollEl = $('reader-scroll');
    let scrollTick = null;
    scrollEl?.addEventListener('scroll', () => {
      const max = Math.max(1, scrollEl.scrollHeight - scrollEl.clientHeight);
      const pct = Math.min(100, Math.max(0, (scrollEl.scrollTop / max) * 100));
      const fill = $('fl-progress-fill');
      if (fill) fill.style.width = pct.toFixed(1) + '%';
      clearTimeout(scrollTick);
      scrollTick = setTimeout(() => {
        const topY = scrollEl.getBoundingClientRect().top + 60;
        let cur = '';
        for (const art of document.querySelectorAll('#paper-stream .sec-block')) {
          if (art.getBoundingClientRect().top <= topY) cur = art.dataset.secBlock;
        }
        if (cur && cur !== state.currentSecId) {
          state.currentSecId = cur;
          renderOutline();
        }
      }, 90);
    }, { passive: true });

    // Global shortcuts
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openCmdPalette();
        return;
      }
      if (e.key === 'Escape') {
        document.querySelectorAll('.fl-popover').forEach((p) => { p.hidden = true; });
        if (!document.querySelector('dialog[open]') && state.focus) setFocusMode(false);
        return;
      }
      if (e.target.matches('input,textarea,select,[contenteditable]')) return;
      if (e.key === '/') {
        e.preventDefault();
        setSearch(true);
      } else if (e.altKey && ['1', '2', '3', '4'].includes(e.key)) {
        e.preventDefault();
        switchView(['review', 'figures', 'history', 'files'][Number(e.key) - 1]);
      }
    });
  }

  /* ---------------- Adopt Unified.js Subbar & Suggestions.js Panel ---------------- */
  function adoptPluginWidgets() {
    // Move #spv22-tools & #spv22-state into clean conditional subbar (#fl-ab-bar)
    const abBar = $('fl-ab-bar');
    const syncSubbar = () => {
      const tools = $('spv22-tools');
      const st = $('spv22-state');
      if (tools && abBar && tools.parentElement !== abBar) abBar.append(tools);
      if (st && abBar && st.parentElement !== abBar) abBar.append(st);
      if (abBar) {
        const visible = (tools && !tools.hidden) || (st && st.textContent.trim().length > 0);
        if (abBar.hidden !== !visible) abBar.hidden = !visible;
      }
    };
    syncSubbar();
    const obs = new MutationObserver(syncSubbar);
    const tb = $('spv2-toolbar');
    if (tb) obs.observe(tb, { childList: true, subtree: true, attributes: true });
    if (abBar) obs.observe(abBar, { childList: true, subtree: true, attributes: true, characterData: true });

    // Adopt #ra-panel into unified drawer AI pane
    const adoptRa = () => {
      const ra = $('ra-panel');
      const host = $('folio-pane-ai');
      if (ra && host && ra.parentElement !== host) {
        host.append(ra);
      }
    };
    adoptRa();
    new MutationObserver(adoptRa).observe($('view-review'), { childList: true });
  }

  /* ---------------- Boot ---------------- */
  renderOutline();
  renderPaperStream();
  renderComposer();
  bindEvents();
  loadLiveComments();
  window.addEventListener('load', () => {
    adoptPluginWidgets();
    setTimeout(poll23, 800);
  });
  setInterval(poll23, 3000);
})();
