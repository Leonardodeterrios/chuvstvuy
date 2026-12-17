"""Расчёт цифр и заработка по сырым данным ночного сбора.

Сырые данные (без имён и телефонов клиентов) лежат в бакете:
  raw/<YYYY-MM>/dikidi-<филиал>.json  {"rows": [[дата, мастер, минуты, муж, свой, стоимость, клиент, услуга], ...]}
      минуты: строка вида "50" или "50+30"; муж: 1 если запись фиолетовая или в комментарии «муж»;
      свой: 1 если запись салатовая или это сеанс мастера у мастера; клиент: короткий хеш id клиента DIKIDI.
  raw/<YYYY-MM>/fin.json   {"days": [[дата, выручка, буква администратора, KPI из столбца G], ...]}        Некрасовка, касса
  raw/<YYYY-MM>/subs.json  {"rows": [[дата, буква администратора, к кому (имя мастера), сумма, что], ...]}

Формула (settings.json → pay) хранится только в закрытом бакете.
"""
import calendar
import re
from collections import defaultdict


def period_of(day):
    """Период зарплаты: a с 3 по 16 число (выплата 17-го), b с 17 по 2 число следующего месяца (выплата 3-го)."""
    y, m, d = int(day[:4]), int(day[5:7]), int(day[8:10])
    if d >= 17:
        return f"{y}-{m:02d}-b"
    if d >= 3:
        return f"{y}-{m:02d}-a"
    y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return f"{y}-{m:02d}-b"


def clean_name(n):
    return re.sub(r"\s*\(.*?\)\s*", " ", n or "").strip()


def bucket(mins, title, pay):
    """Минуты записи → список «ставочных» длительностей: 30, 50, 100. Baby Face = 50 + 30."""
    if re.search(r"baby|беби|бейби", title or "", re.I):
        return list(pay.get("babyface", ["50", "30"]))
    parts = [int(x) for x in re.findall(r"\d+", str(mins or "")) if int(x) > 0]
    total = sum(parts)
    if not total:
        return []
    if total <= 40:
        return ["30"]
    if total <= 65:
        return ["50"]
    if total <= 90:
        return ["50", "30"]
    if total <= 120:
        return ["100"]
    return ["100"] * max(1, round(total / 100))


UNMATCHED = []  # продажи абонементов, где не удалось понять мастера (для проверки владельцем)


