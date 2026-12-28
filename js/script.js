/* I Just Wanna Blog - 静态站交互脚本 */
(function () {
  var body = document.body;
  var toggle = document.getElementById('menu-toggle');
  var year = document.getElementById('footer-year');

  if (year) {
    year.textContent = String(new Date().getFullYear());
  }

  if (toggle) {
    toggle.addEventListener('click', function () {
      var open = body.classList.toggle('menu-open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? '关闭菜单' : '打开菜单');
    });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && body.classList.contains('menu-open')) {
        body.classList.remove('menu-open');
        toggle.setAttribute('aria-expanded', 'false');
        toggle.setAttribute('aria-label', '打开菜单');
      }
    });
  }
})();
