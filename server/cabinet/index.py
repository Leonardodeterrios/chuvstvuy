"""Кабинет мастера «Чувствуй»: API в Yandex Cloud Functions.

Данные лежат в закрытом бакете Object Storage, который смонтирован в функцию (переменная STORE).
Персональных данных клиентов здесь нет: только итоги по мастерам.

Файлы в бакете:
  users.json        {"users": [{"id","name","role","branches":[...],"ph","ph4","salt","pin"}]}
                    role: master (мастер), admin (администратор), manager (управляющая), owner (владелец)
                    ph: HMAC номера телефона (сам номер не хранится), ph4: последние 4 цифры для владельца
  attempts.json     {"<ph>": {"n", "until"}}            неверные попытки входа

Вход: номер телефона из списка владельца + PIN. При первом входе PIN ещё нет, человек задаёт его сам.
  stats/<YYYY-MM>.json  {"updated": "...", "masters": {"<uid>": {...цифры...}}}
  settings.json     {"pay_text": "...", "rules": "..."}
  expenses/<YYYY-MM>.json  {"<YYYY-MM-DD>": [{"sum", "note", "by", "at"}]}   расходы, вносит управляющая
  income/<YYYY-MM>.json    {"updated", "days": {"<YYYY-MM-DD>": {"<филиал>": сумма}}}  доходы из DIKIDI и таблиц
  payroll/<YYYY-MM>-<a|b>.json  {"by", "at", "amounts": {"<uid>": сумма}}  подтверждённая зарплата за период:
                    a: с 3 по 16 число (выплата 17-го), b: с 17 числа по 2 число следующего месяца (выплата 3-го)
  paydays/<YYYY-MM>.json  {"<YYYY-MM-DD>": {"by", "at", "amounts": {"<uid>": сумма}}}  зарплата, подтверждённая за день
                    (не обязательно: управляющая может подтверждать по дням, тогда сумма за период собирается из них)
  users.json → tg   id чата в Telegram-боте (сотрудник сам поделился номером)

Переменные окружения: SECRET (ключ подписи, из Lockbox), STORE (путь монтирования), ORIGIN (адрес сайта для CORS).
"""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time

import bot
import calc

SECRET = os.environ.get("SECRET", "").encode()
STORE = os.environ.get("STORE", "/function/storage/cab")
ORIGINS = [o for o in re.split(r"[,;\s]+", os.environ.get("ORIGIN", "https://chuvstvuy.com http://chuvstvuy.com https://leonardodeterrios.github.io")) if o]
INGEST_ORIGINS = ["https://dikidi.ru", "https://docs.google.com"]
SESSION_DAYS = 30
MAX_FAILS, LOCK_MIN = 5, 15


# ---------- хранилище ----------
def _path(name):
    return os.path.join(STORE, name)


def load(name, default):
    try:
        with open(_path(name), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def save(name, data):
    p = _path(name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, p)


# ---------- подписи и пароли ----------
def b64(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(payload):
    body = b64(json.dumps(payload, separators=(",", ":")).encode())
    mac = b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
    return body + "." + mac


def verify(token):
    try:
        body, mac = token.split(".")
        good = b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(mac, good):
            return None
        p = json.loads(unb64(body))
        return p if p.get("exp", 0) > time.time() else None
    except Exception:
        return None


def pin_hash(pin, salt):
    return b64(hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 200_000))


def norm_phone(p):
    d = re.sub(r"\D", "", str(p or ""))
    if len(d) == 11 and d[0] in "78":
        d = "7" + d[1:]
    elif len(d) == 10:
        d = "7" + d
    return d if re.fullmatch(r"7\d{10}", d) else ""


def ph_key(phone):
    return hmac.new(SECRET, ("phone:" + phone).encode(), hashlib.sha256).hexdigest()


# ---------- ответы ----------
def cors(event):
    h = (event.get("headers") or {})
    origin = h.get("Origin") or h.get("origin") or ""
    allow = origin if origin in ORIGINS + INGEST_ORIGINS else ORIGINS[0]
    return {
        "Access-Control-Allow-Origin": allow,
        "Access-Control-Allow-Headers": "Content-Type, Authorization, X-Ingest",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Max-Age": "3600",
        "Vary": "Origin",
        "Cache-Control": "no-store",
        "Content-Type": "application/json; charset=utf-8",
        "X-Content-Type-Options": "nosniff",
    }


def out(event, code, data):
    return {"statusCode": code, "headers": cors(event), "body": json.dumps(data, ensure_ascii=False)}


def public(u):
    return {"id": u["id"], "name": u["name"], "role": u["role"], "branches": u.get("branches", []),
            "has_pin": bool(u.get("pin")), "ph4": u.get("ph4", ""), "aliases": u.get("aliases", [])}


# ---------- логика ----------
def users():
    return load("users.json", {"users": []})["users"]


def find(uid):
    return next((u for u in users() if u["id"] == uid), None)


def current_user(event):
    h = event.get("headers") or {}
    auth = h.get("Authorization") or h.get("authorization") or ""
    if not auth.startswith("Bearer "):
        return None
    p = verify(auth[7:])
    if not p or p.get("t") != "s":
        return None
    u = find(p["uid"])
    # смена PIN делает старые сессии недействительными
    if not u or p.get("v") != (u.get("pin") or "")[:8]:
        return None
    return u


def msk():
    return time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 3 * 3600))


def month_keys():
    t = time.gmtime(time.time() + 3 * 3600)  # Москва
    cur = f"{t.tm_year}-{t.tm_mon:02d}"
    py, pm = (t.tm_year, t.tm_mon - 1) if t.tm_mon > 1 else (t.tm_year - 1, 12)
    return cur, f"{py}-{pm:02d}"


def stats_for(uid=None):
    res = {}
    for m in month_keys():
        s = load(f"stats/{m}.json", None)
        if s:
            ms = s.get("masters", {})
            ms = ms if uid is None else ({uid: ms.get(uid)} if uid in ms else {})
            ms = {k: {a: b for a, b in (v or {}).items() if a != "dcl"} for k, v in ms.items()}  # хеши клиентов не отдаём
            res[m] = {"updated": s.get("updated"), "masters": ms}
    return res


ROLES = ("master", "admin", "manager", "owner")
STAFF_VIEW = ("manager", "owner")


def payroll_for(uid=None):
    res = {}
    for m in month_keys():
        for h in ("a", "b"):
            p = load(f"payroll/{m}-{h}.json", None)
            if p:
                am = p.get("amounts", {})
                res[f"{m}-{h}"] = {"at": p.get("at"), "amounts": am if uid is None else ({uid: am[uid]} if uid in am else {})}
    return res


def paydays_for(uid=None):
    res = {}
    for m in month_keys():
        for d, v in load(f"paydays/{m}.json", {}).items():
            am = v.get("amounts", {})
            am = am if uid is None else ({uid: am[uid]} if uid in am else {})
            if am:
                res[d] = {"at": v.get("at"), "by": v.get("by"), "amounts": am}
    return res


