// Прокси для Telegram Bot API на Cloudflare Workers (tg.chuvstvuy.com).
// Туда: из Яндекс Облака api.telegram.org недоступен, функция кабинета шлёт запросы сюда, воркер пересылает в Telegram.
// Обратно: Telegram не может подключиться к шлюзу Яндекса, поэтому вебхук стоит на /hook, а воркер пересылает его в /tg функции.
// Пропускает только /bot<токен>/<метод> и /hook. Токен воркер не хранит, секрет вебхука проверяет сама функция.
const GW = "https://d5dniefgu6mmr949ck0n.uvah0e6r.apigw.yandexcloud.net/tg";
export default {
  async fetch(req) {
    const u = new URL(req.url);
    if (u.pathname === "/hook" && req.method === "POST") {
      return fetch(GW, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Telegram-Bot-Api-Secret-Token": req.headers.get("X-Telegram-Bot-Api-Secret-Token") || "" },
        body: await req.arrayBuffer(),
      });
    }
    // Конкурс «Отпусти год»: функция кабинета обращается к OpenAI через /oai (из России OpenAI недоступен). Ключ воркер не хранит.
    if (u.pathname === "/oai/v1/audio/transcriptions" || u.pathname === "/oai/v1/chat/completions") {
      return fetch("https://api.openai.com" + u.pathname.slice(4), {
        method: "POST",
        headers: { "Authorization": req.headers.get("Authorization") || "", "Content-Type": req.headers.get("Content-Type") || "application/json" },
        body: await req.arrayBuffer(),
      });
    }
    // OpenRouter: из Яндекс Облака отвечает 403 (политика по региону), поэтому тоже через воркер, путь /or/api/v1/...
    if (/^\/or\/api\/v1\/(audio\/transcriptions|chat\/completions)$/.test(u.pathname)) {
      return fetch("https://openrouter.ai" + u.pathname.slice(3), {
        method: "POST",
        headers: { "Authorization": req.headers.get("Authorization") || "", "Content-Type": "application/json", "X-Title": "Chuvstvuy" },
        body: await req.arrayBuffer(),
      });
    }
    if (!/^\/bot\d+:[\w-]+\/\w+$/.test(u.pathname)) return new Response("not found", { status: 404 });
    return fetch("https://api.telegram.org" + u.pathname + u.search, {
      method: req.method,
      headers: { "Content-Type": req.headers.get("Content-Type") || "application/json" },
      body: req.method === "GET" ? undefined : await req.arrayBuffer(),
    });
  },
};
