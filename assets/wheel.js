// Новогоднее колесо подарков. Страница /podarok/<филиал>/ (QR в салоне) и ?site=1 (подарок к первому визиту с сайта).
// Подарок выбирает сервер (index.py, wheel_spin): с одного номера один раз, код проверяют мастер или администратор в боте.
(function () {
  var C = window.CV_WHEEL || {};
  var $ = function (s) { return document.querySelector(s); };
  var site = /[?&]site=1/.test(location.search);
  var B = site ? "site" : C.b;
  var KEY = "cv_wheel_" + B;
  var cv = $(".wh-wheel"), ctx = cv.getContext("2d"), prizes = [], angle = 0, info = {};
  var goal = function (n) { try { if (window.METRIKA_ID && window.ym) ym(window.METRIKA_ID, "reachGoal", n); } catch (e) {} };

  if (site) { $(".wh-l-salon").hidden = true; $(".wh-l-site").hidden = false; }
  goal(site ? "wheel_open_site" : "wheel_open_salon");

  function fmt(d) { return d ? d.slice(8, 10) + "." + d.slice(5, 7) + "." + d.slice(0, 4) : ""; }
  function lines(t) {  // название приза в две строки
    var w = t.split(" "), a = "", b = "";
    for (var i = 0; i < w.length; i++) { if (!b && ((a + " " + w[i]).trim().length <= 14 || !a)) a = (a + " " + w[i]).trim(); else b = (b + " " + w[i]).trim(); }
    return b ? [a, b] : [a];
  }
  function draw() {
    var n = prizes.length || 6, R = cv.width / 2, step = 2 * Math.PI / n;
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.save(); ctx.translate(R, R); ctx.rotate(angle);
    for (var i = 0; i < n; i++) {
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.arc(0, 0, R - 8, i * step - Math.PI / 2, (i + 1) * step - Math.PI / 2); ctx.closePath();
      var hot = site && i === 0;
      ctx.fillStyle = hot ? "#f0c070" : i % 2 ? "#12352a" : "#0d1210"; ctx.fill();
      ctx.strokeStyle = "rgba(240,192,112,.55)"; ctx.lineWidth = 3; ctx.stroke();
      ctx.save(); ctx.rotate(i * step + step / 2 - Math.PI / 2);
      ctx.fillStyle = hot ? "#0d1210" : "#f4f0e8"; ctx.textAlign = "right"; ctx.textBaseline = "middle";
      ctx.font = "600 " + (n > 10 ? 20 : 24) + "px Montserrat, Roboto, sans-serif";
      var L = lines(prizes[i] || "Подарок");
      L.forEach(function (t, k) { ctx.fillText(t, R - 34, (k - (L.length - 1) / 2) * (n > 10 ? 23 : 28)); });
      ctx.restore();
    }
    ctx.beginPath(); ctx.arc(0, 0, R - 8, 0, 2 * Math.PI); ctx.strokeStyle = "#f0c070"; ctx.lineWidth = 8; ctx.stroke();
    ctx.beginPath(); ctx.arc(0, 0, 54, 0, 2 * Math.PI); ctx.fillStyle = "#0d1210"; ctx.fill(); ctx.strokeStyle = "#f0c070"; ctx.lineWidth = 4; ctx.stroke();
    ctx.fillStyle = "#f0c070"; ctx.font = "700 40px Montserrat, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText("Ч", 0, 2);
    ctx.restore();
  }
  function spinTo(idx, done) {  // плавно крутим так, чтобы сектор idx встал под стрелку сверху
    var n = prizes.length, step = 2 * Math.PI / n;
    var target = -(idx * step + step / 2) + (Math.random() - .5) * step * .6;
    var from = angle, to = from - (((from - target) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI) - 2 * Math.PI * 6;
    var t0 = performance.now(), T = 5200;
    (function f(t) {
      var k = Math.min(1, (t - t0) / T), e = 1 - Math.pow(1 - k, 4);
      angle = from + (to - from) * e; draw();
      if (k < 1) requestAnimationFrame(f); else done();
    })(t0);
  }
  function show(r) {
    $(".wh-form").hidden = true;
    $(".wh-res").hidden = false;
    $(".wh-prize").textContent = r.prize;
    $(".wh-code").textContent = "Код: " + r.code;
    $(".wh-how").textContent = site
      ? "Вставьте код в комментарий при онлайн-записи или назовите его администратору. Действует в любом нашем салоне до " + fmt(r.valid_until) + ", один раз."
      : r.now
        ? "Покажите этот экран администратору: подарок применят при оплате. Действует до " + fmt(r.valid_until) + ", один раз."
        : "Покажите этот экран мастеру: он выпишет вам подарочный сертификат с этим подарком. Номер сертификата " + r.code + ", действует до " + fmt(r.valid_until) + ".";
    if (r.again) $(".wh-how").textContent += " С этого номера колесо уже крутили, это ваш подарок.";
    $(".wh-book").href = C.dikidi;
    $(".wh-book").onclick = function () { goal("wheel_book"); copy(r); };
    $(".wh-copy").onclick = function () { copy(r); };
    $(".wh-res").scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function copy(r) {
    var t = "Подарок с новогоднего колеса: " + r.prize + ", код " + r.code;
    try { navigator.clipboard.writeText(t); $(".wh-copied").hidden = false; } catch (e) {}
  }

  var demo = /[?&]demo=1/.test(location.search) && C.demo;
  var J = function (b) {
    if (demo) { var D = C.demo; return Promise.resolve({ open: true, spin_until: D.spin_until, valid_until: D.valid_until, prizes: (b === "site" ? D.site : D.prizes).map(function (p) { return p.n; }) }); }
    return fetch(C.api + "/wheel/info?b=" + b).then(function (r) { return r.json(); });
  };
  function demoSpin() {  // как на сервере: случайно по шансам, ничего не сохраняем
    var D = C.demo, L = site ? D.site : D.prizes, sum = 0, i;
    for (i = 0; i < L.length; i++) sum += L[i].w;
    var x = Math.random() * sum;
    for (i = 0; i < L.length - 1 && (x -= L[i].w) > 0; i++);
    return { code: (site ? "С" : D.letter) + "-" + (1000 + Math.floor(Math.random() * 9000)), prize: L[i].n, index: i, valid_until: D.valid_until, now: L[i].now };
  }
  if (demo) { var db = document.createElement("p"); db.className = "wh-k"; db.textContent = "Демо для владельцев: подарки не настоящие, ничего не сохраняется"; $(".wh-wrap").insertBefore(db, $(".wh-wrap").firstChild); }
  (site ? Promise.all([J("site"), J(C.b)]).then(function (a) { a[0].prizes = (a[0].prizes || []).concat(a[1].prizes || []); return a[0]; }) : J(B)).then(function (j) {
    info = j; prizes = j.prizes || []; draw();
    if (!j.open) { $(".wh-form").innerHTML = '<p class="c-hint">' + (j.soon ? "Колесо запустится совсем скоро. Загляните чуть позже!" : "Новогоднее колесо закончилось. Спасибо, что вы с нами!") + "</p>"; return; }
    var saved = null; try { if (!demo) saved = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) {}
    if (saved) { angle = -(saved.index * 2 * Math.PI / prizes.length + Math.PI / prizes.length); draw(); show(saved); }
  }).catch(function () { draw(); $(".wh-err").textContent = "Не удалось загрузить колесо. Проверьте интернет и обновите страницу."; });

  $(".wh-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var phone = $("#wh-phone").value.trim(), err = $(".wh-err"), btn = $(".wh-go");
    err.textContent = "";
    if (phone.replace(/\D/g, "").length < 10) { err.textContent = "Введите номер телефона полностью"; return; }
    btn.disabled = true;
    if (demo) { var r0 = demoSpin(); spinTo(r0.index, function () { show(r0); btn.disabled = false; }); return; }
    fetch(C.api + "/wheel/spin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ b: B, phone: phone, consent: true }) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Ошибка"); return j; }); })
      .then(function (r) {
        goal("wheel_spin");
        try { localStorage.setItem(KEY, JSON.stringify(r)); } catch (e) {}
        spinTo(r.index, function () { show(r); });
      })
      .catch(function (e) { err.textContent = e.message; btn.disabled = false; });
  });

  // снег: несколько точек на CSS, без картинок
  var sn = $(".wh-snow");
  for (var i = 0; i < 40; i++) {
    var s = document.createElement("i");
    s.style.left = Math.random() * 100 + "%"; s.style.animationDelay = -Math.random() * 12 + "s";
    s.style.animationDuration = 8 + Math.random() * 8 + "s"; s.style.opacity = .25 + Math.random() * .5;
    s.style.width = s.style.height = 2 + Math.random() * 4 + "px";
    sn.appendChild(s);
  }
})();