def advances_for(uid=None):
    """Авансы сотрудникам: advances/<месяц выдачи>.json → {uid: [{date, sum, note, by, at}]}."""
    res = {}
    for m in month_keys():
        for k, lst in load(f"advances/{m}.json", {}).items():
            if uid is None or k == uid:
                res.setdefault(k, []).extend(lst)
    return res


def add_advance(uid, day, sm, note, by):
    a = load(f"advances/{day[:7]}.json", {})
    a.setdefault(uid, []).append({"date": day, "sum": sm, "note": note[:200], "by": by, "at": msk()})
    save(f"advances/{day[:7]}.json", a)


def history_for(uid, n=12):
    """Заработок по месяцам мастера (с 3-го числа по 2-е следующего) за последний год, кроме двух последних:
    их кабинет считает сам по дням."""
    m, res = month_keys()[1], {}
    nxt = load(f"stats/{m}.json", {})
    for _ in range(n):
        m = prev_month(m)
        cur = load(f"stats/{m}.json", {})
        v = (cur.get("masters") or {}).get(uid)
        w = (nxt.get("masters") or {}).get(uid) or {}
        nxt = cur
        if not v:
            continue
        if v.get("days"):
            earn = sum(x for d, x in v["days"].items() if d[8:] >= "03") + sum(x for d, x in (w.get("days") or {}).items() if d[8:] <= "02")
            cnt = sum(c[0] for d, c in (v.get("dn") or {}).items() if d[8:] >= "03") + sum(c[0] for d, c in (w.get("dn") or {}).items() if d[8:] <= "02")
            res[m] = {"earn": round(earn), "n": cnt, "pm": True}
        elif v.get("earn") is not None:
            res[m] = {"earn": v["earn"], "n": next((c[1] for c in v.get("cards", []) if c[0] in ("Сеансов", "Смен")), "")}
    return res


MON_G = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]


def next_month(m):
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y}-{mo + 1:02d}" if mo < 12 else f"{y + 1}-01"


def pm_range(pm):
    n = next_month(pm)
    return f"с 3 {MON_G[int(pm[5:]) - 1]} по 2 {MON_G[int(n[5:]) - 1]}"


def fmt_r(v):
    return f"{round(v):,}".replace(",", " ") + " ₽"


def pm_cards(u, pm):
    """«Мои цифры» за месяц мастера: с 3-го числа по 2-е следующего, по дням расчёта."""
    uid, n = u["id"], next_month(pm)
    a = (load(f"stats/{pm}.json", {}).get("masters") or {}).get(uid) or {}
    b = (load(f"stats/{n}.json", {}).get("masters") or {}).get(uid) or {}
    def pick(key):
        res = {d: v for d, v in (a.get(key) or {}).items() if d[8:] >= "03"}
        res.update({d: v for d, v in (b.get(key) or {}).items() if d[8:] <= "02"})
        return res
    dn, dc, dcl = pick("dn"), pick("dc"), pick("dcl")
    if not dn:
        return None
    days = [d for d, v in dn.items() if v[0]]
    hint = pm_range(pm)
    if u["role"] == "admin":
        rev = sum(v[1] for v in dn.values())
        return [["Смен", str(len(days)), hint], ["Выручка в смены", fmt_r(rev), hint], ["Средняя выручка смены", fmt_r(rev / len(days) if days else 0)],
                ["Абонементов продано", str(sum(v.get("3% абонементы", 0) for v in dc.values())), hint]]
    cl = set(c for v in dcl.values() for c in v)
    before = set(load(f"clients/{prev_month(pm)}.json", {}).get(uid, [])) | set(c for d, v in (a.get("dcl") or {}).items() if d[8:] < "03" for c in v)
    back = len(cl & before)
    return [["Сеансов", str(sum(v[0] for v in dn.values())), hint], ["Часов массажа", str(round(sum(v[1] for v in dn.values()) / 60))],
            ["Рабочих дней", str(len(days))], ["Клиентов", str(len(cl))],
            ["Постоянных", f"{round(100 * back / len(cl)) if cl else 0}%", "были у вас раньше"],
            ["Мужчин", str(sum(v.get("Мужчины", 0) for v in dc.values()))]]


def pm_for(u):
    """Текущий и прошлый месяц мастера с цифрами."""
    t = msk()[:10]
    pm = t[:7] if t[8:] >= "03" else prev_month(t[:7])
    res = {}
    for m in (pm, prev_month(pm)):
        c = pm_cards(u, m)
        if c:
            res[m] = {"cards": c, "range": pm_range(m)}
    return res


def pay_text_for(u, text):
    """Каждый видит только свой расчёт: раздел «# Мастера» только мастерам, «# Администраторы» только администраторам,
    остальные разделы всем. Строки про Некрасовку только тем, кто работает в Некрасовке."""
    out_, keep = [], True
    nekr = "nekrasovka" in (u.get("branches") or [])
    for line in str(text or "").split("\n"):
        if line.startswith("#"):
            h = line.lower()
            keep = not (("мастер" in h and u["role"] != "master") or ("админ" in h and u["role"] != "admin")
                        or ("управля" in h and u["role"] != "manager"))
        if keep and (nekr or "некрасовк" not in line.lower() or line.startswith("#")):
            out_.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out_)).strip()


def income_full(month):
    """Доходы месяца: файл income (DIKIDI и таблицы) плюс выручка из вечерних отчётов админов за дни, где филиала в файле нет."""
    inc = load(f"income/{month}.json", {})
    days = {d: dict(v) for d, v in (inc.get("days") or {}).items()}
    for day, brs in load(f"reports/{month}.json", {}).items():
        for b, v in brs.items():
            rev = (v.get("evening") or {}).get("revenue")
            if rev and b not in days.get(day, {}):
                days.setdefault(day, {})[b] = float(rev)
    return {**inc, "days": days}


def cash_now():
    """Последний известный нал в кассе по филиалам (вечерние отчёты из чатов и от управляющей)."""
    res = {}
    for m in month_keys()[:2]:
        for day, brs in sorted(load(f"reports/{m}.json", {}).items(), reverse=True):
            for b, v in brs.items():
                box = (v.get("evening") or {}).get("box")
                if box is not None and (b not in res or res[b]["date"] < day):
                    res[b] = {"date": day, "box": box}
    return res


def prev_month(m):
    y, mo = int(m[:4]), int(m[5:7])
    return f"{y}-{mo - 1:02d}" if mo > 1 else f"{y - 1}-12"


