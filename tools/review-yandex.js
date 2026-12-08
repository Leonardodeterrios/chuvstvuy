// Сбор отзывов со страницы Яндекс Карт (сортировка «По новизне», отзывы прокручены до нужной даты).
// Раскрывает «ещё», кладёт в window.__R [{d:"YYYY-MM-DD", t:"текст"}] начиная с window.__FROM.
(async () => {
  document.querySelectorAll('.business-review-view .spoiler-view__button').forEach(b => b.click());
  await new Promise(r => setTimeout(r, 800));
  const MO = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"];
  const now = new Date();
  const iso = s => {
    const p = s.trim().split(/\s+/);
    const d = +p[0], m = MO.indexOf(p[1]);
    let y = p[2] ? +p[2] : now.getFullYear();
    if (!p[2] && (m > now.getMonth() || (m === now.getMonth() && d > now.getDate()))) y -= 1;
    return `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
  };
  const R = [...document.querySelectorAll('.business-review-view')].map(e => ({
    d: iso(e.querySelector('.business-review-view__date')?.innerText || ''),
    t: (e.querySelector('.business-review-view__body-text, .spoiler-view__text-container')?.textContent || '').trim(),
  }));
  window.__R = R.filter(r => r.d >= (window.__FROM || "2026-11-14"));
  return [R.length, window.__R.length, R[R.length - 1]?.d];
})();
