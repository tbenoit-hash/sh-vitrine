/* SH Développement : choix des voyageurs (adultes, enfants, âge de chaque enfant).
   Remplace le simple champ « nombre de voyageurs ». Balisage :
     <div data-guestpicker data-max="6" data-min="1">
       <button type="button" data-gp-trigger> … <span data-gp-disp data-empty="Qui vient ?"></span></button>
       <input type="hidden" data-gp-guests name|id=…>   nombre total (adultes + enfants)
       <input type="hidden" data-gp-ages   name|id=…>   âges « 6-10 » (x = âge pas encore choisi)
     </div>
   data-min="1" : il y a toujours au moins un adulte (fiche logement). Absent : champ vide possible (recherche).
   Les champs cachés émettent « change ». Le moteur de paiement Hostaway lit ces âges
   dans l'adresse (?numberOfGuests=4&ages=6-10). */
(function () {
  'use strict';
  if (window.__shGuests) return; window.__shGuests = true;

  var css = ''
    + '.gp-pop{position:fixed;z-index:70;width:352px;max-width:calc(100vw - 16px);max-height:calc(100vh - 24px);overflow-y:auto;background:#fff;border:1px solid #E9DFCD;border-radius:24px;box-shadow:0 30px 70px -20px rgba(46,36,16,.42);padding:8px 22px 18px;font-family:Figtree,-apple-system,"Helvetica Neue",Arial,sans-serif;color:#2E2410;opacity:0;transform:translateY(-6px);pointer-events:none;visibility:hidden;transition:opacity .16s ease,transform .16s ease,visibility 0s .16s}'
    + '.gp-pop.gp-show{opacity:1;transform:none;pointer-events:auto;visibility:visible;transition:opacity .16s ease,transform .16s ease}'
    + '.gp-veil{position:fixed;inset:0;z-index:69;background:rgba(46,36,16,.45);opacity:0;pointer-events:none;transition:opacity .2s ease}'
    + '.gp-row{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:16px 0}'
    + '.gp-row+.gp-row{border-top:1px solid #F1E9DC}'
    + '.gp-lab b{display:block;font-weight:600;font-size:16px;line-height:1.25}'
    + '.gp-lab span{display:block;font-size:13.5px;color:#6B605C;margin-top:2px}'
    + '.gp-step{display:flex;align-items:center;gap:6px;flex:none}'
    + '.gp-step button{width:44px;height:44px;border-radius:999px;border:1px solid #D9C9AC;background:#fff;color:#2E2410;font-size:21px;line-height:1;cursor:pointer;display:flex;align-items:center;justify-content:center;font-family:inherit;transition:border-color .15s,background .15s}'
    + '.gp-step button:hover:not(:disabled){border-color:#8A5E1A;background:#FBF8F3}'
    + '.gp-step button:disabled{opacity:.3;cursor:default}'
    + '.gp-step button:focus-visible,.gp-ok:focus-visible,.gp-age select:focus-visible{outline:2px solid #8A5E1A;outline-offset:2px}'
    + '.gp-step output{min-width:30px;text-align:center;font-weight:600;font-size:17px;font-variant-numeric:tabular-nums}'
    + '.gp-ages{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding-bottom:6px}'
    + '.gp-ages:empty{display:none}'
    + '.gp-age span{display:block;font-size:12.5px;font-weight:600;color:#6B605C;margin-bottom:5px}'
    + '.gp-age select{width:100%;height:48px;border-radius:14px;border:1px solid #D9C9AC;background:#FBF8F3;color:#2E2410;font:500 16px/1 Figtree,-apple-system,"Helvetica Neue",Arial,sans-serif;padding:0 10px;cursor:pointer}'
    + '.gp-age.gp-miss select{border-color:#B3261E;background:#FFF6F4}'
    + '.gp-msg{font-size:13.5px;line-height:1.45;color:#6B605C;margin:8px 0 0}'
    + '.gp-msg:empty{display:none}'
    + '.gp-msg.gp-err{color:#B3261E;font-weight:600}'
    + '.gp-ok{width:100%;margin-top:14px;height:50px;border:0;border-radius:999px;background:#2E2410;color:#FBF8F3;font:600 15.5px/1 Figtree,-apple-system,"Helvetica Neue",Arial,sans-serif;cursor:pointer}'
    + '.gp-ok:hover{background:#463618}'
    + '@media (max-width:639px){.gp-pop{left:0!important;right:0;top:auto!important;bottom:0;width:100%;max-width:none;max-height:88vh;border-radius:26px 26px 0 0;border-width:0;padding:12px 22px calc(18px + env(safe-area-inset-bottom));transform:translateY(24px)}.gp-veil.gp-show{opacity:1;pointer-events:auto}}'
    + '@media (prefers-reduced-motion:reduce){.gp-pop,.gp-veil{transition:none!important}}';
  var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);

  function parseAges(s) {
    if (!s) return [];
    return String(s).split('-').map(function (x) { return /^\d{1,2}$/.test(x) && +x <= 17 ? +x : null; });
  }
  function ageLabel(a) { return a === 0 ? 'Moins de 1 an' : a + (a > 1 ? ' ans' : ' an'); }

  function initOne(root) {
    var trig = root.querySelector('[data-gp-trigger]'), disp = root.querySelector('[data-gp-disp]');
    var gEl = root.querySelector('[data-gp-guests]'), aEl = root.querySelector('[data-gp-ages]');
    if (!trig || !gEl || !aEl || root.__gp) return;
    var max = +root.getAttribute('data-max') || 16, min = +root.getAttribute('data-min') || 0;
    var adults = 0, ages = [], pop = null, veil = null, open = false, flag = false, suppress = false, okLabel = 'Valider', okCb = null;

    function total() { return adults + ages.length; }
    function missing() { return ages.filter(function (a) { return a === null; }).length; }
    function read() {
      ages = parseAges(aEl.value);
      var t = parseInt(gEl.value, 10) || 0;
      if (t > max) t = max;
      while (ages.length && ages.length >= t) ages.pop();        // toujours au moins un adulte
      adults = Math.max(t - ages.length, 0);
      if (adults < min) adults = min;
      paint();
    }
    function label() {
      if (!total()) return null;
      var s = adults + ' adulte' + (adults > 1 ? 's' : '');
      if (ages.length) s += ', ' + ages.length + ' enfant' + (ages.length > 1 ? 's' : '');
      return ages.length ? s : total() + ' voyageur' + (total() > 1 ? 's' : '');
    }
    function paint() {
      var l = label();
      if (disp) { disp.textContent = l || disp.getAttribute('data-empty') || 'Qui vient ?'; disp.classList.toggle('is-set', !!l); }
    }
    function commit() {
      suppress = true;
      gEl.value = total() || '';
      aEl.value = ages.map(function (a) { return a === null ? 'x' : a; }).join('-');
      [gEl, aEl].forEach(function (e) { e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); });
      suppress = false;
      paint();
    }

    function build() {
      veil = document.createElement('div'); veil.className = 'gp-veil'; veil.addEventListener('click', close);
      pop = document.createElement('div'); pop.className = 'gp-pop';
      pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', 'Choix des voyageurs');
      document.body.appendChild(veil); document.body.appendChild(pop);
      pop.addEventListener('click', function (e) {
        var b = e.target.closest('button[data-a]'); if (!b) return;
        var a = b.getAttribute('data-a');
        if (a === 'ok') { if (missing()) { flag = true; render(); focusMissing(); return; } var cb = okCb; close(!cb); if (cb) cb(); return; }
        if (a === 'a+') adults++;
        if (a === 'a-') adults--;
        if (a === 'c+') { if (!adults) adults = 1; ages.push(null); }
        if (a === 'c-') ages.pop();
        if (!ages.length) flag = false;
        render(); commit();
        var again = pop.querySelector('button[data-a="' + a + '"]'); if (again && !again.disabled) again.focus({ preventScroll: true });
        place();
      });
      pop.addEventListener('change', function (e) {
        var s = e.target.closest('select[data-k]'); if (!s) return;
        ages[+s.getAttribute('data-k')] = s.value === '' ? null : +s.value;
        var k = s.getAttribute('data-k');
        render(); commit();
        var again = pop.querySelector('select[data-k="' + k + '"]'); if (again) again.focus({ preventScroll: true });
      });
    }
    function row(t, sub, key, n, canLess, canMore) {
      return '<div class="gp-row"><div class="gp-lab"><b>' + t + '</b><span>' + sub + '</span></div><div class="gp-step">'
        + '<button type="button" data-a="' + key + '-" aria-label="Retirer : ' + t.toLowerCase() + '"' + (canLess ? '' : ' disabled') + '>−</button>'
        + '<output aria-live="polite">' + n + '</output>'
        + '<button type="button" data-a="' + key + '+" aria-label="Ajouter : ' + t.toLowerCase() + '"' + (canMore ? '' : ' disabled') + '>+</button></div></div>';
    }
    function render() {
      if (!pop) return;
      var full = total() >= max, opts = '';
      for (var a = 0; a <= 17; a++) opts += '<option value="' + a + '">' + ageLabel(a) + '</option>';
      var lo = Math.max(min, ages.length ? 1 : 0);
      var msg = '', err = false;
      if (missing() && flag) { msg = 'Indiquez l\'âge de chaque enfant pour continuer.'; err = true; }
      else if (full && root.hasAttribute('data-max')) msg = 'Ce logement accueille ' + max + ' voyageur' + (max > 1 ? 's' : '') + ' au maximum, enfants compris.';
      pop.innerHTML = row('Adultes', '18 ans et plus', 'a', adults, adults > lo, !full)
        + row('Enfants', 'De 0 à 17 ans', 'c', ages.length, ages.length > 0, !full && (adults > 0 || max - total() > 1))
        + '<div class="gp-ages">' + ages.map(function (v, k) {
          return '<label class="gp-age' + (v === null && flag ? ' gp-miss' : '') + '"><span>Âge enfant ' + (k + 1) + '</span><select data-k="' + k + '" aria-label="Âge de l\'enfant ' + (k + 1) + '"><option value="">Choisir</option>' + opts.replace('value="' + v + '"', 'value="' + v + '" selected') + '</select></label>';
        }).join('') + '</div>'
        + '<p class="gp-msg' + (err ? ' gp-err' : '') + '" role="' + (err ? 'alert' : 'status') + '">' + msg + '</p>'
        + '<button type="button" class="gp-ok" data-a="ok">' + okLabel + '</button>';
    }
    function focusMissing() {
      var s = [].slice.call(pop.querySelectorAll('select[data-k]')).filter(function (x) { return x.value === ''; })[0];
      if (s) s.focus();
    }
    function place() {
      if (!open || window.innerWidth < 640) return;
      var r = trig.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
      var left = Math.min(Math.max(8, r.right - w), window.innerWidth - w - 8);
      if (r.left + w < window.innerWidth - 8) left = r.left;
      var top = r.bottom + 10;
      if (top + h > window.innerHeight - 8) top = Math.max(8, Math.min(window.innerHeight - h - 8, r.top - h - 10 > 8 ? r.top - h - 10 : window.innerHeight - h - 8));
      pop.style.left = left + 'px'; pop.style.top = top + 'px';
    }
    function show(withFlag) {
      if (!pop) build();
      flag = !!withFlag && missing() > 0;
      if (!total()) { adults = Math.min(2, max); commit(); }
      open = true; render();
      pop.classList.add('gp-show'); veil.classList.add('gp-show');
      trig.setAttribute('aria-expanded', 'true');
      place();
      if (flag) focusMissing();
    }
    function close(focusBack) {
      if (!open) return;
      open = false; okLabel = 'Valider'; okCb = null; pop.classList.remove('gp-show'); veil.classList.remove('gp-show');
      trig.setAttribute('aria-expanded', 'false');
      if (focusBack === true) trig.focus({ preventScroll: true });
    }

    trig.setAttribute('aria-haspopup', 'dialog'); trig.setAttribute('aria-expanded', 'false');
    trig.addEventListener('click', function () { open ? close() : show(); });
    document.addEventListener('mousedown', function (e) { if (open && !pop.contains(e.target) && !trig.contains(e.target)) close(); });
    document.addEventListener('keydown', function (e) { if (open && e.key === 'Escape') close(true); });
    window.addEventListener('scroll', place, { passive: true }); window.addEventListener('resize', place);
    [gEl, aEl].forEach(function (e) { e.addEventListener('change', function () { if (!suppress) { read(); if (open) render(); } }); });

    read();
    if (min && !gEl.value) { suppress = true; gEl.value = total(); suppress = false; }
    root.__gp = {
      total: total, missing: missing, label: label, close: close,
      adults: function () { return adults; },
      ages: function () { return ages.slice(); },
      ask: function () { show(true); },         // ouvre en réclamant les âges manquants
      confirm: function (label, cb) { okLabel = label; okCb = cb; show(false); }
    };
  }

  window.shGuestsInit = function (scope) { (scope || document).querySelectorAll('[data-guestpicker]').forEach(initOne); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { window.shGuestsInit(); });
  else window.shGuestsInit();
})();
