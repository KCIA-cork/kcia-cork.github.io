(function () {
  var btn = document.querySelector('.menu-btn'), nav = document.getElementById('menu');
  var tops = [].slice.call(document.querySelectorAll('.has-sub > button'));
  function closeAll(except) {
    tops.forEach(function (b) { if (b !== except) b.setAttribute('aria-expanded', 'false'); });
  }
  var toc = document.querySelector('.toc');
  if (toc && window.matchMedia('(max-width: 900px)').matches) toc.removeAttribute('open');
  btn.addEventListener('click', function () {
    var open = btn.getAttribute('aria-expanded') !== 'true';
    btn.setAttribute('aria-expanded', open);
    nav.classList.toggle('open', open);
    btn.textContent = open ? '닫기' : '메뉴';
  });
  tops.forEach(function (b) {
    b.addEventListener('click', function () {
      var open = b.getAttribute('aria-expanded') !== 'true';
      closeAll(b);
      b.setAttribute('aria-expanded', open);
    });
  });
  document.addEventListener('click', function (e) { if (!e.target.closest('.has-sub')) closeAll(); });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    var open = tops.filter(function (b) { return b.getAttribute('aria-expanded') === 'true'; })[0];
    if (open) { closeAll(); open.focus(); }
    else if (nav.classList.contains('open')) { btn.click(); btn.focus(); }
  });
})();