def recompute(month):
    raw = {"dikidi": {}, "fin": load(f"raw/{month}/fin.json", {}).get("days", []), "subs": load(f"raw/{month}/subs.json", {}).get("rows", [])}
    for br in ("reutov", "lyubertsy", "nekrasovka"):
        r = load(f"raw/{month}/dikidi-{br}.json", None)
        if r:
            raw["dikidi"][br] = r.get("rows", [])
    raw["prev_clients"] = load(f"clients/{prev_month(month)}.json", {})
    pay = load("settings.json", {}).get("pay", {})
    today = msk()[:10]
    st, inc = calc.compute(month, raw, users(), pay, today)
    save(f"clients/{month}.json", {k: v.pop("clients") for k, v in st.items()})
    save(f"stats/{month}.json", {"updated": msk(), "masters": st, "unmatched": list(calc.UNMATCHED)})
    old = load(f"income/{month}.json", {}).get("days", {})
    old.update(inc)
    save(f"income/{month}.json", {"updated": msk(), "days": old})
    return len(st)


# ---------- новогоднее колесо подарков ----------
# Настройки в бакете settings.json → wheel (владелец может поменять призы и веса), иначе черновик ниже.
# weight: шанс относительно других, max: сколько раз всего можно выиграть (для главных призов).
WHEEL_DEFAULT = {
    "enabled": False,  # включаем, когда владельцы подтвердят призы
    "spin_until": "2026-12-30", "valid_until": "2027-01-31",
    "letters": {"reutov": "Р", "lyubertsy": "Л", "nekrasovka": "Н", "site": "С"},
    # weight в процентах. max: сколько всего можно выиграть. Мелкие шансы настоящие (не ноль): показывать на колесе приз,
    # который выпасть не может, нельзя (недостоверная реклама).
    "reutov": [
        {"id": "d10", "name": "−10% на следующий визит", "weight": 48.2654},
        {"id": "d15", "name": "−15% на следующий визит", "weight": 28},
        {"id": "f30", "name": "Массаж 30 минут", "weight": 15},
        {"id": "f50", "name": "Массаж 50 минут", "weight": 5},
        {"id": "s2", "name": "СПА 2 часа", "weight": 1.5, "max": 5},
        {"id": "s3", "name": "СПА 3 часа", "weight": 1, "max": 3},
        {"id": "f100", "name": "Массаж 100 минут", "weight": 0.5, "max": 2},
        {"id": "s2x", "name": "СПА 2 часа для двоих", "weight": 0.3, "max": 1},
        {"id": "s3x", "name": "СПА 3 часа для двоих", "weight": 0.2, "max": 1},
        {"id": "d20", "name": "−20% на следующий визит", "weight": 0.2},
        {"id": "d30", "name": "−30% на следующий визит", "weight": 0.033},
        {"id": "d50", "name": "−50% на следующий визит", "weight": 0.001, "max": 1},
        {"id": "d100", "name": "Следующий визит бесплатно", "weight": 0.0005, "max": 1},
        {"id": "unl", "name": "Полгода массажа безлимит", "weight": 0.0001, "max": 1, "main": True}],
    "lyubertsy": [
        {"id": "d10", "name": "−10% на следующий визит", "weight": 51.2654},
        {"id": "d15", "name": "−15% на следующий визит", "weight": 28},
        {"id": "f30", "name": "Массаж 30 минут", "weight": 15},
        {"id": "f50", "name": "Массаж 50 минут", "weight": 5},
        {"id": "f100", "name": "Массаж 100 минут", "weight": 0.5, "max": 2},
        {"id": "d20", "name": "−20% на следующий визит", "weight": 0.2},
        {"id": "d30", "name": "−30% на следующий визит", "weight": 0.033},
        {"id": "d50", "name": "−50% на следующий визит", "weight": 0.001, "max": 1},
        {"id": "d100", "name": "Следующий визит бесплатно", "weight": 0.0005, "max": 1},
        {"id": "unl", "name": "Полгода массажа безлимит", "weight": 0.0001, "max": 1, "main": True}],
        # подарочные карты в спорт-клуб: добавить, когда будут известны клуб и количество
    "nekrasovka": [
        {"id": "p10", "name": "−10% на абонемент", "weight": 38.4898, "now": True},
        {"id": "r500", "name": "500 ₽ на любую услугу", "weight": 32, "now": True},
        {"id": "f30", "name": "Массаж 30 минут", "weight": 12},
        {"id": "r1000", "name": "1000 ₽ на любую услугу", "weight": 10, "now": True},
        {"id": "f50", "name": "Массаж 50 минут", "weight": 4},
        {"id": "p15", "name": "−15% на абонемент", "weight": 2, "now": True},
        {"id": "r2000", "name": "2000 ₽ на любую услугу", "weight": 1, "max": 3, "now": True},
        {"id": "f100", "name": "Массаж 100 минут", "weight": 0.5, "max": 2},
        {"id": "p20", "name": "−20% на абонемент", "weight": 0.01, "now": True},
        {"id": "p50", "name": "−50% на абонемент", "weight": 0.0001, "max": 1, "now": True},
        {"id": "p100", "name": "Абонемент в подарок", "weight": 0.00005, "max": 1, "now": True},
        {"id": "unl", "name": "Полгода массажа безлимит", "weight": 0.00005, "max": 1, "main": True}],
        # карты в фитнес-клуб: добавить, когда будет известно количество
    "site": [
        {"id": "d5", "name": "−5% на любую услугу", "weight": 100}],
}
WHEEL_BRANCHES = ("reutov", "lyubertsy", "nekrasovka", "site")


def wheel_cfg():
    w = dict(WHEEL_DEFAULT)
    w.update(load("settings.json", {}).get("wheel") or {})
    return w


def wheel_info(b):
    w = wheel_cfg()
    return {"open": bool(w.get("enabled")) and msk()[:10] <= w["spin_until"], "soon": not w.get("enabled"), "spin_until": w["spin_until"], "valid_until": w["valid_until"],
            "prizes": [p["name"] for p in w.get(b, [])]}


def wheel_spin(b, phone, src_ip=""):
    import random
    w = wheel_cfg()
    prizes = w.get(b) or []
    if not prizes:
        return 400, {"error": "Колесо для этого филиала не настроено"}
    if not w.get("enabled"):
        return 400, {"error": "Колесо запустится совсем скоро"}
    if msk()[:10] > w["spin_until"]:
        return 400, {"error": "Новогоднее колесо уже закончилось"}
    st = load(f"wheel/{b}.json", {"spins": {}, "codes": {}})
    hk = ph_key(phone)
    if hk in st["spins"]:  # с одного номера один раз: показываем тот же подарок
        c = st["spins"][hk]
        x = st["codes"][c]
        pr = next((p for p in prizes if p["id"] == x["p"]), {})
        return 200, {"code": c, "prize": x["name"], "index": next((i for i, p in enumerate(prizes) if p["id"] == x["p"]), 0),
                     "valid_until": w["valid_until"], "again": True, "now": bool(pr.get("now"))}
    won = {}
    for x in st["codes"].values():
        won[x["p"]] = won.get(x["p"], 0) + 1
    pool = [p for p in prizes if not p.get("max") or won.get(p["id"], 0) < p["max"]]
    p = random.choices(pool, weights=[max(0, float(x.get("weight", 1))) for x in pool])[0]
    letter = w["letters"].get(b, "К")
    for _ in range(50):
        code = f"{letter}-{random.randint(1000, 9999)}"
        if code not in st["codes"]:
            break
    st["spins"][hk] = code
    st["codes"][code] = {"p": p["id"], "name": p["name"], "ph": hk, "ph4": phone[-4:], "at": msk(), "used": None}
    save(f"wheel/{b}.json", st)
    return 200, {"code": code, "prize": p["name"], "index": prizes.index(p), "valid_until": w["valid_until"], "now": bool(p.get("now"))}


