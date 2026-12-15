/* Tool finder on the home page (Seb, 15 Dec 2026). Five questions, results from our own rankings.
   Data: data/quiz-<lang>.json, built by scripts/build.py (EN) and scripts/build_i18n.py (NL/DE). No tracking, no storage. */
(function () {
  var root = document.querySelector('.quiz');
  if (!root) return;
  var panel = root.querySelector('.quiz__panel'), bars = root.querySelectorAll('.quiz__bar li');
  var D = null, A = {};

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function fmt(s, o) { return s.replace(/\{(\w+)\}/g, function (m, k) { return o[k] != null ? o[k] : m; }); }
  function goal() { for (var i = 0; i < D.goals.length; i++) if (D.goals[i].k === A.goal) return D.goals[i]; return null; }
  function setBar(n) { bars.forEach(function (b, i) { b.className = i <= n ? 'is-on' : ''; }); }
  function cap(n, m) { return Math.min(n || 0, m); }

  function ask(n, opts) {
    setBar(n);
    var html = '<p class="quiz__step">' + esc(fmt(D.step, { i: n + 1, n: 5 })) + '</p><h3 class="quiz__q">' + esc(D.q[n]) + '</h3><ul class="quiz__opts">';
    opts.forEach(function (o, i) { html += '<li><button type="button" class="quiz__opt" data-i="' + i + '"><strong>' + esc(o[0]) + '</strong><span>' + esc(o[1]) + '</span></button></li>'; });
    html += '</ul>' + (n > 0 ? '<button type="button" class="quiz__back">&#8592; ' + esc(D.back) + '</button>' : '');
    panel.innerHTML = html;
    panel.querySelectorAll('.quiz__opt').forEach(function (b) { b.addEventListener('click', function () { answer(n, parseInt(b.dataset.i, 10)); }); });
    var bk = panel.querySelector('.quiz__back');
    if (bk) bk.addEventListener('click', function () { show(n - 1); });
    var h = panel.querySelector('.quiz__q'); if (h) { h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }); }
  }

  function show(n) {
    if (n === 0) return ask(0, D.goals.map(function (g) { return [g.n, g.d]; }));
    if (n === 1) {
      var g = goal();
      return ask(1, g.cats.map(function (c) { return [c.n, c.tools.slice(0, 2).map(function (t) { return t.n; }).join(', ')]; }).concat([D.any]));
    }
    if (n === 2) return ask(2, D.exp);
    if (n === 3) return ask(3, D.bud);
    if (n === 4) return ask(4, D.pri);
    results();
  }

  function answer(n, i) {
    if (n === 0) A.goal = D.goals[i].k;
    if (n === 1) { var g = goal(); A.cat = i < g.cats.length ? g.cats[i].s : null; }
    if (n === 2) A.exp = i;
    if (n === 3) A.bud = i;
    if (n === 4) A.pri = i;
    show(n + 1);
  }

  function score(t) {
    var s = 30 - t.r * 2;
    if (A.exp === 0) s += 5 * cap(t.solo, 3) + 2 * cap(t.ease, 2) - 2 * cap(t.big, 3);
    if (A.exp === 1) s += 5 * cap(t.team, 3);
    if (A.exp === 2) s += 6 * cap(t.big, 3);
    if (A.bud === 1 && (t.f || t.t)) s += 4;
    if (A.pri === 0) s += 8 * cap(t.ease, 3);
    if (A.pri === 1) s += 8 * cap(t.depth, 3);
    if (A.pri === 2) s += 8 * cap(t.scale, 3);
    if (A.pri === 3) s += t.o ? 24 : 0;
    return s;
  }

  function pick() {
    var g = goal(), pool = [], seen = {}, cats = A.cat ? g.cats.filter(function (c) { return c.s === A.cat; }) : g.cats;
    cats.forEach(function (c) {
      c.tools.slice(0, A.cat ? 8 : 5).forEach(function (t, i) {
        if (seen[t.s] || (!A.cat && t.x)) return; seen[t.s] = 1;
        pool.push({ t: t, c: c, sc: score(t) - (A.cat ? 0 : 0.5 * i) });
      });
    });
    var note = '';
    if (A.bud === 0) {
      var free = pool.filter(function (x) { return x.t.f; });
      if (free.length >= 3) pool = free; else { note = D.none; pool.forEach(function (x) { if (!x.t.f) x.sc -= 15; }); }
    }
    pool.sort(function (a, b) { return b.sc - a.sc || a.t.r - b.t.r; });
    return { top: pool.slice(0, 3), note: note };
  }

  function results() {
    setBar(4);
    var p = pick(), top = p.top;
    var html = '<p class="quiz__step">' + esc(D.res) + '</p><p class="quiz__lede">' + esc(D.resd) + '</p>' + (p.note ? '<p class="quiz__note">' + esc(p.note) + '</p>' : '') + '<ol class="quiz__res">';
    top.forEach(function (x) {
      var t = x.t, badge = t.o ? D.oss : t.f ? D.free : t.t ? D.trial : '';
      html += '<li class="quiz__card">' + (t.l ? '<img src="' + esc(t.l) + '" alt="" width="44" height="44" loading="lazy">' : '') +
        '<div><a class="quiz__name" href="' + esc(t.u) + '">' + esc(t.n) + '</a><span class="quiz__meta">' + esc(fmt(D.rank, { r: t.r, c: x.c.n })) + (badge ? ' &middot; ' + esc(badge) : '') + '</span>' +
        (t.tg ? '<span class="quiz__tg">' + esc(t.tg) + '</span>' : '') +
        '<span class="quiz__links"><a href="' + esc(t.u) + '">' + esc(D.view) + ' &#8594;</a>' + (t.c.length ? '<a href="' + esc(t.c[0].u) + '">' + esc(t.c[0].t) + '</a>' : '') + '</span></div></li>';
    });
    html += '</ol>';
    var cs = {}, links = '', guides = '', seenG = {}, ng = 0;
    top.forEach(function (x) { cs[x.c.s] = x.c; });
    Object.keys(cs).forEach(function (k) {
      var c = cs[k];
      links += '<li><a href="' + esc(c.u) + '">' + esc(D.full) + ': ' + esc(c.n) + '</a></li>';
      c.g.forEach(function (gd) { if (!seenG[gd.u] && ng < 2) { seenG[gd.u] = 1; ng++; guides += '<li><a href="' + esc(gd.u) + '">' + esc(gd.t) + '</a></li>'; } });
    });
    html += '<div class="quiz__more"><ul>' + links + '</ul>' + (guides ? '<div><p>' + esc(D.guides) + '</p><ul>' + guides + '</ul></div>' : '') + '</div>';
    html += '<div class="quiz__foot"><button type="button" class="quiz__back">&#8592; ' + esc(D.back) + '</button><button type="button" class="quiz__again">' + esc(D.again) + '</button></div>';
    panel.innerHTML = html;
    panel.querySelector('.quiz__back').addEventListener('click', function () { show(4); });
    panel.querySelector('.quiz__again').addEventListener('click', function () { A = {}; show(0); });
    var h = panel.querySelector('.quiz__step'); if (h) { h.setAttribute('tabindex', '-1'); h.focus({ preventScroll: true }); }
  }

  function start(ev) {
    var a = ev.target.closest && ev.target.closest('a.quiz__opt');
    if (!a) return;
    ev.preventDefault();
    var k = a.dataset.goal;
    load(function () { A = { goal: k }; show(1); }, a.href);
  }

  function load(cb, href) {
    if (D) return cb();
    fetch(root.dataset.src).then(function (r) { return r.json(); }).then(function (d) { D = d; cb(); })
      .catch(function () { if (href) location.href = href; });
  }

  panel.addEventListener('click', start);
  root.quizTest = { set: function (d, a) { D = d; A = a; }, pick: function () { return pick(); } };
})();
