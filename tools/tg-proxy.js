// Прокси для Telegram Bot API на Cloudflare Workers.
// Из Яндекс Облака api.telegram.org недоступен, поэтому функция кабинета шлёт запросы сюда, а воркер пересылает их в Telegram.
// Пропускает только адреса вида /bot<токен>/<метод>. Токен воркер не хранит.
export default {
  async fetch(req) {
    const u = new URL(req.url);
    if (!/^\/bot\d+:[\w-]+\/\w+$/.test(u.pathname)) return new Response("not found", { status: 404 });
    return fetch("https://api.telegram.org" + u.pathname + u.search, {
      method: req.method,
      headers: { "Content-Type": req.headers.get("Content-Type") || "application/json" },
      body: req.method === "GET" ? undefined : await req.arrayBuffer(),
    });
  },
};
