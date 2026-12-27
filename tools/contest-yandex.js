// Конкурс отзывов: сбор и подсчёт на странице отзывов Яндекс Карт.
// Порядок: открыть https://yandex.ru/maps/org/<id>/reviews/, включить сортировку «По новизне»,
// прокрутить список, пока последний отзыв не станет старше даты начала конкурса,
// заменить __BRANCH__ на reutov / lyubertsy / nekrasovka и выполнить этот код на странице.
// Результат: [всего отзывов на странице, дата последнего, "12-06 Тибанова Наталья; ..."]. Пометка «(обрезан)» значит, что текст не раскрылся: проверить этот отзыв вручную.
// Отзывы без найденного мастера возвращаются с пометкой "-" и списком слов с заглавной буквы для проверки глазами.
(async () => {
  const B = "__BRANCH__", FROM = "2026-11-14";
  document.querySelectorAll('.business-review-view__expand').forEach(b => b.click());
  await new Promise(r => setTimeout(r, 1500));
  const MO = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"];
  const now = new Date();
  const iso = s => { const p = s.trim().split(/\s+/); const d = +p[0], m = MO.indexOf(p[1]);
    let y = p[2] ? +p[2] : now.getFullYear();
    if (!p[2] && (m > now.getMonth() || (m === now.getMonth() && d > now.getDate()))) y -= 1;
    return `${y}-${String(m + 1).padStart(2, "0")}-${String(d).padStart(2, "0")}`; };
  const all = [...document.querySelectorAll('.business-review-view')].map(e => ({
    d: iso(e.querySelector('.business-review-view__date')?.innerText || ''),
    t: (e.querySelector('.business-review-view__body-text, .spoiler-view__text-container')?.textContent || '').trim() }));
  const M = [
    // [ФИО, филиалы, шаблон имени (с заглавной), шаблон фамилии]
    ["Евгения", "reutov", "Евгени[яиюе]|Евгенией|Жен[яиюе](?![А-Яа-яЁё])|Женей|Женечк", null],
    ["Тибанова Наталья", "reutov lyubertsy", "Натал|Наташ", "Тибанов"],
    ["Солдатова Анастасия", "reutov", "Анастаси|Наст[яиюе](?![А-Яа-яЁё])|Настей|Настеньк", "Солдатов"],
    ["Баринова Дарья", "reutov", "Дарь[яиюе]|Дарьей|Дари[ия](?![А-Яа-яЁё])|Даш[аиуе](?![А-Яа-яЁё])|Дашей|Дашеньк", "Баринов"],
    ["Селезнёва Анна", "reutov", "Анн[аыеуо](?![А-Яа-яЁё])|Анной|Ан[яиюе](?![А-Яа-яЁё])|Аней|Анечк|Анют", "Селезн[её]в"],
    ["Серова Наталия", "lyubertsy", "Натал|Наташ", "Серов"],
    ["Завьялова Галина", "lyubertsy", "Галин|Гал[яиюе](?![А-Яа-яЁё])|Галей|Галочк", "Завьялов"],
    ["Калимуллина Диляра", "lyubertsy", "Диляр|Диан", "Калимуллин"],
    ["Титова Надежда", "lyubertsy", "Надежд|Над[яиюе](?![А-Яа-яЁё])|Надей|Наденьк", "Титов"],
    ["Саяна", "lyubertsy", "Саян", null],
    ["Завадич Полина", "lyubertsy", "Полин", "Завадич"],
    ["Польщикова Ксения", "nekrasovka", "Ксени|Ксюш", "Польщиков"],
    ["Полховская Кристина", "nekrasovka", "Кристин|Крис(?![А-Яа-яЁё])", "Полховск"],
    ["Тишкина Ирина", "nekrasovka", "Ирин|Ир[аыеуо](?![А-Яа-яЁё])|Ирой|Ирочк|Ириш", "Тишкин"],
    ["Дементьева Корнелия", "nekrasovka", "Корнели", "Дементьев"],
    ["Кальницкая Ирина", "nekrasovka", "Ирин|Ир[аыеуо](?![А-Яа-яЁё])|Ирой|Ирочк|Ириш", "Кальн?и?цк"],
    ["Жасмин", "nekrasovka", "Жасмин", null],
  ];

  const W = "(?:^|[^А-Яа-яЁё])(?:"; const re = (s, f) => new RegExp(W + s + ")", f);
  const here = M.filter(m => m[1].split(" ").includes(B));
  const res = all.filter(r => r.d >= FROM).map(r => { const t = r.t;
    const bySur = here.filter(m => m[3] && re(m[3], "i").test(t)).map(m => m[0]);
    const byName = here.filter(m => re(m[2], "").test(t)).map(m => m[0]);
    const named = new Set(bySur), out = new Set(bySur);
    for (const n of byName) { const m = M.find(x => x[0] === n);
      if (!here.some(x => x[0] !== n && x[2] === m[2] && named.has(x[0]) && !named.has(n))) out.add(n); }
    // имя со строчной буквы («мастер дарья»): не засчитываем автоматически, показываем «?» для проверки глазами
    const low = out.size ? [] : here.filter(m => re(m[2], "i").test(t) || (m[3] && re(m[3], "i").test(t))).map(m => m[0]);
    return r.d.slice(5) + " " + (low.length ? "?" + low.join("+") + " " : "") + (out.size ? [...out].join("+") : "-[" + (t.match(/[А-ЯЁ][а-яё]{2,}/g) || []).join(",") + "]") + (/…$/.test(t) ? " (обрезан)" : ""); });
  return [all.length, all[all.length - 1]?.d, res.join("; ")];
})();
