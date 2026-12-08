/* Кабинет мастера: вход по PIN, свои цифры, отзывы, заработок, правила, раздел владельца.
   Сервер: Yandex Cloud Functions за API-шлюзом, адрес в data.json → site.cabinet_api.
   Вход: номер телефона из списка владельца + PIN, при первом входе PIN задаётся.
   Демо без сервера: /master/#demo (мастер) или /master/#demo-owner (владелец). */
(function () {
  "use strict";
  var CFG = JSON.parse(document.getElementById("cb-cfg").textContent);
  var API = (CFG.api || "").replace(/\/$/, "");
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var KEY = "cv_cab";
  var DEMO = /^#demo/.test(location.hash) ? (location.hash === "#demo-owner" ? "owner" : "master") : "";
  var state = { token: null, me: null };

  function store(v) { try { v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY); } catch (e) {} }
  function stored() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function num(n) { return n == null || n === "" ? "нет данных" : String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " "); }
  function rub(n) { return n == null ? "нет данных" : num(Math.round(n)) + " ₽"; }
  function monthName(k) {
    var m = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"];
    var p = k.split("-"); return m[+p[1] - 1] + " " + p[0];
  }

  function api(path, method, body) {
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
  function show(sel, on) { var el = $(sel); if (el) el.hidden = !on; }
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
    state.me = data.user;
    show(".cb-login", false); show(".cb-tabs", true); show(".cb-out", true);
    var owner = data.user.role === "owner";
    $('.cb-tabs [data-tab="own"]').hidden = !owner;
    $(".cb-hello").textContent = (owner ? "" : "Здравствуйте, ") + data.user.name.split(" ").slice(-1)[0] + (owner ? ": владелец" : "!");
    renderNums(data);
    renderPay(data);
    renderRules(data);
    markMe(data.user.name);
    if (owner) renderOwner(data);
    var t = null; try { t = sessionStorage.getItem("cv_cab_tab"); } catch (e) {}
    tab(t && (t !== "own" || owner) ? t : (owner ? "own" : "num"));
  }

  // ---------- мои цифры ----------
  var FIELDS = [
    ["sessions", "Сеансов", num],
    ["hours", "Часов массажа", num],
    ["load", "Загрузка смен", function (v) { return v == null ? "нет данных" : Math.round(v) + "%"; }],
    ["clients", "Клиентов", num],
    ["returned_pct", "Вернулись", function (v) { return v == null ? "нет данных" : Math.round(v) + "%"; }],
    ["new_clients", "Новых клиентов", num]
  ];
  function myStats(data, uid) {
    var months = Object.keys(data.stats || {}).sort().reverse();
    return months.map(function (m) { return { m: m, upd: data.stats[m].updated, s: (data.stats[m].masters || {})[uid] }; });
  }
  function cards(s, fields) {
    return fields.map(function (f) {
      var v = s ? s[f[0]] : null;
      return '<div class="cb-card"><b>' + esc(f[2](v)) + "</b><span>" + esc(f[1]) + "</span>" + (s && s[f[0] + "_hint"] ? "<small>" + esc(s[f[0] + "_hint"]) + "</small>" : "") + "</div>";
    }).join("");
  }
  function monthSwitch(box, list, render) {
    box.innerHTML = list.map(function (x, i) { return '<button type="button" class="' + (i ? "" : "on") + '" data-i="' + i + '">' + esc(monthName(x.m)) + "</button>"; }).join("");
    $$("button", box).forEach(function (b) {
      b.onclick = function () { $$("button", box).forEach(function (o) { o.classList.toggle("on", o === b); }); render(list[+b.dataset.i]); };
    });
    if (list.length) render(list[0]);
  }
  function renderNums(data) {
    var list = myStats(data, data.user.id);
    if (data.user.role === "owner") { $(".cb-cards").innerHTML = '<p class="c-hint">Цифры каждого мастера в разделе «Владелец».</p>'; return; }
    if (!list.length) { $(".cb-cards").innerHTML = '<p class="c-hint">Цифры появятся после первой загрузки из DIKIDI.</p>'; return; }
    monthSwitch($(".cb-month"), list, function (x) {
      $(".cb-cards").innerHTML = x.s ? cards(x.s, FIELDS) : '<p class="c-hint">За этот месяц цифр пока нет.</p>';
      $(".cb-upd").textContent = x.upd ? "Обновлено " + x.upd + " по данным DIKIDI." : "";
    });
  }

  // ---------- заработок ----------
  var PAY = [
    ["earn", "Заработано", rub],
    ["bonus", "Бонусы", rub],
    ["next_bonus", "До следующего бонуса", function (v) { return v == null ? "нет данных" : String(v); }]
  ];
  function renderPay(data) {
    var txt = data.user.role === "owner" ? (data.settings || {}).pay_text : data.pay;
    $(".cb-paytext").innerHTML = rich(txt || "Как считается заработок, владельцы напишут здесь.");
    if (data.user.role === "owner") { $(".cb-paycards").innerHTML = ""; return; }
    var list = myStats(data, data.user.id);
    $(".cb-paycards").innerHTML = list.length && list[0].s ? cards(list[0].s, PAY) : '<p class="c-hint">Заработок появится после первого расчёта.</p>';
  }

  // ---------- правила ----------
  function rich(t) {
    return String(t || "").split(/\n{2,}/).map(function (b) {
      b = b.trim(); if (!b) return "";
      if (/^#\s*/.test(b)) return "<h3>" + esc(b.replace(/^#\s*/, "")) + "</h3>";
      if (/^[-•]\s/m.test(b)) return "<ul>" + b.split(/\n/).map(function (l) { return "<li>" + esc(l.replace(/^[-•]\s*/, "")) + "</li>"; }).join("") + "</ul>";
      return "<p>" + esc(b).replace(/\n/g, "<br>") + "</p>";
    }).join("");
  }
  function renderRules(data) {
    var t = data.user.role === "owner" ? (data.settings || {}).rules : data.rules;
    $(".cb-rules").innerHTML = rich(t || "Правила и материалы появятся здесь.");
  }

  // ---------- отзывы: своё место ----------
  function markMe(name) {
    var li = null;
    $$(".mr-list li").forEach(function (x) { var me = x.dataset.name === name; x.classList.toggle("me", me); if (me) li = x; });
    var o = $(".mr-mine");
    if (!li) { o.textContent = ""; return; }
    var t = li.querySelector("em").textContent;
    o.textContent = "Ваше место: " + li.querySelector("i").textContent + ". Отзывов: " + li.querySelector(".mr-n").firstChild.textContent + "." + (t ? " " + t[0].toUpperCase() + t.slice(1) + "." : "");
  }

  // ---------- владелец ----------
  function renderOwner(data) {
    var people = data.people || [];
    var bn = CFG.branches;
    var BR = Object.keys(bn);
    function brChecks(sel, name) {
      return BR.map(function (b) { return '<label class="cb-chk"><input type="checkbox" name="' + name + '" value="' + b + '"' + (sel.indexOf(b) >= 0 ? " checked" : "") + "> " + esc(bn[b]) + "</label>"; }).join("");
    }
    $(".cb-people").innerHTML = people.map(function (p, i) {
      return '<li data-id="' + esc(p.id) + '"><div><b>' + esc(p.name) + "</b><small>" + esc(p.role === "owner" ? "владелец" : (p.branches || []).map(function (b) { return bn[b]; }).join(", ")) +
        (p.ph4 ? " · номер …" + esc(p.ph4) : "") + (p.has_pin ? " · PIN задан" : " · ещё не входил") + "</small></div>" +
        '<div class="cb-pbtn">' + (p.has_pin && p.id !== data.user.id ? '<button type="button" class="btn line cb-reset">Сбросить PIN</button>' : "") +
        (p.role !== "owner" ? '<button type="button" class="btn line cb-del" aria-label="Удалить">Удалить</button>' : "") + "</div></li>";
    }).join("");
    $(".cb-add-br").innerHTML = brChecks([], "cb-nb");
    function savePeople(list, msg) {
      if (DEMO) { $(".cb-oerr").textContent = "Демо: не сохраняется"; return; }
      api("/admin/people", "POST", { people: list }).then(function (j) { data.people = j.people; renderOwner(data); $(".cb-oerr").textContent = msg; })
        .catch(function (e) { $(".cb-oerr").textContent = e.message; });
    }
    function base() { return people.map(function (p) { return { id: p.id, name: p.name, role: p.role, branches: p.branches }; }); }
    $$(".cb-reset").forEach(function (b) {
      b.onclick = function () {
        var id = b.closest("li").dataset.id;
        if (!confirm("Сбросить PIN? Человек задаст новый при следующем входе.")) return;
        if (DEMO) { $(".cb-oerr").textContent = "Демо: не сохраняется"; return; }
        api("/admin/reset", "POST", { id: id }).then(function () { return api("/me"); }).then(function (j) { renderOwner(j); $(".cb-oerr").textContent = "PIN сброшен"; })
          .catch(function (e) { $(".cb-oerr").textContent = e.message; });
      };
    });
    $$(".cb-del").forEach(function (b) {
      b.onclick = function () {
        var li = b.closest("li");
        if (!confirm("Удалить " + li.querySelector("b").textContent + " из кабинета?")) return;
        savePeople(base().filter(function (p) { return p.id !== li.dataset.id; }), "Удалено");
      };
    });
    $(".cb-add-go").onclick = function () {
      var name = $(".cb-add-name").value.trim(), phone = $(".cb-add-phone").value.trim();
      var brs = $$('input[name="cb-nb"]:checked').map(function (x) { return x.value; });
      if (!name || !phone) { $(".cb-oerr").textContent = "Введите имя и номер"; return; }
      if (!brs.length) { $(".cb-oerr").textContent = "Отметьте филиал"; return; }
      savePeople(base().concat([{ name: name, phone: phone, role: "master", branches: brs }]), "Добавлено. Отправьте мастеру ссылку chuvstvuy.com/master");
      $(".cb-add-name").value = ""; $(".cb-add-phone").value = "";
    };
    // таблица цифр
    var months = Object.keys(data.stats || {}).sort().reverse();
    var m = months[0];
    if (!m) { $(".cb-all").innerHTML = '<p class="c-hint">Цифр пока нет: появятся после первой загрузки из DIKIDI.</p>'; }
    else {
      var ms = data.stats[m].masters || {};
      var head = "<tr><th>Мастер</th>" + FIELDS.concat(PAY.slice(0, 2)).map(function (f) { return "<th>" + esc(f[1]) + "</th>"; }).join("") + "</tr>";
      var rows = people.filter(function (p) { return p.role !== "owner"; }).map(function (p) {
        var s = ms[p.id] || {};
        return "<tr><td>" + esc(p.name) + "</td>" + FIELDS.concat(PAY.slice(0, 2)).map(function (f) { return "<td>" + (s[f[0]] == null ? "" : esc(f[2](s[f[0]]))) + "</td>"; }).join("") + "</tr>";
      }).join("");
      $(".cb-all").innerHTML = "<p class=\"c-hint\">" + esc(monthName(m)) + (data.stats[m].updated ? ", обновлено " + esc(data.stats[m].updated) : "") + '</p><div class="cb-scroll"><table class="cb-tbl">' + head + rows + "</table></div>";
    }
    var st = data.settings || {};
    $(".cb-ed-pay").value = st.pay_text || "";
    $(".cb-ed-rules").value = st.rules || "";
    $(".cb-save").onclick = function () {
      var body = { pay_text: $(".cb-ed-pay").value, rules: $(".cb-ed-rules").value };
      if (DEMO) { $(".cb-oerr").textContent = "Демо: не сохраняется"; return; }
      api("/admin/settings", "POST", body).then(function () {
        $(".cb-oerr").textContent = "Сохранено";
        data.settings = Object.assign(st, body); renderRules(data); renderPay(data);
      }).catch(function (e) { $(".cb-oerr").textContent = e.message; });
    };
  }
  // для ночной загрузки цифр: вызывается со страницы, где вошёл владелец
  window.cabinetUpload = function (month, masters, updated) {
    return api("/admin/stats", "POST", { month: month, masters: masters, updated: updated });
  };
  window.cabinetPeople = function () { return api("/me").then(function (j) { return j.people; }); };

  // ---------- вход и выход ----------
  function logout(silent) {
    state.token = null; store(null);
    if (!silent) screenLogin(); else screenLogin();
  }
  $(".cb-out").onclick = function () { logout(); };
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
      setting = false; show(".cb-pin2", false); $(".cb-go").textContent = "Войти";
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
  $("#cb-pin2").addEventListener("keydown", function (e) { if (e.key === "Enter") $(".cb-go").click(); });
  $("#cb-pin").addEventListener("keydown", function (e) { if (e.key === "Enter") $(".cb-go").click(); });
  $$(".cb-tabs button").forEach(function (b) { b.onclick = function () { tab(b.dataset.tab); }; });

  function load() {
    return api("/me").then(screenCabinet).catch(function (e) { screenLogin(); $(".cb-err").textContent = e.message === "Нужно войти" ? "" : e.message; });
  }

  // ---------- демо ----------
  function demo(role) {
    var masters = CFG.masters.slice(0, 6).map(function (n, i) { return { id: "d" + i, name: n, role: "master", branches: ["reutov"], has_pin: i % 2 === 0, ph4: String(1000 + i * 1111).slice(-4) }; });
    var me = role === "owner" ? { id: "o", name: "Екатерина", role: "owner", branches: [], has_pin: true } : masters[1];
    var st = {}; masters.forEach(function (m, i) {
      st[m.id] = { sessions: 42 - i * 3, hours: 48 - i * 3, load: 78 - i * 5, clients: 35 - i * 2, returned_pct: 52 - i * 4, new_clients: 9 - i, earn: 61500 - i * 4200, bonus: 3000 - i * 400, next_bonus: "ещё 4 сеанса до +2 000 ₽" };
    });
    var prev = {}; masters.forEach(function (m, i) { prev[m.id] = { sessions: 51 - i * 2, hours: 60 - i * 2, load: 81 - i * 3, clients: 44 - i, returned_pct: 48 - i * 2, new_clients: 12 - i, earn: 70200 - i * 3000, bonus: 4000 }; });
    var data = { user: me, stats: { "2026-12": { updated: "08.12.2026 03:00", masters: st }, "2026-11": { updated: "30.11.2026 23:00", masters: prev } },
      people: [me].concat(masters), pay: "# Тестовый текст\n\nЗдесь будет ваша формула: процент от сеанса, бонусы за отзывы и вернувшихся клиентов.",
      rules: "# Тестовые правила\n\nСтандарты работы, как встречать клиента, как просить отзыв.\n\n- Пункт один\n- Пункт два",
      settings: { pay_text: "Здесь будет формула зарплаты.", rules: "# Тестовые правила\n\nТекст правил." } };
    screenCabinet(data);
    var note = document.createElement("p"); note.className = "cb-demo"; note.textContent = "Демо на тестовых цифрах. Настоящие данные появятся после подключения сервера.";
    $(".cb-top").after(note);
  }

  // ---------- старт ----------
  if (DEMO) demo(DEMO);
  else { state.token = stored(); if (state.token) load(); else screenLogin(); }
})();
