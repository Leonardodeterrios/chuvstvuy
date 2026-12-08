"""Telegram-бот «Чувствуй Учёт» (@chuvstvuy_uchet_bot).

- Сотрудник пишет /start и делится своим номером: бот находит его в списке кабинета (по HMAC номера) и запоминает чат.
- Каждый вечер (таймер, payload "ask") бот спрашивает управляющую и владельцев, сколько сегодня потрачено и на что.
  Ответ «1500 масло» (можно несколько строк) записывается в расходы за сегодня. «0» или «нет» значит расходов не было.
- Каждое утро (таймер, payload "report") владельцам приходит отчёт: доходы, расходы и прибыль за вчера и с начала месяца.
Токен бота лежит в Lockbox (секрет cabinet-tg, ключ TG_TOKEN) и передаётся в функцию переменной TG_TOKEN.
"""
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.request

_t = re.search(r"\d{6,}:[\w-]{30,}", os.environ.get("TG_TOKEN", ""))  # на случай лишних пробелов или текста вокруг
TOKEN = _t.group(0) if _t else ""
# из России api.telegram.org недоступен: запросы идут через прокси на Cloudflare (tools/tg-proxy.js)
API = os.environ.get("TG_API", "https://api.telegram.org").rstrip("/")


def api(method, **params):
    if not TOKEN:
        return {}
    req = urllib.request.Request(f"{API}/bot{TOKEN}/{method}", data=json.dumps(params).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as ex:  # ошибка Telegram: текст ошибки без токена
        try:
            return json.loads(ex.read())
        except Exception:
            return {"ok": False, "description": f"HTTP {ex.code}"}
    except Exception as ex:  # сеть: не роняем функцию
        print("tg error", method, type(ex).__name__)
        return {"ok": False, "description": f"{type(ex).__name__}: {str(getattr(ex, 'reason', ''))[:120]}"}


def send(chat, text, **kw):
    return api("sendMessage", chat_id=chat, text=text, **kw)


def rub(v):
    return f"{round(v):,}".replace(",", " ") + " ₽"


def parse_expenses(text):
    """«1500 масло», «масло 1 500», «2000 химчистка, 300 вода» → [(сумма, на что)]. «0», «нет» → []"""
    t = text.strip().lower()
    if t in ("0", "нет", "ничего", "не тратили", "-"):
        return []
    items = []
    for part in re.split(r"[\n;,]+", text):
        part = part.strip()
        if not part:
            continue
        m = re.search(r"(\d[\d\s]*(?:[.,]\d{1,2})?)\s*(?:₽|р\.?|руб\.?)?", part)
        if not m:
            continue
        s = float(m.group(1).replace(" ", "").replace(",", "."))
        note = (part[:m.start()] + part[m.end():]).strip(" -—:.")
        if s:
            items.append((s, note[:200]))
    return items


def handle_update(upd, ctx):
    """ctx: функции и данные кабинета (load, save, users, ph_key, norm_phone, msk)."""
    msg = upd.get("message") or {}
    chat = (msg.get("chat") or {}).get("id")
    if not chat:
        return
    data = ctx["load"]("users.json", {"users": []})
    me = next((u for u in data["users"] if u.get("tg") == chat), None)

    if msg.get("contact"):
        c = msg["contact"]
        if c.get("user_id") != (msg.get("from") or {}).get("id"):
            send(chat, "Поделитесь, пожалуйста, своим номером кнопкой ниже.")
            return
        ph = ctx["norm_phone"](c.get("phone_number"))
        u = next((x for x in data["users"] if ph and x.get("ph") == ctx["ph_key"](ph)), None)
        if not u:
            send(chat, "Этого номера нет в списке сотрудников. Обратитесь к администратору.", reply_markup={"remove_keyboard": True})
            return
        for x in data["users"]:
            if x.get("tg") == chat:
                x.pop("tg", None)
        u["tg"] = chat
        ctx["save"]("users.json", data)
        hello = {"owner": "Каждый вечер спрошу, были ли у вас расходы, а утром пришлю отчёт о прибыли.",
                 "manager": "Каждый вечер спрошу, сколько сегодня потрачено и на что. Можно писать и в любое время: «1500 масло».",
                 }.get(u["role"], "Здесь будут приходить новости кабинета.")
        send(chat, f"Здравствуйте, {u['name'].split()[-1]}! {hello}\nКабинет: https://chuvstvuy.com/master/", reply_markup={"remove_keyboard": True})
        return

    text = (msg.get("text") or "").strip()
    if text.startswith("/start") or not me:
        send(chat, "Здравствуйте! Это бот кабинета «Чувствуй». Нажмите кнопку ниже, чтобы поделиться номером: так я пойму, кто вы.",
             reply_markup={"keyboard": [[{"text": "Поделиться номером", "request_contact": True}]], "resize_keyboard": True, "one_time_keyboard": True})
        return
    if me["role"] not in ("owner", "manager"):
        send(chat, "Цифры и заработок смотрите в кабинете: https://chuvstvuy.com/master/")
        return
    if text.startswith("/report"):
        send(chat, report_text(ctx, ctx["msk"]()[:10], full=True))
        return
    items = parse_expenses(text)
    day = ctx["msk"]()[:10]
    if not items and text.strip().lower() not in ("0", "нет", "ничего", "не тратили", "-"):
        send(chat, "Не понял сумму. Напишите, например: «1500 масло» или «0», если расходов не было.")
        return
    ex = ctx["load"](f"expenses/{day[:7]}.json", {})
    lst = ex.get(day, [])
    for s, note in items:
        lst.append({"sum": s, "note": note, "by": me["name"], "at": ctx["msk"]()})
    ex[day] = lst
    ctx["save"](f"expenses/{day[:7]}.json", ex)
    total = sum(x["sum"] for x in lst)
    if items:
        send(chat, "Записал: " + ", ".join(f"{rub(s)} {n}".strip() for s, n in items) + f". Всего за сегодня {rub(total)}. Исправить можно в кабинете, вкладка «Расходы».")
    else:
        send(chat, "Записал: сегодня без расходов.")


def report_text(ctx, day, full=False):
    """Отчёт: вчера и с начала месяца. day: сегодняшняя дата по Москве."""
    import datetime
    d = datetime.date.fromisoformat(day) - datetime.timedelta(days=1)
    y = d.isoformat()
    m = y[:7]
    inc = ctx["load"](f"income/{m}.json", {}).get("days", {})
    ex = ctx["load"](f"expenses/{m}.json", {})
    st = ctx["load"](f"stats/{m}.json", {}).get("masters", {})
    names = {"reutov": "Реутов", "lyubertsy": "Люберцы", "nekrasovka": "Некрасовка"}
    di = inc.get(y, {})
    de = sum(x["sum"] for x in ex.get(y, []))
    mi = sum(sum(v.values()) for k, v in inc.items() if k <= y)
    me_ = sum(sum(x["sum"] for x in v) for k, v in ex.items() if k <= y)
    pay = sum(v.get("earn", 0) for v in st.values())
    lines = [f"Отчёт за {d.strftime('%d.%m')}",
             "Доходы: " + rub(sum(di.values())) + (" (" + ", ".join(f"{names.get(b, b)} {rub(v)}" for b, v in di.items()) + ")" if di else ""),
             f"Расходы: {rub(de)}" + (" (" + ", ".join(x['note'] for x in ex.get(y, []) if x.get('note')) + ")" if ex.get(y) else ""),
             "",
             f"С начала месяца: доходы {rub(mi)}, расходы {rub(me_)}, зарплата примерно {rub(pay)}",
             f"Чистая прибыль примерно: {rub(mi - me_ - pay)}",
             "Подробно: https://chuvstvuy.com/master/"]
    return "\n".join(lines)


def timer(payload, ctx):
    users = ctx["load"]("users.json", {"users": []})["users"]
    if payload == "ask":
        for u in users:
            if u.get("tg") and u["role"] in ("owner", "manager"):
                send(u["tg"], "Добрый вечер! Сколько сегодня потрачено и на что? Например: «1500 масло, 300 вода». Если ничего, напишите «0».")
    elif payload == "report":
        txt = report_text(ctx, ctx["msk"]()[:10])
        for u in users:
            if u.get("tg") and u["role"] == "owner":
                send(u["tg"], txt)


def secret_ok(header, secret):
    good = hmac.new(secret, b"tg-webhook", "sha256").hexdigest()[:48]
    return hmac.compare_digest(header or "", good), good
