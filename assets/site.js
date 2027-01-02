/* Первый экран, ленты по кругу, связи, видео, «Поделиться». Без чужих скриптов. */
window.byannaStart = function (root) {
  var calm = matchMedia('(prefers-reduced-motion: reduce)');
  clearInterval(window.byannaTimer);

  // первый экран: фильмы сменяют друг друга
  var hero = root.querySelector('.hero');
  if (hero) {
    var shots = [].slice.call(hero.querySelectorAll('.shot')), ticks = [].slice.call(root.querySelectorAll('.ticks .t')), pp = root.querySelector('.ticks .pp'), at = 0, run = !calm.matches;
    var show = function (i) {
      at = (i + shots.length) % shots.length;
      hero.querySelectorAll('iframe').forEach(function (o) { o.remove(); });
      shots.forEach(function (s, k) { s.classList.toggle('on', k === at); });
      ticks.forEach(function (t, k) { t.setAttribute('aria-current', k === at); });
    };
    var tick = function () {
      clearInterval(window.byannaTimer);
      if (run) window.byannaTimer = setInterval(function () { if (!document.hidden) show(at + 1); }, 6500);
      pp.classList.toggle('stopped', !run);
      pp.setAttribute('aria-label', run ? pp.dataset.pause : pp.dataset.play);
      pp.querySelector('path').setAttribute('d', run ? 'M5 3h3v12H5zM10 3h3v12h-3z' : 'M5 2v14l11-7z');
    };
    ticks.forEach(function (t, k) { t.onclick = function () { show(k); tick(); }; });
    pp.onclick = function () { run = !run; tick(); };
    show(0); tick();
  }

  // ленты по кругу
  var mute = function (c) { c.setAttribute('aria-hidden', 'true'); [c].concat([].slice.call(c.querySelectorAll('a'))).forEach(function (a) { a.tabIndex = -1; }); };
  root.querySelectorAll('.reel').forEach(function (reel) {
    var items = [].slice.call(reel.children);
    if (items.length < (items[0] && items[0].classList.contains('ph') ? 3 : 4)) return;
    for (var n = 0; n < 2; n++) items.forEach(function (x) { var c = x.cloneNode(true); mute(c); reel.appendChild(c); });
    var lap = function () { return reel.children[items.length].offsetLeft - reel.children[0].offsetLeft; };
    var fix = function () { var l = lap(); if (reel.scrollLeft < 4) reel.scrollLeft += l; else if (reel.scrollLeft > l * 1.9) reel.scrollLeft -= l; };
    reel.addEventListener('scroll', fix, { passive: true });
    if (items[0].classList.contains('ph')) for (var z = 0; z < 2; z++) items.forEach(function (x) { var c = x.cloneNode(true); mute(c); reel.appendChild(c); });
    var b = reel.parentNode.querySelectorAll('.arrows button'), step = function (d) { fix(); reel.scrollBy({ left: d * (reel.children[1].offsetLeft - reel.children[0].offsetLeft), behavior: calm.matches ? 'auto' : 'smooth' }); };
    if (b[0]) { b[0].onclick = function () { step(-1); }; b[1].onclick = function () { step(1); }; }
  });

  // связи: имя, фестиваль или тема подсвечивает фильмы
  var web = root.querySelector('.web');
  if (web) {
    var lit = function (ids) {
      web.classList.toggle('picking', !!ids);
      web.querySelectorAll('.titles li').forEach(function (li) { li.classList.toggle('lit', !!ids && ids.indexOf(li.dataset.id) > -1); });
    };
    web.querySelectorAll('.picks a[data-films]').forEach(function (x) {
      var ids = x.dataset.films.split(' ');
      x.onmouseenter = x.onfocus = function () { lit(ids); };
      x.onmouseleave = x.onblur = function () { lit(null); };
    });
  }

  // длинный список: сначала главное, остальное по кнопке
  root.querySelectorAll('.fold').forEach(function (b) {
    var rest = [].slice.call(b.parentNode.querySelectorAll(b.closest('.other') ? '.row1:not(.only-print)' : 'a'), +b.dataset.show), more = b.textContent;
    var set = function (open) {
      rest.forEach(function (a) { a.hidden = !open; });
      b.setAttribute('aria-expanded', open); b.textContent = open ? b.dataset.less : more;
    };
    b.hidden = false; set(false);
    b.onclick = function () { set(b.getAttribute('aria-expanded') !== 'true'); };
  });

  // видео открывается на месте по нажатию
  root.querySelectorAll('[data-embed]').forEach(function (x) {
    x.onclick = function (e) {
      if (window.byannaPreview || e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      var f = document.createElement('iframe');
      f.src = x.dataset.embed; f.allow = 'autoplay; fullscreen; picture-in-picture'; f.allowFullscreen = true; f.referrerPolicy = 'strict-origin-when-cross-origin'; f.title = x.dataset.title;
      var box = x.closest('.card,.shot,.still');
      if (box.classList.contains('shot')) { clearInterval(window.byannaTimer); root.querySelectorAll('.shot iframe').forEach(function (o) { o.remove(); }); }
      if (box.classList.contains('card')) { root.querySelectorAll('.card iframe').forEach(function (o) { o.remove(); }); }
      if (box.classList.contains('still')) box.replaceChildren(f); else box.appendChild(f);
      f.focus();
    };
  });

  root.querySelectorAll('[data-print]').forEach(function (x) { x.onclick = function () { window.print(); }; });

  root.querySelectorAll('[data-share]').forEach(function (x) {
    x.onclick = function () {
      var d = { title: document.title, url: x.dataset.share };
      if (navigator.share) { navigator.share(d).catch(function () {}); return; }
      var say = function (t) { var n = document.createElement('div'); n.className = 'note'; n.setAttribute('role', 'status'); n.textContent = t; document.body.appendChild(n); setTimeout(function () { n.remove(); }, 2400); };
      (navigator.clipboard ? navigator.clipboard.writeText(d.url) : Promise.reject()).then(function () { say(x.dataset.copied); }, function () { say(d.url); });
    };
  });
};
// список языков закрывается по нажатию мимо и по Esc
['click', 'keydown'].forEach(function (ev) {
  document.addEventListener(ev, function (e) {
    var d = document.querySelector('.lang[open]');
    if (!d || (ev === 'keydown' ? e.key !== 'Escape' : d.contains(e.target))) return;
    d.open = false;
    if (ev === 'keydown') d.querySelector('summary').focus();
  });
});
if (!window.byannaPreview) window.byannaStart(document);
