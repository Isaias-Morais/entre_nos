(function () {
 var a = ['system', 'light', 'dark'], t = 'system';
 try {
  var s = window.localStorage.getItem('entre-nos-theme');
  if (a.indexOf(s) !== -1) t = s;
 } catch (e) { /* sem storage */ }
 var c = document.documentElement.classList;
 c.remove('theme-light', 'theme-dark');
 if (t !== 'system') c.add('theme-' + t);
 var d = t === 'dark' || (t === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
 var m = document.querySelector('meta[name="theme-color"]');
 if (m) m.setAttribute('content', d ? '#141615' : '#FAF8F5');
})();
