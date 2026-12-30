/* Кабинет «Чувствуй»: мастера, администраторы, управляющая, владельцы.
   Вход: номер телефона из списка + PIN, при первом входе PIN задаётся.
   Сервер: Yandex Cloud Functions за API-шлюзом, адрес в data.json → site.cabinet_api (код: server/cabinet/index.py).
   Цифры считает ночной сбор (tools/cabinet.md) и загружает через window.cabinetUpload / cabinetIncome.
   Периоды зарплаты: «a» с 3 по 16 число (выплата 17-го), «b» с 17 числа по 2 число следующего месяца (выплата 3-го). Исключения в PAY_SPECIAL (декабрь 2026: выплата 30-го).
   Демо без сервера: #demo (мастер), #demo-owner (владелец), #demo-manager (управляющая). */
(function () {
  "use strict";
  var CFG = JSON.parse(document.getElementById("cb-cfg").textContent);
  var API = (CFG.api || "").replace(/\/$/, "");
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var KEY = "cv_cab";
  var DM = location.hash.match(/^#demo(?:-(owner|manager))?$/);
  var DEMO = DM ? (DM[1] || "master") : "";
  var ROLE = { master: "мастер", admin: "администратор", manager: "управляющая", owner: "владелец" };
  var BN = CFG.branches;
  var MON = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"];
  var MON1 = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"];
  var state = { token: null, data: null };

  function store(v) { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) {} }
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function num(n) { return n == null || n === "" ? "нет данных" : String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
  function rub(n) { return n == null ? "нет данных" : num(n) + " ₽"; }
  function monthName(k) { var p = k.split("-"); return MON1[+p[1] - 1] + " " + p[0]; }
  function today() { return new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10); }
  function addMonth(m, n) { var d = new Date(m + "-01T00:00:00Z"); d.setUTCMonth(d.getUTCMonth() + n); return d.toISOString().slice(0, 7); }
  function show(sel, on) { var el = $(sel); if (el) el.hidden = !on; }
  function rich(t) {
    return String(t || "").split(/\n{2,}/).map(function (b) {
      b = b.trim(); if (!b) return "";
      if (/^#\s*/.test(b)) return "<h3>" + esc(b.replace(/^#\s*/, "")) + "</h3>";
      if (/^[-•]\s/m.test(b)) return "<ul>" + b.split(/\n/).map(function (l) { return "<li>" + esc(l.replace(/^[-•]\s*/, "")) + "</li>"; }).join("") + "</ul>";
      return "<p>" + esc(b).replace(/\n/g, "<br>") + "</p>";
    }).join("");
  }

  // ---------- периоды зарплаты ----------
  // Особые выплаты: период закрывается раньше и выплачивается в другой день.
  // 2026: зарплату за 17–30 декабря отдают 30 декабря (решение владельцев), 31.12–2.01 идут в выплату 17 января.
  var PAY_SPECIAL = { "2026-12-b": { end: "2026-12-30", pay: "2026-12-30" } };
  function isoAdd(d, n) { var x = new Date(d + "T00:00:00Z"); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10); }
  function perPrev(per) { var m = per.slice(0, 7); return per.slice(8) === "a" ? addMonth(m, -1) + "-b" : m + "-a"; }
  function perNext(per) { var m = per.slice(0, 7); return per.slice(8) === "a" ? m + "-b" : addMonth(m, 1) + "-a"; }
  function perEnd(per) { var m = per.slice(0, 7), sp = PAY_SPECIAL[per]; return sp && sp.end ? sp.end : per.slice(8) === "a" ? m + "-16" : addMonth(m, 1) + "-02"; }
  function perStart(per) { var m = per.slice(0, 7), pv = PAY_SPECIAL[perPrev(per)]; return pv && pv.end ? isoAdd(pv.end, 1) : m + (per.slice(8) === "a" ? "-03" : "-17"); }
  function payDate(per) { var m = per.slice(0, 7), sp = PAY_SPECIAL[per]; return sp && sp.pay ? sp.pay : per.slice(8) === "a" ? m + "-17" : addMonth(m, 1) + "-03"; }
  function dmon(d) { return +d.slice(8) + " " + MON[+d.slice(5, 7) - 1]; }
  function periodOfDate(d) {
    var m = d.slice(0, 7), n = +d.slice(8), p = n >= 17 ? m + "-b" : n >= 3 ? m + "-a" : addMonth(m, -1) + "-b";
    if (d > perEnd(p)) p = perNext(p);
    else if (d < perStart(p)) p = perPrev(p);
    return p;
  }
  function periodsNow() { var c = periodOfDate(today()); return [c, perPrev(c)]; }
  function periodName(per) {
    var a = perStart(per), b = perEnd(per);
    return a.slice(5, 7) === b.slice(5, 7) ? "с " + +a.slice(8) + " по " + dmon(b) : "с " + dmon(a) + " по " + dmon(b);
  }
  function payDay(per) { return dmon(payDate(per)); }
  function periodDates(per) {
    var res = [], d = perStart(per), end = perEnd(per);
    while (d <= end) { res.push(d); d = isoAdd(d, 1); }
    return res;
  }
  function yesterday() { var d = new Date(today() + "T00:00:00Z"); d.setUTCDate(d.getUTCDate() - 1); return d.toISOString().slice(0, 10); }
  // заработок за день: подтверждённый управляющей, иначе по расчёту
  function dayCalc(data, uid, d) { var s = (data.stats || {})[d.slice(0, 7)]; var v = s && (s.masters || {})[uid]; return v && v.days ? v.days[d] : undefined; }
  function dayConf(data, uid, d) { var c = (data.paydays || {})[d]; return c ? (c.amounts || {})[uid] : undefined; }
  function dayParts(data, uid, d) {  // из чего сумма дня: «3 жен по 50 мин + 1 муж 30 мин + 3% абонементы 500 ₽»
    var s = (data.stats || {})[d.slice(0, 7)], v = s && (s.masters || {})[uid], p = v && v.dp && v.dp[d];
    if (!p) return "";
    var out = [], dd = v.dd && v.dd[d];
    if (dd) {
      Object.keys(dd).sort(function (a, b) { return a[0] === b[0] ? (parseInt(a.slice(1)) - parseInt(b.slice(1))) : (a[0] === "ж" ? -1 : 1); }).forEach(function (k) {
        var n = dd[k], who = k[0] === "м" ? "муж" : "жен", dur = k.slice(1);
        out.push(n + " " + who + (n > 1 ? " по " : " ") + dur + " мин");
      });
    }
    Object.keys(p).forEach(function (n) {
      if (dd && (n === "Девушки" || n === "Мужчины" || n === "Сеансы")) return;
      var c = v.dc && v.dc[d] && v.dc[d][n];
      out.push((n === "KPI" ? n : n.toLowerCase()) + (c && (n === "Девушки" || n === "Мужчины") ? " (" + c + ")" : "") + " " + rub(p[n]));
    });
    return out.join(" + ");
  }
  function dayVal(data, uid, d) { var c = dayConf(data, uid, d); return c != null ? c : dayCalc(data, uid, d); }
  function estimate(data, uid, per) {
    var v = null, byDay = false;
    periodDates(per).forEach(function (d) {
      var s = (data.stats || {})[d.slice(0, 7)], x = s && (s.masters || {})[uid];
      if (x && x.days) byDay = true;
      var dv = dayVal(data, uid, d); if (dv != null) v = (v || 0) + dv;
    });
    if (byDay || v != null) return v;
    Object.keys(data.stats || {}).forEach(function (m) {  // старый расчёт без дней
      var p = ((data.stats[m].masters || {})[uid] || {}).periods || {};
      if (p[per] != null) v = p[per];
    });
    return v;
  }

  // месяц мастера: с 3-го числа по 2-е следующего (два периода выплат a и b)
  function pmDates(pm) { return periodDates(pm + "-a").concat(periodDates(pm + "-b")); }
  function pmName(pm) { return "с " + dmon(perStart(pm + "-a")) + " по " + dmon(perEnd(pm + "-b")); }
  var PART = { "Девушки": "Сеансы с девушками", "Мужчины": "Сеансы с мужчинами", "Сеансы": "Сеансы", "Выход": "Смены", "KPI": "KPI дня", "3% абонементы": "3% с абонементов и сертификатов" };
  function pmStat(data, uid, pm) {  // заработок, части, рабочие дни за месяц мастера по дням расчёта
    var earn = null, parts = {}, cnt = {}, work = 0, y = yesterday(), seen = 0, total = 0;
    pmDates(pm).forEach(function (d) {
      total++; if (d <= y) seen++; else return;  // сегодняшние записи ещё не проведены: считаем по вчера, как в таблице зарплаты
      var v = dayVal(data, uid, d); if (v == null) return;
      earn = (earn || 0) + v; if (v > 0) work++;
      var s = (data.stats || {})[d.slice(0, 7)], x = s && (s.masters || {})[uid];
      var p = x && x.dp && x.dp[d], c = x && x.dc && x.dc[d];
      if (p) Object.keys(p).forEach(function (k) { var n = PART[k] || k; parts[n] = (parts[n] || 0) + p[k]; });
      if (c) Object.keys(c).forEach(function (k) { var n = PART[k] || k; cnt[n] = (cnt[n] || 0) + c[k]; });
    });
    return { earn: earn, parts: Object.keys(parts).map(function (k) { return [k + (cnt[k] ? ", " + cnt[k] : ""), parts[k]]; }), work: work, seen: seen, total: total };
  }
  function advList(data, uid, per) {  // авансы сотрудника, выданные в этот период (вычитаются из его выплаты)
    var ds = periodDates(per);
    return (((data.advances || {})[uid]) || []).filter(function (a) { return ds.indexOf(a.date) >= 0; });
  }
  function advSum(data, uid, per) { return advList(data, uid, per).reduce(function (a, x) { return a + (+x.sum || 0); }, 0); }

  function api(path, method, body) {
    if (DEMO) return Promise.reject(new Error("Демо: не сохраняется"));
    if (!API) return Promise.reject(new Error("Кабинет ещё не подключён к серверу"));
    var h = { "Content-Type": "application/json" };
    if (state.token) h.Authorization = "Bearer " + state.token;
    return fetch(API + path, { method: method || "GET", headers: h, body: body ? JSON.stringify(body) : undefined, credentials: "omit" })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) {
          if (r.status === 401 && path === "/me") { state.token = null; store(null); }
          if (r.status === 409 && j.need_pin) { var x = new Error("need"); x.need = true; x.name = j.name; throw x; }
          if (!r.ok) throw new Error(j.error || "Ошибка " + r.status);
          return j;
        });
      });
  }

  // ---------- экраны ----------
  function tab(name) {
    $$(".cb-tabs button").forEach(function (b) { b.classList.toggle("on", b.dataset.tab === name); });
    $$(".cb-p").forEach(function (p) { p.hidden = p.dataset.p !== name; });
    try { sessionStorage.setItem("cv_cab_tab", name); } catch (e) {}
  }
  function screenLogin() {
    show(".cb-login", true); show(".cb-tabs", false); show(".cb-out", false);
    $$(".cb-p").forEach(function (p) { p.hidden = !p.classList.contains("cb-pub"); });
    $(".cb-hello").textContent = "Кабинет мастера";
    try { var last = localStorage.getItem("cv_cab_phone"); if (last && !$("#cb-phone").value) $("#cb-phone").value = last; } catch (e) {}
  }
  function screenCabinet(data) {
    state.data = data;
    var role = data.user.role, mgrView = false, staff = role === "owner" || role === "manager";
    show(".cb-login", false); show(".cb-tabs", true); show(".cb-out", true);
    $$(".cb-tabs button").forEach(function (b) { b.hidden = b.dataset.roles.split(" ").indexOf(role) < 0 || (mgrView && ["mypay"].indexOf(b.dataset.tab) < 0); });
    var first = data.user.name.split(" ").slice(-1)[0];
    $(".cb-hello").textContent = staff ? first + ": " + ROLE[role] : "Здравствуйте, " + first + "!";
    renderRules(data);
    markMe(data.user.name);
    if (role === "manager") renderMgr(data);
    if (staff) { renderReport(data); renderExpenses(); renderSalary(data); renderTeam(data); }
    else if (!mgrView) { renderNums(data); renderPay(data); }
    var t = null; try { t = sessionStorage.getItem("cv_cab_tab"); } catch (e) {}
    var ok = $$(".cb-tabs button").filter(function (b) { return !b.hidden; }).map(function (b) { return b.dataset.tab; });
    tab(ok.indexOf(t) >= 0 ? t : ok[0]);
  }

  // ---------- общие куски ----------
  function months(stats) { return Object.keys(stats || {}).sort().reverse(); }
  function switcher(box, items, render) {
    box.innerHTML = items.map(function (x, i) { var cl = (i ? "" : "on") + (/, выплачено /.test(x[1]) ? " cb-paid-per" : ""); return '<button type="button" class="' + cl.trim() + '" data-k="' + x[0] + '">' + esc(x[1]) + "</button>"; }).join("");
    $$("button", box).forEach(function (b) {
      b.onclick = function () { $$("button", box).forEach(function (o) { o.classList.toggle("on", o === b); }); render(b.dataset.k); };
    });
    var pick = items.filter(function (x) { return x[0] === box.dataset.keep; })[0] || items[0];
    if (pick) { $$("button", box).forEach(function (o) { o.classList.toggle("on", o.dataset.k === pick[0]); }); render(pick[0]); }
  }
  function card(label, value, hint, cls) {
    return '<div class="cb-card' + (cls ? " " + cls : "") + '"><b>' + esc(value) + "</b><span>" + esc(label) + "</span>" + (hint ? "<small>" + esc(hint) + "</small>" : "") + "</div>";
  }
  function list(rows) { return '<ul class="cb-list">' + rows.map(function (r) { return "<li><span>" + esc(r[0]) + "</span><b>" + esc(r[1]) + "</b></li>"; }).join("") + "</ul>"; }

  // ---------- мастер и администратор: цифры ----------
  function renderNums(data) {
    var pk = Object.keys(data.pm || {}).sort().reverse();
    if (pk.length) {  // месяц мастера: с 3-го по 2-е
      switcher($(".cb-month"), pk.map(function (m) { return [m, MON1[+m.slice(5) - 1].replace(/^./, function (c) { return c.toUpperCase(); }) + " (с 3-го)"]; }), function (m) {
        var x = data.pm[m];
        // пояснение к каждой цифре: мастера не понимали, что они значат (17.12.2026)
        var NUMHINT = {
          "Сеансов": "Сколько записей вы провели. Каждая запись в DIKIDI считается один раз",
          "Часов массажа": "Сколько времени вы делали массаж: все сеансы, сложенные вместе",
          "Рабочих дней": "Дни, когда у вас был хотя бы один клиент",
          "Клиентов": "Разные люди. Если человек пришёл к вам дважды, он считается один раз",
          "Постоянных": "Какая часть ваших клиентов в этом месяце уже была у вас в прошлом месяце. Чем больше, тем чаще к вам возвращаются",
          "Мужчин": "Сколько сеансов было с мужчинами",
          "Смен": "Сколько смен вы отработали",
          "Выручка в смены": "Сколько касса приняла за ваши смены",
          "Средняя выручка смены": "Выручка в смены, делённая на число смен",
          "Абонементов продано": "Абонементы и сертификаты, которые продали вы"
        };
        $(".cb-numcards").innerHTML = '<p class="c-hint cb-wide">Здесь ваша работа, а не деньги: сколько клиентов вы приняли и как часто к вам возвращаются. Цифры за месяц мастера, ' + esc(x.range) + ". Сколько вы заработали, смотрите во вкладке «Зарплата».</p>" +
          x.cards.filter(function (c) { return c[0] !== "Выручка в смены" && c[0] !== "Средняя выручка смены"; })  // администраторам выручка не нужна (решение владельцев 17.12.2026)
            .map(function (c) { return card(c[0], c[1], NUMHINT[c[0]] || (c[2] && c[2] !== x.range ? c[2] : "")); }).join("");
        var st = (data.stats || {})[months(data.stats)[0]] || {};
        $(".cb-upd").textContent = st.updated ? "Обновлено " + st.updated + "." : "";
      });
      return;
    }
    var ms = months(data.stats), uid = data.user.id;
    if (!ms.length) { $(".cb-numcards").innerHTML = '<p class="c-hint">Цифры появятся после первой загрузки из DIKIDI.</p>'; return; }
    switcher($(".cb-month"), ms.map(function (m) { return [m, monthName(m)]; }), function (m) {
      var s = (data.stats[m].masters || {})[uid];
      $(".cb-numcards").innerHTML = s && s.cards ? s.cards.map(function (c) { return card(c[0], c[1], c[2]); }).join("") : '<p class="c-hint">За этот месяц цифр пока нет.</p>';
      $(".cb-upd").textContent = data.stats[m].updated ? "Обновлено " + data.stats[m].updated + "." : "";
    });
  }

  // ---------- управляющая: процент от выручки филиалов ----------
  function renderMgr(data) {
    var uid = data.user.id, ms = months(data.stats).filter(function (m) { return (data.stats[m].masters || {})[uid]; });
    if (!ms.length) { $(".cb-mg-cards").innerHTML = '<p class="c-hint">Зарплата появится после расчёта.</p>'; return; }
    switcher($(".cb-mg-month"), ms.map(function (m) { return [m, monthName(m)]; }), function (m) {
      var s = data.stats[m].masters[uid], mon = monthName(m).split(" ")[0];
      $(".cb-mg-cards").innerHTML = (s.cards || []).map(function (c, i) { return card(c[0], c[1], c[2], i === s.cards.length - 1 ? "cb-hot" : ""); }).join("");
      $(".cb-mg-prog").innerHTML = "";
      $(".cb-mg-parts").innerHTML = (s.parts || []).length ? "<h2>Из чего складывается</h2>" + list(s.parts.map(function (p) { return [p[0], rub(p[1])]; }).concat([["Аванс " + (s.advance_day || 17) + "-го числа", rub(s.advance)], ["Остаток " + (s.rest_day || 3) + "-го числа следующего месяца", rub(s.rest)]])) : "";
      $(".cb-mg-upd").textContent = data.stats[m].updated ? "Обновлено " + data.stats[m].updated + "." : "";
    });
  }

  // ---------- мастер и администратор: заработок ----------
  function renderPay(data) {
    var uid = data.user.id;
    var per = periodsNow()[0], est = estimate(data, uid, per), conf = data.payroll || {};
    var pm = per.slice(0, 7), ps = pmStat(data, uid, pm), pmTitle = MON1[+pm.slice(5) - 1].toLowerCase();
    $(".cb-paytext").innerHTML = rich(data.pay || "");
    var proj = ps.earn != null && ps.seen && ps.seen < ps.total ? Math.round(ps.earn / ps.seen * ps.total / 100) * 100 : null;
    if (proj && ps.earn) {
      var pct = Math.max(4, Math.min(100, Math.round(100 * ps.earn / proj))), perDay = ps.work ? ps.earn / ps.work : 0;
      $(".cb-prog").innerHTML = '<div class="cb-goal"><p>За ' + esc(pmTitle) + " (" + esc(pmName(pm)) + ", это обе выплаты месяца) уже заработано <b>" + rub(ps.earn) + "</b>. В том же темпе выйдет около <b>" + rub(proj) + '</b></p><div class="cb-bar"><i style="width:' + pct + '%"></i></div>' +
        '<p class="cb-goal-s"><span>' + rub(ps.earn) + " сейчас</span><span>" + rub(proj) + " прогноз</span></p>" + (perDay ? '<p class="cb-tip">Ещё 2 рабочих дня дадут около ' + rub(Math.round(perDay * 2 / 100) * 100) + "</p>" : "") + "</div>";
    } else $(".cb-prog").innerHTML = "";
    var edit = !!data.view;  // владелец или управляющая смотрят кабинет сотрудника: суммы по дням можно править
    var y = yesterday(), ds = periodsNow().reduce(function (a, p) { return a.concat(periodDates(p)); }, []).filter(function (d) { var lim = payDate(periodOfDate(d)) === today() ? today() : y; return d <= lim && (edit || dayVal(data, uid, d) != null); }).sort().reverse();  // в день выплаты в список входит и сегодня
    // Карточки: самое большее две, и каждая про одну конкретную выплату.
    // 1) в день выплаты (17-го и 3-го): «К выплате сегодня» за прошедший период;
    // 2) «Следующая выплата <дата>»: заработано в текущем периоде по вчера, минус авансы этого периода.
    // Итог за месяц мастера показывает шкала ниже, отдельной карточкой его не дублируем.
    var cards = "", payday = payDate(periodsNow()[1]) === today(), paynow = payDate(per) === today();
    if (paynow) {  // текущий период выплачивается сегодня (например, 30 декабря)
      var nc = ((conf[per] || {}).amounts || {})[uid], ne = estimate(data, uid, per), nb = nc != null ? nc : ne;
      if (nb != null) {
        var na = advSum(data, uid, per), nl = advList(data, uid, per);
        cards += card("К выплате сегодня, " + payDay(per), rub(Math.max(0, nb - na)),
          "За работу " + periodName(per) + ". Начислено " + rub(nb) + (nc != null ? "" : ", примерно, вместе с записями на сегодня") + (na ? ", аванс " + nl.map(function (a) { return rub(a.sum) + " от " + dm(a.date); }).join(", ") + ", остаток " + rub(Math.max(0, nb - na)) : ""), "cb-hot");
      }
    }
    if (payday) {
      var pp = periodsNow()[1], pe = estimate(data, uid, pp), pc = ((conf[pp] || {}).amounts || {})[uid], pb = pc != null ? pc : pe;
      if (pb != null) {
        var pa = advSum(data, uid, pp), pl = advList(data, uid, pp);
        cards += card("К выплате сегодня, " + payDay(pp), rub(Math.max(0, pb - pa)),
          "За работу " + periodName(pp) + ". Начислено " + rub(pb) + (pc != null ? "" : ", примерно") + (pa ? ", аванс " + pl.map(function (a) { return rub(a.sum) + " от " + dm(a.date); }).join(", ") + ", остаток " + rub(Math.max(0, pb - pa)) : ""), "cb-hot");
      }
    }
    var upto = periodDates(per).filter(function (d) { return d <= y; }).reduce(function (a, d) { var v = dayVal(data, uid, d); return v != null ? (a || 0) + v : a; }, null);
    var adv = advSum(data, uid, per), cf = ((conf[per] || {}).amounts || {})[uid], base = cf != null ? cf : upto;
    if (!paynow && (!payday || base || adv)) {
      var first = perStart(per).slice(5, 7) === per.slice(5, 7) ? String(+perStart(per).slice(8)) : dm(perStart(per));
      cards += card("Следующая выплата " + payDay(per) + (cf != null ? "" : ", примерно"), rub(Math.max(0, (base || 0) - adv)),
        (base ? "Заработано с " + first + "-го " + (cf != null ? "" : "по вчера, " + dm(y)) + ": " + rub(base) : "С " + first + "-го пока ничего не заработано") +
        (adv ? ", аванс " + advList(data, uid, per).map(function (a) { return rub(a.sum) + " от " + dm(a.date); }).join(", ") : "") +
        ". Сумма растёт каждый день, точную подтверждает управляющая", payday ? "" : "cb-hot");
    }
    var mA = pm + "-a", mB = pm + "-b", sumBox = "";
    (function () {  // итог за месяц по периодам выплат: заработано, уже выплачено, выплатим
      var rows = [], tot = 0, any = false;
      [mA, mB].forEach(function (k) {
        var c = ((conf[k] || {}).amounts || {})[uid], e = estimate(data, uid, k), v = c != null ? c : e;
        if (v == null) return; any = true; tot += v;
        var a = advSum(data, uid, k), paid = payDate(k) < today(), now = payDate(k) === today();
        rows.push('<li class="' + (paid ? "cb-paid" : "") + '"><span>' + esc(periodName(k)) + "<small>" + (paid ? "выплачено " : now ? "выплачиваем сегодня, " : "выплата ") + esc(payDay(k)) + (c != null ? "" : ", примерно") + (a ? ", аванс " + rub(a) : "") + "</small></span><b>" + rub(v) + "</b></li>");
      });
      if (any) sumBox = '<div class="cb-sumbox"><h3>Зарплата за месяц, ' + esc("с " + dmon(perStart(mA)) + " по " + dmon(perEnd(mB))) + '</h3><ul class="cb-list">' + rows.join("") + '<li class="cb-sum-tot"><span>Всего за месяц</span><b>' + rub(tot) + "</b></li></ul></div>";
    })();
    $(".cb-earn").innerHTML = (cards ? '<div class="cb-cards">' + cards + "</div>" : '<p class="c-hint">Зарплата появится после первого расчёта.</p>') + sumBox;
    $(".cb-days").innerHTML = (ds.length ? "<h2>По дням</h2>" + (edit ? '<p class="c-hint">Поправьте сумму дня и нажмите «Сохранить»: сотрудник увидит её как проверенную. Пустое поле вернёт сумму по расчёту.</p>' : "") + '<ul class="cb-list">' + ds.slice(0, edit ? 40 : 16).map(function (d) {
      var ok = dayConf(data, uid, d) != null, v = dayVal(data, uid, d), calc = dayCalc(data, uid, d), pd = payDate(periodOfDate(d)) < today() ? " cb-paid-day" : "";
      var parts = (function (t) { return t ? '<small class="cb-dp">' + esc(t) + "</small>" : ""; })(dayParts(data, uid, d));
      if (edit) return '<li class="cb-dedit' + pd + '" data-d="' + d + '"><span>' + dm(d) + '<small class="' + (ok ? "cb-ok" : "") + '">' + (ok ? "проверено" : d === today() ? "сегодня, по записям" : "по расчёту") + "</small>" + parts + (ok && calc != null && calc !== v ? '<small class="cb-dp">по расчёту ' + rub(calc) + "</small>" : "") +
        '</span><span class="cb-dedit-f"><input class="c-in-f cb-day-in" inputmode="numeric" value="' + (ok ? v : (v != null ? Math.round(v) : "")) + '" placeholder="0"> <button type="button" class="btn line cb-day-save">Сохранить</button></span></li>';
      return '<li class="' + pd.trim() + '"><span>' + dm(d) + '<small class="' + (ok ? "cb-ok" : "") + '">' + (ok ? "проверено" : d === today() ? "сегодня, по записям" : "примерно") + "</small>" + (ok ? "" : parts) + "</span><b>" + rub(v) + "</b></li>";
    }).join("") + "</ul>" + (edit ? '<p class="mk-err cb-dedit-err" role="status"></p>' : "") : "");
    if (edit) $$(".cb-day-save").forEach(function (b) {
      b.onclick = function () {
        var li = b.closest("li"), d = li.dataset.d, raw = $(".cb-day-in", li).value.replace(/\s/g, "");
        var calc = dayCalc(data, uid, d), sum = raw;
        if (raw !== "" && isNaN(+raw)) { $(".cb-dedit-err").textContent = "Сумма должна быть числом"; return; }
        if (raw !== "" && dayConf(data, uid, d) == null && calc != null && +raw === Math.round(calc)) sum = raw;  // подтверждаем расчёт как есть
        b.disabled = true;
        api("/payroll/day", "POST", { date: d, uid: uid, sum: sum }).then(function () { return api("/view?id=" + encodeURIComponent(uid)); })
          .then(function (nd) { var y = window.scrollY; viewAs(nd, "sal"); tab("pay"); window.scrollTo({ top: y, behavior: "instant" }); $(".cb-dedit-err").textContent = "Сохранено: " + dm(d) + (sum === "" ? ", вернули сумму по расчёту" : ", " + rub(+sum)) + "."; })
          .catch(function (e) { b.disabled = false; $(".cb-dedit-err").textContent = e.message; });
      };
    });
    $(".cb-parts").innerHTML = ps.parts.length ? "<h2>Из чего складывается за " + esc(pmTitle) + "</h2>" + '<p class="c-hint">' + esc(pmName(pm)) + "</p>" + list(ps.parts.map(function (p) { return [p[0], rub(p[1])]; })) : "";
    var hist = [], ppm = addMonth(pm, -1), pps = pmStat(data, uid, ppm);
    if (pps.earn != null) hist.push([ppm, pps.earn, ""]);
    Object.keys(data.history || {}).forEach(function (k) { var x = data.history[k]; if (k !== ppm) hist.push([k, x.earn, x.n ? "сеансов " + x.n : "", x.pm]); });
    hist.sort(function (a, b) { return a[0] < b[0] ? 1 : -1; });
    $(".cb-hist").innerHTML = hist.length ? "<h2>Прошлые месяцы</h2>" + '<ul class="cb-list">' + hist.map(function (h, i) {
      var pmLike = i === 0 && h[0] === ppm || h[3];
      return "<li><span>" + esc(MON1[+h[0].slice(5) - 1] + " " + h[0].slice(0, 4)) + "<small>" + esc(pmLike ? pmName(h[0]) : "календарный месяц") + (h[2] ? ", " + esc(h[2]) : "") + "</small></span><b>" + rub(h[1]) + "</b></li>";
    }).join("") + "</ul>" : "";
    var keys = Object.keys(conf).sort().reverse().filter(function (k) { return conf[k].amounts[uid] != null; });
    $(".cb-conf").innerHTML = keys.length ? "<h2>Подтверждено управляющей</h2>" + keys.map(function (k) {
      var a = advSum(data, uid, k), v = conf[k].amounts[uid], rows = [["Начислено", rub(v)]];
      if (a) { rows.push(["Аванс", rub(a)]); rows.push(["Остаток к выплате " + payDay(k), rub(Math.max(0, v - a))]); }
      else rows.push(["К выплате " + payDay(k), rub(v)]);
      return '<p class="c-hint">' + esc(periodName(k)) + "</p>" + list(rows);
    }).join("") : "";
  }

  // ---------- правила, отзывы ----------
  function renderRules(data) { $(".cb-rules").innerHTML = rich((data.settings ? data.settings.rules : data.rules) || "Правила и материалы появятся здесь."); }
  function markMe(name) {
    var li = null;
    $$(".mr-list li").forEach(function (x) { var me = x.dataset.name === name; x.classList.toggle("me", me); if (me) li = x; });
    var o = $(".mr-mine");
    if (!li) { o.textContent = ""; return; }
    var t = li.querySelector("em").textContent;
    o.textContent = "Ваше место: " + li.querySelector("i").textContent + ". Отзывов: " + li.querySelector(".mr-n").firstChild.textContent + "." + (t ? " " + t[0].toUpperCase() + t.slice(1) + "." : "");
  }

  // ---------- деньги: доходы и расходы ----------
  var MONEY = {};
  function loadMonth(m) {
    if (MONEY[m]) return Promise.resolve(MONEY[m]);
    if (DEMO) { MONEY[m] = demoMoney(m); return Promise.resolve(MONEY[m]); }
    return api("/expenses?month=" + m).then(function (j) { MONEY[m] = j; return j; });
  }
  function sumItems(items) { return (items || []).reduce(function (a, x) { return a + (+x.sum || 0); }, 0); }
  function sumObj(o) { return Object.keys(o || {}).reduce(function (a, k) { return a + (+o[k] || 0); }, 0); }
  function dm(d) { return d.slice(8) + "." + d.slice(5, 7); }

  // обязательные платежи: аренда и коммуналка из настроек (settings.fixed), зарплаты по периодам, управляющая
  function fixedFor(data, m) {
    var fx = ((data.settings || {}).fixed) || [], last = +new Date(Date.UTC(+m.slice(0, 4), +m.slice(5, 7), 0)).getUTCDate();
    return fx.map(function (f) { var d = Math.min(+f.day, last); return { date: m + "-" + (d < 10 ? "0" : "") + d, sum: +f.sum || 0, note: f.note || "", hint: f.hint || "" }; });
  }
  function payPlan(data, m, j) {
    var people = (data.people || []).filter(function (p) { return p.role === "master" || p.role === "admin"; });
    var mgr = (data.people || []).filter(function (p) { return p.role === "manager"; })[0];
    function tot(per) { return people.reduce(function (a, p) { var e = estimate(data, p.id, per); return a + (e || 0); }, 0); }
    function conf(per) { var c = ((data.payroll || {})[per] || {}).amounts; return c ? Object.keys(c).reduce(function (a, k) { return a + (+c[k] || 0); }, 0) : null; }
    var prev = addMonth(m, -1), items = fixedFor(data, m).map(function (f) { return [f.date, f.note + (f.hint ? " (" + f.hint + ")" : ""), f.sum]; });
    var pb = prev + "-b", pa = m + "-a", cb = conf(pb), ca = conf(pa);
    function adv(per) { return people.reduce(function (a, p) { return a + advSum(data, p.id, per); }, 0); }
    [prev + "-a", pb, pa, m + "-b"].forEach(function (per) {  // зарплаты, которые выплачиваются в этом месяце
      if (payDate(per).slice(0, 7) !== m) return;
      var c = conf(per);
      items.push([payDate(per), "Зарплата мастерам и администраторам " + periodName(per) + (c != null ? ", подтверждено" : ", примерно"), Math.max(0, (c != null ? c : tot(per)) - adv(per))]);
    });
    people.forEach(function (p) {  // выданные авансы: уже ушли из кассы, из выплаты вычтены
      ((data.advances || {})[p.id] || []).forEach(function (a) { if (a.date.slice(0, 7) === m) items.push([a.date, "Аванс " + p.name, +a.sum || 0]); });
    });
    if (mgr) {
      var sp = (((data.stats || {})[prev] || {}).masters || {})[mgr.id], sc = (((data.stats || {})[m] || {}).masters || {})[mgr.id];
      if (sp) items.push([m + "-" + ("0" + (sp.rest_day || 3)).slice(-2), mgr.name + ": остаток за " + MON1[+prev.slice(5) - 1], sp.rest || 0]);
      if (sc) items.push([m + "-" + (sc.advance_day || 17), mgr.name + ": аванс за " + MON1[+m.slice(5) - 1], sc.advance || 0]);
    }
    var t = today(), up = items.filter(function (x) { return x[0] >= t; }).sort(function (a, b) { return a[0] < b[0] ? -1 : 1; });
    var done = items.filter(function (x) { return x[0] < t; }).sort(function (a, b) { return a[0] < b[0] ? 1 : -1; });
    var left = up.reduce(function (a, x) { return a + x[2]; }, 0), paid = done.reduce(function (a, x) { return a + x[2]; }, 0);
    // нал в кассах по последним вечерним отчётам (факт, без прогнозов)
    var cash = (j && j.cash) || {}, cashSum = 0, cashTxt = Object.keys(cash).map(function (b) { cashSum += +cash[b].box || 0; return (BN[b] || b) + " " + rub(cash[b].box) + " на " + dm(cash[b].date); }).join(", ");
    var html = "<h2>Платежи</h2>";
    if (m === t.slice(0, 7)) {
      html += '<div class="cb-cards">' + card("Предстоит", rub(left), up.length ? "ближайший " + dm(up[0][0]) : "", "cb-hot") +
        card("Нал в кассах", cashTxt ? rub(cashSum) : "нет данных", cashTxt || "появится после вечерних отчётов") + "</div>";
    }
    function short(x) { return x.replace(/Зарплата мастерам и администраторам /, "Зарплата ").replace(/, (примерно|подтверждено)$/, "").replace(/ \(коммуналка по запросу\)/, " + коммуналка"); }
    function row(x, past) {
      return '<li class="' + (past ? "cb-paid" : "cb-due") + '"><span>' + dm(x[0]) + " · " + esc(short(x[1])) + "</span><b>" + rub(x[2]) + "</b></li>";
    }
    html += (up.length ? '<ul class="cb-list">' + up.map(function (x) { return row(x, false); }).join("") + "</ul>" : "") +
      (done.length ? '<ul class="cb-list cb-list-paid">' + done.map(function (x) { return row(x, true); }).join("") + "</ul>" : "");
    return html;
  }

  function renderReport(data) {
    var m0 = today().slice(0, 7);
    switcher($(".cb-rep-m"), [[m0, monthName(m0)], [addMonth(m0, -1), monthName(addMonth(m0, -1))]], function (m) {
      loadMonth(m).then(function (j) {
        var inc = (j.income || {}).days || {}, ex = Object.assign({}, j.expenses || {});
        fixedFor(data, m).forEach(function (f) { if (f.date <= today()) ex[f.date] = (ex[f.date] || []).concat([{ sum: f.sum, note: f.note }]); });
        var days = Object.keys(inc).concat(Object.keys(ex)).filter(function (d, i, a) { return a.indexOf(d) === i; }).sort().reverse();
        var tIn = 0, tEx = 0, byBr = {};
        days.forEach(function (d) { var b = inc[d] || {}; Object.keys(b).forEach(function (k) { tIn += b[k]; byBr[k] = (byBr[k] || 0) + b[k]; }); tEx += sumItems(ex[d]); });
        var st = (data.stats || {})[m], pay = st ? Object.keys(st.masters || {}).reduce(function (a, k) { return a + (+st.masters[k].earn || 0); }, 0) : 0;
        $(".cb-repcards").innerHTML = card("Прибыль", rub(tIn - tEx - pay), "", "cb-hot") +
          card("Доходы", rub(tIn), Object.keys(byBr).map(function (k) { return (BN[k] || k) + " " + rub(byBr[k]); }).join(", ")) + card("Расходы", rub(tEx)) + card("Зарплата", rub(pay), "примерно");
        var BRS = ["reutov", "lyubertsy", "nekrasovka"];
        $(".cb-reptbl").innerHTML = days.length ? payPlan(data, m, j) + '<details class="cb-more" open><summary>Доходы и расходы по дням</summary><div class="cb-scroll"><table class="cb-tbl cb-days-tbl"><tr><th>День</th>' + BRS.map(function (b) { return "<th>" + esc(BN[b] || b) + "</th>"; }).join("") + "<th>Доходы</th><th>Расходы</th><th>На что</th></tr>" + days.map(function (d) {
          var b = inc[d] || {};
          return "<tr><td>" + dm(d) + "</td>" + BRS.map(function (k) { return "<td>" + (b[k] ? rub(b[k]) : "") + "</td>"; }).join("") + "<td><b>" + rub(sumObj(b)) + "</b></td><td>" + (sumItems(ex[d]) ? rub(sumItems(ex[d])) : "") + '</td><td class="cb-wrap">' + esc((ex[d] || []).map(function (x) { return x.note; }).filter(Boolean).join(", ")) + "</td></tr>";
        }).join("") + "</table></div></details>" + ((j.income || {}).updated ? '<p class="mr-upd">Обновлено ' + esc(j.income.updated) + "</p>" : "") : '<p class="c-hint">За этот месяц данных пока нет.</p>';
      }).catch(function (e) { $(".cb-reptbl").innerHTML = '<p class="mk-err">' + esc(e.message) + "</p>"; });
    });
  }

  function expRow(x) {
    return '<div class="cb-exp-row"><input class="c-in-f cb-exp-sum" inputmode="decimal" placeholder="Сумма" value="' + esc(x ? x.sum : "") + '"><input class="c-in-f cb-exp-note" maxlength="200" placeholder="На что" value="' + esc(x ? x.note : "") + '"></div>';
  }
  function renderExpenses() {
    var d = $("#cb-exp-d"); if (!d.value) d.value = today();
    function fill() {
      loadMonth(d.value.slice(0, 7)).then(function (j) {
        var ex = j.expenses || {}, items = ex[d.value] || [], ks = Object.keys(ex).sort().reverse();
        $(".cb-exp-rows").innerHTML = (items.length ? items : [null, null]).map(expRow).join("");
        $(".cb-exp-list").innerHTML = ks.length ? list(ks.map(function (k) { return [dm(k) + " · " + (ex[k].map(function (x) { return x.note; }).filter(Boolean).join(", ") || "без описания"), rub(sumItems(ex[k]))]; })) +
          '<p class="mr-upd">Итого за месяц: ' + rub(ks.reduce(function (a, k) { return a + sumItems(ex[k]); }, 0)) + "</p>" : '<p class="c-hint">В этом месяце расходов пока нет.</p>';
      }).catch(function (e) { $(".cb-exp-err").textContent = e.message; });
    }
    d.onchange = fill; fill();
    $(".cb-exp-add").onclick = function () { $(".cb-exp-rows").insertAdjacentHTML("beforeend", expRow(null)); };
    $(".cb-exp-save").onclick = function () {
      var items = $$(".cb-exp-row").map(function (r) { return { sum: $(".cb-exp-sum", r).value.trim(), note: $(".cb-exp-note", r).value.trim() }; }).filter(function (x) { return x.sum; });
      api("/expenses", "POST", { date: d.value, items: items }).then(function () {
        delete MONEY[d.value.slice(0, 7)]; $(".cb-exp-err").textContent = "Сохранено"; fill(); renderReport(state.data);
      }).catch(function (e) { $(".cb-exp-err").textContent = e.message; });
    };
  }

  // ---------- зарплата: проверка и подтверждение ----------
  var SAL_PER = "", BACK_Y = null;  // выбранный период: после «Подтвердить» и аванса остаёмся на нём и на том же месте страницы
  function renderSalary(data) {
    renderDay(data);
    var people = (data.people || []).filter(function (p) { return p.role === "master" || p.role === "admin"; });
    // сначала период, который ещё не выплачен; выплаченный идёт вторым и зачёркнут
    var pers = periodsNow(), t0 = today();
    if (payDate(pers[1]) >= t0) pers = pers.slice().reverse();
    $(".cb-sal-m").dataset.keep = SAL_PER || "";
    switcher($(".cb-sal-m"), pers.map(function (p) { var paid = payDate(p) < t0; return [p, periodName(p) + (paid ? ", выплачено " : ", выплата ") + payDay(p)]; }), function (per) {
      var conf = (data.payroll || {})[per] || {};
      var tAdv = 0;
      $(".cb-sal").innerHTML = '<div class="cb-scroll"><table class="cb-tbl"><tr><th>Сотрудник</th><th>По расчёту</th><th>Итог за период</th><th>Аванс</th><th>На руки</th><th></th></tr>' + people.map(function (p) {
        var est = estimate(data, p.id, per), c = (conf.amounts || {})[p.id], al = advList(data, p.id, per), a = advSum(data, p.id, per), v = c != null ? c : (est != null ? Math.round(est) : "");
        tAdv += a;
        return '<tr data-id="' + esc(p.id) + '" data-adv="' + a + '"><td>' + esc(p.name) + "<small>" + esc(ROLE[p.role]) + "</small></td><td>" + (est == null ? "" : rub(est)) +
          '</td><td><input class="c-in-f cb-sal-in" inputmode="numeric" value="' + esc(v) + '">' + (c != null && est != null && Math.round(est) !== c ? '<small class="cb-sal-diff">по дням ' + rub(est) + "</small>" : "") + "</td><td>" +
          al.map(function (x) { return '<button type="button" class="cb-adv-x" title="Убрать аванс" data-at="' + esc(x.at) + '">' + rub(x.sum) + "<small>" + dm(x.date) + "</small></button>"; }).join("") +
          '</td><td class="cb-sal-net">' + (v === "" ? "" : rub(Math.max(0, v - a))) + '</td><td><button type="button" class="btn ' + (c != null ? 'line cb-sal-done' : 'lamp') + ' cb-sal-one">' + (c != null ? 'Подтверждено' : 'Подтвердить') + '</button> <button type="button" class="btn line cb-sal-view">Сверить</button> <button type="button" class="btn line cb-adv">+ Аванс</button></td></tr>';
      }).join("") + "<tr><td><b>Всего</b></td><td><b>" + rub(people.reduce(function (a, p) { return a + (estimate(data, p.id, per) || 0); }, 0)) + "</b></td><td></td><td><b>" + (tAdv ? rub(tAdv) : "") + "</b></td><td></td><td></td></tr></table></div>" + (conf.at ? '<p class="mr-upd">Подтверждено ' + esc(conf.at) + (conf.by ? ", " + esc(conf.by) : "") + ".</p>" : "");
      $$(".cb-sal-in").forEach(function (inp) {
        inp.oninput = function () { var tr = inp.closest("tr"), v = +inp.value.replace(/\s/g, ""); $(".cb-sal-net", tr).textContent = inp.value.trim() === "" ? "" : rub(Math.max(0, v - (+tr.dataset.adv || 0))); };
      });
      function reload(msg) { var y = window.scrollY; SAL_PER = per; return api("/me").then(function (j) { state.data = j; renderSalary(j); $(".cb-sal-err").textContent = msg; window.scrollTo({ top: y, behavior: "instant" }); }); }
      $$(".cb-adv").forEach(function (b) {
        b.onclick = function () {
          var tr = b.closest("tr"), name = $("td", tr).firstChild.textContent;
          if (b.disabled) return;
          var v = window.prompt("Аванс для " + name + ", сумма в рублях:", "");
          if (!v || !v.replace(/\D/g, "")) return;
          // дата выдачи решает, из какой выплаты вычтется аванс: 3–16 из выплаты 17-го, 17–2 из выплаты 3-го.
          // В день выплаты (17-го и 3-го) по умолчанию вчера: деньги, выданные в день зарплаты, обычно и есть эта зарплата
          var td = today(), dd = +td.slice(8), def = (dd === 17 || dd === 3) ? yesterday() : td;
          var ds = window.prompt("Дата выдачи (ДД.ММ). От неё зависит, из какой выплаты вычтется аванс: выдан 3–16 числа, из выплаты 17-го; выдан 17–2, из выплаты 3-го.", def.slice(8) + "." + def.slice(5, 7));
          if (ds == null) return;
          var m = ds.trim().match(/^(\d{1,2})[.,/](\d{1,2})$/);
          if (!m) { $(".cb-sal-err").textContent = "Дата в виде ДД.ММ, например 15.12"; return; }
          var y = +td.slice(0, 4); if (+m[2] === 12 && td.slice(5, 7) === "01") y--;
          var date = y + "-" + ("0" + m[2]).slice(-2) + "-" + ("0" + m[1]).slice(-2);
          b.disabled = true;
          api("/advances", "POST", { uid: tr.dataset.id, date: date, sum: v.replace(/\s/g, "") }).then(function () { return reload("Аванс записан: " + name + ", " + rub(+v.replace(/\D/g, "")) + " от " + dm(date) + ", вычтется из выплаты " + payDay(periodOfDate(date)) + "."); })
            .catch(function (e) { b.disabled = false; $(".cb-sal-err").textContent = e.message; });
        };
      });
      $$(".cb-adv-x").forEach(function (b) {
        b.onclick = function () {
          var tr = b.closest("tr");
          if (!window.confirm("Убрать этот аванс?")) return;
          api("/advances", "POST", { uid: tr.dataset.id, at: b.dataset.at, delete: true }).then(function () { return reload("Аванс убран."); })
            .catch(function (e) { $(".cb-sal-err").textContent = e.message; });
        };
      });
      // подтвердить одного: к уже подтверждённым суммам периода добавляем (или меняем) сумму этого сотрудника
      $$(".cb-sal-one").forEach(function (b) {
        b.onclick = function () {
          var tr = b.closest("tr"), v = $(".cb-sal-in", tr).value.replace(/\s/g, ""), name = $("td", tr).firstChild.textContent;
          if (v === "" || isNaN(+v)) { $(".cb-sal-err").textContent = "Впишите сумму для " + name; return; }
          var am = {}, old = conf.amounts || {};
          for (var k in old) am[k] = old[k];
          am[tr.dataset.id] = v;
          b.disabled = true;
          api("/payroll/confirm", "POST", { period: per, amounts: am }).then(function () { return reload("Подтверждено: " + name + ", " + rub(+v) + ". В кабинете сотрудника теперь эта сумма."); })
            .catch(function (e) { b.disabled = false; $(".cb-sal-err").textContent = e.message; });
        };
      });
      $$(".cb-sal-in").forEach(function (inp) {
        inp.addEventListener("input", function () { var b = $(".cb-sal-one", inp.closest("tr")); b.textContent = "Подтвердить"; b.className = "btn lamp cb-sal-one"; });
      });
      $$(".cb-sal-view").forEach(function (b) {
        b.onclick = function () {
          var id = b.closest("tr").dataset.id;
          BACK_Y = window.scrollY; SAL_PER = per;
          api("/view?id=" + encodeURIComponent(id)).then(function (d) { viewAs(d, "sal"); tab("pay"); }).catch(function (e) { $(".cb-sal-err").textContent = e.message; });
        };
      });
      $(".cb-sal-ok").onclick = function () {
        var am = {}; $$(".cb-sal tr[data-id]").forEach(function (tr) { var v = $(".cb-sal-in", tr).value.replace(/\s/g, ""); if (v !== "") am[tr.dataset.id] = v; });
        api("/payroll/confirm", "POST", { period: per, amounts: am }).then(function () {
          var y = window.scrollY; SAL_PER = per;
          return api("/me").then(function (j) { state.data = j; renderSalary(j); $(".cb-sal-err").textContent = "Подтверждено. Сотрудники видят точные суммы."; window.scrollTo({ top: y, behavior: "instant" }); });
        }).catch(function (e) { $(".cb-sal-err").textContent = e.message; });
      };
    });
  }

  function renderDay(data) {
    var people = (data.people || []).filter(function (p) { return p.role === "master" || p.role === "admin"; }), inp = $("#cb-day-d");
    if (!inp) return;
    if (!inp.value) inp.value = yesterday();
    function fill() {
      var d = inp.value, c = (data.paydays || {})[d] || {};
      var rows = people.filter(function (p) { return dayVal(data, p.id, d) != null; });
      $(".cb-day").innerHTML = rows.length ? '<div class="cb-scroll"><table class="cb-tbl"><tr><th>Сотрудник</th><th>По расчёту</th><th>За день</th></tr>' + rows.map(function (p) {
        var calc = dayCalc(data, p.id, d), cf = dayConf(data, p.id, d);
        return '<tr data-id="' + esc(p.id) + '"><td>' + esc(p.name) + "</td><td>" + (calc == null ? "" : rub(calc)) + '</td><td><input class="c-in-f cb-day-in" inputmode="numeric" value="' + esc(cf != null ? cf : (calc != null ? calc : "")) + '"></td></tr>';
      }).join("") + "</table></div>" + (c.at ? '<p class="mr-upd">День проверен ' + esc(c.at) + (c.by ? ", " + esc(c.by) : "") + ".</p>" : "") : '<p class="c-hint">За этот день записей нет.</p>';
      $(".cb-day-ok").hidden = !rows.length;
    }
    inp.onchange = fill; fill();
    $(".cb-day-ok").onclick = function () {
      var am = {}; $$(".cb-day tr[data-id]").forEach(function (tr) { var v = $(".cb-day-in", tr).value.replace(/\s/g, ""); if (v !== "") am[tr.dataset.id] = v; });
      api("/payroll/day", "POST", { date: inp.value, amounts: am }).then(function () {
        var y = window.scrollY;
        return api("/me").then(function (j) { state.data = j; renderSalary(j); $(".cb-day-err").textContent = "День подтверждён."; window.scrollTo({ top: y, behavior: "instant" }); });
      }).catch(function (e) { $(".cb-day-err").textContent = e.message; });
    };
  }

  // ---------- команда ----------
  function renderTeam(data) {
    var people = data.people || [], owner = data.user.role === "owner";
    $(".cb-add").hidden = !owner; $(".cb-own-texts").hidden = !owner; $(".cb-team-hint").hidden = !owner; $(".cb-collect").hidden = !owner;
    $$("[data-open]").forEach(function (b) { b.onclick = function () { window.cabinetOpen(b.dataset.open); }; });
    var rc = $(".cb-recalc");
    if (rc) rc.onclick = function () {  // пересчёт по уже загруженным данным: после смены формулы или ставок
      var m0 = today().slice(0, 7);
      $(".cb-recalc-msg").textContent = "Считаю...";
      api("/admin/recompute", "POST", { month: addMonth(m0, -1) }).then(function () { return api("/admin/recompute", "POST", { month: m0 }); })
        .then(function () { return api("/me"); }).then(function (j) { state.data = j; $(".cb-recalc-msg").textContent = "Готово, зарплата пересчитана за этот и прошлый месяц."; })
        .catch(function (e) { $(".cb-recalc-msg").textContent = e.message; });
    };
    $(".cb-people").innerHTML = people.map(function (p) {
      return '<li data-id="' + esc(p.id) + '"><div><b>' + esc(p.name) + "</b><small>" + esc(ROLE[p.role] || "") +
        ((p.branches || []).length && p.role !== "owner" && p.role !== "manager" ? ", " + p.branches.map(function (b) { return BN[b]; }).join(", ") : "") +
        (p.ph4 ? " · номер …" + esc(p.ph4) : "") + (p.has_pin ? " · PIN задан" : " · ещё не входил") + "</small></div>" +
        '<div class="cb-pbtn">' + (p.role === "master" || p.role === "admin" || (owner && p.role === "manager") ? '<button type="button" class="btn line cb-view">Открыть кабинет</button>' : "") + (owner ? "" + (p.has_pin && p.id !== data.user.id ? '<button type="button" class="btn line cb-reset">Сбросить PIN</button>' : "") +
          (p.id !== data.user.id ? '<button type="button" class="btn line cb-del">Удалить</button>' : "") : "") + "</div></li>";
    }).join("");
    $$(".cb-view").forEach(function (b) {
      b.onclick = function () {
        var id = b.closest("li").dataset.id;
        if (DEMO) { var d = Object.assign({}, data, { user: people.filter(function (p) { return p.id === id; })[0], view: true }); delete d.settings; viewAs(d); return; }
        var pp = people.filter(function (p) { return p.id === id; })[0];
        if (pp && pp.role === "manager") { viewAs(Object.assign({}, data, { user: pp, view: true })); return; } // управляющая видит то же, что владелец, кроме добавления людей
        api("/view?id=" + encodeURIComponent(id)).then(viewAs).catch(function (e) { $(".cb-oerr").textContent = e.message; });
      };
    });
    if (!owner) return;
    $(".cb-add-br").innerHTML = Object.keys(BN).map(function (b) { return '<label class="cb-chk"><input type="checkbox" name="cb-nb" value="' + b + '"> ' + esc(BN[b]) + "</label>"; }).join("");
    function base() { return people.map(function (p) { return { id: p.id, name: p.name, role: p.role, branches: p.branches, aliases: p.aliases || [] }; }); }
    function save(lst, msg) {
      api("/admin/people", "POST", { people: lst }).then(function (j) { data.people = j.people; renderTeam(data); renderSalary(data); $(".cb-oerr").textContent = msg; })
        .catch(function (e) { $(".cb-oerr").textContent = e.message; });
    }
    $$(".cb-reset").forEach(function (b) {
      b.onclick = function () {
        if (!confirm("Сбросить PIN? Человек задаст новый при следующем входе.")) return;
        api("/admin/reset", "POST", { id: b.closest("li").dataset.id }).then(function () { return api("/me"); })
          .then(function (j) { state.data = j; renderTeam(j); $(".cb-oerr").textContent = "PIN сброшен"; })
          .catch(function (e) { $(".cb-oerr").textContent = e.message; });
      };
    });
    $$(".cb-del").forEach(function (b) {
      b.onclick = function () {
        var li = b.closest("li");
        if (!confirm("Удалить " + li.querySelector("b").textContent + " из кабинета?")) return;
        save(base().filter(function (p) { return p.id !== li.dataset.id; }), "Удалено");
      };
    });
    $(".cb-add-go").onclick = function () {
      var name = $(".cb-add-name").value.trim(), phone = $(".cb-add-phone").value.trim(), role = $(".cb-add-role").value;
      var brs = $$('input[name="cb-nb"]:checked').map(function (x) { return x.value; });
      if (!name || !phone) { $(".cb-oerr").textContent = "Введите имя и номер"; return; }
      if ((role === "master" || role === "admin") && !brs.length) { $(".cb-oerr").textContent = "Отметьте филиал"; return; }
      save(base().concat([{ name: name, phone: phone, role: role, branches: brs }]), "Добавлено. Отправьте человеку ссылку chuvstvuy.com/master");
      $(".cb-add-name").value = ""; $(".cb-add-phone").value = "";
    };
    var st = data.settings || {};
    $(".cb-ed-pay").value = st.pay_text || ""; $(".cb-ed-rules").value = st.rules || "";
    $(".cb-save").onclick = function () {
      var body = { pay_text: $(".cb-ed-pay").value, rules: $(".cb-ed-rules").value };
      api("/admin/settings", "POST", body).then(function () { data.settings = Object.assign(st, body); renderRules(data); $(".cb-oerr").textContent = "Сохранено"; })
        .catch(function (e) { $(".cb-oerr").textContent = e.message; });
    };
  }

  // просмотр кабинета сотрудника владельцем или управляющей
  var home = null;
  function viewAs(d, back) {
    home = home || state.data;
    screenCabinet(d);
    $$(".cb-viewbar").forEach(function (x) { x.remove(); });  // одна плашка, даже если открыли второй раз
    var bar = document.createElement("p"); bar.className = "cb-demo cb-viewbar";
    bar.innerHTML = "Вы смотрите кабинет: <b>" + esc(d.user.name) + '</b>. <button type="button" class="cb-back">Вернуться в свой</button>';
    $(".cb-top").after(bar);
    $(".cb-back", bar).onclick = function () {  // назад к своей таблице: свежие суммы, тот же период и то же место на странице
      bar.remove(); var h = home, y = BACK_Y; home = null; BACK_Y = null;
      function done(dd) { screenCabinet(dd); tab(back || "team"); if (y != null) window.scrollTo({ top: y, behavior: "instant" }); }
      api("/me").then(function (j) { state.data = j; done(j); }).catch(function () { done(h); });
    };
    window.scrollTo(0, 0);
  }

  // ---------- для ночного сбора (страница, где вошёл владелец) ----------
  window.cabinetPeople = function () { return api("/me").then(function (j) { return j.people; }); };
  window.cabinetUpload = function (month, masters, updated) { return api("/admin/stats", "POST", { month: month, masters: masters, updated: updated }); };
  window.cabinetIncome = function (month, days, updated) { return api("/admin/income", "POST", { month: month, days: days, updated: updated }); };
  window.cabinetMonth = function (month) { return api("/expenses?month=" + month); };
  // добавить сотрудников из DIKIDI: [{name, phone, role, branches, aliases}]; существующих (по имени) не дублирует
  window.cabinetAddPeople = function (list) {
    return api("/me").then(function (j) {
      var cur = j.people.map(function (p) { return { id: p.id, name: p.name, role: p.role, branches: p.branches, aliases: p.aliases || [] }; });
      var names = cur.map(function (p) { return p.name.toLowerCase(); });
      var add = list.filter(function (p) { return names.indexOf(p.name.toLowerCase()) < 0; });
      return api("/admin/people", "POST", { people: cur.concat(add) }).then(function (r) { return add.length + " добавлено, всего " + r.people.length; });
    });
  };

  // ---------- мост ночного сбора ----------
  // Владелец, вошедший в кабинет, нажимает «Собрать данные»: кабинет открывает DIKIDI или таблицу во вкладке,
  // скрипт сбора там (tools/collect-*.js) присылает строки сюда через postMessage, а кабинет отправляет их на сервер
  // от имени владельца. Ключи и токены никуда не копируются.
  var ALLOW = { "https://dikidi.ru": 1, "https://docs.google.com": 1 };
  window.addEventListener("message", function (ev) {
    if (!ALLOW[ev.origin] || !ev.data || ev.data.cv !== "ingest" || !state.token) return;
    var d = ev.data;
    api("/ingest/" + d.kind, "POST", { month: d.month, branch: d.branch, rows: d.rows })
      .then(function (j) { ev.source.postMessage({ cv: "ingest-ok", id: d.id, people: j.people }, ev.origin); })
      .catch(function (e) { ev.source.postMessage({ cv: "ingest-err", id: d.id, error: e.message }, ev.origin); });
  });
  window.cabinetOpen = function (url) { return window.open(url, "_blank"); };

  // ---------- вход и выход ----------
  $(".cb-out").onclick = function () { state.token = null; store(null); screenLogin(); };
  var setting = false;
  $(".cb-go").onclick = function () {
    var phone = $("#cb-phone").value.trim(), pin = $("#cb-pin").value.trim(), err = $(".cb-err");
    err.textContent = "";
    if (phone.replace(/\D/g, "").length < 10) { err.textContent = "Введите номер телефона полностью"; return; }
    if (setting) {
      if (!/^\d{4,8}$/.test(pin)) { err.textContent = "PIN: от 4 до 8 цифр"; return; }
      if (pin !== $("#cb-pin2").value.trim()) { err.textContent = "PIN не совпадает"; return; }
    } else if (pin && !/^\d{4,8}$/.test(pin)) { err.textContent = "PIN: от 4 до 8 цифр"; return; }
    api(setting ? "/setpin" : "/login", "POST", { phone: phone, pin: pin }).then(function (j) {
      try { localStorage.setItem("cv_cab_phone", phone); } catch (e) {}
      state.token = j.token; store(j.token); $("#cb-pin").value = ""; $("#cb-pin2").value = "";
      setting = false; show(".cb-pin2", false); $(".cb-go").textContent = "Войти"; $(".cb-pin-l").textContent = "PIN";
      return load();
    }).catch(function (e) {
      if (e.need) {
        setting = true; show(".cb-pin2", true);
        $(".cb-pin-l").textContent = "Придумайте PIN: от 4 до 8 цифр";
        $(".cb-go").textContent = "Сохранить PIN и войти";
        err.textContent = "Здравствуйте, " + e.name + "! Это первый вход: задайте PIN.";
        $("#cb-pin").value = ""; $("#cb-pin").focus();
      } else err.textContent = e.message;
    });
  };
  ["#cb-pin", "#cb-pin2"].forEach(function (s) { $(s).addEventListener("keydown", function (e) { if (e.key === "Enter") $(".cb-go").click(); }); });
  $$(".cb-tabs button").forEach(function (b) { b.onclick = function () { tab(b.dataset.tab); }; });
  function load() {
    return api("/me").then(screenCabinet).catch(function (e) { screenLogin(); $(".cb-err").textContent = e.message === "Нужно войти" ? "" : e.message; });
  }

  // ---------- демо ----------
  function demoMoney(m) {
    var inc = {}, ex = {};
    for (var i = 0; i < 8; i++) {
      var k = m + "-0" + (i + 1);
      inc[k] = { reutov: 21000 + i * 900, lyubertsy: 26000 + i * 700, nekrasovka: 32000 + i * 1100 };
      ex[k] = i % 3 ? [{ sum: 1800 + i * 150, note: "масло, полотенца" }] : [{ sum: 4500, note: "химчистка" }, { sum: 900, note: "вода" }];
    }
    return { income: { updated: "08.12.2026 03:00", days: inc }, expenses: ex };
  }
  function demo(role) {
    var per = periodsNow();
    var people = CFG.masters.slice(0, 6).map(function (n, i) { return { id: "d" + i, name: n, role: "master", branches: ["reutov"], has_pin: i % 2 === 0, ph4: String(1000 + i * 1111).slice(-4) }; });
    people.push({ id: "a1", name: "Лилия", role: "admin", branches: ["nekrasovka"], has_pin: true, ph4: "7788" });
    var me = role === "owner" ? { id: "o", name: "Екатерина", role: "owner", has_pin: true } : role === "manager" ? { id: "mm", name: "Мария", role: "manager", has_pin: true } : people[1];
    var st = {};
    people.forEach(function (p, i) {
      var earn = 38500 - i * 2600, pp = {}; pp[per[0]] = Math.round(earn * 0.45); pp[per[1]] = Math.round(earn * 0.55);
      st[p.id] = p.role === "admin"
        ? { cards: [["Смен", "6"], ["Выручка в смены", "212 400 ₽"], ["Абонементов продано", "3"]], earn: 26400, periods: pp, proj: 68000, proj_hint: "Ещё 2 смены дадут около 7 000 ₽", parts: [["Смены (тест)", 18000], ["Доплаты (тест)", 8400]] }
        : { cards: [["Сеансов", String(39 - i * 3)], ["Часов массажа", String(42 - i * 3)], ["Загрузка смен", (78 - i * 5) + "%"], ["Клиентов", String(33 - i * 2)], ["Вернулись", (48 - i * 4) + "%"], ["Мужчин", String(5 - i % 3)]],
          earn: earn, periods: pp, proj: Math.round(earn * 31 / 8 / 100) * 100, proj_hint: "Ещё 2 смены дадут около 8 000 ₽ (тестовая цифра)",
          parts: [["Сеансы (тест)", 30000], ["Доплаты (тест)", 5000]] };
      var dd = {}, y = yesterday();
      per.forEach(function (q) { periodDates(q).forEach(function (d, k) { if (d <= y && k % 3 !== 2) dd[d] = 4400 - i * 300 + (k % 2) * 1100; }); });
      st[p.id].days = dd;
    });
    var pr = {}; pr[per[1]] = { at: "03.12.2026 12:10", by: "Мария", amounts: { d1: 31200 } };
    var data = { user: me, stats: {}, people: [me].concat(people),
      pay: "Здесь будет описание, как считается заработок.",
      rules: "# Тестовые правила\n\nСтандарты работы, как встречать клиента, как просить отзыв.\n\n- Пункт один\n- Пункт два",
      settings: { pay_text: "Формула зарплаты.", rules: "# Тестовые правила\n\nТекст правил." }, payroll: pr, paydays: {}, advances: { d1: [{ date: today(), sum: 5000, at: "x1", by: "Мария" }] } };
    data.stats[yesterday().slice(0, 7)] = { updated: "тест", masters: st };
    if (today().slice(0, 7) !== yesterday().slice(0, 7)) data.stats[today().slice(0, 7)] = { updated: "тест", masters: st };
    data.paydays[yesterday()] = { at: "тест", by: "Мария", amounts: { d1: 5000 } };
    screenCabinet(data);
    var note = document.createElement("p"); note.className = "cb-demo"; note.textContent = "Демо на тестовых цифрах. Настоящие данные появятся после первой ночной загрузки.";
    $(".cb-top").after(note);
  }

  // ---------- старт ----------
  if (DEMO) demo(DEMO);
  else { state.token = stored(); if (state.token) load(); else screenLogin(); }
})();
