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


BRANCH_KEYS = [("nekrasovka", r"вертол[её]тчик|некрасовк"), ("lyubertsy", r"весенн|люберц"), ("reutov", r"реутов|октябр")]


def _num(s):
    m = re.search(r"\d[\d\s]*", s or "")
    return int(re.sub(r"\s", "", m.group(0))) if m else None


def parse_report(text, today):
    """Отчёт из чата администраторов или мастеров → {branch, date, kind, поля}. None, если это не отчёт."""
    low = text.lower()
    br = next((b for b, rx in BRANCH_KEYS if re.search(rx, low[:80])), None)
    dm = re.search(r"\b(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?\b", text[:80])
    if not br:
        return None
    y = int(today[:4])
    if dm:
        d, mth = int(dm.group(1)), int(dm.group(2))
        if dm.group(3):
            y = int(dm.group(3)) + (2000 if len(dm.group(3)) == 2 else 0)
        elif mth == 12 and today[5:7] == "01":
            y -= 1
        try:
            import datetime
            date = datetime.date(y, mth, d).isoformat()
        except ValueError:
            return None
    else:
        date = today
    r = {"branch": br, "date": date}
    for line in text.splitlines():
        l = line.lower().strip()
        val = line.split(":", 1)[1] if ":" in line else line
        if re.search(r"в кассе|остаток", l):
            r["box"] = _num(val)
        elif re.search(r"выручк", l) and "план" in l:
            r["plan"] = _num(val)
        elif re.search(r"выручк", l):
            r["revenue"] = _num(val)
        elif re.search(r"qr|перевод|сбп", l):
            r["qr"] = _num(val) or 0
        elif re.search(r"оплат\w* нал|^нал\b|наличн", l):
            r["cash"] = _num(val) or 0
        elif re.search(r"сертификат", l):
            m = re.search(r"(\d+)\s*на\s*([\d\s]+)", val)
            r["certs"] = [int(m.group(1)), _num(m.group(2))] if m else [0, 0]
        elif re.search(r"абонемент", l):
            m = re.search(r"(\d+)\s*на\s*([\d\s]+)", val)
            r["passes"] = [int(m.group(1)), _num(m.group(2))] if m else [0, 0]
        elif l.startswith("администратор"):
            r["admin"] = val.strip()
        elif l.startswith("массажист") or l.startswith("мастер"):
            r["masters"] = [x.strip() for x in re.split(r"[,;]", val) if x.strip()]
        elif l.startswith("новых"):
            r["new"] = _num(val) or 0
        elif re.search(r"по аб", l):
            r["by_pass"] = _num(val) or 0
        elif re.search(r"вод[аы]|чай|расход|потрат|моющ", l) and _num(val):
            r.setdefault("spent", []).append([_num(val), line.strip()[:80]])
    if "утро" in low[:120] or "plan" in r or "masters" in r:
        r["kind"] = "morning"
    elif {"revenue", "box", "cash"} & r.keys():
        r["kind"] = "evening"
    else:
        return None
    if r["kind"] == "evening" and r.get("revenue") is not None:
        r["card"] = r["revenue"] - (r.get("cash") or 0) - (r.get("qr") or 0)  # терминал: сверить с банком
    return r


def handle_group(msg, ctx):
    """Сообщения из рабочих чатов. Бот молчит, только записывает отчёты.
    Читает только чаты, которые включил владелец или управляющая командой /uchet в самом чате."""
    chat = msg["chat"]["id"]
    text = (msg.get("text") or msg.get("caption") or "").strip()
    st = ctx["load"]("tg-groups.json", {"groups": {}})
    if text.startswith("/uchet"):
        users = ctx["load"]("users.json", {"users": []})["users"]
        who = next((u for u in users if u.get("tg") == (msg.get("from") or {}).get("id")), None)
        if who and who["role"] in ("owner", "manager"):
            st["groups"][str(chat)] = {"title": msg["chat"].get("title", ""), "by": who["name"], "at": ctx["msk"]()}
            ctx["save"]("tg-groups.json", st)
            send(chat, "Записываю отчёты из этого чата: утро, вечер, нал в кассе. Сам писать сюда не буду.")
        return
    if str(chat) not in st["groups"] or not text:
        return
    r = parse_report(text, ctx["msk"]()[:10])
    if not r:
        return
    f = f"reports/{r['date'][:7]}.json"
    rep = ctx["load"](f, {})
    day = rep.setdefault(r["date"], {}).setdefault(r["branch"], {})
    r.update({"msg": msg.get("message_id"), "chat": chat, "at": ctx["msk"]()})
    day[r["kind"]] = r  # исправленное сообщение перезаписывает прежнее
    ctx["save"](f, rep)


def cash_lines(ctx, y):
    """Касса за день y по филиалам: выручка, нал, QR, терминал и сверка остатка с прошлым днём."""
    import datetime
    names = {"reutov": "Реутов", "lyubertsy": "Люберцы", "nekrasovka": "Некрасовка"}
    rep = ctx["load"](f"reports/{y[:7]}.json", {}).get(y, {})
    if not rep:
        return []
    out = ["", "Касса по отчётам из чатов:"]
    for b, v in rep.items():
        e = v.get("evening")
        if not e:
            out.append(f"{names.get(b, b)}: вечернего отчёта нет")
            continue
        parts = [f"выручка {rub(e.get('revenue') or 0)}", f"нал {rub(e.get('cash') or 0)}", f"QR {rub(e.get('qr') or 0)}"]
        if e.get("card") is not None:
            parts.append(f"терминал {rub(e['card'])}")
        if e.get("box") is not None:
            parts.append(f"в кассе {rub(e['box'])}")
            p = (datetime.date.fromisoformat(y) - datetime.timedelta(days=1)).isoformat()
            pe = ((ctx["load"](f"reports/{p[:7]}.json", {}).get(p, {}).get(b) or {}).get("evening") or {})
            if pe.get("box") is not None:
                gap = pe["box"] + (e.get("cash") or 0) - e["box"]
                if gap:
                    parts.append(f"ушло из кассы {rub(gap)} (траты или инкассация, проверьте)" if gap > 0 else f"в кассе больше ожидаемого на {rub(-gap)}")
        out.append(f"{names.get(b, b)}: " + ", ".join(parts))
    return out


def handle_update(upd, ctx):
    """ctx: функции и данные кабинета (load, save, users, ph_key, norm_phone, msk)."""
    msg = upd.get("message") or upd.get("edited_message") or {}
    chat = (msg.get("chat") or {}).get("id")
    if not chat:
        return
    if (msg.get("chat") or {}).get("type") in ("group", "supergroup"):
        handle_group(msg, ctx)
        return
    if upd.get("edited_message"):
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
             f"Чистая прибыль примерно: {rub(mi - me_ - pay)}"] + cash_lines(ctx, y) + [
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
