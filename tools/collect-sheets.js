// Ночной сбор для кабинета: таблицы Некрасовки «фин за день» и «аб и серт».
// Выполнять по очереди на странице каждой из двух таблиц в Google Таблицах (docs.google.com), где открыт аккаунт владельца:
// скрипт сам понимает по адресу, какая таблица открыта, и берёт список вкладок со страницы.
// Страницу открывает кабинет владельца (кнопка «Собрать данные»), данные уходят через него, ключей здесь нет.
// В облако уходят только: дата, выручка дня и буква администратора; дата, буква администратора, к какому мастеру, сумма, что куплено.
// Имена клиентов не уходят.
(async () => {
  // отправка через вкладку кабинета, которая открыла эту страницу (вход владельца там, ключей здесь нет)
  const opener = window.opener;
  if (!opener) return "Откройте эту страницу кнопкой «Собрать данные» из кабинета владельца";
  const send = (kind, payload) => new Promise((ok) => {
    const id = Math.random().toString(36).slice(2);
    const on = (ev) => { if (ev.data && ev.data.id === id) { window.removeEventListener("message", on); ok(ev.data); } };
    window.addEventListener("message", on);
    const msg = Object.assign({ cv: "ingest", id, kind }, payload);
    for (const o of ["https://chuvstvuy.com", "http://chuvstvuy.com"]) opener.postMessage(msg, o);
    setTimeout(() => ok({ error: "кабинет не ответил" }), 30000);
  });
  const FIN = "1KAqwUpJID0nhyvDSrWdetRezkqifVjnJQuK844j_MsQ";
  const SUBS = "1tBIL0D8YO5ed22FRG48Yc3vVVE4aPNQ6byHfWmhNH-Y";
  const MON = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
  const msk = new Date(Date.now() + 3 * 3600e3);
  const months = window.CV_MONTHS || [msk.toISOString().slice(0, 7)];  // CV_MONTHS: собрать прошлые месяцы
  if (!window.CV_MONTHS && msk.getUTCDate() <= 3) { const p = new Date(msk); p.setUTCDate(0); months.push(p.toISOString().slice(0, 7)); }

  const here = location.pathname.includes(FIN) ? "fin" : location.pathname.includes(SUBS) ? "subs" : "";
  if (!here) return "Откройте таблицу «фин за день» или «аб и серт»";
  const tabNames = [...document.querySelectorAll(".docs-sheet-tab-name")].map((x) => x.innerText);
  function pick(names, month) {
    const pre = MON[+month.slice(5) - 1];
    const c = names.filter((n) => n.trim().toLowerCase().startsWith(pre));
    // вкладки за каждый год идут подряд («ноябрь», «ноябрь 1», «ноябрь 2»): последняя за этот год, перед ней за прошлый
    const back = new Date(Date.now() + 3 * 3600e3).getUTCFullYear() - +month.slice(0, 4);
    return c.length > back ? c[c.length - 1 - back] : null;
  }
  function csv(t) {
    const rows = []; let row = [], cur = "", q = false;
    for (let i = 0; i < t.length; i++) {
      const ch = t[i];
      if (q) { if (ch === '"' && t[i + 1] === '"') { cur += '"'; i++; } else if (ch === '"') q = false; else cur += ch; }
      else if (ch === '"') q = true; else if (ch === ",") { row.push(cur); cur = ""; }
      else if (ch === "\n") { row.push(cur); rows.push(row); row = []; cur = ""; } else cur += ch;
    }
    row.push(cur); rows.push(row); return rows;
  }
  async function sheet(id, name) {
    const t = await fetch(`/spreadsheets/d/${id}/gviz/tq?tqx=out:csv&sheet=${encodeURIComponent(name)}`, { credentials: "include" }).then((r) => r.text());
    return csv(t);
  }
  const money = (s) => { const v = parseFloat(String(s || "").replace(/\s/g, "").replace(",", ".")); return isFinite(v) ? v : 0; };
  // дата вида «3.12»: вкладка месяца иногда захватывает 1–2 число следующего месяца, поэтому месяц берём из самой даты
  const dateOf = (s, month) => { const m = String(s || "").trim().match(/^(\d{1,2})[.,](\d{1,2})/); if (!m) return null;
    const mo = +m[2]; const tm = +month.slice(5); let y = +month.slice(0, 4);
    if (Math.abs(mo - tm) > 1 && !(tm === 12 && mo === 1) && !(tm === 1 && mo === 12)) return null;
    if (tm === 12 && mo === 1) y += 1; if (tm === 1 && mo === 12) y -= 1;
    return y + "-" + String(mo).padStart(2, "0") + "-" + m[1].padStart(2, "0"); };

  const report = [];
  const acc = {};  // месяц -> строки (из вкладок соседних месяцев тоже)
  const look = [...new Set(months.flatMap((m) => { const d = new Date(m + "-01T00:00:00Z"); d.setUTCMonth(d.getUTCMonth() - 1); return [d.toISOString().slice(0, 7), m]; }))];
  for (const month of look) {
    // касса: строка дня с датой, затем строки оплат, затем строка итога: сумма в колонке «итог/итого», рядом буква администратора
    const ft = here === "fin" ? pick(tabNames, month) : null; const days = [];
    if (ft) {
      const r = await sheet(FIN, ft); const head = r[0].map((x) => x.trim().toLowerCase());
      let ti = head.findIndex((x) => x.startsWith("итог")); if (ti < 0) ti = 4;
      let day = null;
      for (const row of r.slice(1)) {
        const d = dateOf(row[0], month); if (d) day = d;
        const tot = money(row[ti]);
        const li = row.findIndex((x, i) => i > ti && /^[А-ЯЁA-Z]$/i.test(String(x).trim()));
        const letter = li > 0 ? String(row[li]).trim() : "";
        // строка итога: сумма в «итог» (бывает 0, если смена без выручки), рядом буква администратора, в следующем столбце (G) его KPI дня
        if (day && (tot || (letter && String(row[ti]).trim() !== "")) && !money(row[2])) {
          days.push([day, tot, letter, li > 0 ? money(row[li + 1]) : 0]);
        }
      }
    }
    // абонементы и сертификаты: число, кто (в конце буква администратора), что, к кому, внесли
    const st = here === "subs" ? pick(tabNames, month) : null; const subs = [];
    if (st) {
      const r = await sheet(SUBS, st); let day = null;
      for (const row of r.slice(1)) {
        const d = dateOf(row[0], month); if (d) day = d;
        const sum = money(row[4]); if (!day || !sum) continue;
        const letter = ((String(row[1]).trim().match(/\s([А-ЯЁ])$/) || [])[1]) || "";
        subs.push([day, letter, String(row[3] || "").trim().toLowerCase(), sum, String(row[2] || "").trim().slice(0, 30)]);
      }
    }
    for (const r of (here === "fin" ? days : subs)) (acc[r[0].slice(0, 7)] = acc[r[0].slice(0, 7)] || []).push(r);
  }
  for (const month of months) {
    const rows = acc[month] || [];
    const res = await send(here, { month, rows });
    report.push(here + " " + month + ": " + rows.length + (res.error ? ", ошибка: " + res.error : ""));
  }
  return report.join("; ");
})();
