// Голосование жителей о декоре входа «Чувствуй», Некрасовка.
// Страница и ответы живут в одном проекте Apps Script, привязанном к Google Таблице.

var SHEET = "Голоса";
var HEAD = ["Дата", "Как вам цветы", "Оставить круглый год", "Где живёт", "Адрес", "Имя", "Телефон", "Комментарий", "Согласие на ПД", "Устройство"];

function doGet() {
  var t = HtmlService.createTemplateFromFile("Index");
  t.url = ScriptApp.getService().getUrl();
  return t.evaluate()
    .setTitle("Оставим цветы у входа? Голосование | Чувствуй")
    .addMetaTag("viewport", "width=device-width, initial-scale=1, viewport-fit=cover")
    .setXFrameOptionsMode(HtmlService.XFrameOptionsMode.ALLOWALL);
}

function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET) || ss.insertSheet(SHEET);
  if (sh.getLastRow() === 0) { sh.appendRow(HEAD); sh.setFrozenRows(1); sh.getRange(1, 1, 1, HEAD.length).setFontWeight("bold"); }
  return sh;
}

function clip_(s, n) { return String(s || "").slice(0, n).replace(/^[=+\-@]/, "'$&"); }

function submit(d) {
  if (!d || !d.consent || !d.like || !d.keep || !d.live || !d.name) throw new Error("Не все поля заполнены");
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    sheet_().appendRow([new Date(), clip_(d.like, 40), clip_(d.keep, 10), clip_(d.live, 60), clip_(d.addr, 120),
      clip_(d.name, 80), clip_(d.phone, 20), clip_(d.comment, 1000), "да", clip_(d.ua, 200)]);
  } finally { lock.releaseLock(); }
  return true;
}

function stats() {
  var sh = sheet_(), n = sh.getLastRow() - 1, like = 0;
  if (n > 0) sh.getRange(2, 2, n, 1).getValues().forEach(function (r) { if (r[0] === "Очень нравится" || r[0] === "Нравится") like++; });
  return { total: Math.max(n, 0), like: like };
}
