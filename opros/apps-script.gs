// Google Apps Script для голосования /opros/
// Вставьте в Расширения → Apps Script таблицы, затем Развернуть → Новое развертывание → Веб-приложение
// (Выполнять от: меня, Доступ: все). Полученный адрес вставьте в ENDPOINT в opros/index.html.

var SHEET = "Голоса";
var HEAD = ["Дата", "Как вам цветы", "Оставить круглый год", "Где живёт", "Адрес", "Имя", "Телефон", "Комментарий", "Согласие на ПД", "Устройство"];

function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET) || ss.insertSheet(SHEET);
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); sh.getRange(1, 1, 1, HEAD.length).setFontWeight("bold"); }
  return sh;
}

function clip_(s, n) { return String(s || "").replace(/^[=+\-@]/, "'$&").slice(0, n); }

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var d = JSON.parse(e.postData.contents);
    if (!d.consent || !d.like || !d.keep || !d.live || !d.name) throw new Error("bad");
    sheet_().appendRow([new Date(), clip_(d.like, 40), clip_(d.keep, 10), clip_(d.live, 60), clip_(d.addr, 120),
      clip_(d.name, 80), clip_(d.phone, 20), clip_(d.comment, 1000), "да", clip_(d.ua, 200)]);
    return ContentService.createTextOutput(JSON.stringify({ ok: true })).setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService.createTextOutput(JSON.stringify({ ok: false })).setMimeType(ContentService.MimeType.JSON);
  } finally { lock.releaseLock(); }
}

function doGet(e) {
  var sh = sheet_(), n = sh.getLastRow() - 1, like = 0;
  if (n > 0) sh.getRange(2, 2, n, 1).getValues().forEach(function (r) { if (/нравится/i.test(r[0]) && !/^не/i.test(r[0])) like++; });
  return ContentService.createTextOutput(JSON.stringify({ total: Math.max(n, 0), like: like })).setMimeType(ContentService.MimeType.JSON);
}
