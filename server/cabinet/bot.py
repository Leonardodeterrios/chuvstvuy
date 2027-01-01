"""Telegram-бот «Чувствуй Учёт» (@chuvstvuy_uchet_bot).

- Сотрудник пишет /start и делится своим номером: бот находит его в списке кабинета (по HMAC номера) и запоминает чат.
- Каждый вечер (таймер, payload "ask") бот спрашивает управляющую и владельцев, сколько сегодня потрачено и на что.
  Ответ «1500 масло» (можно несколько строк) записывается в расходы за сегодня. «0» или «нет» значит расходов не было.
- Каждое утро (таймер, payload "report") владельцам приходит отчёт: доходы, расходы и прибыль за вчера и с начала месяца.
Токен бота лежит в Lockbox (секрет cabinet-tg, ключ TG_TOKEN) и передаётся в функцию переменной TG_TOKEN.
- По понедельникам (и по команде /metrika) владельцам приходит сводка Яндекс Метрики за прошлую неделю.
  OAuth-токен Метрики (только чтение статистики) лежит там же, в секрете cabinet-tg, ключ METRIKA_TOKEN.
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


# Запасные адреса прокси: пока в кеше DNS у части резолверов старые записи Reg.ru (без tg), имя может не находиться.
# Сертификат проверяется по имени, адрес только для соединения. Адреса Cloudflare: dns.google, 09.12.2026.
import socket
_FALLBACK = {"tg.chuvstvuy.com": ["104.21.41.41", "172.67.159.249"]}
_gai = socket.getaddrinfo


def _getaddrinfo(host, *a, **kw):
    try:
        return _gai(host, *a, **kw)
    except socket.gaierror:
        if host not in _FALLBACK:
            raise
        port = a[0] if a else kw.get("port", 443)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, int(port or 443))) for ip in _FALLBACK[host]]


socket.getaddrinfo = _getaddrinfo


def api(method, **params):
    if not TOKEN:
        return {}
    req = urllib.request.Request(f"{API}/bot{TOKEN}/{method}", data=json.dumps(params).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "chuvstvuy-cabinet/1.0"})  # Cloudflare режет Python-urllib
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


CASH_Q = ("Из кассы сегодня что-то брали? Напишите ответом на это сообщение траты и инкассацию, например: "
          "«300 чай, 500 моющие, инкассация 20000 Алексей». Если ничего, «0».")
REPORT_Q = ("Добрый вечер! Когда закроете смену и рассчитаете последних клиентов, пришлите отчёт: нал, QR/перевод, "
            "сертификаты, абонементы, выручка, нал в кассе. Если сейчас есть только предварительный, присылайте, потом его можно исправить или прислать итоговый.")


def handle_group(msg, ctx):
    """Сообщения из рабочих чатов. Читает только чаты, которые включил владелец или управляющая командой /uchet в самом чате.
    Записывает отчёты, в 21:50 сам спрашивает отчёт и кассу, на ответы о кассе отвечает сверкой."""
    chat = msg["chat"]["id"]
    text = (msg.get("text") or msg.get("caption") or "").strip()
    st = ctx["load"]("tg-groups.json", {"groups": {}})
    today = ctx["msk"]()[:10]
    if text.startswith("/uchet"):
        users = ctx["load"]("users.json", {"users": []})["users"]
        who = next((u for u in users if u.get("tg") == (msg.get("from") or {}).get("id")), None)
        if who and who["role"] in ("owner", "manager"):
            br = next((b for b, rx in BRANCH_KEYS if re.search(rx, text.lower())), "nekrasovka")
            st["groups"][str(chat)] = {"title": msg["chat"].get("title", ""), "branch": br, "by": who["name"], "at": ctx["msk"]()}
            ctx["save"]("tg-groups.json", st)
            send(chat, f"Подключил чат к учёту ({NAMES[br]}). Записываю утренние и вечерние отчёты, в 21:50 по Москве спрошу отчёт за смену и что брали из кассы.")
        return
    g = st["groups"].get(str(chat))
    if not g or not text:
        return
    r = parse_report(text, today)
    if r and (r["kind"] == "morning" or {"revenue", "box", "cash"} & r.keys()):
        f, rep, day = _report(ctx, r["date"], r["branch"])
        r.update({"msg": msg.get("message_id"), "chat": chat, "at": ctx["msk"]()})
        day[r["kind"]] = r  # исправленное сообщение перезаписывает прежнее
        ctx["save"](f, rep)
        if r["kind"] == "evening" and r["date"] == today and g.get("await") == today:
            if "out" not in day:
                if not msg.get("edit_date"):
                    send(chat, CASH_Q, reply_to_message_id=msg.get("message_id"))
            else:  # итоговый отчёт после ответа о кассе: сверяем заново
                c = check_cash(ctx, today, r["branch"])
                if c:
                    send(chat, "Обновил отчёт, касса сходится." if not c[0] else
                         f"Обновил отчёт. Касса не сходится на {rub(abs(c[0]))}: {c[1]}. Проверьте, пожалуйста.",
                         reply_to_message_id=msg.get("message_id"))
        return
    to_bot = ((msg.get("reply_to_message") or {}).get("from") or {}).get("is_bot")
    if to_bot or (g.get("await") == today and re.search(r"^\s*(0|нет|ничего)\s*$|\d", text) and re.search(COLLECT_RX + r"|^\s*(0|нет|ничего)\s*$|[а-яё]", text.lower())):
        fr = msg.get("from") or {}
        me = {"name": " ".join(x for x in (fr.get("first_name"), fr.get("last_name")) if x) or "чат", "branches": [g.get("branch", "nekrasovka")]}
        ans = cash_reply(me, text, ctx)
        if ans:
            send(chat, ans, reply_to_message_id=msg.get("message_id"))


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
        if not e.get("revenue") and e.get("box") is None:
            continue
        parts = [f"выручка {rub(e.get('revenue') or 0)}", f"нал {rub(e.get('cash') or 0)}", f"QR {rub(e.get('qr') or 0)}"] if e.get("revenue") is not None else []
        if e.get("card") is not None:
            parts.append(f"терминал {rub(e['card'])}")
        if e.get("box") is not None:
            parts.append(f"в кассе {rub(e['box'])}")
            c = check_cash(ctx, y, b)
            prev = _prev_box(ctx, y, b)
            if c:
                parts.append("касса сходится" if not c[0] else f"НЕ СХОДИТСЯ на {rub(abs(c[0]))}: {c[1]}")
            elif prev is not None and e.get("revenue") is not None:
                gap = prev + (e.get("cash") or 0) - e["box"]
                if gap:
                    parts.append(f"ушло из кассы {rub(gap)}, администратор не написал на что" if gap > 0 else f"в кассе больше ожидаемого на {rub(-gap)}")
            elif prev is not None:
                parts.append(f"накануне {rub(prev)}")
        out.append(f"{names.get(b, b)}: " + ", ".join(parts))
    return out


NAMES = {"reutov": "Реутов", "lyubertsy": "Люберцы (Весенняя)", "nekrasovka": "Некрасовка"}
COLLECT_RX = r"инкас|забрал|сдал|изъял|выдал|отдал"


def _report(ctx, date, branch):
    f = f"reports/{date[:7]}.json"
    rep = ctx["load"](f, {})
    return f, rep, rep.setdefault(date, {}).setdefault(branch, {})


def _prev_box(ctx, date, branch):
    import datetime
    p = (datetime.date.fromisoformat(date) - datetime.timedelta(days=1)).isoformat()
    return (((ctx["load"](f"reports/{p[:7]}.json", {}).get(p, {}).get(branch) or {}).get("evening") or {}).get("box"))


def check_cash(ctx, date, branch):
    """Сходится ли касса: вчерашний остаток + нал за день − траты − инкассация = остаток сегодня.
    Возвращает (разница, пояснение) или None, если данных мало."""
    _, _, day = _report(ctx, date, branch)
    e = day.get("evening") or {}
    prev = _prev_box(ctx, date, branch)
    if e.get("box") is None or prev is None or "out" not in day:
        return None
    spent = sum(x[0] for x in day["out"].get("spent", []))
    coll = sum(x[0] for x in day["out"].get("collected", []))
    expect = prev + (e.get("cash") or 0) - spent - coll
    return e["box"] - expect, (f"вчера в кассе {rub(prev)}, нал за день {rub(e.get('cash') or 0)}, траты {rub(spent)}, "
                               f"инкассация {rub(coll)}: должно быть {rub(expect)}, в отчёте {rub(e['box'])}")


def admin_on_shift(ctx, date, branch, users):
    """Администратор смены: по утреннему отчёту, иначе все администраторы филиала с ботом."""
    _, _, day = _report(ctx, date, branch)
    name = ((day.get("morning") or {}).get("admin") or "").lower()
    adm = [u for u in users if u["role"] == "admin" and branch in (u.get("branches") or []) and u.get("tg")]
    pick = [u for u in adm if name and any(w.lower().startswith(name[:4]) for w in u["name"].split())]
    return pick or adm


def admin_reply(me, text, ctx):
    """Ответы администратора в личке: отчёт целиком, траты из кассы, инкассация."""
    branch = next((b for b in (me.get("branches") or []) if b in NAMES), "nekrasovka")
    today = ctx["msk"]()[:10]
    r = parse_report(text if re.search(r"вертол|весенн|реутов|некрасов", text.lower()[:80]) else NAMES[branch].split()[0] + "\n" + text, today)
    if r and (r["kind"] == "morning" or r.get("revenue") is not None or r.get("box") is not None):
        f, rep, day = _report(ctx, r["date"], r["branch"])
        r.update({"by": me["name"], "at": ctx["msk"]()})
        day[r["kind"]] = r
        ctx["save"](f, rep)
        if r["kind"] == "evening" and "out" not in day:
            return ("Записал отчёт. Из кассы сегодня что-то брали? Напишите траты и инкассацию, например: "
                    "«300 чай, 500 моющие, инкассация 20000 Алексей». Если ничего, «0».")
        return "Записал отчёт."
    return cash_reply(me, text, ctx) or "Не понял. Напишите, например: «300 чай, инкассация 20000 Алексей» или «0», если из кассы ничего не брали."


def cash_reply(me, text, ctx, date=None):
    """Траты из кассы и инкассация за день (по умолчанию сегодня) → запись и сверка. None, если в тексте нет сумм."""
    branch = next((b for b in (me.get("branches") or []) if b in NAMES), "nekrasovka")
    today = date or ctx["msk"]()[:10]
    t = text.strip().lower()
    f, rep, day = _report(ctx, today, branch)
    was = "out" in day
    out = {"spent": [], "collected": []}
    if t not in ("0", "нет", "ничего", "-"):
        # одна сумма на весь список («т. бумага, диски, конфеты - 1400»): одна трата, в пояснении весь список
        parts = [text] if len(re.findall(r"\d[\d\s]*", text.replace(" ", ""))) == 1 else re.split(r"[\n;,]+", text)
        for part in parts:
            n = _num(part)
            if not n:
                continue
            note = re.sub(r"\d[\d\s]*\s*(₽|р\.?|руб\.?)?", "", part).strip(" -:.")
            out["collected" if re.search(COLLECT_RX, part.lower()) else "spent"].append([n, note[:80]])
        if not out["spent"] and not out["collected"]:
            return None
    day["out"] = out
    day["out"]["by"] = me["name"]
    ctx["save"](f, rep)
    if out["spent"]:  # траты из кассы идут и в общие расходы
        ex = ctx["load"](f"expenses/{today[:7]}.json", {})
        lst = [x for x in ex.get(today, []) if not (x.get("cash") and x.get("branch") == branch)]
        lst += [{"sum": n, "note": note, "by": me["name"], "at": ctx["msk"](), "branch": branch, "cash": True} for n, note in out["spent"]]
        ex[today] = lst
        ctx["save"](f"expenses/{today[:7]}.json", ex)
    c = check_cash(ctx, today, branch)
    w = "Записал (прежнюю запись за сегодня заменил)" if was else "Записал"
    if c and c[0]:
        return f"{w}. Касса не сходится на {rub(abs(c[0]))} ({'больше' if c[0] > 0 else 'меньше'} ожидаемого): {c[1]}. Проверьте, пожалуйста, и напишите, что не учли."
    return f"{w}, касса сходится." if c else f"{w}."


def masha_boxes(me, text, ctx):
    """Управляющая присылает нал в кассах: «Реутов 12000, Весенняя 8000». Вечером (с 18:00) это сегодняшний вечер, утром вчерашний.
    Возвращает (ответ или None, остаток текста без касс: его разбираем как расходы)."""
    import datetime
    now = ctx["msk"]()
    d = datetime.date.fromisoformat(now[:10])
    y = (d if now[11:13] >= "18" else d - datetime.timedelta(days=1)).isoformat()
    found, rest = [], []
    for part in re.split(r"[\n;,]+", text):
        low = part.lower().strip()
        hit = None
        # «Реутов 12000», «Нал Реутов 12000», «Реутов нал: 12 000 ₽», «в кассе Весенняя 8000»: порядок слов любой
        bare = re.sub(r"\b(?:нал\w*|наличн\w*|в\s+кассе|касс\w*|остат\w*)\b", " ", low)
        for b, rx in BRANCH_KEYS:
            if b != "nekrasovka":
                m = re.fullmatch(rf"[\s:\-–]*(?:{rx})\w*[\s:\-–]*(\d[\d\s]*)\s*(?:₽|р\.?|руб\.?)?[\s.]*", bare)
                if m:
                    hit = (b, _num(m.group(1)))
        (found.append(hit) if hit else rest.append(part))
    if not found:
        return None, text
    lines = []
    for b, v in found:
        f, rep, day = _report(ctx, y, b)
        e = day.setdefault("evening", {"branch": b, "date": y, "kind": "evening"})
        e.update({"box": v, "by": me["name"], "at": now})
        ctx["save"](f, rep)
        prev = _prev_box(ctx, y, b)
        lines.append(f"{NAMES[b]}: {rub(v)}" + (f" (накануне {rub(prev)}, {'+' if v >= prev else '−'}{rub(abs(v - prev))})" if prev is not None else ""))
    have = ctx["load"](f"reports/{y[:7]}.json", {}).get(y, {})
    missing = [NAMES[b] for b in ("reutov", "lyubertsy") if ((have.get(b) or {}).get("evening") or {}).get("box") is None]
    return ("Записал нал на вечер " + y[8:] + "." + y[5:7] + ":\n" + "\n".join(lines)
            + (f"\nЕщё жду: {', '.join(missing)}." if missing else "")), ",".join(rest).strip(" ,")


def _stem_match(word, part):
    """«Серовой» ~ «Серова», «Наталье» ~ «Наталья»: совпадает всё, кроме окончания."""
    w, p = word.lower().replace("ё", "е"), part.lower().replace("ё", "е")
    n = 0
    while n < min(len(w), len(p)) and w[n] == p[n]:
        n += 1
    return n >= 4 and n >= min(len(w), len(p)) - 2


def advance_reply(me, text, ctx):
    """«Аванс Серова 5000», «Серовой Наталье выдали аванс 5 000», «аванс вчера Наталья Серова 3000»."""
    import datetime
    data = ctx["load"]("users.json", {"users": []})
    staff = [u for u in data["users"] if u["role"] in ("master", "admin")]
    words = re.findall(r"[А-Яа-яЁё]{3,}", text)
    hits = [u for u in staff if any(_stem_match(w, part) for w in words for part in u["name"].split())]
    if len(hits) > 1:  # уточняем по второму слову: фамилия и имя вместе
        both = [u for u in hits if sum(any(_stem_match(w, part) for w in words) for part in u["name"].split()) >= 2]
        hits = both or hits
    if len(hits) != 1:
        names = ", ".join(u["name"] for u in hits[:6])
        return ("Кому аванс? Похожие: " + names + ". Напишите фамилию и имя, например «аванс Серова Наталья 5000».") if hits else \
            "Не нашёл сотрудника. Напишите так: «аванс Серова Наталья 5000»."
    m = re.search(r"\d[\d\s]*", text)
    sm = int(re.sub(r"\s", "", m.group(0))) if m else 0
    if sm < 100:
        return "Не понял сумму. Напишите, например: «аванс Серова 5000»."
    day = ctx["msk"]()[:10]
    if "вчера" in text.lower():
        day = (datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat()
    u = hits[0]
    ctx["advance"](u["id"], day, sm, "", me["name"])
    return f"Записал аванс: {u['name']}, {rub(sm)}, {day[8:]}.{day[5:7]}. Его вычтут из ближайшей выплаты, сотрудник видит остаток в кабинете. Ошиблись: исправить можно во вкладке «Зарплата»."


BR_NAME = {"reutov": "Реутов", "lyubertsy": "Люберцы", "nekrasovka": "Некрасовка", "site": "с сайта, любой филиал"}
CODE_RX = re.compile(r"^\s*(выда[лн]\w*\s+)?([РЛНСрлнс]\s*-?\s*)?\d{4}\s*$", re.I)


def wheel_reply(me, text, ctx):
    """Проверка кода новогоднего колеса: «Р-4827» или «4827»; «выдан 4827» отмечает подарок выданным."""
    give = bool(re.match(r"\s*выда[лн]", text, re.I))
    hits = ctx["wheel_find"](re.sub(r"^\s*выда[лн]\w*\s*", "", text, flags=re.I))
    if not hits:
        return "Такого кода нет. Проверьте цифры: код выглядит как Р-4827."
    if len(hits) > 1:
        return "Таких кодов несколько: " + ", ".join(c for _, c, _ in hits) + ". Напишите с буквой, например Р-4827."
    b, c, x = hits[0]
    used = x.get("used")
    if give:
        if used:
            return f"Код {c} уже выдан {used['at'][8:10]}.{used['at'][5:7]} ({used.get('by', '')}). Второй раз не выдаём."
        ctx["wheel_mark"](b, c, me["name"])
        return (f"Записал: {c}, «{x['name']}», выдал(а) {me['name']}. Спасибо!\n"
                f"На сертификате: подарок «{x['name']}», номер {c}, действует до {ctx['wheel_valid']()}.")
    line = f"Код {c}: «{x['name']}». Филиал: {BR_NAME.get(b, b)}. Телефон клиента заканчивается на {x['ph4']}."
    if used:
        return line + f"\nУже выдан {used['at'][8:10]}.{used['at'][5:7]} ({used.get('by', '')}). Второй раз не выдаём."
    return line + f"\nЕщё не выдан. Выпишите сертификат и напишите: выдал {c[-4:]}"


def wheel_text(ctx):
    st = ctx["wheel_stats"]()
    out = ["Новогоднее колесо: выиграно / выдано"]
    for b, c in st.items():
        if not c:
            continue
        out.append("")
        out.append(BR_NAME.get(b, b) + ":")
        out += [f"• {n}: {v[0]} / {v[1]}" for n, v in sorted(c.items(), key=lambda kv: -kv[1][0])]
    return "\n".join(out) if len(out) > 1 else "Колесо ещё никто не крутил."


# ---------- новогодняя акция: учёт подарков ----------
GIFT_RX = re.compile(r"^\s*(отмена\s+)?подар\w*\s+(ванн\w*|чай\w*|набор\w*)\s*(.*)$", re.I)
STOCK_RX = re.compile(r"^\s*(приход|остаток)\s+(\d+)\s+(ванн\w*|чай\w*|набор\w*)\s*(.*)$", re.I)
GIFT_NAME = {"vanna": "чай для ванны", "chay": "чайный набор"}
LOW = 15


def _br_word(t):
    t = (t or "").lower()
    for k, b in (("реут", "reutov"), ("октяб", "reutov"), ("люб", "lyubertsy"), ("весен", "lyubertsy"), ("некр", "nekrasovka"), ("вертол", "nekrasovka")):
        if k in t:
            return b
    return ""


def _gift_kind(w):
    return "vanna" if w.lower().startswith("ванн") else "chay"


def _left_line(st, b):
    x = st.get(b, {})
    return f"осталось: ванна {max(x.get('vanna', 0), 0)}, набор {max(x.get('chay', 0), 0)}"


def gift_reply(me, text, ctx):
    """Мастер: «подарок ванна» или «подарок чай [филиал]». «отмена подарок ванна» убирает свою последнюю запись."""
    m = GIFT_RX.match(text)
    kind = _gift_kind(m.group(2))
    b = _br_word(m.group(3))
    mine = [x for x in (me.get("branches") or []) if x in BR_NAME]
    if not b:
        if len(mine) == 1:
            b = mine[0]
        else:
            return f"В каком филиале? Напишите, например: «подарок {m.group(2).lower()} Реутов»."
    st = ctx["load"]("gifts/stock.json", {})
    log = ctx["load"]("gifts/log.json", [])
    if m.group(1):
        for i in range(len(log) - 1, -1, -1):
            x = log[i]
            if x.get("by") == me["id"] and x.get("b") == b and x.get("k") == kind and x.get("n", -1) < 0:
                log.pop(i)
                st.setdefault(b, {})[kind] = st.get(b, {}).get(kind, 0) + 1
                ctx["save"]("gifts/log.json", log)
                ctx["save"]("gifts/stock.json", st)
                return f"Отменил одну выдачу: {GIFT_NAME[kind]}, {BR_NAME[b]}. Сейчас {_left_line(st, b)}."
        return "Не нашёл вашей выдачи, которую можно отменить."
    left = st.get(b, {}).get(kind, 0) - 1
    st.setdefault(b, {})[kind] = left
    log.append({"at": ctx["msk"](), "b": b, "k": kind, "n": -1, "by": me["id"], "who": me["name"]})
    ctx["save"]("gifts/stock.json", st)
    ctx["save"]("gifts/log.json", log)
    if left == LOW - 1 or left == 5 or left == 0:  # предупреждаем владельцев и управляющую один раз на каждом пороге
        users = ctx["load"]("users.json", {"users": []})["users"]
        for u in users:
            if u.get("tg") and u["role"] in ("owner", "manager"):
                send(u["tg"], f"Подарки: в филиале {BR_NAME[b]} {GIFT_NAME[kind]} осталось {max(left, 0)}. Пора дозаказать или привезти.")
    warn = " Подарки этого вида в филиале закончились, предложите другой." if left < 0 else ""
    return f"Записал: {GIFT_NAME[kind]}, {BR_NAME[b]}. Спасибо! Сейчас {_left_line(st, b)}.{warn}"


def stock_reply(me, text, ctx):
    """Управляющая, администратор или владелец: «приход 30 ванна Реутов» добавляет, «остаток 12 чай Некрасовка» задаёт число после пересчёта."""
    if me["role"] not in ("owner", "manager", "admin"):
        return "Приход подарков записывают управляющая и администраторы."
    m = STOCK_RX.match(text)
    n, kind, b = int(m.group(2)), _gift_kind(m.group(3)), _br_word(m.group(4))
    if not b:
        return "Укажите филиал, например: «приход 30 ванна Реутов»."
    st = ctx["load"]("gifts/stock.json", {})
    cur = st.get(b, {}).get(kind, 0)
    new = cur + n if m.group(1).lower() == "приход" else n
    st.setdefault(b, {})[kind] = new
    log = ctx["load"]("gifts/log.json", [])
    log.append({"at": ctx["msk"](), "b": b, "k": kind, "n": new - cur, "by": me["id"], "who": me["name"], "op": m.group(1).lower()})
    ctx["save"]("gifts/stock.json", st)
    ctx["save"]("gifts/log.json", log)
    return f"Записал. {BR_NAME[b]}, {_left_line(st, b)}."


def gifts_text(ctx, day=None):
    """Сводка для владельцев и управляющей: выдано сегодня и всего, что выбирают, остатки."""
    st = ctx["load"]("gifts/stock.json", {})
    log = ctx["load"]("gifts/log.json", [])
    out = ["Подарки акции" + (f" за {day[8:10]}.{day[5:7]}" if day else "")]
    tot = {"vanna": 0, "chay": 0}
    for b in ("reutov", "lyubertsy", "nekrasovka"):
        give = [x for x in log if x["b"] == b and x.get("n", 0) < 0]
        today = [x for x in give if day and x["at"][:10] == day]
        v = sum(1 for x in give if x["k"] == "vanna")
        c = sum(1 for x in give if x["k"] == "chay")
        tot["vanna"] += v
        tot["chay"] += c
        out.append(f"{BR_NAME[b]}: выдано {len(give)}" + (f" (сегодня {len(today)})" if day else "") + f", ванна {v}, набор {c}; {_left_line(st, b)}")
    all_ = tot["vanna"] + tot["chay"]
    if all_:
        out.append(f"Всего {all_}: чай для ванны {round(100 * tot['vanna'] / all_)}%, чайный набор {round(100 * tot['chay'] / all_)}%")
    return "\n".join(out)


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
        hello = {"owner": "Каждый вечер в 21:50 спрошу, были ли у вас расходы, а утром в 9:00 пришлю отчёт о прибыли и кассе.",
                 "manager": "Каждый вечер в 21:50 спрошу нал в кассах Реутова и Весенней и расходы за день.",
                 "admin": "Отчёт за смену можно присылать и в рабочий чат, и сюда. В 21:50 спрошу, что брали из кассы.",
                 }.get(u["role"], "Здесь будут приходить новости кабинета.")
        send(chat, f"Здравствуйте, {u['name'].split()[-1]}! {hello}\nКабинет: https://chuvstvuy.com/master/", reply_markup={"remove_keyboard": True})
        return

    text = (msg.get("text") or "").strip()
    if text.startswith("/start") or not me:
        send(chat, "Здравствуйте! Это бот кабинета «Чувствуй». Нажмите кнопку ниже, чтобы поделиться номером: так я пойму, кто вы.",
             reply_markup={"keyboard": [[{"text": "Поделиться номером", "request_contact": True}]], "resize_keyboard": True, "one_time_keyboard": True})
        return
    if GIFT_RX.match(text):  # подарок акции выдан
        send(chat, gift_reply(me, text, ctx))
        return
    if STOCK_RX.match(text):
        send(chat, stock_reply(me, text, ctx))
        return
    if text.startswith("/golos") and me["role"] in ("owner", "manager"):
        t = ctx["voice_top"](10, True)
        send(chat, f"Конкурс «Отпусти год»: участников {t['count']}\n" + "\n".join(f"{i + 1}. {x['n']}: {x['p']}, номер на …{x.get('ph4', '')}" for i, x in enumerate(t["top"])))
        return
    if text.startswith("/podarki") and me["role"] in ("owner", "manager"):
        send(chat, gifts_text(ctx, ctx["msk"]()[:10]))
        return
    if CODE_RX.match(text):  # код новогоднего колеса: проверить могут все сотрудники
        send(chat, wheel_reply(me, text, ctx))
        return
    if text.startswith("/koleso") and me["role"] in ("owner", "manager"):
        send(chat, wheel_text(ctx))
        return
    if me["role"] == "admin":
        send(chat, admin_reply(me, text, ctx))
        return
    if me["role"] not in ("owner", "manager"):
        send(chat, "Цифры и заработок смотрите в кабинете: https://chuvstvuy.com/master/")
        return
    if "аванс" in text.lower():
        send(chat, advance_reply(me, text, ctx))
        return
    ans, rest = masha_boxes(me, text, ctx)
    if ans:
        send(chat, ans)
        if "Ещё жду" not in ans:  # всё собрано: владельцам сводка кассы
            m = re.search(r"вечер (\d\d)\.(\d\d)", ans)
            y = f"{ctx['msk']()[:4]}-{m.group(2)}-{m.group(1)}"
            txt = "\n".join([f"Касса за {m.group(1)}.{m.group(2)}"] + cash_lines(ctx, y)[2:])
            for u in data["users"]:
                if u.get("tg") and u["role"] == "owner" and u.get("tg") != chat:
                    send(u["tg"], txt)
        if not rest:
            return
        text = rest
    if text.startswith("/report"):
        send(chat, report_text(ctx, ctx["msk"]()[:10], full=True))
        return
    if text.startswith("/week"):
        if me["role"] == "owner":
            send(chat, week_text(ctx, ctx["msk"]()[:10]))
        return
    if text.startswith("/metrika"):
        if me["role"] == "owner":
            send(chat, metrika_text(ctx["msk"]()[:10]))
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
    inc = ctx["income"](m).get("days", {})
    ex = ctx["load"](f"expenses/{m}.json", {})
    st = ctx["load"](f"stats/{m}.json", {}).get("masters", {})
    names = {"reutov": "Реутов", "lyubertsy": "Люберцы", "nekrasovka": "Некрасовка"}
    import calendar
    last = calendar.monthrange(d.year, d.month)[1]
    for f in ctx["load"]("settings.json", {}).get("fixed") or []:  # аренда и постоянные платежи по датам
        fd = f"{m}-{min(int(f.get('day', 1)), last):02d}"
        if fd <= y:
            ex[fd] = list(ex.get(fd, [])) + [{"sum": float(f.get("sum", 0)), "note": f.get("note", "")}]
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


def rent_reminder(ctx, today):
    """За 2 дня и за 1 день до аренды и коммуналки: напоминание управляющей подготовить сумму."""
    import calendar
    import datetime
    d0 = datetime.date.fromisoformat(today)
    fixed = ctx["load"]("settings.json", {}).get("fixed") or []
    lines = []
    for ahead in (1, 2):
        d = d0 + datetime.timedelta(days=ahead)
        last = calendar.monthrange(d.year, d.month)[1]
        items = [f for f in fixed if min(int(f.get("day", 1)), last) == d.day]
        if not items:
            continue
        when = "Завтра" if ahead == 1 else "Послезавтра"
        what = "; ".join(f"{f.get('note', '')} {rub(float(f.get('sum', 0)))}" + (f" + {f['hint']}" if f.get("hint") else "") for f in items)
        lines.append(f"{when}, {d.strftime('%d.%m')}: {what}.")
    if not lines:
        return ""
    return "Напоминание об оплате аренды:\n" + "\n".join(lines) + "\nПодготовьте сумму. Коммуналку по запросу уточните и внесите в «Расходы» в кабинете."


def week_text(ctx, today):
    """Неделя Пн–Вс перед today: по каждому сотруднику дни, сеансы, часы и заработок (у админа смены и выручка)."""
    import datetime
    d = datetime.date.fromisoformat(today)
    end = d - datetime.timedelta(days=d.weekday() + 1)  # прошлое воскресенье
    start = end - datetime.timedelta(days=6)
    days = [(start + datetime.timedelta(days=i)).isoformat() for i in range(7)]
    users = {u["id"]: u for u in ctx["load"]("users.json", {"users": []})["users"]}
    acc, upd = {}, []
    for m in sorted({x[:7] for x in days}):
        st = ctx["load"](f"stats/{m}.json", {})
        if st.get("updated"):
            upd.append(st["updated"])
        for uid, v in (st.get("masters") or {}).items():
            a = acc.setdefault(uid, [0, 0, 0, 0])  # дни, сеансы, минуты/выручка, заработок
            for day in days:
                if day in (v.get("days") or {}):
                    a[3] += v["days"][day]
                dn = (v.get("dn") or {}).get(day)
                if dn and dn[0]:
                    a[0] += 1
                    a[1] += dn[0]
                    a[2] += dn[1]
    rows_m, rows_a = [], []
    for uid, (dd, n, mins, earn) in acc.items():
        u = users.get(uid)
        if not u or not (earn or n) or u["role"] not in ("master", "admin"):
            continue
        if u["role"] == "admin":
            rows_a.append((earn, f"{u['name']}: смен {n}, выручка {rub(mins)}, заработок {rub(earn)}"))
        else:
            h = mins / 60
            rows_m.append((earn, f"{u['name']}: дней {dd}, сеансов {n}, часов {round(h)}, заработок {rub(earn)}"
                                 + (f", {rub(earn / h)} в час" if h else "")))
    rows_m.sort(reverse=True)
    rows_a.sort(reverse=True)
    tot = sum(e for e, _ in rows_m) + sum(e for e, _ in rows_a)
    out = [f"Неделя {start.strftime('%d.%m')}–{end.strftime('%d.%m')}: кто сколько отработал и заработал",
           "Суммы примерные, по формуле, итог подтверждает Мария.", ""]
    out += [f"{i}. {t}" for i, (_, t) in enumerate(rows_m, 1)] or ["Мастера: данных нет"]
    if rows_a:
        out += ["", "Администраторы:"] + [t for _, t in rows_a]
    out += ["", f"Всего начислено примерно {rub(tot)}"]
    if upd:
        out.append(f"Данные DIKIDI и таблиц обновлены {max(upd)[8:10]}.{max(upd)[5:7]} в {max(upd)[11:16]}. Если позже воскресенья, неделя полная.")
    return "\n".join(out)


METRIKA_ID = "114955918"
_mt = re.search(r"[\w.-]{20,}", os.environ.get("METRIKA_TOKEN", ""))
METRIKA_TOKEN = _mt.group(0) if _mt else ""
BRANCH_PATHS = [("Реутов", "/reutov"), ("Люберцы", "/lyubertsy"), ("Некрасовка", "/nekrasovka")]


def _metrika(path, **params):
    import urllib.parse
    q = urllib.parse.urlencode({"ids": METRIKA_ID, "lang": "ru", "accuracy": "full", **params})
    req = urllib.request.Request(f"https://api-metrika.yandex.net{path}?{q}",
                                 headers={"Authorization": f"OAuth {METRIKA_TOKEN}"})
    with urllib.request.urlopen(req, timeout=6) as r:
        return json.loads(r.read())


def _pct(a, b):
    if not b:
        return ""
    d = round((a - b) / b * 100)
    return f" ({'+' if d >= 0 else ''}{d}% к прошлой)"


def metrika_text(today):
    """Сводка Метрики за прошлую неделю Пн–Вс: визиты, источники, филиалы, действия (цели)."""
    import datetime
    if not METRIKA_TOKEN:
        return "Метрика не подключена: нет токена METRIKA_TOKEN в секрете cabinet-tg."
    d = datetime.date.fromisoformat(today)
    end = d - datetime.timedelta(days=d.weekday() + 1)
    start = end - datetime.timedelta(days=6)
    p_end, p_start = start - datetime.timedelta(days=1), start - datetime.timedelta(days=7)
    rng = {"date1": start.isoformat(), "date2": end.isoformat()}
    try:
        tot = lambda d1, d2: _metrika("/stat/v1/data", metrics="ym:s:visits,ym:s:users,ym:s:bounceRate,ym:s:avgVisitDurationSeconds",
                                      date1=d1, date2=d2)["totals"]
        v, u, br, dur = tot(rng["date1"], rng["date2"])
        pv = tot(p_start.isoformat(), p_end.isoformat())[0]
        src = _metrika("/stat/v1/data", dimensions="ym:s:lastTrafficSource", metrics="ym:s:visits", limit=10, **rng)["data"]
        pages = _metrika("/stat/v1/data", dimensions="ym:pv:URLPath", metrics="ym:pv:pageviews", limit=200, **rng)["data"]
        goals = _metrika(f"/management/v1/counter/{METRIKA_ID}/goals", ids="")["goals"]
        gres = []
        if goals:
            goals = goals[:20]
            g = _metrika("/stat/v1/data", metrics=",".join(f"ym:s:goal{x['id']}reaches" for x in goals), **rng)["totals"]
            gres = [(x["name"], int(n)) for x, n in zip(goals, g)]
    except Exception as ex:
        return f"Метрика: не удалось получить данные ({type(ex).__name__}). Возможно, токен устарел."
    out = [f"Сайт chuvstvuy.com, неделя {start.strftime('%d.%m')}–{end.strftime('%d.%m')}", "",
           f"Визитов {int(v)}{_pct(v, pv)}, посетителей {int(u)}",
           f"Отказы {round(br)}%, в среднем {int(dur) // 60} мин {int(dur) % 60} с на сайте"]
    if src:
        out += ["", "Откуда пришли:"] + [f"• {x['dimensions'][0]['name']}: {int(x['metrics'][0])}" for x in src if x["metrics"][0]]
    br_views = []
    for name, pref in BRANCH_PATHS:
        n = sum(x["metrics"][0] for x in pages if (x["dimensions"][0]["name"] or "").startswith(pref))
        br_views.append(f"• {name}: {int(n)}")
    out += ["", "Просмотры страниц филиалов:"] + br_views
    gres = [x for x in gres if x[1]]
    if gres:
        out += ["", "Действия на сайте:"] + [f"• {n}: {c}" for n, c in sorted(gres, key=lambda x: -x[1])]
    else:
        out += ["", "Действий на сайте (запись, звонок, сообщение) за неделю не было."]
    return "\n".join(out)


def timer(payload, ctx):
    """report: 9:00 МСК отчёт владельцам. close: 21:50 МСК вопросы в рабочие чаты, управляющей и владельцам."""
    users = ctx["load"]("users.json", {"users": []})["users"]
    if payload == "report":
        import datetime
        today = ctx["msk"]()[:10]
        rem = rent_reminder(ctx, today)
        if rem:
            for u in users:
                if u.get("tg") and u["role"] == "manager":
                    send(u["tg"], rem)
        txt = report_text(ctx, today)
        monday = datetime.date.fromisoformat(today).weekday() == 0
        for u in users:
            if u.get("tg") and u["role"] == "owner":
                send(u["tg"], txt)
                if monday:  # по понедельникам ещё итоги недели по сотрудникам и по сайту
                    send(u["tg"], week_text(ctx, today))
                    send(u["tg"], metrika_text(today))
    elif payload == "close":
        today = ctx["msk"]()[:10]
        st = ctx["load"]("tg-groups.json", {"groups": {}})
        asked = set()
        for gid, g in st["groups"].items():
            b = g.get("branch", "nekrasovka")
            _, _, day = _report(ctx, today, b)
            if (day.get("evening") or {}).get("revenue") is None:
                send(int(gid), REPORT_Q)
            elif "out" not in day:
                send(int(gid), CASH_Q)
            else:
                continue
            g["await"] = today
            asked.add(b)
        ctx["save"]("tg-groups.json", st)
        if "nekrasovka" not in asked:  # чат не подключён: спрашиваем администратора смены в личке
            _, _, day = _report(ctx, today, "nekrasovka")
            if (day.get("evening") or {}).get("revenue") is None or "out" not in day:
                for u in admin_on_shift(ctx, today, "nekrasovka", users):
                    send(u["tg"], REPORT_Q)
        if ctx["load"]("gifts/log.json", []):
            gt = gifts_text(ctx, today)
            for u in users:
                if u.get("tg") and u["role"] in ("owner", "manager"):
                    send(u["tg"], gt)
        for u in users:
            if u.get("tg") and u["role"] == "manager":
                send(u["tg"], "Добрый вечер! Сколько сегодня нала в кассах Реутова и Весенней и какие были расходы? "
                              "Например: «Реутов 12000, Весенняя 8000, 300 вода». Если расходов не было, напишите только кассы.")
            elif u.get("tg") and u["role"] == "owner":
                send(u["tg"], "Добрый вечер! Были сегодня расходы? Например: «1500 масло, 300 вода». Если ничего, «0».")


def secret_ok(header, secret):
    good = hmac.new(secret, b"tg-webhook", "sha256").hexdigest()[:48]
    return hmac.compare_digest(header or "", good), good
