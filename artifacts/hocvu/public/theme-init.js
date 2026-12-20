(function () {
  try {
    var t = localStorage.getItem('hv_theme');
    if (
      t === 'dark' ||
      (t === 'system' && typeof matchMedia === 'function' && matchMedia('(prefers-color-scheme: dark)').matches)
    ) {
      document.documentElement.classList.add('dark');
    }
  } catch (_) {}
})();
