// Ночной сбор для кабинета: записи DIKIDI трёх филиалов за месяц.
// Выполнять на любой странице кабинета владельца DIKIDI (https://dikidi.ru/ru/owner/...), где выполнен вход.
// Ключ сбора лежит в localStorage этого сайта (cv_ingest), его один раз кладёт туда владелец (tools/cabinet.md).
// В облако уходят только: дата, мастер, длительность, мужчина ли, свой ли сеанс, стоимость, хеш id клиента, название услуги.
// Имена и телефоны клиентов не уходят. Результат: строка с числом записей по филиалам.
(async () => {
  const API = "https://d5dniefgu6mmr949ck0n.uvah0e6r.apigw.yandexcloud.net";
  const KEY = localStorage.getItem("cv_ingest");
  if (!KEY) return "Нет ключа сбора cv_ingest";
  const B = { reutov: 2088607, lyubertsy: 1702252, nekrasovka: 774793 };
  const msk = new Date(Date.now() + 3 * 3600e3);
  const months = [msk.toISOString().slice(0, 7)];
  if (msk.getUTCDate() <= 3) { const p = new Date(msk); p.setUTCDate(0); months.push(p.toISOString().slice(0, 7)); }
  const clean = (n) => (n || "").replace(/\s*\(.*?\)\s*/g, " ").trim().toLowerCase();
  const sha = async (s) => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode("cv:" + s)))].slice(0, 6).map((b) => b.toString(16).padStart(2, "0")).join("");
  const report = [];
  for (const month of months) {
    const last = new Date(Date.UTC(+month.slice(0, 4), +month.slice(5, 7), 0)).getUTCDate();
    for (const [br, id] of Object.entries(B)) {
      const body = new URLSearchParams();
      body.append("request[get][]", "masters.records");
      body.append("request[options][masters][records][0][date_from]", month + "-01");
      body.append("request[options][masters][records][0][date_to]", month + "-" + String(last).padStart(2, "0"));
      let j;
      try {
        j = await fetch("/ru/owner/ajax/journal/api/?company=" + id, { method: "POST", body, credentials: "include",
          headers: { "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8" } }).then((r) => r.json());
      } catch (e) { report.push(br + " " + month + ": ошибка DIKIDI"); continue; }
      const data = (((j || {}).masters || {}).records || {}).data || {};
      const recs = [];
      for (const m in data) for (const d in data[m]) for (const k in data[m][d]) recs.push(data[m][d][k]);
      const staffNames = new Set(recs.map((r) => clean((r.info || {}).master_username)));
      const rows = [];
      for (const r of recs) {
        const x = r.info || {};
        if (x.is_time_reservation == 1 || x.deleted_datetime || !(x.services || []).length) continue;
        const color = String(x.color_label_id || "0");
        const mins = (x.services || []).map((s) => s.duration).filter(Boolean).join("+") || String(Math.round((+r.duration || 0) / 60));
        const male = color === "3" || /муж/i.test(x.comment || "") ? 1 : 0;
        const staff = color === "5" || staffNames.has(clean(x.client_name)) ? 1 : 0;
        const cost = (x.services || []).reduce((a, s) => a + (+s.cost || 0), 0);
        rows.push([r.date, x.master_username || "", mins, male, staff, cost, x.client_id ? await sha(x.client_id) : "", (x.services || []).map((s) => s.title).join(" + ").slice(0, 80)]);
      }
      const res = await fetch(API + "/ingest/dikidi", { method: "POST", headers: { "Content-Type": "application/json", "X-Ingest": KEY },
        body: JSON.stringify({ month, branch: br, rows }) }).then((r) => r.json()).catch(() => ({ error: "нет связи с облаком" }));
      report.push(br + " " + month + ": " + rows.length + " записей" + (res.error ? ", ошибка: " + res.error : ""));
    }
  }
  return report.join("; ");
})();