def wheel_find(code):
    """«Р-4827», «р 4827», «4827» → (филиал, код, запись)."""
    m = re.fullmatch(r"\s*([РЛНСрлнс])?\s*-?\s*(\d{4})\s*", code or "")
    if not m:
        return None
    hits = []
    for b in WHEEL_BRANCHES:
        st = load(f"wheel/{b}.json", {"codes": {}})
        for c, x in st.get("codes", {}).items():
            if c[-4:] == m.group(2) and (not m.group(1) or c[0].upper() == m.group(1).upper()):
                hits.append((b, c, x))
    return hits


def wheel_mark(b, code, by):
    st = load(f"wheel/{b}.json", {"spins": {}, "codes": {}})
    if code in st["codes"] and not st["codes"][code].get("used"):
        st["codes"][code]["used"] = {"at": msk(), "by": by}
        save(f"wheel/{b}.json", st)
        return True
    return False


def wheel_stats():
    out = {}
    for b in WHEEL_BRANCHES:
        st = load(f"wheel/{b}.json", {"codes": {}})
        c = {}
        for x in st.get("codes", {}).values():
            k = c.setdefault(x["name"], [0, 0])
            k[0] += 1
            k[1] += 1 if x.get("used") else 0
        out[b] = c
    return out



# ---------- конкурс «Отпусти год»: голос → текст → шуточный вердикт ----------
# Запись и текст не храним: только имя, последние 4 цифры, баллы по дням и последний вердикт.
VOICE_UNTIL = "2026-12-31 23:59"
VOICE_MAX_SEC = 185
VOICE_MEDS = ("tension", "tired", "sleep", "fedup", "anxiety", "noise", "nopower", "year", "ground", "newme")
VOICE_DAY_CAP = 400  # баллов в день на номер: записей сколько угодно, но рейтинг не накрутить
OAI = os.environ.get("TG_API", "").rstrip("/") + "/oai"
HELP = ("Если сейчас совсем тяжело, вы не одни. Бесплатно и круглосуточно помогают психологи: "
        "в Москве 051 (с мобильного +7 495 051), по России 8 800 333-44-34. Если есть опасность, звоните 112.")
VERDICT_PROMPT = """Ответь только JSON-объектом без пояснений. Ты голос центров массажа «Чувствуй»: тёплый, остроумный, с самоиронией. Человек в конце года наговорил голосовое, вот его текст.
Верни JSON:
- crisis: true только если человек прямо говорит, что не хочет жить, думает о самоубийстве, хочет навредить себе или другим, или ему грозит опасность. Обычная усталость, злость, жалобы на работу, людей и жизнь это false.
- title: шуточный «новогодний статус» до 45 символов про уровень усталости и настроения. Например «Батарейка 7%, режим пледа», «Ёжик в тумане, но с мандаринами». Без слов про психику, диагнозы и болезни.
- text: 2–3 коротких предложения. Смешно и по-доброму откликнись на то, что человек сказал, без насмешки над ним. Без длинных тире, без канцелярита, без советов «обратиться к специалисту».
- tips: ровно 3 коротких уютных совета на ближайшие вечера (до 70 символов каждый), один из них можно про массаж в «Чувствуй».
- med: одна медитация из списка: tension (снять напряжение), tired (усталое тело), sleep (не могу уснуть), fedup (всё надоело), anxiety (тревожно), noise (шум в голове), nopower (нет сил), year (отпустить 2026), ground (вернуть опору), newme (новая версия себя)."""


def _oai(path, data=None, files=None, timeout=40):
    import urllib.request, urllib.error
    orkey = os.environ.get("OPENROUTER_KEY", "")
    if orkey:  # OpenRouter: тот же формат запросов, модели с префиксом openai/, доступен из России напрямую
        key, base = orkey, os.environ.get("TG_API", "").rstrip("/") + "/or/api"  # через воркер: напрямую из Облака 403
        data = dict(data or {})
        if data.get("model") and "/" not in data["model"]:
            data["model"] = "openai/" + data["model"]
    else:
        key, base = os.environ.get("OPENAI_KEY", ""), OAI
    if not key or not base.startswith("http"):
        raise RuntimeError("no_ai")
    headers = {"Authorization": "Bearer " + key, "User-Agent": "chuvstvuy-cabinet/1.0", "X-Title": "Chuvstvuy"}
    if files and orkey:  # OpenRouter принимает аудио в JSON: input_audio {data: base64, format}
        fn, blob, ct = next(iter(files.values()))
        data["input_audio"] = {"data": base64.b64encode(blob).decode(), "format": fn.rsplit(".", 1)[-1]}
        files = None
    if files:
        bnd = "cv" + secrets.token_hex(8)
        body = b""
        for k, v in (data or {}).items():
            body += f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, (fn, blob, ct) in files.items():
            body += f'--{bnd}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\nContent-Type: {ct}\r\n\r\n'.encode() + blob + b"\r\n"
        body += f"--{bnd}--\r\n".encode()
        headers["Content-Type"] = "multipart/form-data; boundary=" + bnd
    else:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as ex:
        raise RuntimeError(f"http {ex.code}: {ex.read().decode('utf-8', 'replace')[:300]}")


def _short_name(n):
    w = re.sub(r"[^А-Яа-яЁёA-Za-z\- ]", "", str(n or "")).split()
    if not w:
        return ""
    return (w[0][:20].capitalize() + (" " + w[1][0].upper() + "." if len(w) > 1 else ""))


def voice_top(n=10, ph4=False):
    st = load("voice/state.json", {"u": {}})
    rows = sorted(st["u"].values(), key=lambda x: -x.get("total", 0))
    # последние 4 цифры номера только для бота владельцев, в открытую таблицу не отдаём
    return {"top": [dict({"n": x["name"], "p": x.get("total", 0)}, **({"ph4": x.get("ph4", "")} if ph4 else {})) for x in rows[:n]], "count": len(rows),
            "until": VOICE_UNTIL, "open": msk() <= VOICE_UNTIL}



# Яндекс SpeechKit и YandexGPT: OpenAI и OpenRouter не пускают запросы из России (проверено 12.12.2026).
# Браузер присылает голос 8 кГц в µ-law (1 байт на отсчёт, 3 минуты = 1,4 МБ), сервер делает из него PCM
# и распознаёт кусками по 29 секунд (синхронный API v1: до 30 с и 1 МБ). Доступ: сервисный аккаунт функции,
# роли ai.speechkit-stt.user и ai.languageModels.user на каталог.
YC_FOLDER = os.environ.get("FOLDER_ID", "b1g4ee9h4vh8thnpp6gm")
_IAM = {"t": "", "exp": 0}


