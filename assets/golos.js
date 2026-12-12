// Конкурс «Отпусти год»: запись голоса в браузере (до 3 минут), отправка на сервер (/voice), вердикт и таблица лидеров.
(function () {
  var C = window.CV_VO || {};
  var $ = function (s) { return document.querySelector(s); };
  var goal = function (n) { try { if (window.METRIKA_ID && window.ym) ym(window.METRIKA_ID, "reachGoal", n); } catch (e) {} };
  var rec = null, chunks = [], blob = null, mime = "", t0 = 0, timer = 0, dur = 0;
  var go = $(".vo-go"), time = $(".vo-time"), err = $(".vo-err"), after = $(".vo-after"), play = $(".vo-play");
  var fmt = function (s) { s = Math.floor(s); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); };

  function top() {
    fetch(C.api + "/voice/top").then(function (r) { return r.json(); }).then(function (j) {
      var ol = $(".vo-top"); ol.innerHTML = "";
      if (!j.top || !j.top.length) { ol.innerHTML = "<li>Пока никто не выговорился. Будьте первым!</li>"; return; }
      j.top.forEach(function (x) { var li = document.createElement("li"); li.innerHTML = "<b></b><span></span>"; li.firstChild.textContent = x.n; li.lastChild.textContent = x.p + " " + (x.p % 10 === 1 && x.p % 100 !== 11 ? "балл" : (x.p % 10 >= 2 && x.p % 10 <= 4 && (x.p % 100 < 10 || x.p % 100 >= 20) ? "балла" : "баллов")); ol.appendChild(li); });
    }).catch(function () { $(".vo-top").innerHTML = "<li>Таблица скоро появится</li>"; });
  }

  function stop() {
    if (rec && rec.state === "recording") rec.stop();
    clearInterval(timer);
  }

  go.addEventListener("click", function () {
    err.textContent = "";
    if (rec && rec.state === "recording") { stop(); return; }
    if (!navigator.mediaDevices || !window.MediaRecorder) { err.textContent = "Браузер не умеет записывать звук. Откройте страницу в Chrome или Safari."; return; }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      var opts = {};
      ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus"].some(function (m) { if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(m)) { opts.mimeType = m; return true; } });
      opts.audioBitsPerSecond = 32000;
      rec = new MediaRecorder(stream, opts); chunks = [];
      rec.ondataavailable = function (e) { if (e.data.size) chunks.push(e.data); };
      rec.onstop = function () {
        stream.getTracks().forEach(function (t) { t.stop(); });
        dur = (performance.now() - t0) / 1000; mime = rec.mimeType || "audio/webm";
        blob = new Blob(chunks, { type: mime }); play.src = URL.createObjectURL(blob);
        after.hidden = false; go.textContent = "Записать"; time.hidden = true; goal("voice_rec");
      };
      rec.start(1000); t0 = performance.now(); go.textContent = "Остановить"; time.hidden = false; after.hidden = true;
      timer = setInterval(function () {
        var s = (performance.now() - t0) / 1000; time.textContent = fmt(s) + " / " + fmt(C.max);
        if (s >= C.max) stop();
      }, 250);
    }).catch(function () { err.textContent = "Нет доступа к микрофону. Разрешите его в настройках браузера и попробуйте снова."; });
  });

  $(".vo-again").addEventListener("click", function () { after.hidden = true; blob = null; go.click(); });

  $(".vo-send").addEventListener("click", function () {
    var name = $("#vo-name").value.trim(), phone = $("#vo-phone").value.trim(), btn = this;
    err.textContent = "";
    if (phone && phone.replace(/\D/g, "").length < 10) { err.textContent = "Введите номер телефона полностью или оставьте поле пустым"; return; }
    if (phone && !name) { err.textContent = "Для рейтинга напишите имя"; return; }
    if (!blob) { err.textContent = "Сначала запишите голосовое"; return; }
    btn.disabled = true; btn.textContent = "Слушаем вас…";
    var fr = new FileReader();
    fr.onload = function () {
      var b64 = String(fr.result).split(",")[1];
      fetch(C.api + "/voice", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name, phone: phone, consent: true, audio: b64, mime: mime, dur: Math.round(dur) }) })
        .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Ошибка"); return j; }); })
        .then(show)
        .catch(function (e) { err.textContent = e.message; })
        .then(function () { btn.disabled = false; btn.textContent = "Отправить"; });
    };
    fr.readAsDataURL(blob);
  });

  function show(r) {
    goal("voice_done");
    $(".vo-form").hidden = true;
    var box = $(".vo-res"); box.hidden = false;
    $(".vo-title").textContent = r.title; $(".vo-text").textContent = r.text;
    var ul = $(".vo-tips"); ul.innerHTML = "";
    (r.tips || []).forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
    $(".vo-score").textContent = r.ranked
      ? "Плюс " + r.points + " баллов. Всего: " + r.total + (r.place ? ", место " + r.place : "") + (r.capped ? ". На сегодня лимит баллов набран, приходите завтра." : ". Можно записать ещё.")
      : "Вы сказали " + r.words + " слов. Чтобы они шли в рейтинг, оставьте имя и телефон.";
    var m = $(".vo-med"); m.href = "../../spa/?m=" + (r.med || "year") + "#med"; m.textContent = "Медитация «" + ((C.meds || {})[r.med] || "Отпустить год") + "»";
    $(".vo-share").hidden = !!r.crisis;
    box.scrollIntoView({ behavior: "smooth", block: "start" });
    top();
  }

  $(".vo-more").addEventListener("click", function () { $(".vo-res").hidden = true; $(".vo-form").hidden = false; after.hidden = true; blob = null; $(".vo-form").scrollIntoView({ behavior: "smooth" }); });

  $(".vo-share").addEventListener("click", function () {
    var t = "Мой новогодний статус: " + $(".vo-title").textContent + ". А какой у вас? " + location.origin + location.pathname;
    if (navigator.share) navigator.share({ text: t }).catch(function () {});
    else { try { navigator.clipboard.writeText(t); this.textContent = "Скопировано"; } catch (e) {} }
    goal("voice_share");
  });

  top();
})();