def compute(month, raw, users, pay, today):
    UNMATCHED.clear()
    """raw: {"dikidi": {филиал: rows}, "fin": days, "subs": rows, "prev_clients": {мастер: set(хешей)}}.
    Возвращает (stats_masters, income_days)."""
    mp, ap = pay.get("master", {}), pay.get("admin", {})
    by_name = {}
    for u in users:
        for n in [u["name"]] + list(u.get("aliases") or []):
            by_name[clean_name(n).lower()] = u
    first = defaultdict(list)
    for u in users:
        if u["role"] in ("master", "admin"):
            first[(clean_name(u["name"]).split()[-1].lower())].append(u)
    out = {}
    income = defaultdict(dict)
    dim = calendar.monthrange(int(month[:4]), int(month[5:7]))[1]
    elapsed = min(dim, int(today[8:10])) if today[:7] == month else dim

    def acc(uid):
        return out.setdefault(uid, {"n": 0, "min": 0, "male": 0, "clients": set(), "days": set(), "earn": 0.0,
                                    "periods": defaultdict(float), "byday": defaultdict(float), "dn": defaultdict(lambda: [0, 0]), "dp": defaultdict(lambda: defaultdict(float)), "dc": defaultdict(lambda: defaultdict(int)), "dcl": defaultdict(set), "dd": defaultdict(lambda: defaultdict(int)), "parts": defaultdict(float), "cnt": defaultdict(int)})

    # --- мастера: записи DIKIDI ---
    for br, rows in (raw.get("dikidi") or {}).items():
        for r in rows:
            day, master, mins, male, staff, cost, client, title = (list(r) + [None] * 8)[:8]
            if not day or day[:7] != month or day > today:
                continue
            male, staff = int(male or 0) == 1, int(staff or 0) == 1
            if not staff and br != "nekrasovka":
                income[day][br] = income[day].get(br, 0) + float(cost or 0)
            u = by_name.get(clean_name(master).lower())
            if not u or staff:
                continue
            a = acc(u["id"])
            b = bucket(mins, title, mp)
            if not b:
                continue
            rates = mp.get("m" if male else "f", {})
            for prev_r in sorted(mp.get("before") or [], key=lambda x: x.get("until", "")):  # старые ставки до даты смены
                if day < prev_r.get("until", ""):
                    rates = prev_r.get("m" if male else "f", rates)
                    break
            money = sum(float(rates.get(x, 0)) for x in b)
            a["n"] += 1
            a["min"] += sum(int(x) for x in re.findall(r"\d+", str(mins or ""))) or sum(int(x) for x in b)
            a["male"] += 1 if male else 0
            if client:
                a["clients"].add(client)
                a["dcl"][day].add(client)
            a["days"].add(day)
            a["earn"] += money
            a["periods"][period_of(day)] += money
            a["byday"][day] += money
            a["dn"][day][0] += 1
            a["dn"][day][1] += sum(int(x) for x in re.findall(r"\d+", str(mins or ""))) or sum(int(x) for x in b)
            a["dp"][day]["Мужчины" if male else "Девушки"] += money  # по дням: из чего сумма
            a["dc"][day]["Мужчины" if male else "Девушки"] += 1
            a["dd"][day][("м" if male else "ж") + "+".join(b)] += 1  # по дням: сколько сеансов какой длины
            a["parts"]["Сеансы с мужчинами" if male else "Сеансы с девушками"] += money
            a["cnt"]["Сеансы с мужчинами" if male else "Сеансы с девушками"] += 1

    # --- Некрасовка: касса и смены администраторов ---
    admins = [u for u in users if u["role"] == "admin" and "nekrasovka" in u.get("branches", [])]
    def admin_by_letter(letter):
        letter = (letter or "").strip().upper()[:1]
        c = [u for u in admins if clean_name(u["name"]).split()[-1][:1].upper() == letter or clean_name(u["name"])[:1].upper() == letter]
        return c[0] if len(c) == 1 else None
    for row in raw.get("fin") or []:
        day, total, letter = (list(row) + [None] * 3)[:3]
        kpi_g = row[3] if len(row) > 3 else None  # KPI дня из таблицы (столбец G), его ставит сам администратор
        if not day or day[:7] != month or day > today:
            continue
        income[day]["nekrasovka"] = income[day].get("nekrasovka", 0) + float(total or 0)
        u = admin_by_letter(letter)
        if not u:
            continue
        a = acc(u["id"])
        shift = float(ap.get("shift", 0))
        kpi = 0.0
        t = float(total or 0)
        if kpi_g is not None:
            kpi = float(kpi_g or 0)
        elif t >= ap.get("kpi_from", 10 ** 12):
            kpi = ap.get("kpi_base", 0) + (t - ap["kpi_from"]) / 10000 * ap.get("kpi_per_10k", 0)
        a["days"].add(day)
        a["n"] += 1
        a["min"] += t  # для администратора: выручка в смены
        a["earn"] += shift + kpi
        a["periods"][period_of(day)] += shift + kpi
        a["byday"][day] += shift + kpi
        a["dn"][day][0] += 1
        a["dn"][day][1] += t
        a["dp"][day]["Выход"] += shift
        a["dc"][day]["Выход"] += 1
        if kpi:
            a["dp"][day]["KPI"] += kpi
        a["parts"]["Смены"] += shift
        a["cnt"]["Смены"] += 1
        a["parts"]["KPI дня"] += kpi

    # --- абонементы и сертификаты: 3% администратору и мастеру Некрасовки ---
    for day, letter, to, amount, what in raw.get("subs") or []:
        if not day or day[:7] != month or day > today:
            continue
        amount = float(amount or 0)
        u = admin_by_letter(letter)
        if u and ap.get("sub_pct"):
            v = amount * ap["sub_pct"] / 100
            a = acc(u["id"])
            a["earn"] += v
            a["periods"][period_of(day)] += v
            a["byday"][day] += v
            a["parts"]["3% с абонементов"] += v
            a["dp"][day]["3% абонементы"] += v
            a["dc"][day]["3% абонементы"] += 1
            a["cnt"]["Абонементов"] += 1
        tp = (to or "").replace(".", " ").split()
        m = [x for x in first.get(tp[0].lower() if tp else "", []) if x["role"] == "master" and "nekrasovka" in x.get("branches", [])]
        if len(m) > 1 and len(tp) > 1:  # «Ирина Т»: две Ирины, берём ту, чья фамилия на Т
            m = [x for x in m if clean_name(x["name"]).split()[0][:len(tp[1])].lower() == tp[1].lower()] or m
        if len(m) != 1 and to and amount:
            UNMATCHED.append([day, str(to)[:40], round(amount)])
        if len(m) == 1 and mp.get("nekr_sub_pct"):
            v = amount * mp["nekr_sub_pct"] / 100
            a = acc(m[0]["id"])
            a["earn"] += v
            a["periods"][period_of(day)] += v
            a["byday"][day] += v
            a["parts"]["3% с абонементов и сертификатов"] += v
            a["dp"][day]["3% абонементы"] += v
            a["dc"][day]["3% абонементы"] += 1
            a["cnt"]["3% с абонементов и сертификатов"] += 1

    # --- постоянные доплаты (settings.json → pay.extras: [{uid, sum, note, day}]), например уборка раз в месяц ---
    for x in pay.get("extras") or []:
        uid, sm = x.get("uid"), float(x.get("sum") or 0)
        day = f"{month}-{int(x.get('day') or 16):02d}"
        if not uid or not sm or day > today or (x.get("from") and day < x["from"]) or (x.get("until") and day > x["until"]):
            continue
        note = str(x.get("note") or "Доплата")[:40]
        a = acc(uid)
        a["earn"] += sm
        a["periods"][period_of(day)] += sm
        a["byday"][day] += sm
        a["parts"][note] += sm
        a["dp"][day][note] += sm

    # --- карточки и прогноз ---
    prev = raw.get("prev_clients") or {}
    role = {u["id"]: u["role"] for u in users}
    res = {}
    for uid, a in out.items():
        days = len(a["days"])
        per_day = a["earn"] / days if days else 0
        proj = a["earn"] / elapsed * dim if elapsed and today[:7] == month and elapsed < dim else a["earn"]
        if role.get(uid) == "admin":
            cards = [["Смен", str(a["cnt"].get("Смены", 0))], ["Выручка в смены", fmt_rub(a["min"])],
                     ["Средняя выручка смены", fmt_rub(a["min"] / days if days else 0)], ["Абонементов продано", str(a["cnt"].get("Абонементов", 0))]]
        else:
            cl = a["clients"]
            back = len([c for c in cl if c in set(prev.get(uid, []))])
            cards = [["Сеансов", str(a["n"])], ["Часов массажа", str(round(a["min"] / 60))], ["Рабочих дней", str(days)],
                     ["Клиентов", str(len(cl))], ["Постоянных", f"{round(100 * back / len(cl)) if cl else 0}%", "были у вас раньше"],
                     ["Мужчин", str(a["male"])]]
        parts = [[f"{k}, {a['cnt'][k]}" if a["cnt"].get(k) else k, round(v)] for k, v in a["parts"].items() if v]
        res[uid] = {"cards": cards, "earn": round(a["earn"]), "periods": {k: round(v) for k, v in a["periods"].items()}, "days": {k: round(v) for k, v in sorted(a["byday"].items())},
                    "dn": {k: [v[0], round(v[1])] for k, v in sorted(a["dn"].items())},
                    "dp": {k: {n: round(x) for n, x in v.items() if round(x)} for k, v in sorted(a["dp"].items())},
                    "dc": {k: dict(v) for k, v in sorted(a["dc"].items())},
                    "dcl": {k: sorted(v) for k, v in sorted(a["dcl"].items())},
                    "dd": {k: dict(v) for k, v in sorted(a["dd"].items())},  # клиенты по дням (хеши), наружу не отдаются  # по дням: сколько сеансов, смен, абонементов  # по дням: из чего сумма  # по дням: сеансы и минуты (у админа смены и выручка)
                    "proj": round(proj / 100) * 100 if proj else None,
                    "proj_hint": f"Ещё 2 рабочих дня дадут около {fmt_rub(round(per_day * 2 / 100) * 100)}" if per_day and today[:7] == month else "",
                    "parts": parts, "clients": sorted(a["clients"])}
    # --- управляющая: процент от выручки филиалов за месяц (ставка по ступени выручки филиала) ---
    mg = pay.get("manager") or {}
    if mg.get("scales"):
        names = {"reutov": "Реутов", "lyubertsy": "Люберцы", "nekrasovka": "Некрасовка"}
        def rate(sc, r):
            return max((p for p in sc if r >= p[0]), key=lambda p: p[0], default=[0, 0])[1]
        def nxt(sc, r):
            up = sorted(p for p in sc if p[0] > r)
            return next((p for p in up if p[1] > rate(sc, r)), None)
        rev = defaultdict(float)
        for d, br in income.items():
            if d[:7] == month and d <= today:
                for b, v in br.items():
                    rev[b] += v
        for u in users:
            if u["role"] != "manager":
                continue
            cards, parts, earn, proj, hints, dp = [], [], 0.0, 0.0, [], defaultdict(dict)
            for b in ("nekrasovka", "reutov", "lyubertsy"):
                sc = mg["scales"].get(b)
                if not sc:
                    continue
                r, pr = rev.get(b, 0), rev.get(b, 0)
                if today[:7] == month and elapsed and elapsed < dim:
                    pr = r / elapsed * dim
                k = rate(sc, r)
                earn += r * k / 100
                proj += pr * rate(sc, pr) / 100
                n = nxt(sc, r)
                hint = f"ставка {k:g}%" + (f", до {n[1]:g}% не хватает {fmt_rub(n[0] - r)}" if n else "")
                cards.append([f"Выручка {names[b]}", fmt_rub(r), hint])
                parts.append([f"{names[b]}: {k:g}% от {fmt_rub(r)}", round(r * k / 100)])
                if n and today[:7] == month:
                    hints.append(f"{names[b]}: до {n[1]:g}% не хватает {fmt_rub(n[0] - r)} выручки")
                for d, br in income.items():
                    if d[:7] == month and d <= today and br.get(b):
                        dp[d][names[b]] = round(br[b] * k / 100)
            adv = float(mg.get("advance", 0))
            cards.append(["Выручка всего", fmt_rub(sum(rev.values()))])
            ad, rd = int(mg.get("advance_day", 17)), int(mg.get("rest_day", 3))
            cards.append(["Начислено за месяц, примерно", fmt_rub(earn), f"аванс {fmt_rub(adv)} {ad}-го, остаток {fmt_rub(max(0, earn - adv))} {rd}-го следующего месяца"])
            res[u["id"]] = {"kind": "manager", "cards": cards, "earn": round(earn), "periods": {f"{month}-m": round(earn)},
                            "days": {d: sum(v.values()) for d, v in sorted(dp.items())}, "dp": dict(sorted(dp.items())),
                            "proj": round(proj / 100) * 100 if proj and today[:7] == month else None,
                            "proj_hint": "; ".join(hints), "parts": parts, "advance": round(adv), "advance_day": ad, "rest_day": rd,
                            "rest": round(max(0, earn - adv)), "clients": []}
    return res, {d: {b: round(v) for b, v in br.items()} for d, br in income.items()}


def fmt_rub(v):
    return f"{round(v):,}".replace(",", " ") + " ₽"
