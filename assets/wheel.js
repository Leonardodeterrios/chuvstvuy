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
      ctx.fillStyle = i % 2 ? "#12352a" : "#0d1210"; ctx.fill();
      ctx.strokeStyle = "rgba(240,192,112,.55)"; ctx.lineWidth = 3; ctx.stroke();
      ctx.save(); ctx.rotate(i * step + step / 2 - Math.PI / 2);
      ctx.fillStyle = "#f4f0e8"; ctx.textAlign = "right"; ctx.textBaseline = "middle";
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
    $(".wh-how").textContent = (site ? "Вставьте код в комментарий при онлайн-записи или назовите его администратору. Действует в любом нашем салоне. "
      : "Покажите код мастеру или администратору в следующий визит в «Чувствуй» " + C.name + ". ") +
      "Подарок действует до " + fmt(r.valid_until) + ", один раз." + (r.again ? " С этого номера колесо уже крутили, это ваш подарок." : "");
    $(".wh-book").href = C.dikidi;
    $(".wh-book").onclick = function () { goal("wheel_book"); copy(r); };
    $(".wh-copy").onclick = function () { copy(r); };
    $(".wh-res").scrollIntoView({ behavior: "smooth", block: "center" });
  }
  function copy(r) {
    var t = "Подарок с новогоднего колеса: " + r.prize + ", код " + r.code;
    try { navigator.clipboard.writeText(t); $(".wh-copied").hidden = false; } catch (e) {}
  }

  fetch(C.api + "/wheel/info?b=" + B).then(function (r) { return r.json(); }).then(function (j) {
    info = j; prizes = j.prizes || []; draw();
    if (prizes.length === 1) {  // на сайте один подарок для всех: без колеса, сразу код
      $(".wh-stage").hidden = true; $(".wh-go").textContent = "Получить скидку";
      $("h1").textContent = "Новогодняя скидка 5%"; $(".wh-form .c-hint").textContent = "Одна скидка на один номер. По номеру мастер или администратор проверит код.";
      $(".wh-l-site").textContent = "Скидка " + prizes[0].replace("−", "").replace(" на любую услугу", "") + " на любую услугу, и на первый визит тоже. Хотите скидку больше? Приходите на любую процедуру до " + fmt(j.spin_until) + " и крутите колесо подарков в салоне.";
    }
    if (!j.open) { $(".wh-form").innerHTML = '<p class="c-hint">' + (j.soon ? "Колесо запустится совсем скоро. Загляните чуть позже!" : "Новогоднее колесо закончилось. Спасибо, что вы с нами!") + "</p>"; return; }
    var saved = null; try { saved = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) {}
    if (saved) { angle = -(saved.index * 2 * Math.PI / prizes.length + Math.PI / prizes.length); draw(); show(saved); }
  }).catch(function () { draw(); $(".wh-err").textContent = "Не удалось загрузить колесо. Проверьте интернет и обновите страницу."; });

  $(".wh-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var phone = $("#wh-phone").value.trim(), err = $(".wh-err"), btn = $(".wh-go");
    err.textContent = "";
    if (phone.replace(/\D/g, "").length < 10) { err.textContent = "Введите номер телефона полностью"; return; }
    btn.disabled = true;
    fetch(C.api + "/wheel/spin", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ b: B, phone: phone, consent: true }) })
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Ошибка"); return j; }); })
      .then(function (r) {
        goal("wheel_spin");
        try { localStorage.setItem(KEY, JSON.stringify(r)); } catch (e) {}
        if (prizes.length === 1) show(r); else spinTo(r.index, function () { show(r); });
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