def _iam():
    import urllib.request
    if _IAM["t"] and time.time() < _IAM["exp"] - 60:
        return _IAM["t"]
    req = urllib.request.Request("http://169.254.169.254/computeMetadata/v1/instance/service-accounts/default/token",
                                 headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(req, timeout=5) as r:
        j = json.loads(r.read().decode())
    _IAM["t"], _IAM["exp"] = j["access_token"], time.time() + int(j.get("expires_in", 3600))
    return _IAM["t"]


def _ulaw_to_pcm(b):
    import array
    tbl = []
    for x in range(256):
        u = ~x & 0xFF
        v = (((u & 0x0F) << 3) + 0x84) << ((u >> 4) & 7)
        v -= 0x84
        tbl.append(-v if u & 0x80 else v)
    a = array.array("h", (tbl[c] for c in b))
    if a.itemsize != 2:
        raise RuntimeError("int16")
    return a.tobytes()  # little-endian на x86


def _yc_post(url, body, ctype, timeout=30):
    import urllib.request, urllib.error
    req = urllib.request.Request(url, data=body, method="POST", headers={"Authorization": "Bearer " + _iam(), "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as ex:
        raise RuntimeError(f"http {ex.code}: {ex.read().decode('utf-8', 'replace')[:300]}")


def yc_stt(ulaw):
    from concurrent.futures import ThreadPoolExecutor
    pcm = _ulaw_to_pcm(ulaw)
    step = 8000 * 2 * 29
    parts = [pcm[i:i + step] for i in range(0, len(pcm), step)]
    url = f"https://stt.api.cloud.yandex.net/speech/v1/stt:recognize?folderId={YC_FOLDER}&lang=ru-RU&format=lpcm&sampleRateHertz=8000"
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(lambda p: _yc_post(url, p, "application/octet-stream").get("result", ""), parts))
    return " ".join(x for x in res if x).strip()


def yc_gpt(system, user):
    r = _yc_post("https://llm.api.cloud.yandex.net/foundationModels/v1/completion", json.dumps({
        "modelUri": f"gpt://{YC_FOLDER}/yandexgpt/latest",
        "completionOptions": {"stream": False, "temperature": 0.8, "maxTokens": "600"},
        "jsonObject": True,
        "messages": [{"role": "system", "text": system}, {"role": "user", "text": user}]}).encode(), "application/json", timeout=40)
    t = r["result"]["alternatives"][0]["message"]["text"].strip().strip("`")
    if t.startswith("json"):
        t = t[4:]
    return json.loads(t[t.find("{"):t.rfind("}") + 1])


CRISIS_RX = re.compile(r"не\s+хочу\s+жить|покончить\s+с\s+собой|суицид|самоубий|убить\s+себя|вскрыть\s+вены|наложить\s+на\s+себя\s+руки|не\s+хочу\s+больше\s+жить", re.I)


def voice_submit(body):
    name = _short_name(body.get("name"))
    phone = norm_phone(body.get("phone"))
    if str(body.get("phone") or "").strip() and not phone:
        return 400, {"error": "Введите номер телефона полностью или оставьте поле пустым"}
    if phone and not name:
        return 400, {"error": "Для рейтинга напишите имя"}
    if not body.get("consent"):
        return 400, {"error": "Отметьте согласие на обработку данных"}
    if msk() > VOICE_UNTIL:  # рейтинг закрыт, но выговориться можно: номер не берём, ничего не сохраняем
        phone, name = "", ""
    try:
        audio = base64.b64decode(str(body.get("audio") or ""))
    except Exception:
        audio = b""
    dur = float(body.get("dur") or 0)
    if len(audio) < 4000 or dur < 3:
        return 400, {"error": "Запись слишком короткая. Расскажите хотя бы пару фраз"}
    if len(audio) > 1_600_000 or dur > VOICE_MAX_SEC:
        return 400, {"error": "Запись слишком длинная, до 3 минут"}
    day = msk()[:10]
    try:
        text = yc_stt(audio)
    except Exception as ex:
        print("voice stt", repr(ex)[:400])
        return 503, {"error": "Не получилось распознать запись. Попробуйте ещё раз через минуту"}
    words = len(re.findall(r"[А-Яа-яЁёA-Za-z]{2,}", text))
    if words < 5:
        return 400, {"error": "Мы не расслышали слов. Попробуйте ещё раз ближе к микрофону"}
    v = {"title": "Новогодний статус: заслужили отдых", "text": "Вы честно дожили до конца года, это уже подвиг.", "tips": [], "med": "year", "crisis": False}
    try:
        v = dict(v, **{k: x for k, x in yc_gpt(VERDICT_PROMPT, text[:6000]).items() if k in ("crisis", "title", "text", "tips", "med")})
        if not isinstance(v.get("tips"), list):
            v["tips"] = []
    except Exception as ex:
        print("voice llm", repr(ex)[:300])
    v["crisis"] = v.get("crisis") is True or str(v.get("crisis")).lower() == "true" or bool(CRISIS_RX.search(text))
    if v.get("crisis"):  # без шуток: тёплые слова и где получить помощь
        v = {"title": "Спасибо, что рассказали", "text": "Похоже, этот год дался вам очень тяжело. Берегите себя, вы важны. " + HELP,
             "tips": [], "med": "anxiety", "crisis": True}
    dash = lambda t: re.sub(r"\s*[—–]\s*", ", ", str(t)).replace(" ,", ",")
    v["title"], v["text"] = dash(v["title"])[:60], dash(v["text"])[:600]
    v["tips"] = [dash(t)[:90] for t in (v.get("tips") or [])][:3]
    if v.get("med") not in VOICE_MEDS:
        v["med"] = "year"
    last = {k: v[k] for k in ("title", "text", "tips", "med", "crisis")}
    if not phone:  # просто выговориться: без рейтинга, ничего не сохраняем
        return 200, dict(last, words=words, ranked=False)
    hk = ph_key(phone)
    st = load("voice/state.json", {"u": {}})  # перечитываем перед записью: распознавание шло долго
    me = st["u"].get(hk) or {"name": name, "ph4": phone[-4:], "days": {}, "total": 0}
    had = me["days"].get(day, 0)
    points = max(0, min(words, VOICE_DAY_CAP - had))
    me["name"] = name
    me["days"][day] = had + points
    me["total"] = sum(me["days"].values())
    me["last"] = last
    st["u"][hk] = me
    save("voice/state.json", st)
    place = 1 + sum(1 for x in st["u"].values() if x.get("total", 0) > me["total"])
    return 200, dict(last, points=points, total=me["total"], place=place, words=words, ranked=True, capped=me["days"][day] >= VOICE_DAY_CAP)


def route(event):
    method = event.get("httpMethod", "GET")
    path = "/" + (event.get("path") or event.get("url") or "/").split("?")[0].strip("/")
    if method == "OPTIONS":
        return out(event, 204, {})
    try:
        body = json.loads(base64.b64decode(event["body"]).decode() if event.get("isBase64Encoded") else (event.get("body") or "{}"))
    except Exception:
        body = {}

    if path == "/tg" and method == "POST":
        ok, _ = bot.secret_ok({k.lower(): v for k, v in (event.get("headers") or {}).items()}.get("x-telegram-bot-api-secret-token"), SECRET)
        if ok:
            bot.handle_update(body, BOT_CTX)
        return {"statusCode": 200, "body": "ok"}

    if path == "/wheel/info" and method == "GET":
        b = (event.get("queryStringParameters") or {}).get("b", "")
        if b not in WHEEL_BRANCHES:
            return out(event, 404, {"error": "Нет такого колеса"})
        return out(event, 200, wheel_info(b))
    if path == "/wheel/spin" and method == "POST":
        b = str(body.get("b", ""))
        phone = norm_phone(body.get("phone"))
        if b not in WHEEL_BRANCHES:
            return out(event, 404, {"error": "Нет такого колеса"})
        if not phone:
            return out(event, 400, {"error": "Введите номер телефона полностью"})
        if not body.get("consent"):
            return out(event, 400, {"error": "Отметьте согласие на обработку номера"})
        code, res = wheel_spin(b, phone)
        return out(event, code, res)

    if path == "/voice/top" and method == "GET":
        return out(event, 200, voice_top())
    if path == "/voice" and method == "POST":
        code, res = voice_submit(body)
        return out(event, code, res)

    if path in ("/login", "/setpin") and method == "POST":
        phone, pin = norm_phone(body.get("phone")), str(body.get("pin", ""))
        if not phone:
            return out(event, 400, {"error": "Введите номер телефона полностью"})
        key = ph_key(phone)
        att = load("attempts.json", {})
        a = att.get(key, {"n": 0, "until": 0})
        if a["until"] > time.time():
            return out(event, 429, {"error": f"Слишком много попыток. Попробуйте через {int((a['until'] - time.time()) // 60) + 1} мин."})
        data = load("users.json", {"users": []})
        u = next((x for x in data["users"] if x.get("ph") == key), None)
        def fail(msg, code=401):
            a["n"] += 1
            att[key] = {"n": 0, "until": time.time() + LOCK_MIN * 60} if a["n"] >= MAX_FAILS else a
            save("attempts.json", att)
            return out(event, code, {"error": msg})
        if not u:
            return fail("Этого номера нет в списке. Обратитесь к администратору.", 404)
        if path == "/login":
            if not u.get("pin"):
                return out(event, 409, {"need_pin": True, "name": u["name"]})
            if not hmac.compare_digest(pin_hash(pin, u["salt"]), u["pin"]):
                return fail("Неверный PIN")
        else:  # /setpin: только если PIN ещё не задан (первый вход или сброс владельцем)
            if u.get("pin"):
                return out(event, 409, {"error": "PIN уже задан. Если забыли, попросите администратора сбросить."})
            if not re.fullmatch(r"\d{4,8}", pin) or len(set(pin)) == 1:
                return out(event, 400, {"error": "PIN: от 4 до 8 цифр, не одинаковые"})
            u["salt"] = secrets.token_hex(8)
            u["pin"] = pin_hash(pin, u["salt"])
            save("users.json", data)
        att.pop(key, None)
        save("attempts.json", att)
        tok = sign({"t": "s", "uid": u["id"], "v": u["pin"][:8], "exp": time.time() + SESSION_DAYS * 86400})
        return out(event, 200, {"token": tok, "user": public(u)})

    if path.startswith("/ingest/") and method == "POST":
        # ночной сбор: страницы DIKIDI и Google Таблиц отправляют сырые данные без персональных данных клиентов
        h = event.get("headers") or {}
        p = verify(h.get("X-Ingest") or h.get("x-ingest") or "")
        who = current_user(event)
        if not (p and p.get("t") == "i") and not (who and who["role"] == "owner"):
            return out(event, 401, {"error": "Нужен вход владельца"})
        month = str(body.get("month", ""))
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
            return out(event, 400, {"error": "month: YYYY-MM"})
        kind = path[8:]
        if kind == "dikidi":
            br = str(body.get("branch", ""))
            if br not in ("reutov", "lyubertsy", "nekrasovka"):
                return out(event, 400, {"error": "branch"})
            save(f"raw/{month}/dikidi-{br}.json", {"at": msk(), "rows": body.get("rows", [])[:20000]})
        elif kind in ("fin", "subs"):
            save(f"raw/{month}/{kind}.json", {"at": msk(), ("days" if kind == "fin" else "rows"): body.get("rows", [])[:5000]})
        else:
            return out(event, 404, {"error": "Нет такого вида данных"})
        n = recompute(month)
        return out(event, 200, {"ok": True, "people": n})

    me = current_user(event)
    if not me:
        return out(event, 401, {"error": "Нужно войти"})

    if path == "/me" and method == "GET":
        st = load("settings.json", {})
        if me["role"] in STAFF_VIEW:
            return out(event, 200, {"user": public(me), "stats": stats_for(), "people": [public(u) for u in users()],
                                    "settings": st, "payroll": payroll_for(), "paydays": paydays_for(), "advances": advances_for()})
        return out(event, 200, {"user": public(me), "stats": stats_for(me["id"]), "rules": st.get("rules", ""),
                                "pay": pay_text_for(me, st.get("pay_text", "")), "payroll": payroll_for(me["id"]), "paydays": paydays_for(me["id"]), "history": history_for(me["id"]), "advances": advances_for(me["id"]), "pm": pm_for(me)})

    if me["role"] in STAFF_VIEW:
        if path == "/view" and method == "GET":
            # кабинет сотрудника глазами владельца или управляющей; кабинет владельца не открывает никто
            uid = (event.get("queryStringParameters") or {}).get("id", "")
            u = find(uid)
            if not u or u["role"] == "owner" or (u["role"] == "manager" and me["role"] != "owner") or u["id"] == me["id"]:
                return out(event, 403, {"error": "Этот кабинет открыть нельзя"})
            st = load("settings.json", {})
            return out(event, 200, {"user": public(u), "stats": stats_for(u["id"]), "rules": st.get("rules", ""),
                                    "pay": pay_text_for(u, st.get("pay_text", "")), "payroll": payroll_for(u["id"]), "paydays": paydays_for(u["id"]), "history": history_for(u["id"]), "advances": advances_for(u["id"]), "pm": pm_for(u), "view": True})
        if path == "/advances" and method == "POST":
            # выдать аванс {uid, date, sum, note} или убрать {uid, at, delete: true}
            uid = str(body.get("uid", ""))
            u = find(uid)
            if not u or u["role"] not in ("master", "admin"):
                return out(event, 400, {"error": "Аванс можно записать только мастеру или администратору"})
            if body.get("delete"):
                at = str(body.get("at", ""))
                for m in month_keys():
                    a = load(f"advances/{m}.json", {})
                    if uid in a and any(x.get("at") == at for x in a[uid]):
                        a[uid] = [x for x in a[uid] if x.get("at") != at]
                        save(f"advances/{m}.json", a)
                return out(event, 200, {"ok": True})
            day = str(body.get("date", "")) or msk()[:10]
            if not re.fullmatch(r"20\d\d-\d\d-\d\d", day):
                return out(event, 400, {"error": "Дата: ГГГГ-ММ-ДД"})
            try:
                sm = round(float(str(body.get("sum", "")).replace(" ", "").replace(",", ".")))
            except ValueError:
                return out(event, 400, {"error": "Сумма должна быть числом"})
            if sm <= 0:
                return out(event, 400, {"error": "Укажите сумму аванса"})
            add_advance(uid, day, sm, str(body.get("note", "")), me["name"])
            return out(event, 200, {"ok": True})
        if path == "/expenses" and method == "POST":
            day = str(body.get("date", ""))
            if not re.fullmatch(r"20\d\d-\d\d-\d\d", day):
                return out(event, 400, {"error": "Дата: ГГГГ-ММ-ДД"})
            items = []
            for it in body.get("items", []):
                try:
                    sm = round(float(str(it.get("sum", "")).replace(" ", "").replace(",", ".")), 2)
                except ValueError:
                    return out(event, 400, {"error": "Сумма должна быть числом"})
                if sm:
                    items.append({"sum": sm, "note": str(it.get("note", ""))[:200], "by": me["name"], "at": msk()})
            ex = load(f"expenses/{day[:7]}.json", {})
            ex[day] = items  # полная замена дня: так можно исправить ошибку
            save(f"expenses/{day[:7]}.json", ex)
            return out(event, 200, {"ok": True, "day": items})
        if path == "/expenses" and method == "GET":
            q = (event.get("queryStringParameters") or {}).get("month") or month_keys()[0]
            return out(event, 200, {"month": q, "expenses": load(f"expenses/{q}.json", {}), "income": income_full(q), "cash": cash_now()})
        if path == "/payroll/confirm" and method == "POST":
            period = str(body.get("period", ""))
            if not re.fullmatch(r"20\d\d-\d\d-[ab]", period):
                return out(event, 400, {"error": "Период: ГГГГ-ММ-a или ГГГГ-ММ-b"})
            ids = {u["id"] for u in users()}
            am = {}
            for k, v in (body.get("amounts") or {}).items():
                if k in ids:
                    try:
                        am[k] = round(float(v))
                    except (TypeError, ValueError):
                        return out(event, 400, {"error": "Суммы должны быть числами"})
            save(f"payroll/{period}.json", {"by": me["name"], "at": msk(), "amounts": am})
            return out(event, 200, {"ok": True})
        if path == "/payroll/day" and method == "POST":
            # подтверждение за один день (по желанию); пустые amounts снимают подтверждение
            day = str(body.get("date", ""))
            if not re.fullmatch(r"20\d\d-\d\d-\d\d", day):
                return out(event, 400, {"error": "Дата: ГГГГ-ММ-ДД"})
            ids = {u["id"] for u in users()}
            pd = load(f"paydays/{day[:7]}.json", {})
            if body.get("uid"):  # один сотрудник: {date, uid, sum}; пустая сумма снимает его подтверждение за день
                uid = str(body["uid"])
                if uid not in ids:
                    return out(event, 400, {"error": "Нет такого сотрудника"})
                am = dict((pd.get(day) or {}).get("amounts") or {})
                calc_v = round(((load(f"stats/{day[:7]}.json", {}).get("masters") or {}).get(uid, {}).get("days") or {}).get(day, 0))
                old_v = am.get(uid, calc_v)
                if str(body.get("sum", "")).strip() == "":
                    am.pop(uid, None)
                    new_v = calc_v
                else:
                    try:
                        am[uid] = new_v = round(float(str(body["sum"]).replace(" ", "")))
                    except ValueError:
                        return out(event, 400, {"error": "Сумма должна быть числом"})
                # если зарплата за период уже подтверждена, правка дня сразу меняет и её на ту же разницу,
                # иначе «к выплате» расходится с суммой по дням
                per = calc.period_of(day)
                pr = load(f"payroll/{per}.json", None)
                if pr and uid in (pr.get("amounts") or {}) and new_v != old_v:
                    pr["amounts"][uid] = round(pr["amounts"][uid] + new_v - old_v)
                    pr["at"], pr["by"] = msk(), me["name"]
                    save(f"payroll/{per}.json", pr)
            else:
                am = {}
                for k, v in (body.get("amounts") or {}).items():
                    if k in ids:
                        try:
                            am[k] = round(float(v))
                        except (TypeError, ValueError):
                            return out(event, 400, {"error": "Суммы должны быть числами"})
            if am:
                pd[day] = {"by": me["name"], "at": msk(), "amounts": am}
            else:
                pd.pop(day, None)
            save(f"paydays/{day[:7]}.json", pd)
            return out(event, 200, {"ok": True})

    if me["role"] != "owner":
        return out(event, 403, {"error": "Только для владельца"})

    if path == "/admin/people" and method == "POST":
        # body: {"people":[{"id"?, "name", "role", "branches", "phone"?}]} полная замена списка, PIN сохраняются.
        # phone передаётся только при добавлении или смене номера; хранится лишь HMAC и последние 4 цифры.
        data = load("users.json", {"users": []})
        old = {u["id"]: u for u in data["users"]}
        new = []
        for p in body.get("people", []):
            uid = p.get("id") or ("m" + secrets.token_hex(3))
            u = old.get(uid, {"id": uid})
            u.update({"name": str(p["name"])[:60], "role": p.get("role") if p.get("role") in ROLES else "master",
                      "branches": [b for b in p.get("branches", []) if b in ("reutov", "lyubertsy", "nekrasovka")]})
            if "aliases" in p:  # другие имена этого человека в DIKIDI (в разных филиалах пишут по-разному)
                u["aliases"] = [str(a)[:60] for a in p.get("aliases") or []][:6]
            if p.get("phone"):
                ph = norm_phone(p["phone"])
                if not ph:
                    return out(event, 400, {"error": f"Неверный номер у {u['name']}"})
                if ph_key(ph) != u.get("ph"):
                    u.update({"ph": ph_key(ph), "ph4": ph[-4:], "pin": None, "salt": None})
            if not u.get("ph"):
                return out(event, 400, {"error": f"Нет номера телефона у {u['name']}"})
            new.append(u)
        keys = [u["ph"] for u in new]
        if len(keys) != len(set(keys)):
            return out(event, 400, {"error": "Один номер указан у двух человек"})
        if not any(u["role"] == "owner" for u in new):
            return out(event, 400, {"error": "Должен остаться хотя бы один владелец"})
        save("users.json", {"users": new})
        return out(event, 200, {"people": [public(u) for u in new]})

    if path == "/admin/reset" and method == "POST":
        data = load("users.json", {"users": []})
        u = next((x for x in data["users"] if x["id"] == str(body.get("id", ""))), None)
        if not u:
            return out(event, 404, {"error": "Нет такого человека"})
        u["pin"], u["salt"] = None, None
        save("users.json", data)
        return out(event, 200, {"ok": True})

    if path == "/admin/stats" and method == "POST":
        month = str(body.get("month", ""))
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
            return out(event, 400, {"error": "month: YYYY-MM"})
        ids = {u["id"] for u in users()}
        masters = {k: v for k, v in (body.get("masters") or {}).items() if k in ids and isinstance(v, dict)}
        save(f"stats/{month}.json", {"updated": body.get("updated") or msk(), "masters": masters})
        return out(event, 200, {"ok": True, "count": len(masters)})

    if path == "/admin/ingest-key" and method == "POST":
        return out(event, 200, {"key": sign({"t": "i", "exp": time.time() + 400 * 86400})})

    if path == "/admin/tg-setup" and method == "POST":
        # привязка бота к адресу шлюза; токен знает только функция
        host = (event.get("headers") or {}).get("Host") or (event.get("headers") or {}).get("host") or ""
        me_ = bot.api("getMe")
        # Telegram не достаёт до шлюза Яндекса: вебхук идёт через прокси (tools/tg-proxy.js, путь /hook)
        hook = bot.API + "/hook" if "api.telegram.org" not in bot.API else f"https://{host}/tg"
        r = tg_setup(hook) if host and me_.get("ok") else me_
        linked = [u["name"] for u in users() if u.get("tg")]
        return out(event, 200, {"ok": bool(r.get("ok")), "error": r.get("description", ""), "bot_name": (me_.get("result") or {}).get("username"), "tlen": len(bot.TOKEN), "bot": bool(bot.TOKEN), "linked": linked})

    if path == "/admin/unmatched" and method == "GET":
        m = (event.get("queryStringParameters") or {}).get("month", "")
        return out(event, 200, {"unmatched": load(f"stats/{m}.json", {}).get("unmatched", [])})

    if path == "/admin/tg-status" and method == "GET":
        w = (bot.api("getWebhookInfo").get("result") or {})
        w.pop("url", None)
        return out(event, 200, {"webhook": w, "linked": [u["name"] for u in users() if u.get("tg")],
                                "groups": load("tg-groups.json", {"groups": {}})["groups"]})

    if path == "/admin/recompute" and method == "POST":
        return out(event, 200, {"people": recompute(str(body.get("month") or month_keys()[0]))})

    if path == "/admin/income" and method == "POST":
        month = str(body.get("month", ""))
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month):
            return out(event, 400, {"error": "month: YYYY-MM"})
        days = {d: {b: float(v) for b, v in br.items()} for d, br in (body.get("days") or {}).items()
                if re.fullmatch(r"20\d\d-\d\d-\d\d", d) and isinstance(br, dict)}
        save(f"income/{month}.json", {"updated": body.get("updated") or msk(), "days": days})
        return out(event, 200, {"ok": True})

    if path == "/admin/box" and method == "POST":  # нал в кассе на вечер дня: {date, branch, box}
        day, b = str(body.get("date", "")), str(body.get("branch", ""))
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", day) or b not in ("reutov", "lyubertsy", "nekrasovka"):
            return out(event, 400, {"error": "date: ГГГГ-ММ-ДД, branch: reutov/lyubertsy/nekrasovka"})
        rep = load(f"reports/{day[:7]}.json", {})
        e = rep.setdefault(day, {}).setdefault(b, {}).setdefault("evening", {"branch": b, "date": day, "kind": "evening"})
        e.update({"box": round(float(body.get("box", 0))), "by": me["name"], "at": msk()})
        save(f"reports/{day[:7]}.json", rep)
        return out(event, 200, {"ok": True, "evening": e})

    if path == "/admin/cashout" and method == "POST":  # траты из кассы за день вручную: {date, branch, text, by}
        day, b = str(body.get("date", "")), str(body.get("branch", ""))
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", day) or b not in ("reutov", "lyubertsy", "nekrasovka"):
            return out(event, 400, {"error": "date: ГГГГ-ММ-ДД, branch: reutov/lyubertsy/nekrasovka"})
        ans = bot.cash_reply({"name": str(body.get("by") or me["name"])[:60], "branches": [b]}, str(body.get("text", "")), BOT_CTX, day)
        return out(event, 200, {"ok": bool(ans), "answer": ans})

    if path == "/admin/settings" and method == "POST":
        st = load("settings.json", {})
        for k in ("pay", "pay_text", "rules", "fixed", "wheel"):
            if k in body:
                st[k] = body[k]
        save("settings.json", st)
        return out(event, 200, {"ok": True})

    return out(event, 404, {"error": "Нет такого адреса"})


def handler(event, context):
    if not SECRET:
        return {"statusCode": 500, "body": "SECRET not set"}
    if event.get("messages"):  # таймер: payload "ask" (вечерний вопрос о расходах) или "report" (утренний отчёт)
        for m in event["messages"]:
            bot.timer(((m.get("details") or {}).get("payload") or "").strip(), BOT_CTX)
        return {"statusCode": 200, "body": "ok"}
    try:
        return route(event)
    except Exception as ex:  # без подробностей наружу
        print("error", repr(ex))
        return out(event, 500, {"error": "Ошибка сервера"})


BOT_CTX = {"income": income_full, "load": load, "save": save, "ph_key": ph_key, "norm_phone": norm_phone, "msk": msk, "advance": add_advance,
           "wheel_find": wheel_find, "wheel_mark": wheel_mark, "wheel_stats": wheel_stats, "voice_top": voice_top,
           "wheel_valid": lambda: (lambda d: d[8:10] + "." + d[5:7] + "." + d[:4])(wheel_cfg()["valid_until"])}


def tg_setup(url):
    """Из Cloud Shell: привязать бота к адресу <шлюз>/tg с секретом, который знает только функция."""
    _, good = bot.secret_ok("", SECRET)
    return bot.api("setWebhook", url=url, secret_token=good, allowed_updates=["message", "edited_message"])


def bootstrap(name, phone, uid="owner", role="owner"):
    """Запуск из Cloud Shell: создаёт сотрудника (по умолчанию владельца) с номером телефона. PIN он задаёт сам."""
    ph = norm_phone(phone)
    assert ph, "номер телефона"
    data = load("users.json", {"users": []})
    u = next((x for x in data["users"] if x["id"] == uid), None)
    if not u:
        u = {"id": uid, "role": role, "branches": ["reutov", "lyubertsy", "nekrasovka"]}
        data["users"].append(u)
    u.update({"name": name, "ph": ph_key(ph), "ph4": ph[-4:]})
    save("users.json", data)
    return ph[-4:]
