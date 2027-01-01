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
      if (C.closed) j.top = j.top.slice(0, 3);
      j.top.forEach(function (x) { var li = document.createElement("li"); li.innerHTML = "<b></b><span></span>"; li.firstChild.textContent = x.n; li.lastChild.textContent = x.p + " " + (x.p % 10 === 1 && x.p % 100 !== 11 ? "балл" : (x.p % 10 >= 2 && x.p % 10 <= 4 && (x.p % 100 < 10 || x.p % 100 >= 20) ? "балла" : "баллов")); ol.appendChild(li); });
    }).catch(function () { $(".vo-top").innerHTML = "<li>Таблица скоро появится</li>"; });
  }


  // Голос в 8 кГц µ-law: так 3 минуты весят 1,4 МБ, а сервер распознаёт его в Яндекс SpeechKit
  function mu(x) {
    var s = Math.max(-32768, Math.min(32767, Math.round(x * 32767))), sign = s < 0 ? 0x80 : 0;
    if (s < 0) s = -s;
    s = Math.min(s, 32635) + 0x84;
    var exp = 7; for (var m = 0x4000; (s & m) === 0 && exp > 0; exp--, m >>= 1) {}
    return ~(sign | (exp << 4) | ((s >> (exp + 3)) & 0x0F)) & 0xFF;
  }
  function toUlaw(b) {
    var AC = window.AudioContext || window.webkitAudioContext, OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    return b.arrayBuffer().then(function (ab) {
      var ac = new AC();
      return new Promise(function (res, rej) { ac.decodeAudioData(ab, res, rej); }).then(function (buf) {
        try { ac.close(); } catch (e) {}
        var off = new OAC(1, Math.max(1, Math.ceil(buf.duration * 8000)), 8000), src = off.createBufferSource();
        src.buffer = buf; src.connect(off.destination); src.start(0);
        return off.startRendering();
      });
    }).then(function (r) {
      var d = r.getChannelData(0), out = "", CH = 0x8000;
      for (var i = 0; i < d.length; i += CH) {
        var n = Math.min(CH, d.length - i), a = new Array(n);
        for (var k = 0; k < n; k++) a[k] = mu(d[i + k]);
        out += String.fromCharCode.apply(null, a);
      }
      return btoa(out);
    });
  }

  function stop() {
    if (rec && rec.state === "recording") rec.stop();
    clearInterval(timer);
  }

  go.addEventListener("click", function () {
    err.textContent = "";
    var cb = document.querySelector('[data-consent="vo"]');
    if (cb && !cb.checked && !(rec && rec.state === "recording")) {
      err.textContent = "Отметьте галочку согласия выше, и можно записывать.";
      cb.closest("label") && cb.closest("label").scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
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

  function send(name, phone, btn, errEl, label) {
    errEl.textContent = "";
    if (phone && phone.replace(/\D/g, "").length < 10) { errEl.textContent = "Введите номер телефона полностью или оставьте поле пустым"; return; }
    if (phone && !name) { errEl.textContent = "Для рейтинга напишите имя"; return; }
    if (!blob) { errEl.textContent = "Сначала запишите голосовое"; return; }
    btn.disabled = true; btn.textContent = "Слушаем вас…";
    toUlaw(blob).then(function (b64) {
      return fetch(C.api + "/voice", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name, phone: phone, consent: true, audio: b64, mime: "audio/x-mulaw-8k", dur: Math.round(dur) }) });
    }).then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || "Ошибка"); return j; }); })
      .then(show)
      .catch(function (e) { errEl.textContent = e && e.message && /[а-я]/i.test(e.message) ? e.message : "Не получилось обработать запись. Попробуйте ещё раз."; })
      .then(function () { btn.disabled = false; btn.textContent = label; });
  }

  $(".vo-send").addEventListener("click", function () {
    var cb = document.querySelector('[data-consent="vo"]');
    if (cb && !cb.checked) { err.textContent = "Отметьте галочку согласия выше."; return; }
    send($("#vo-name").value.trim(), $("#vo-phone").value.trim(), this, err, "Отправить");
  });

  $(".vo-rank-go").addEventListener("click", function () {
    var n = $("#vo-name2").value.trim(), p = $("#vo-phone2").value.trim(), e2 = $(".vo-err2");
    if (!p) { e2.textContent = "Введите номер телефона"; return; }
    $("#vo-name").value = n; $("#vo-phone").value = p;
    send(n, p, this, e2, "Засчитать в рейтинг");
  });

  function show(r) {
    goal("voice_done");
    $(".vo-form").hidden = true;
    var box = $(".vo-res"); box.hidden = false;
    $(".vo-rank").hidden = !!r.ranked || !!C.closed;
    $(".vo-title").textContent = r.title; $(".vo-text").textContent = r.text;
    var ul = $(".vo-tips"); ul.innerHTML = "";
    (r.tips || []).forEach(function (t) { var li = document.createElement("li"); li.textContent = t; ul.appendChild(li); });
    $(".vo-score").textContent = r.ranked
      ? "Плюс " + r.points + " баллов. Всего: " + r.total + (r.place ? ", место " + r.place : "") + (r.capped ? ". На сегодня лимит баллов набран, приходите завтра." : ". Можно записать ещё.")
      : "Вы сказали " + r.words + " слов.";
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
