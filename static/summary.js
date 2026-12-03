(function () {
  const form = document.getElementById('items-form');
  const store = (k, v) => { try { sessionStorage.setItem(k, v); } catch (e) {} };
  const load = (k) => { try { return sessionStorage.getItem(k); } catch (e) { return null; } };
  const openKey = `curator:${window.SUMMARY.wid}:open-sections`;
  const secs = Array.from(document.querySelectorAll('.sec'));

  // "Other data" sections load their rows the first time they are opened
  function loadBody(sec) {
    const body = sec.querySelector('.sec-body[data-load]');
    if (!body || body.dataset.loaded) return;
    body.dataset.loaded = '1';
    fetch(body.dataset.load, {cache: 'no-store'}).then(r => r.text()).then(html => { body.innerHTML = html; update(); })
      .catch(() => { body.innerHTML = '<p class="flash flash-danger">Could not load this section. Reload the page.</p>'; });
  }
  function setOpen(sec, open) {
    if (open) loadBody(sec);
    sec.classList.toggle('collapsed', !open);
    const t = sec.querySelector('.sec-toggle');
    t.textContent = open ? '▾' : '▸';
    t.setAttribute('aria-expanded', String(open));
  }
  function saveOpen() { store(openKey, JSON.stringify(secs.filter(s => !s.classList.contains('collapsed')).map(s => s.id))); }

  const saved = JSON.parse(load(openKey) || 'null');
  if (saved) secs.forEach(s => setOpen(s, saved.includes(s.id)));
  if (location.hash) { const s = document.getElementById(location.hash.slice(1)); if (s && s.classList.contains('sec')) setOpen(s, true); }

  secs.forEach(sec => sec.querySelector('.sec-head').addEventListener('click', e => {
    if (e.target.closest('a, label, input')) return;
    setOpen(sec, sec.classList.contains('collapsed'));
    saveOpen();
  }));
  document.querySelectorAll('.summary-nav a[href^="#"]').forEach(a => a.addEventListener('click', () => {
    const s = document.getElementById(a.getAttribute('href').slice(1));
    if (s) { setOpen(s, true); saveOpen(); }
  }));
  document.getElementById('expand-all').addEventListener('click', () => { secs.forEach(s => setOpen(s, true)); saveOpen(); });
  document.getElementById('collapse-all').addEventListener('click', () => { secs.forEach(s => setOpen(s, false)); saveOpen(); });

  const boxes = () => Array.from(form.querySelectorAll('input[name="keys"]'));
  const btn = document.getElementById('delete-btn');
  const info = document.getElementById('sel-info');
  function update() {
    const n = boxes().filter(b => b.checked).length;
    btn.disabled = n === 0;
    info.textContent = n ? `${n} selected` : '';
    document.querySelectorAll('[data-select-section]').forEach(all => {
      const own = Array.from(all.closest('.sec').querySelectorAll('input[name="keys"]'));
      const c = own.filter(b => b.checked).length;
      all.checked = own.length > 0 && c === own.length;
      all.indeterminate = c > 0 && c < own.length;
    });
  }
  form.addEventListener('change', e => {
    if (e.target.matches('[data-select-section]')) {
      e.target.closest('.sec').querySelectorAll('input[name="keys"]').forEach(b => { b.checked = e.target.checked; });
    }
    update();
  });
  // Range selection: tick (or untick) one entry, then Shift-click or Shift+Enter another entry in the same section
  // to give every entry between them the same state. Enter alone toggles the focused entry.
  let anchor = null;
  const isKey = el => el && el.matches && el.matches('input[name="keys"]');
  function applyRange(box, state) {
    if (!anchor || !anchor.isConnected || anchor === box) return false;
    const sec = box.closest('.sec');
    if (anchor.closest('.sec') !== sec) return false;
    const own = Array.from(sec.querySelectorAll('input[name="keys"]'));
    const a = own.indexOf(anchor), b = own.indexOf(box);
    if (a < 0 || b < 0) return false;
    own.slice(Math.min(a, b), Math.max(a, b) + 1).forEach(x => { x.checked = state; });
    update();
    return true;
  }
  form.addEventListener('mousedown', e => {
    if (e.shiftKey && isKey(e.target)) e.preventDefault();            // no text selection across the rows
  });
  form.addEventListener('click', e => {
    if (!isKey(e.target)) return;
    if (e.shiftKey && anchor) applyRange(e.target, anchor.checked);  // the range takes the first row's state
    anchor = e.target;
  });
  form.addEventListener('keydown', e => {
    if (e.key !== 'Enter' || !isKey(e.target)) return;
    e.preventDefault();                                              // never submit the form from a tick box
    if (!(e.shiftKey && anchor && applyRange(e.target, anchor.checked))) {
      e.target.checked = !e.target.checked;
      update();
    }
    anchor = e.target;
  });

  form.addEventListener('click', e => {
    const tick = e.target.closest('[data-tick-before]');
    if (!tick) return;
    const sec = tick.closest('.sec'), upto = sec.querySelector('[data-tick-date]').value;
    if (!upto) return;
    sec.querySelectorAll('tr[data-date]').forEach(tr => {
      const box = tr.querySelector('input[name="keys"]');
      if (box && tr.dataset.date && tr.dataset.date <= upto) box.checked = true;
    });
    update();
  });
  form.addEventListener('submit', e => {
    const by = e.submitter;
    if (by && by.getAttribute('formaction')) return;          // Restore
    const n = boxes().filter(b => b.checked).length;
    if (!confirm(`Delete ${n} item(s) from the working copy?\n\nThe original upload is not changed, and deleted items can be restored.`)) e.preventDefault();
  });
  update();
})();
