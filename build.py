#!/usr/bin/env python3
"""Собирает сайт «Чувствуй» из data.json.

Запуск:  python3 build.py
Результат: index.html, reutov/index.html, lyubertsy/index.html, nekrasovka/index.html, sitemap.xml, robots.txt
"""
import json, os
from html import escape as e

ROOT = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
S, B, SV = D["site"], D["branches"], D["services"]
VER = "115"  # меняйте, чтобы браузеры подхватили новые стили и скрипт


def rub(n):
    return "уточняйте" if n is None else f"{n:,}".replace(",", " ") + " ₽"


def book_link(b):
    """Куда ведёт «Записаться»: онлайн-запись филиала, иначе WhatsApp администратора."""
    return b["book"] or S["whatsapp"]


def maps_link(b):
    """Карточка филиала в Яндекс Картах, если задана, иначе поиск по адресу."""
    if b.get("maps"):
        return b["maps"]
    from urllib.parse import quote
    return "https://yandex.ru/maps/?text=" + quote(b["address_full"])


def metrika():
    """Номер счётчика для app.js. Метрика грузится сразу, баннер о cookie в app.js сообщает о ней и даёт отказаться."""
    mid = S["metrika_id"]
    return f"<script>window.METRIKA_ID={int(mid)};</script>" if mid else ""


def head(title, desc, path, pre, extra="", home=False, image=None, noindex=False):
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{S['domain']}{path}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{S['domain']}{path}">
<meta property="og:site_name" content="Центр массажа «Чувствуй»">
<meta property="og:locale" content="ru_RU">
<meta property="og:image" content="{S['domain']}/img/{image or 'reutov-2'}-1600.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="robots" content="{'noindex, nofollow' if noindex else 'index, follow, max-image-preview:large'}">
<meta name="format-detection" content="telephone=no">
<link rel="icon" href="{pre}favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="192x192" href="{pre}img/icon-192.png">
<link rel="apple-touch-icon" href="{pre}apple-touch-icon.png">
<meta name="theme-color" content="#0d1210">
<link rel="preload" href="{pre}assets/fonts/montserrat.woff" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
<script type="application/json" id="msgr">{json.dumps({"wa": S["whatsapp"], "tg": S.get("telegram", ""), "max": S.get("max", "")})}</script>
<script>(function(d){{d.className+=" js";var k=0;try{{var n=performance.getEntriesByType("navigation")[0];k=sessionStorage.getItem("cv_nav")&&!(n&&n.type==="reload")||(n&&n.type==="back_forward");sessionStorage.removeItem("cv_nav")}}catch(_){{}}if(!k)d.className+=" loading"}})(document.documentElement)</script>
{extra}{metrika()}{promo_flag()}
</head>
"""


def loader(pre=""):
    """Экран загрузки: переливающийся фон, слоган, полоска. Показывается один раз за визит."""
    return f"""<div class="loader" aria-hidden="true">
  <div class="flow"><i></i><i></i><i></i><i></i></div>
  <div class="water" data-fx="0.3" data-fy="0.32"><img src="{pre}img/master-2-1600.jpg" srcset="{pre}img/master-2-800.jpg 800w, {pre}img/master-2-1600.jpg 1600w" sizes="100vw" alt="" fetchpriority="high"></div>
  <div class="l-in">
    <p class="l-slogan"><span><i>Не ищи смысл.</i></span><span><i>Просто чувствуй</i></span></p>
    <div class="l-bar"><i></i></div>
  </div>
</div>
"""


def header(pre, current=None, cta_href=None, cta_goal="book_header", cta_text="Записаться"):
    links = "".join(
        f'<a href="{pre}{b["slug"]}/"{" aria-current=page" if b["slug"] == current else ""}>{e(b["name"])}</a>' for b in B
    )
    links += f'<a href="{pre}massazh/"{" aria-current=page" if current == "massazh" else ""}>Виды массажа</a>'
    cta = cta_href or f"{pre}#places"
    return f"""<header class="top">
  <a class="logo" href="{pre}">ЧУВСТВУЙ</a>
  <nav aria-label="Филиалы">{links}<a class="btn lamp" href="{e(cta)}" data-goal="{cta_goal}">{e(cta_text)}</a></nav>
</header>
"""


def footer(pre, slug=None):
    br = "".join(f'<li><a href="{pre}{b["slug"]}/">{e(b["name"])} — {e(b["address"])}</a></li>' for b in B)
    tg = (f'<li><a href="{e(S["telegram"])}" data-goal="telegram" data-direct>Telegram</a></li>' if S.get("telegram") else "") + \
         (f'<li><a href="{e(S["max"])}" data-goal="max" data-direct>MAX</a></li>' if S.get("max") else "")
    return f"""<footer class="band dark">
  <div class="wrap">
    <div><a class="flogo" href="{pre}">ЧУВСТВУЙ</a><p>Центры массажа в Реутове, Люберцах и Москве</p></div>
    <div><p>Филиалы</p><ul>{br}</ul><a class="f-more" href="{pre}massazh/">Виды массажа<i aria-hidden="true"></i></a></div>
    <div><p>Администратор</p><ul>
      <li><a href="tel:{S['phone']}" data-goal="call">{S['phone_text']}</a></li>
      <li><a href="{e(S['whatsapp'])}" data-goal="whatsapp" data-direct>WhatsApp</a></li>{tg}
    </ul></div>
  </div>
  <div class="wrap legal">
    <p>{e(op_req(op_for(slug))) if slug else "Центры массажа «Чувствуй»: " + e("; ".join(o["short"] + " (" + ", ".join(b["name"] for b in B if b["slug"] in o["branches"]) + ")" for o in OPS))}</p>
    <p><a href="{pre}sertifikat/">Правила подарочных сертификатов</a><a href="{pre}privacy/">Политика обработки персональных данных</a><a href="{pre}soglasie/">Согласие на обработку персональных данных</a></p>
  </div>
</footer>
<script src="{pre}assets/app.js?v={VER}" defer></script>
</body>
</html>
"""


def pic(name, alt="", sizes="100vw", lazy=True, pre=""):
    l = ' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"'
    return f'<img src="{pre}img/{name}-800.jpg" srcset="{pre}img/{name}-800.jpg 800w, {pre}img/{name}-1600.jpg 1600w" sizes="{sizes}" alt="{e(alt)}"{l}>'


def services_list():
    return "".join(f'<li><b>{e(s["name"])}</b><span>{e(s["text"])}</span></li>' for s in SV)


def plist(b, extra=True):
    out = []
    for r in b["price_rows"]:
        note = f'<small>{e(r["note"])}</small>' if r.get("note") else ""
        old = f' <s>{rub(r["old"])}</s>' if r.get("old") else ""
        best = ' class="best"' if r["label"].startswith("100") else ""
        out.append(f'<li{best}><span>{e(r["label"])}{note}</span><b>{rub(r["price"])}{old}</b></li>')
    if extra and b.get("spa"):
        out.append(f'<li><span>SPA для лица Baby face<small>1,5 часа</small></span><b>{rub(b["spa"])}</b></li>')
    return '<ul class="plist">' + "".join(out) + "</ul>"


def plural(n, one, few, many):
    m10, m100 = n % 10, n % 100
    w = one if m10 == 1 and m100 != 11 else few if 2 <= m10 <= 4 and not 12 <= m100 <= 14 else many
    return f"{n} {w}"


def sessions(n):
    return f"{n} сеанса" if n in (2, 3, 4) else f"{n} сеансов"


def long_block(pre, cta_href, cta_text, price_note):
    cards = "".join(
        f'<button type="button" class="tcard" aria-pressed="false" data-name="{e(c["name"])}">{pic(c["img"], c["name"], "(max-width:900px) 50vw, 25vw", pre=pre)}'
        f'<span class="tick" aria-hidden="true"></span><span class="t"><b>{e(c["name"])}</b><span>{e(c["text"])}</span></span></button>' for c in D["cards"])
    return f"""<section class="band dark long" id="long">
    <div class="wrap">
      <div class="head">
        <div>
          <p class="k">Сеанс 100 минут</p>
          <h2 class="h">Соберите свой массаж</h2>
          <div class="big">{rub(S['long_price'])}<small>100 минут</small></div>
        </div>
        <ul class="why">
          <li><b>Несколько техник в одном сеансе.</b> Например, спина, ноги и лицо.</li>
          <li><b>Цена не меняется,</b> что бы вы ни выбрали.</li>
          <li><b>Хватает времени</b> на спокойную проработку всего тела. {e(price_note)}</li>
        </ul>
      </div>
      <div class="cards">{cards}</div>
      <div class="mix" id="mix">
        <div><div class="bar"></div><p class="what"></p><p class="sub">Выберите до трёх техник. Окончательно решите с мастером на месте.</p></div>
        <a class="btn lamp" href="{e(cta_href)}" data-goal="book_long">{e(cta_text)}</a>
      </div>
    </div>
  </section>"""


C = D["cert"]


def months(n):
    return plural(n, "месяц", "месяца", "месяцев")


def cert_where(b):
    """У каждого филиала свой сертификат."""
    return [b["name"]]


def cert_block(pre="", b=None):
    if not b:
        href = S["cert_link"] or S["whatsapp"]
        buy = f'<a class="btn ink" href="{e(href)}" data-goal="certificate">Купить сертификат</a>'
        note = ""
    else:
        buy = '<button type="button" class="btn ink c-open" data-goal="cert_open">Купить сертификат</button>'
        where = cert_where(b)
        note = (f'<ul class="c-facts"><li>На любую сумму от {rub(C["min"][b["slug"]])}, на несколько процедур или на конкретный массаж</li>'
                f'<li>Срок выбираете сами: 3, 6, 12 месяцев или без срока</li>'
                f'<li>Остаток не сгорает, тратить можно частями</li>'
                f'<li>Действует в филиале {e(where[0])}</li></ul>'
                f'<p class="c-rules"><a href="{pre}sertifikat/">Правила сертификатов</a></p>')
    return f"""<section class="band cert" id="cert">
    <div class="wrap grid">
      <div>
        <p class="k">Подарочные сертификаты</p>
        <h2 class="h">Подарите время для себя</h2>
        <p class="lead">Сертификат на массаж: подарок, который точно пригодится. Выберите сумму, процедуры или конкретный массаж, впишите имя получателя и пожелание.</p>
        {note}
        <div class="row">{buy}<a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
      </div>
      <div class="ph">{pic("gift-1", "Подарочный сертификат «Чувствуй» в зелёном конверте", "(max-width:900px) 100vw, 50vw", pre=pre)}</div>
    </div>
  </section>"""


def cert_layout_css(tpl):
    """CSS-переменные раскладки полей шаблона (cert.layouts), проценты от кадра 794×1123."""
    L = (C.get("layouts") or {}).get(tpl)
    if not L:
        return ""
    X, Y = lambda v: f"{v / 794 * 100:.2f}%", lambda v: f"{v / 1123 * 100:.2f}%"
    v = {"--to-t": Y(L["to"][0]), "--to-h": Y(L["to"][1]), "--val-t": Y(L["val"][0]), "--val-h": Y(L["val"][1]),
         "--pl": X(L["x"][0]), "--pw": X(L["x"][1])}
    for k in ("term", "num"):
        cy, l, w, a = L[k]
        v[f"--{k}-t"], v[f"--{k}-l"], v[f"--{k}-w"], v[f"--{k}-a"] = Y(cy - (14 if k == "term" else 10)), X(l), X(w), {"left": "start", "right": "end"}.get(a, a)
    v["--term-h"] = Y(28)
    return " style=\"" + ";".join(f"{a}:{b}" for a, b in v.items()) + "\""


def cert_preview(tpl):
    """Превью сертификата. С шаблоном Canva: настоящий макет A4, поля поверх плашек (раскладка из cert.layouts)."""
    if tpl:
        return f"""<div class="c-preview tpl"{cert_layout_css(tpl)} aria-hidden="true"><div class="cp-bg"></div>
      <div class="cpt cpt-to"><p class="cp-to"></p><p class="cp-msg"></p></div>
      <div class="cpt cpt-val"><p class="cp-val"></p></div>
      <div class="cpt cpt-term"><p class="cp-term"></p></div>
      <p class="cp-num"></p></div>"""
    return """<div class="c-preview" aria-hidden="true"><div class="cp-bg"></div><div class="cp-in">
      <p class="cp-brand">ЧУВСТВУЙ</p><p class="cp-k">Подарочный сертификат</p>
      <p class="cp-val">5 000 ₽</p><p class="cp-to"></p><p class="cp-msg"></p>
      <p class="cp-foot"><span class="cp-num"></span><span class="cp-term"></span></p></div></div>"""


def cert_modal(b, pre="../"):
    """Окно покупки сертификата: 3 шага и живое превью. Данные для скрипта в #certdata."""
    sp = b.get("sess_prices") or {r["label"].split()[0]: {"regular": r["price"]} for r in b["price_rows"]}
    price = {"m30": sp["30"]["regular"], "m50": sp["50"]["regular"], "m100": sp["100"]["regular"], "spa": b.get("spa")}
    procs = []
    for p in C["procedures"]:
        if not price.get(p["id"]):
            continue
        techs = []
        if p.get("mins"):
            m = D["menu"][p["mins"]]
            techs = [{"id": t, "n": TECH[t]["name"]} for t in m["body"] + m["face"]]
        procs.append(dict(p, price=price[p["id"]], techs=techs))
    SP = b.get("spa_programs")
    if SP and SP.get("publish", True):
        for i, x in enumerate(SP["items"]):
            for j, o in enumerate(x["opts"]):
                two = " для двоих" if x["who"] == "для двоих" else ""
                procs.append({"id": f"spp{i}_{j}", "name": f"СПА «{x['name']}»{two}, {o[0]}", "price": o[1], "techs": []})
    where = cert_where(b)
    data = {"branch": b["name"], "min": C["min"][b["slug"]], "max": C["max"], "chips": [c for c in C["chips"] if c >= C["min"][b["slug"]]],
            "procs": procs, "maxCount": C["max_count"], "terms": C["terms"], "term": C["term_default"], "where": where, "pay": C["pay_api"],
            "wa": S["whatsapp"], "cover": f"{pre}img/{b['cover']}-800.jpg",
            "letter": C["letters"][b["slug"]], "slug": b["slug"], "make": f"{pre}sertifikat/sdelat/"}
    tpl = C["templates"].get(b["slug"])
    if tpl:
        data["tpl"] = f"{pre}img/{tpl}-1200.jpg"
    return f"""<div class="qmodal cmodal" hidden role="dialog" aria-modal="true" aria-label="Подарочный сертификат">
  <div class="qm-in c-in{' has-tpl' if tpl else ''}">
    <button type="button" class="qm-x" aria-label="Закрыть"></button>
    <p class="k">Подарочный сертификат · {e(b['name'])}</p>
    <ol class="c-steps" aria-label="Шаги"><li class="on">Что дарим</li><li>Кому</li><li>Контакты</li></ol>
    {cert_preview(tpl)}
    <form class="c-form" novalidate>
      <fieldset class="c-step" data-step="0">
        <div class="seg c-mode" role="tablist"><button type="button" role="tab" aria-selected="true" data-m="sum">Сумма</button><button type="button" role="tab" aria-selected="false" data-m="proc">Процедуры</button></div>
        <div class="c-sum">
          <label class="c-l" for="c-amount">Сумма, ₽</label>
          <input id="c-amount" class="c-in-f" type="number" inputmode="numeric" min="{data['min']}" max="{C['max']}" step="100" value="5000">
          <div class="chips c-chips"></div>
          <p class="c-hint">Любая сумма от {rub(data['min'])}. Тратить можно частями, остаток не сгорает.</p>
        </div>
        <div class="c-proc" hidden>
          <div class="c-plist"></div>
          <div class="c-tech"><label class="c-l" for="c-tech">Какой массаж</label><select id="c-tech" class="c-in-f"></select></div>
          <div class="c-count"><span class="c-l">Количество</span><div class="stepper"><button type="button" class="st-m" aria-label="Меньше"></button><b>1</b><button type="button" class="st-p" aria-label="Больше"></button></div></div>
        </div>
      </fieldset>
      <fieldset class="c-step" data-step="1" hidden>
        <label class="c-l" for="c-to">Имя получателя</label>
        <input id="c-to" class="c-in-f" type="text" maxlength="40" placeholder="Например, Анна" autocomplete="off">
        <label class="c-l" for="c-msg">Пожелание на сертификате</label>
        <textarea id="c-msg" class="c-in-f" maxlength="140" rows="3" placeholder="Например, С днём рождения! Отдохни как следует"></textarea>
        <p class="c-hint"><span class="c-left">140</span> символов. Можно оставить пустым.</p>
        <p class="c-l">Срок действия</p>
        <div class="chips c-terms"></div>
        <p class="c-hint">Советуем 3 месяца, чтобы подарок не забылся. Не успели? Администратор продлит без проблем.</p>
      </fieldset>
      <fieldset class="c-step" data-step="2" hidden>
        <label class="c-l" for="c-name">Ваше имя</label>
        <input id="c-name" class="c-in-f" type="text" maxlength="60" autocomplete="name" required>
        <label class="c-l" for="c-phone">Телефон</label>
        <input id="c-phone" class="c-in-f" type="tel" inputmode="tel" autocomplete="tel" placeholder="+7" required>
        {consent_box(pre, "cert")}
      </fieldset>
      <p class="c-err" role="alert"></p>
      <div class="c-nav">
        <button type="button" class="btn line c-back" hidden>Назад</button>
        <div class="c-total"><span>Итого</span><b>5 000 ₽</b></div>
        <button type="button" class="btn lamp c-next">Дальше</button>
        <button type="submit" class="btn lamp c-pay" data-needs-consent="cert" hidden>{"Оплатить" if C["pay_api"] else "Оформить заказ"}</button>
      </div>
      <p class="c-small">{"" if C["pay_api"] else "Заказ уйдёт администратору в мессенджер. Он ответит, пришлёт ссылку на оплату и готовый сертификат."}</p>
    </form>
  </div>
</div>
<script type="application/json" id="certdata">{json.dumps(data, ensure_ascii=False).replace("</", "<\\/")}</script>
"""


def cert_rules_page():
    mins = ", ".join(f"{b['name']} от {rub(C['min'][b['slug']])}" for b in B)
    body = f"""
<h2>Что можно подарить</h2>
<ul>
<li>любую сумму ({e(mins)});</li>
<li>любое количество процедур, например «5 процедур по 50 минут»;</li>
<li>конкретную услугу, например «расслабляющий массаж 50 минут» или SPA для лица Baby face (в филиалах, где он есть).</li>
</ul>
<h2>Где действует</h2>
<p>У каждого филиала свой сертификат. Он действует в том филиале, где оформлен: {e(", ".join(b["name"] for b in B))}.</p>
<h2>Сколько действует</h2>
<p>Срок выбирает покупатель: 3, 6, 12 месяцев или без срока. Мы советуем 3 месяца, чтобы получатель не отложил подарок надолго. Дата окончания написана на сертификате.</p>
<p>Не успели прийти вовремя? Напишите администратору, и он продлит сертификат без проблем.</p>
<h2>Как воспользоваться</h2>
<ul>
<li>Запишитесь онлайн или через администратора и скажите, что у вас сертификат.</li>
<li>На визите покажите сертификат или назовите его номер.</li>
<li>Сертификат на сумму можно тратить как угодно и частями. Остаток не сгорает.</li>
<li>Сертификат на процедуры списывается по одной процедуре за визит.</li>
<li>Если услуга дороже остатка, разницу можно доплатить.</li>
</ul>
<h2>Если планы изменились</h2>
<p>Сертификат можно передать другому человеку. Если он не понадобился, свяжитесь с администратором по телефону <a href="tel:{S['phone']}">{S['phone_text']}</a>, и мы решим вопрос.</p>
<p>Оформляя сертификат, покупатель даёт <a href="../soglasie/">согласие на обработку персональных данных</a>.</p>
"""
    return doc_page("sertifikat", "Правила подарочных сертификатов", "Подарочные сертификаты",
                    "Что можно подарить, где и сколько действует сертификат, как им воспользоваться.", body)



def master_page():
    """Кабинет мастера: вход по PIN (сервер в Яндекс Облаке, адрес в site.cabinet_api) и конкурс отзывов.
    Без входа видна только таблица конкурса. Закрыт от поиска. Скрипт: assets/cabinet.js."""
    pre = "../"
    T = D["team"]; K = T["contest"]
    try:
        R = json.load(open(os.path.join(ROOT, "data", "contest.json"), encoding="utf-8"))
    except FileNotFoundError:
        R = {"reviews": [], "updated": ""}
    bname = {b["slug"]: b["name"] for b in B}
    cnt = {m["name"]: {"all": 0, "ya": 0, "gis": 0} for m in T["masters"]}
    for d_, src, br, names in R["reviews"] + R.get("manual", []):
        if not (K["from"] <= d_ <= K["to"]):
            continue
        for n in names:
            if n in cnt:
                cnt[n]["all"] += 1
                cnt[n][src] += 1
    rows = sorted(T["masters"], key=lambda m: (-cnt[m["name"]]["all"], m["name"]))
    place, prev, out = 0, None, []
    for i, m in enumerate(rows):
        c = cnt[m["name"]]["all"]
        if c != prev:
            place, prev = i + 1, c
        out.append((place, m, cnt[m["name"]]))
    def fmt(dt):
        y, mo, dd = dt.split("-")
        return f"{dd}.{mo}.{y}"
    prize = "".join(f'<li><b>{i + 1} место</b><span>{rub(v)}</span></li>' for i, v in enumerate(K["prizes"]))
    trs = []
    for pl, m, c in out:
        up = next(((p2, c2["all"]) for p2, m2, c2 in reversed(out) if c2["all"] > c["all"]), None)
        gap = f'до {up[0]} места не хватает {up[1] - c["all"]}' if up else ("лидер" if c["all"] else "")
        win = f' class="mr-top mr-t{pl}"' if c["all"] and pl <= len(K["prizes"]) else ""
        br = ", ".join(bname[x] for x in m["branches"])
        trs.append(f'<li{win} data-name="{e(m["name"])}"><i>{pl}</i><div><b>{e(m["name"])}</b><small>{e(br)}</small></div>'
                   f'<span class="mr-n">{c["all"]}<small>Яндекс {c["ya"]} · 2ГИС {c["gis"]}</small></span><em>{gap}</em></li>')
    cfg = {"api": S.get("cabinet_api", ""), "branches": bname, "masters": [m["name"] for m in T["masters"]]}
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>Кабинет мастера | Чувствуй</title>
<link rel="icon" href="{pre}favicon.ico">
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
</head><body class="mk mr">
<main class="mk-wrap">
  <div class="cb-top"><p class="k">Кабинет мастера</p><button type="button" class="cb-out" hidden>Выйти</button></div>
  <h1 class="cb-hello">Чувствуй</h1>

  <section class="cb-login" hidden>
    <p class="mk-lead">Войдите по своему номеру телефона. При первом входе придумайте PIN, дальше входите с ним.</p>
    <label class="c-l" for="cb-phone">Номер телефона</label>
    <input id="cb-phone" class="c-in-f" type="tel" inputmode="tel" autocomplete="tel" placeholder="+7 900 000-00-00">
    <div class="cb-pinbox">
      <label class="c-l cb-pin-l" for="cb-pin">PIN</label>
      <input id="cb-pin" class="c-in-f" type="password" inputmode="numeric" autocomplete="current-password" maxlength="8">
      <div class="cb-pin2" hidden>
        <label class="c-l" for="cb-pin2">PIN ещё раз</label>
        <input id="cb-pin2" class="c-in-f" type="password" inputmode="numeric" autocomplete="new-password" maxlength="8">
      </div>
    </div>
    <p class="mk-err cb-err" role="alert"></p>
    <button type="button" class="btn lamp cb-go">Войти</button>
    <p class="c-hint">Забыли PIN: попросите администратора сбросить его, затем задайте новый.</p>
  </section>

  <nav class="cb-tabs" hidden>
    <button type="button" data-tab="num" data-roles="master admin">Мои цифры</button>
    <button type="button" data-tab="pay" data-roles="master admin">Зарплата</button>
    <button type="button" data-tab="mypay" data-roles="manager">Моя зарплата</button>
    <button type="button" data-tab="rep" data-roles="owner manager">Отчёт</button>
    <button type="button" data-tab="exp" data-roles="owner manager">Расходы</button>
    <button type="button" data-tab="sal" data-roles="owner manager">Зарплата</button>
    <button type="button" data-tab="team" data-roles="owner manager">Команда</button>
    <button type="button" data-tab="rev" data-roles="master admin owner manager">Отзывы</button>
  </nav>

  <section class="cb-p" data-p="num" hidden>
    <div class="cb-month"></div>
    <div class="cb-cards cb-numcards"></div>
    <p class="mr-upd cb-upd"></p>
  </section>

  <section class="cb-p" data-p="pay" hidden>
    <div class="cb-earn"></div>
    <div class="cb-prog"></div>
    <div class="cb-days"></div>
    <div class="cb-parts"></div>
    <div class="cb-hist"></div>
    <div class="cb-conf"></div>
    <div class="cb-text cb-paytext"></div>
  </section>

  <section class="cb-p" data-p="mypay" hidden>
    <div class="cb-month cb-mg-month"></div>
    <div class="cb-cards cb-mg-cards"></div>
    <div class="cb-mg-prog"></div>
    <div class="cb-mg-parts"></div>
    <p class="mr-upd cb-mg-upd"></p>
  </section>

  <section class="cb-p" data-p="rep" hidden>
    <div class="cb-month cb-rep-m"></div>
    <div class="cb-cards cb-repcards"></div>
    <div class="cb-reptbl"></div>
  </section>

  <section class="cb-p" data-p="exp" hidden>
    <h2>Расходы за день</h2>
    <label class="c-l" for="cb-exp-d">Дата</label>
    <input id="cb-exp-d" class="c-in-f" type="date">
    <div class="cb-exp-rows"></div>
    <button type="button" class="btn line cb-exp-add">Ещё строка</button>
    <p class="mk-err cb-exp-err" role="alert"></p>
    <button type="button" class="btn lamp cb-exp-save">Сохранить расходы</button>
    <h2>Расходы за месяц</h2>
    <div class="cb-exp-list"></div>
  </section>

  <section class="cb-p" data-p="sal" hidden>
    <div class="cb-month cb-sal-m"></div>
    <p class="c-hint">Суммы посчитаны по журналу DIKIDI и таблицам. «Сверить» открывает кабинет сотрудника: там видно, из чего сумма по дням. Проверьте, поправьте, если нужно, и подтвердите: сотрудники увидят точную сумму. Выданный аванс запишите кнопкой «+ Аванс» (или в боте: «аванс Серова 5000»): он вычтется из выплаты, сотрудник увидит остаток.</p>
    <div class="cb-sal"></div>
    <p class="mk-err cb-sal-err" role="alert"></p>
    <button type="button" class="btn line cb-sal-ok">Подтвердить всех сразу</button>
    <h2>Проверить один день</h2>
    <p class="c-hint">По желанию. Подтверждённые дни сотрудники видят как точные, а сумма за период собирается из них сама.</p>
    <label class="c-l" for="cb-day-d">Дата</label>
    <input id="cb-day-d" class="c-in-f" type="date">
    <div class="cb-day"></div>
    <p class="mk-err cb-day-err" role="alert"></p>
    <button type="button" class="btn line cb-day-ok">Подтвердить день</button>
  </section>

  <section class="cb-p" data-p="team" hidden>
    <p class="c-hint cb-team-hint">Добавьте сотрудника и его номер телефона. При первом входе он сам задаст PIN. «Сбросить PIN» нужен, если человек его забыл.</p>
    <ul class="cb-people"></ul>
    <div class="cb-add">
      <input class="c-in-f cb-add-name" placeholder="Имя и фамилия, как в DIKIDI">
      <input class="c-in-f cb-add-phone" type="tel" inputmode="tel" placeholder="+7 900 000-00-00">
      <select class="c-in-f cb-add-role"><option value="master">Мастер</option><option value="admin">Администратор</option><option value="manager">Управляющая</option><option value="owner">Владелец</option></select>
      <div class="cb-add-br"></div>
      <button type="button" class="btn line cb-add-go">Добавить</button>
    </div>
    <p class="mk-err cb-oerr" role="alert"></p>
    <div class="cb-collect">
      <h2>Ночной сбор данных</h2>
      <p class="c-hint">Каждую ночь цифры собираются сами. Если нужно обновить сейчас, откройте по очереди: страница откроется в новой вкладке, данные заберёт помощник.</p>
      <div class="cb-collect-b"><button type="button" class="btn line" data-open="https://dikidi.ru/ru/owner/journal/?company=774793">DIKIDI</button>
      <button type="button" class="btn line" data-open="https://docs.google.com/spreadsheets/d/1KAqwUpJID0nhyvDSrWdetRezkqifVjnJQuK844j_MsQ/edit">Касса Некрасовки</button>
      <button type="button" class="btn line" data-open="https://docs.google.com/spreadsheets/d/1tBIL0D8YO5ed22FRG48Yc3vVVE4aPNQ6byHfWmhNH-Y/edit">Абонементы</button>
      <button type="button" class="btn line cb-recalc">Пересчитать зарплату</button></div>
      <p class="mk-err cb-recalc-msg" role="status"></p>
    </div>
    <div class="cb-own-texts">
      <h2>Как считается заработок</h2>
      <textarea class="c-in-f cb-ed-pay" rows="6" placeholder="Текст для сотрудников: как считается зарплата"></textarea>
      <h2>Правила и материалы</h2>
      <textarea class="c-in-f cb-ed-rules" rows="10" placeholder="Пустая строка начинает новый абзац, строка с # становится заголовком, строка с - пунктом списка"></textarea>
      <button type="button" class="btn lamp cb-save">Сохранить тексты</button>
    </div>
  </section>

  <section class="cb-p" data-p="rules" hidden><div class="cb-text cb-rules"></div></section>

  <section class="cb-p cb-pub" data-p="rev">
    <h2 class="cb-rev-h">{e(K["title"])}</h2>
    <p class="mk-lead">С {fmt(K["from"])} по {fmt(K["to"])}. Побеждают мастера, которых клиенты чаще всего называют по имени в отзывах на Яндекс Картах и в 2ГИС. Места общие для трёх филиалов.</p>
    <ul class="mr-prize">{prize}</ul>
    <p class="mr-mine" aria-live="polite"></p>
    <ol class="mr-list">{"".join(trs)}</ol>
    <p class="mr-upd">Обновлено {fmt(R["updated"]) if R.get("updated") else ""}. Таблица обновляется каждый день.</p>
    <h2>Как считаем</h2>
    <ul class="c-facts">
      <li>Отзыв засчитывается, если в нём есть ваше имя или фамилия.</li>
      <li>Если в отзыве только имя, а мастеров с таким именем в филиале двое, отзыв получают обе.</li>
      <li>Если в отзыве два мастера, отзыв получает каждая.</li>
      <li>Удалённые площадкой отзывы не считаются.</li>
    </ul>
  </section>
</main>
<script type="application/json" id="cb-cfg">{json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")}</script>
<script src="{pre}assets/cabinet.js?v={VER}"></script>
</body></html>"""


def cert_make_page():
    """Страница для администратора: готовый сертификат по ссылке из заказа. Не для поиска."""
    pre = "../../"
    cfg = {"branches": {}}
    for x in B:
        tpl = C["templates"].get(x["slug"])
        if tpl:
            cfg["branches"][x["slug"]] = {"name": x["name"], "letter": C["letters"][x["slug"]], "tpl": f"{pre}img/{tpl}-1200.jpg", "layout": (C.get("layouts") or {}).get(tpl)}
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<meta name="referrer" content="no-referrer">
<title>Сертификат для клиента | Чувствуй</title>
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
</head><body class="mk">
<main class="mk-wrap">
  <p class="k">Для администратора · <span class="mk-branch"></span></p>
  <h1>Сертификат для клиента</h1>
  <p class="mk-lead">Только после оплаты. Скопируйте сообщение клиента с заказом из мессенджера и вставьте сюда.</p>
  <div class="mk-step1">
    <label class="c-l" for="f-paste">Сообщение клиента</label>
    <textarea id="f-paste" class="c-in-f" rows="6" placeholder="Здравствуйте! Хочу купить подарочный сертификат..."></textarea>
    <p class="mk-err mk-err0" role="alert"></p>
    <button type="button" class="btn lamp mk-go">Сделать сертификат</button>
  </div>
  <div class="mk-grid" hidden>
    <canvas id="cv" width="1200" height="1697" aria-label="Готовый сертификат"></canvas>
    <div class="mk-form">
      <label class="c-l" for="f-num">Номер сертификата</label><input id="f-num" class="c-in-f" autocomplete="off">
      <p class="c-hint">Следующий номер по порядку подставляется сам на этом телефоне. Если продавали с другого, поправьте.</p>
      <label class="c-l" for="f-to">Имя получателя</label><input id="f-to" class="c-in-f" maxlength="40">
      <label class="c-l" for="f-msg">Пожелание</label><input id="f-msg" class="c-in-f" maxlength="140">
      <label class="c-l" for="f-val">Что дарим</label><input id="f-val" class="c-in-f" maxlength="80">
      <label class="c-l" for="f-term">Срок</label><input id="f-term" class="c-in-f" maxlength="80">
      <p class="mk-err" role="alert"></p>
      <div class="mk-btns"><button type="button" class="btn lamp mk-share">Отправить</button><button type="button" class="btn line mk-dl">Скачать</button></div>
    </div>
  </div>
</main>
<script type="application/json" id="cfg">{json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")}</script>
<script src="{pre}assets/cert-make.js?v={VER}"></script>
</body></html>
"""


# ---------- SEO: цены, FAQ, разметка, страницы техник ----------
TECH_SLUG = {"general": "obshchiy", "sport": "sportivnyy", "relax": "rasslablyayushchiy", "lymph": "limfodrenazhnyy",
             "anti": "antitsellyulitnyy", "honey": "medovyy", "back_neck": "spiny-i-shei", "back": "spiny", "neck": "shei",
             "head": "golovy", "hands": "ruk", "face_classic": "litsa-klassicheskiy", "face_lymph": "litsa-limfodrenazhnyy"}


def tech_title(t):
    """Название техники для заголовков и поиска: «Антицеллюлитный массаж», «Массаж спины»."""
    n = t["name"]
    if n.startswith("Массаж"):
        return n
    return f"{n} массаж"


def bprices(b):
    """Цены сеансов филиала: {'30': {'first','regular'}, ...}."""
    if b.get("sess_prices"):
        return b["sess_prices"]
    flat = {r["label"].split()[0]: r["price"] for r in b["price_rows"]}
    return {k: {"first": v, "regular": v} for k, v in flat.items()}


def where(b):
    return b["h1"].replace("Массаж ", "")  # «в Реутове»


def branch_faq(b):
    sp = bprices(b)
    menu = D["menu"]
    w = where(b)
    pr = ", ".join(f"{m} минут {rub(sp[m]['regular'])}" for m in ("30", "50", "100") if m in sp)
    items = [
        (f"Сколько стоит массаж {w}?",
         f"Цена зависит только от длительности, техника любая: {pr}."
         + (f" Первый визит на 50 минут стоит {rub(sp['50']['first'])}." if sp.get("50", {}).get("first") != sp.get("50", {}).get("regular") else "")),
        (f"Где находится центр массажа «Чувствуй» {w}?",
         f"{b['address_full']}{', ' + b['address_note'] if b.get('address_note') else ''}. {b['hours']}."),
        ("Как записаться на массаж?",
         "Онлайн на этой странице: выберите длительность и технику и нажмите «Записаться онлайн», откроется свободное время мастеров. "
         f"Или напишите администратору в WhatsApp, Telegram или MAX, или позвоните: {S['phone_text']}."),
        ("Какие виды массажа можно выбрать?",
         "Массаж тела: " + ", ".join(TECH[i]["name"].lower() for i in menu["50"]["body"]) + ". "
         "Массаж лица: " + ", ".join(TECH[i]["name"].lower().replace("массаж лица ", "") for i in menu["50"]["face"]) + ". "
         "За 30 минут делаем массаж спины, шеи, головы или рук."),
        ("Можно ли совместить массаж тела и лица?",
         "Да, в сеансе 100 минут можно выбрать до трёх техник, в том числе тело и лицо. В сеансе 50 минут выбирается до двух техник тела или до двух техник лица."),
        ("Есть ли подарочные сертификаты?",
         f"Да. Сертификат на любую сумму от {rub(D['cert']['min'][b['slug']])} или на любые процедуры. Оформить можно прямо на сайте, администратор пришлёт ссылку на оплату и готовый сертификат."),
    ]
    if b.get("happy"):
        h = b["happy"]
        items.append(("Есть ли скидки?",
                      f"Счастливые часы с {h['from']} до {h['to']}: {h['mins']} минут за {rub(h['price'])} вместо {rub(h['old'])}. Есть абонементы и скидка в день рождения."))
    return items


def faq_html(items, title="Частые вопросы"):
    qs = "".join(f"<details class=\"faq-i\"><summary>{e(q)}</summary><p>{e(a)}</p></details>" for q, a in items)
    return f"""<section class="band faq" aria-label="{e(title)}">
    <div class="wrap">
      <h2 class="h">{e(title)}</h2>
      <div class="faq-l">{qs}</div>
    </div>
  </section>"""


def faq_ld(items):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": f"{S['domain']}{u}"} for i, (n, u) in enumerate(items)]}


def org_id():
    return f"{S['domain']}/#org"


def branch_ld(b):
    sp = bprices(b)
    reg = "Москва" if b["city"] == "Москва" else "Московская область"
    offers = []
    for m in ("30", "50", "100"):
        if m in sp:
            offers.append({"@type": "Offer", "price": sp[m]["regular"], "priceCurrency": "RUB",
                           "itemOffered": {"@type": "Service", "name": f"Массаж {m} минут, любая техника"}})
    for t in D["techniques"]:
        offers.append({"@type": "Offer", "priceCurrency": "RUB", "price": sp["50"]["regular"] if t["id"] in D["menu"]["50"]["body"] + D["menu"]["50"]["face"] else sp["30"]["regular"],
                       "url": f"{S['domain']}/massazh/{TECH_SLUG[t['id']]}/",
                       "itemOffered": {"@type": "Service", "name": tech_title(t), "description": t["short"]}})
    ld = {
        "@context": "https://schema.org", "@type": ["HealthAndBeautyBusiness", "DaySpa"],
        "@id": f"{S['domain']}/{b['slug']}/#place",
        "name": f"Центр массажа «Чувствуй» {where(b)}", "alternateName": ["Чувствуй", "Chuvstvuy", f"Чувствуй {b['name']}"],
        "description": f"Массаж {where(b)}: 30, 50 и 100 минут, любая техника по одной цене. Антицеллюлитный, лимфодренажный, спортивный, медовый, расслабляющий массаж, массаж лица.",
        "url": f"{S['domain']}/{b['slug']}/", "telephone": S["phone"],
        "priceRange": f"{rub(min(v['first'] for v in sp.values()))} – {rub(max(v['regular'] for v in sp.values()))}",
        "currenciesAccepted": "RUB", "paymentAccepted": "Наличные, банковская карта, СБП",
        "image": [f"{S['domain']}/img/{p}-1600.jpg" for p in [b["cover"]] + [x for x in b.get("photos", []) if x != b["cover"]][:4]],
        "logo": f"{S['domain']}/img/icon-512.png",
        "address": {"@type": "PostalAddress", "streetAddress": b["address"], "addressLocality": b["city"], "addressRegion": reg, "addressCountry": "RU"},
        "areaServed": [b["city"], reg],
        "parentOrganization": {"@id": org_id()},
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": "Массаж", "itemListElement": offers},
    }
    if b["hours"] == "Ежедневно 10:00–22:00":
        ld["openingHoursSpecification"] = [{"@type": "OpeningHoursSpecification", "dayOfWeek": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], "opens": "10:00", "closes": "22:00"}]
    if b.get("maps"):
        ld["hasMap"] = b["maps"]
        ld["sameAs"] = [b["maps"]]
    return ld


def org_ld():
    return {"@context": "https://schema.org", "@type": "Organization", "@id": org_id(), "name": "Центр массажа «Чувствуй»",
            "alternateName": ["Чувствуй", "Chuvstvuy"], "url": f"{S['domain']}/", "logo": f"{S['domain']}/img/icon-512.png",
            "telephone": S["phone"], "slogan": "Не ищи смысл. Просто чувствуй",
            "subOrganization": [{"@id": f"{S['domain']}/{b['slug']}/#place"} for b in B]}


def lds(*objs):
    return "".join(f'<script type="application/ld+json">{json.dumps(o, ensure_ascii=False)}</script>\n' for o in objs)


def tech_durs(t):
    return [k for k, v in D["menu"].items() if t["id"] in v["body"] + v["face"]]


def tech_page(t):
    pre = "../../"
    name = tech_title(t)
    durs = tech_durs(t)
    best = "50" if "50" in durs else durs[0]
    rows = ""
    for b in B:
        sp = bprices(b)
        cells = "".join(f"<td>{rub(sp[m]['regular']) if m in durs and m in sp else '—'}</td>" for m in ("30", "50", "100"))
        rows += f'<tr><th><a href="{pre}{b["slug"]}/" data-pick=\'{json.dumps({"mins": best, "ids": [t["id"]]})}\'>{e(b["name"])}</a><span>{e(b["address"])}</span></th>{cells}</tr>'
    pairs = "".join(f'<li><a href="{pre}massazh/{TECH_SLUG[p]}/">{e(tech_title(TECH[p]))}</a></li>' for p in t["pairs"])
    others = "".join(f'<a href="{pre}massazh/{TECH_SLUG[o["id"]]}/">{e(tech_title(o))}</a>' for o in D["techniques"] if o is not t)
    places = "".join(
        f'<a class="place" href="{pre}{b["slug"]}/" data-pick=\'{json.dumps({"mins": best, "ids": [t["id"]]})}\'><div class="ph">{pic(b["cover"], "Центр массажа «Чувствуй», " + b["name"], "(max-width:900px) 100vw, 33vw", pre=pre)}</div>'
        f'<div class="tx"><h3>{e(name)} {e(where(b))}</h3><span class="addr">{e(b["address"])}</span><span class="go">Выбрать время</span></div></a>' for b in B)
    low = min(bprices(b)[m]["regular"] for b in B for m in durs if m in bprices(b))
    faq = [
        (f"Сколько стоит {name.lower()}?", f"От {rub(low)}. Цена зависит только от длительности сеанса: " + ", ".join(f"{m} минут" for m in durs) + ". Точные цены по филиалам в таблице выше."),
        (f"Где сделать {name.lower()}?", "В центрах «Чувствуй» в Реутове (ул. Октября, 52), в Люберцах (Весенняя ул., 10) и в Некрасовке (ул. Вертолётчиков, 4к1). Ежедневно с 10:00 до 22:00."),
        ("Кому подойдёт?", t["for"]),
        ("Какие ощущения?", t["feel"]),
        ("С чем сочетать?", "Хорошо сочетается с: " + ", ".join(tech_title(TECH[p]).lower() for p in t["pairs"]) + ". Совместить техники тела и лица можно в сеансе 100 минут."),
    ]
    title = f"{name} в Реутове, Люберцах и Некрасовке: цены от {rub(low)}, запись онлайн | Чувствуй"
    desc = f"{name} в центрах «Чувствуй». {t['short']} Цена от {rub(low)}, " + ", ".join(f"{m}" for m in durs) + " минут. Запись онлайн, ежедневно 10:00–22:00."
    crumbs = [("Главная", "/"), ("Виды массажа", "/massazh/"), (name, f"/massazh/{TECH_SLUG[t['id']]}/")]
    svc = {"@context": "https://schema.org", "@type": "Service", "name": name, "serviceType": "Массаж", "description": t["long"],
           "provider": [{"@id": f"{S['domain']}/{b['slug']}/#place"} for b in B],
           "areaServed": ["Реутов", "Люберцы", "Москва", "Московская область"],
           "offers": {"@type": "AggregateOffer", "priceCurrency": "RUB", "lowPrice": low,
                      "highPrice": max(bprices(b)[m]["regular"] for b in B for m in durs if m in bprices(b))}}
    extra = lds(svc, faq_ld(faq), crumbs_ld(crumbs))
    return head(title, desc, f"/massazh/{TECH_SLUG[t['id']]}/", pre, extra, image=t["img"]) + '<body class="docpage tpage">\n' + loader(pre) + header(pre, "massazh", "#where", "book_header") + f"""<main>
  <section class="mhero">
    <div class="wrap">
      <nav class="crumb" aria-label="Навигация"><a href="{pre}">Главная</a> / <a href="{pre}massazh/">Виды массажа</a></nav>
      <h1>{e(name)}</h1>
      <p class="lead">{e(t['short'])} В Реутове, Люберцах и Некрасовке, от {rub(low)}.</p>
      <div class="row"><a class="btn lamp" href="#where" data-goal="tech_book">Выбрать филиал и время</a><a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
    </div>
  </section>
  <section class="band">
    <div class="wrap tp-grid">
      <div class="ph">{pic(t['img'], name, "(max-width:900px) 100vw, 40vw", pre=pre)}</div>
      <div class="doc">
        <h2>Что это за массаж</h2>
        <p>{e(t['long'])}</p>
        <h2>Кому подойдёт</h2>
        <p>{e(t['for'])}</p>
        <h2>Ощущения</h2>
        <p>{e(t['feel'])}</p>
        <h2>Длительность</h2>
        <p>{', '.join(m + ' минут' for m in durs)}. {"Можно совместить с другими техниками в одном сеансе." if len(durs) > 1 else ""}</p>
        <h2>Хорошо сочетается с</h2>
        <ul>{pairs}</ul>
      </div>
    </div>
  </section>
  <section class="band" id="where">
    <div class="wrap">
      <h2 class="h">Цены и где сделать</h2>
      <div class="ptab-w"><table class="ptab"><thead><tr><th>Филиал</th><th>30 мин</th><th>50 мин</th><th>100 мин</th></tr></thead><tbody>{rows}</tbody></table></div>
      <p class="ptab-n">Цена не зависит от техники: любой массаж по цене длительности. Нажмите на филиал, и массаж уже будет выбран в записи.</p>
      <div class="places">{places}</div>
    </div>
  </section>
  {faq_html(faq)}
  <section class="band">
    <div class="wrap">
      <p class="k">Другие виды массажа</p>
      <div class="tlinks">{others}</div>
      <p><a class="f-more" href="{pre}massazh/">Все виды массажа и тест<i aria-hidden="true"></i></a></p>
    </div>
  </section>
</main>
""" + footer(pre)


def tech_city_page(t, b):
    """Страница «техника в городе»: /<филиал>/<техника>/. Только факты из data.json."""
    pre = "../../"
    name = tech_title(t)
    sp = bprices(b)
    durs = [m for m in tech_durs(t) if m in sp]
    if not durs:
        return None
    best = "50" if "50" in durs else durs[0]
    low = min(sp[m]["regular"] for m in durs)
    pick = json.dumps({"mins": best, "ids": [t["id"]]})
    wh = where(b)
    rows = "".join(f"<tr><th>{m} минут</th><td>{rub(sp[m]['regular'])}</td></tr>" for m in durs)
    first = [m for m in durs if sp[m]["first"] != sp[m]["regular"]]
    first_note = ("<p class=\"ptab-n\">Первый визит: " + ", ".join(f"{m} минут {rub(sp[m]['first'])}" for m in first) + ".</p>") if first else ""
    pairs = "".join(f'<li><a href="{pre}{b["slug"]}/{TECH_SLUG[p]}/">{e(tech_title(TECH[p]))} {e(wh)}</a></li>' for p in t["pairs"])
    others = "".join(f'<a href="{pre}{b["slug"]}/{TECH_SLUG[o["id"]]}/">{e(tech_title(o))}</a>' for o in D["techniques"] if o is not t)
    elsewhere = "".join(f'<a href="{pre}{o["slug"]}/{TECH_SLUG[t["id"]]}/"><b>{e(name)} {e(where(o))}</b><span>{e(o["address"])}</span></a>' for o in B if o is not b)
    faq = [
        (f"Сколько стоит {name.lower()} {wh}?", f"От {rub(low)}. " + ", ".join(f"{m} минут: {rub(sp[m]['regular'])}" for m in durs) + ". Цена зависит только от длительности, не от техники."),
        (f"Где сделать {name.lower()} {wh}?", f"В центре массажа «Чувствуй»: {b['address']}" + (f", {b['address_note']}" if b.get("address_note") else "") + (f". {b['hours']}." if b.get("hours") else ".")),
        ("Кому подойдёт?", t["for"]),
        ("Какие ощущения?", t["feel"]),
        ("Как записаться?", "Онлайн через DIKIDI или через администратора в WhatsApp, Telegram и MAX. Можно позвонить: " + S["phone_text"] + "."),
    ]
    title = f"{name} {wh}, {b['address']}: цена от {rub(low)} | Чувствуй"
    desc = f"{name} {wh} в центре «Чувствуй», {b['address']}. {t['short']} От {rub(low)}, " + ", ".join(durs) + " минут. Запись онлайн."
    url = f"/{b['slug']}/{TECH_SLUG[t['id']]}/"
    crumbs = [("Главная", "/"), (b["name"], f"/{b['slug']}/"), (name, url)]
    svc = {"@context": "https://schema.org", "@type": "Service", "name": f"{name} {wh}", "serviceType": "Массаж", "description": t["long"],
           "provider": {"@id": f"{S['domain']}/{b['slug']}/#place"}, "areaServed": b.get("city") or b["name"],
           "offers": [{"@type": "Offer", "name": f"{name}, {m} минут", "price": sp[m]["regular"], "priceCurrency": "RUB"} for m in durs]}
    extra = lds(svc, faq_ld(faq), crumbs_ld(crumbs))
    return head(title, desc, url, pre, extra, image=t["img"]) + '<body class="docpage tpage">\n' + loader(pre) + header(pre, b["slug"], f"{pre}{b['slug']}/#sess", "book_header") + f"""<main>
  <section class="mhero">
    <div class="wrap">
      <nav class="crumb" aria-label="Навигация"><a href="{pre}">Главная</a> / <a href="{pre}{b['slug']}/">{e(b['name'])}</a></nav>
      <h1>{e(name)} {e(wh)}</h1>
      <p class="lead">{e(t['short'])} {e(b['address'])}, от {rub(low)}.</p>
      <div class="row"><a class="btn lamp" href="{pre}{b['slug']}/" data-pick='{pick}' data-goal="tech_book">Выбрать время</a><a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
    </div>
  </section>
  <section class="band">
    <div class="wrap tp-grid">
      <div class="ph">{pic(b['cover'], "Центр массажа «Чувствуй», " + b['name'], "(max-width:900px) 100vw, 40vw", pre=pre)}</div>
      <div class="doc">
        <h2>Цены {e(wh)}</h2>
        <div class="ptab-w"><table class="ptab"><tbody>{rows}</tbody></table></div>
        {first_note}
        <p class="ptab-n">Любой массаж по цене длительности. Технику можно поменять в день визита.</p>
        <h2>Что это за массаж</h2>
        <p>{e(t['long'])}</p>
        <h2>Кому подойдёт</h2>
        <p>{e(t['for'])}</p>
        <h2>Ощущения</h2>
        <p>{e(t['feel'])}</p>
        <h2>Хорошо сочетается с</h2>
        <ul>{pairs}</ul>
        <h2>Адрес</h2>
        <p>{e(b['address'])}{(' · ' + e(b['address_note'])) if b.get('address_note') else ''}. {e(b.get('hours') or '')}</p>
        <div class="row"><a class="btn lamp" href="{pre}{b['slug']}/" data-pick='{pick}' data-goal="tech_book">Записаться</a><a class="btn line" href="{e(maps_link(b))}" data-goal="route">Маршрут</a></div>
      </div>
    </div>
  </section>
  {faq_html(faq)}
  <section class="band">
    <div class="wrap">
      <p class="k">Другие массажи {e(wh)}</p>
      <div class="tlinks">{others}</div>
      <p class="k" style="margin-top:28px">{e(name)} в других филиалах</p>
      <div class="others">{elsewhere}</div>
    </div>
  </section>
</main>
""" + footer(pre, b["slug"])


def home():
    cards = "".join(
        f'<a class="bcard" href="{b["slug"]}/" style="--i:{i}" data-goal="to_branch">'
        f'<div class="ph" style="view-transition-name:ph-{b["slug"]}">{pic(b["cover"], "Центр массажа «Чувствуй», " + b["name"], "(max-width:900px) 100vw, 34vw", lazy=False)}</div>'
        f'<div class="tx"><span class="num">0{i + 1}</span><h2>{e(b["name"])}</h2>'
        f'<p class="addr">{e(b["address"])}</p>'
        f'<p class="meta">{e(b["hours"])}</p>'
        f'<div class="foot"><span class="price">{rub(b["lead_price"])}<small>{e(b["lead_label"])}</small></span><span class="go">Цены и запись<i aria-hidden="true"></i></span></div></div></a>'
        for i, b in enumerate(B))
    title = "Массаж в Реутове, Люберцах и Некрасовке: любой массаж по одной цене, запись онлайн | Чувствуй"
    desc = "Центры массажа «Чувствуй»: любой массаж по единой цене филиала, сеансы 30, 50 и 100 минут. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Подарочные сертификаты."
    site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "Центр массажа «Чувствуй»", "url": f"{S['domain']}/", "inLanguage": "ru"}
    return head(title, desc, "/", "", lds(org_ld(), site_ld) + "".join(lds(branch_ld(x)) for x in B), home=True) + "<body class=\"home\">\n" + loader() + header("", cta_href=f"tel:{S['phone']}", cta_goal="call", cta_text="Позвонить") + f"""<main class="choose" id="choose">
  <div class="c-head">
    <p class="k">Центры массажа «Чувствуй»</p>
    <h1>Выберите филиал<span class="sr"> центра массажа в Реутове, Люберцах или Некрасовке</span></h1>
    <p class="c-lead">Любой массаж по одной цене. Технику выбираете в день визита.</p>
  </div>
  <div class="c-grid">{cards}</div>
</main>
""" + footer("")


def branch(b):
    pre = "../"
    book = book_link(b)
    lead = rub(b["lead_price"])
    facts = [f"<li><b>{e(b['address'])}</b>{(' · ' + e(b['address_note'])) if b['address_note'] else ''}</li>"]
    if b["hours"]:
        facts.append(f"<li>{e(b['hours'])}</li>")
    if b["rating"]:
        facts.append(f"<li>Рейтинг <b>{e(b['rating'])}</b> на Яндекс Картах, {plural(b['reviews'], 'оценка', 'оценки', 'оценок')}</li>")
    passes = ""
    if b["passes"]:
        groups = "".join(
            f'<div class="pcard"><h3>{e(g["title"])}</h3><ul class="plist">'
            + "".join(f'<li><span>{sessions(i["n"])}<small>по {rub(round(i["price"] / i["n"]))} за сеанс</small></span><b>{rub(i["price"])}</b></li>' for i in g["items"])
            + "</ul></div>" for g in b["passes"])
        passes = f'<h3 class="sub">Абонементы</h3><div class="pcards two">{groups}</div>'
    offers = '<ul class="offers">' + "".join(f"<li>{e(o)}</li>" for o in b["offers"]) + "</ul>" if b["offers"] else ""
    others = "".join(f'<a href="{pre}{o["slug"]}/"><b>{e(o["name"])}</b><span>{e(o["address"])}</span></a>' for o in B if o is not b)
    strip = "".join(pic(n, f"Центр массажа «Чувствуй», {b['name']}", "80vw", pre=pre) for n in b["photos"][1:])
    long_row = next((r for r in b["price_rows"] if r["label"].startswith("100")), None)
    note = f"Вместо {rub(long_row['old'])}." if long_row and long_row.get("old") else "Выгоднее двух сеансов по 50 минут."
    title = f"{b['h1']} — любой массаж, {b['lead_label']} {lead} | Чувствуй"
    desc = f"Центр массажа «Чувствуй» — {b['city']}, {b['address']}. Любой массаж по одной цене: {b['lead_label']} — {lead}. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Онлайн-запись."
    faq = branch_faq(b)
    extra = lds(branch_ld(b), faq_ld(faq), crumbs_ld([("Главная", "/"), (b["h1"], f"/{b['slug']}/")]))
    return head(title, desc, f"/{b['slug']}/", pre, extra) + '<body class="branch-page">\n' + loader(pre) + header(pre, b["slug"], book, "book_header") + f"""<main>
  <section class="bhero">
    <div class="liquid" style="view-transition-name:ph-{b['slug']}">{pic(b["cover"], "", "100vw", lazy=False, pre=pre)}</div>
    <div class="in">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <h1>{e(b['h1'])}</h1>
      <ul class="facts">{''.join(facts)}</ul>
      <div class="row">
        <a class="btn lamp" href="{e(book)}" data-goal="book">Записаться онлайн</a>
        <a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a>
        <a class="btn line" href="{e(S['whatsapp'])}" data-goal="write">Написать</a>
        <a class="btn line" href="{e(maps_link(b))}" data-goal="route">Маршрут</a>
      </div>
    </div>
  </section>

  <section class="band">
    <div class="wrap">
      <p class="k">Цены</p>
      <h2 class="h">Любой массаж — одна цена</h2>
      <div class="pmain">{plist(b)}{offers}</div>
      {passes}
    </div>
  </section>

  {long_block(pre, book, "Записаться на 100 минут", note)}

  <section class="band" style="padding-inline:0">
    <div class="wrap" style="padding-inline:max(5vw,18px)"><p class="k">Филиал</p><h2 class="h">Как у нас внутри</h2></div>
    <div class="strip" style="margin:0">{strip}</div>
  </section>

  <section class="band" style="padding-top:0">
    <div class="wrap">
      <h3 class="sub" style="margin-top:0">Что входит в «любой массаж»</h3>
      <ul class="svc">{services_list()}</ul>
    </div>
  </section>

  {cert_block(pre)}

  <section class="band" style="padding-top:0">
    <div class="wrap">
      <p class="k">Другие филиалы</p>
      <div class="others">{others}</div>
    </div>
  </section>
</main>
<div class="dock"><a class="btn lamp" href="{e(book)}" data-goal="book_dock">Записаться</a><a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
""" + footer(pre)


def gallery(b, pre):
    """Первый экран филиала: листалка «Как у нас внутри» из фото интерьера."""
    shots = [n for n in b["photos"] if not n.startswith(("master", "t-"))]
    slides = "".join(
        f'<figure class="slide">{pic(n, f"Как у нас внутри: центр массажа «Чувствуй», {b['name']}, фото {i + 1}", "100vw", lazy=i > 0, pre=pre)}</figure>'
        for i, n in enumerate(shots))
    dots = "".join(f'<button type="button" aria-label="Фото {i + 1}"{" aria-current=true" if i == 0 else ""}></button>' for i in range(len(shots)))
    return slides, dots, len(shots)


TECH = {t["id"]: t for t in D["techniques"]}


def chips_html(ids):
    return "".join(f'<button type="button" class="chip" aria-pressed="false" data-id="{x}">{e(TECH[x]["name"])}</button>' for x in ids)


def session_card(b, mins, pr, note, best=False, pre="../"):
    m = D["menu"][mins]
    first, regular = pr["first"], pr["regular"]
    price = first
    old = f'<s>{rub(pr["old"])}</s>' if pr.get("old") else ""
    tag = f'<em>{e(pr["tag"])}</em>' if pr.get("tag") else ""
    var = ' data-first="%s" data-regular="%s"' % (rub(first), rub(regular)) if first != regular else ""
    sid = f"s{mins}"
    if not m["face"]:
        groups = f'<div class="chips" data-g="body">{chips_html(m["body"])}</div>'
        hint = f"До {m['max']} техник. Массаж лица делаем в сеансах 50 и 100 минут."
    elif m["mix"]:
        groups = (f'<p class="g-l">Тело</p><div class="chips" data-g="body">{chips_html(m["body"])}</div>'
                  f'<p class="g-l">Лицо</p><div class="chips" data-g="face">{chips_html(m["face"])}</div>')
        hint = f"До {m['max']} техник, можно совместить тело и лицо."
    else:
        groups = (f'<div class="seg" role="tablist"><button type="button" role="tab" aria-selected="true" data-g="body">Тело</button>'
                  f'<button type="button" role="tab" aria-selected="false" data-g="face">Лицо</button></div>'
                  f'<div class="chips" data-g="body">{chips_html(m["body"])}</div><div class="chips" data-g="face" hidden>{chips_html(m["face"])}</div>')
        hint = f"До {m['max']} техник тела или до {m['max']} техник лица. Тело и лицо в одном сеансе не совмещаются."
    extra = ' best' if best else ''
    if b.get("dikidi"):
        acts = (f'<div class="s-acts"><a class="btn lamp s-online" href="https://dikidi.net/{b["dikidi"]["company"]}" target="_blank" rel="noopener" data-goal="dikidi_{mins}">Записаться онлайн</a>'
                f'<a class="btn line s-go" href="{e(book_link(b))}" data-goal="book_{mins}">Через администратора</a></div>')
    else:
        acts = f'<a class="btn lamp s-go" href="{e(book_link(b))}" data-goal="book_{mins}">Записаться на {mins} минут</a>'
    return f"""<div class="sess{extra}" data-mins="{mins}" data-branch="{e(b['name'])}" data-dur="{mins} минут" data-price="{rub(price)}"{var} data-max="{m['max']}" data-mix="{1 if m['mix'] else 0}">
        <div class="s-head"><b>{mins} минут</b><span class="s-p"><span class="pv">{rub(price)}</span>{old}</span></div>
        {f'<p class="s-tag">{tag}</p>' if tag else ''}
        <p class="s-note">{e(note)}</p>
        <button type="button" class="pick-btn" aria-expanded="false" aria-controls="{sid}"><span>Выберите массаж</span><i aria-hidden="true"></i></button>
        <div class="s-body" id="{sid}"><div>
          {groups}
          <p class="s-hint">{e(hint)}</p>
          <a class="more" href="{pre}massazh/">Подробнее о каждом массаже</a>
        </div></div>
        {acts}
      </div>"""


def quiz_data(b=None):
    t = {x["id"]: {"n": x["name"], "s": x["short"], "g": x["group"]} for x in D["techniques"]}
    menu = {k: {"max": v["max"], "mix": v["mix"], "ids": v["body"] + v["face"]} for k, v in D["menu"].items()}
    br = [{"slug": b["slug"], "name": b["name"], "menu": bool(b.get("menu"))} for b in B]
    return '<script type="application/json" id="cvdata">' + json.dumps({"t": t, "menu": menu, "br": br, "dk": (b or {}).get("dikidi")}, ensure_ascii=False).replace("</", "<\\/") + "</script>"


def quiz_modal(slug):
    return f"""<div class="qmodal" hidden role="dialog" aria-modal="true" aria-label="Тест: какой массаж нужен именно вам">
  <div class="qm-in">
    <button type="button" class="qm-x" aria-label="Закрыть тест"></button>
    <p class="k">Тест, 4 вопроса</p>
    <div class="quiz" data-branch="{slug}" data-modal="1">
      <div class="q-intro" hidden><button type="button" class="q-start" hidden></button></div>
      <div class="q-run"></div>
      <div class="q-res" hidden></div>
    </div>
  </div>
</div>
"""


def quiz_block(slug="", dark=False):
    cls = "band quizband dark" if dark else "band quizband"
    return f"""<section class="{cls}" id="test">
    <div class="wrap quiz" data-branch="{slug}">
      <div class="q-intro">
        <p class="k">Тест, 4 вопроса</p>
        <h2 class="h">Какой массаж нужен именно вам</h2>
        <p class="lead">Ответьте на четыре коротких вопроса, и мы подскажем технику и длительность сеанса.</p>
        <button type="button" class="btn lamp q-start">Пройти тест</button>
      </div>
      <div class="q-run" hidden></div>
      <div class="q-res" hidden></div>
    </div>
  </section>"""


def branch_menu(b):
    pre = "../"
    book = book_link(b)
    lead = rub(b["lead_price"])
    facts = [f"<li><b>{e(b['address'])}</b>{(' · ' + e(b['address_note'])) if b['address_note'] else ''}</li>"]
    if b["hours"]:
        facts.append(f"<li>{e(b['hours'])}</li>")
    if b["rating"]:
        facts.append(f"<li>Рейтинг <b>{e(b['rating'])}</b> на Яндекс Картах, {plural(b['reviews'], 'оценка', 'оценки', 'оценок')}</li>")
    slides, dots, n = gallery(b, pre)
    if b.get("sess_prices"):
        sp = b["sess_prices"]
    else:
        flat = {r["label"].split()[0]: r["price"] for r in b["price_rows"]}
        sp = {k: {"first": v, "regular": v} for k, v in flat.items()}
    price = {k: v["regular"] for k, v in sp.items()}
    price["30"] = min(sp["30"]["first"], sp["30"]["regular"])
    m = D["menu"]
    cards = (session_card(b, "30", sp["30"], m["30"]["note"])
             + session_card(b, "50", sp["50"], m["50"]["note"])
             + session_card(b, "100", sp["100"], m["100"]["note"] + ". Выгоднее двух сеансов по 50 минут.", best=True))
    has_first = any(v["first"] != v["regular"] for v in sp.values())
    visit = ""
    if has_first:
        visit = """<div class="visit"><p>Вы у нас впервые?</p><div class="vseg" role="group" aria-label="Вы у нас впервые?">
          <button type="button" aria-pressed="true" data-v="first">Да, первый визит</button><button type="button" aria-pressed="false" data-v="regular">Уже были у нас</button></div>
          <p class="v-note">Для первого визита особая цена на 50 минут.</p></div>"""
    spp = ""
    SP = b.get("spa_programs")
    if SP and SP.get("publish", True):  # publish: false прячет блок, тексты остаются в data.json
        def spp_card(x):
            prices = "".join(f'<div class="spp-o"><span>{e(o[0])}</span><b>{rub(o[1])}</b></div>' for o in x["opts"])
            txt = f'СПА-программа «{x["name"]}», {x["who"]}, ' + " или ".join(f'{o[0]} ({rub(o[1])})' for o in x["opts"])
            return (f'<article class="spp-c"><p class="spp-w">{e(x["who"])}</p><h3>{e(x["name"])}</h3><div class="spp-ps">{prices}</div>'
                    f'<details class="spp-d"><summary>Что входит</summary><p class="spp-t">{e(x["text"])}</p></details>'
                    + (f'<a class="btn lamp" href="https://dikidi.net/{b["dikidi"]["company"]}?p=2.pi-ssm-sd&amp;s={x["dk"]}" target="_blank" rel="noopener" data-goal="dikidi_spp">Записаться онлайн</a>'
                       f'<a class="btn line" href="{e(book)}" data-goal="book_spp" data-text="{e(txt)}">Через администратора</a>' if x.get("dk") and b.get("dikidi") else
                       f'<a class="btn milk" href="{e(book)}" data-goal="book_spp" data-text="{e(txt)}">Записаться через администратора</a>')
                    + '</article>')
        spp = f"""<section class="band spa-band" id="spa">
    <div class="wrap spp">
      <p class="spp-new">Новинка</p>
      <h2 class="h">СПА-программы: время только для себя</h2>
      <p class="lead">{e(SP["lead"])}</p>
      <div class="spp-g">{"".join(spp_card(x) for x in SP["items"])}</div>
    </div>
  </section>"""
    soon = "".join(f'<div class="spa soon"><div><b>{e(x["title"])}</b><span>{e(x["text"])}</span></div><span class="soon-tag">Скоро</span></div>' for x in b.get("soon") or [])
    happy = ""
    h = b.get("happy")
    if h:
        txt = f"Счастливые часы, {h['mins']} минут, с {h['from']} до {h['to']} ({rub(h['price'])})"
        online = ""
        if b.get("dikidi") and h.get("dk"):
            online = f'<a class="btn lamp" href="https://dikidi.net/{b["dikidi"]["company"]}?p=2.pi-ssm-sd&amp;s={h["dk"]}" target="_blank" rel="noopener" data-goal="dikidi_happy">Записаться онлайн</a>'
        happy = f"""<div class="happy">
        <div class="h-tx"><p class="h-k">Счастливые часы</p>
          <p class="h-t">Каждый день с {h['from']} до {h['to']}</p>
          <p class="h-s">Любой массаж {h['mins']} минут для тех, кто уже был у нас</p></div>
        <div class="h-p"><b>{rub(h['price'])}</b><s>{rub(h['old'])}</s></div>
        <div class="h-a">{online}<a class="btn line" href="{e(book)}" data-goal="book_happy" data-text="{e(txt)}">Через администратора</a></div>
      </div>"""
    women = ""
    if b.get("women_only"):
        names = ", ".join(b["women_only"])
        one = len(b["women_only"]) == 1
        women = (f'<p class="w-note"><b>{e(names)}</b> {"принимает" if one else "принимают"} только девушек. '
                 f'Остальные мастера работают со всеми. При онлайн-записи мужчинам лучше выбрать конкретного мастера, а не «Любой специалист».</p>')
    passes = ""
    if b.get("passes"):
        groups = []
        for g in b["passes"]:
            mins = g["title"].split(",")[1].split()[0]
            single = sp[mins]["regular"]
            rows = "".join(
                f'<li><div><b>{sessions(i["n"])}</b><span>{rub(round(i["price"] / i["n"]))} за сеанс</span></div>'
                f'<div class="p-r"><b>{rub(i["price"])}</b><small>экономия {rub(single * i["n"] - i["price"])}</small></div>'
                f'<a class="btn lamp sm" href="{e(book)}" data-goal="pass_{mins}_{i["n"]}" data-text="абонемент {mins} минут, {sessions(i["n"])} ({rub(i["price"])})">Купить</a></li>' for i in g["items"])
            groups.append(f'<div class="pass"><h3>{mins} минут</h3><p class="p-base">Разовый визит {rub(single)}</p><ul>{rows}</ul></div>')
        offers = "".join(f"<li>{e(o)}</li>" for o in b["offers"])
        passes = f"""<section class="band" id="passes">
    <div class="wrap">
      <p class="k">Абонементы</p>
      <h2 class="h">Ходите регулярно? Так выгоднее</h2>
      <p class="lead">Абонемент на несколько сеансов одной длительности. Массаж в каждый визит можно выбирать заново.</p>
      <div class="passes">{''.join(groups)}</div>
      {f'<ul class="offers big">{offers}</ul>' if offers else ''}
    </div>
  </section>"""
    spa = ""
    dk = b.get("dikidi") or {}
    spa_id = dk.get("s", {}).get("spa")
    spa_online = f'<a class="btn lamp" href="https://dikidi.net/{dk["company"]}?p=2.pi-ssm-sd&amp;s={spa_id}" target="_blank" rel="noopener" data-goal="dikidi_spa">Записаться онлайн</a>' if spa_id else ""
    if b.get("spa"):
        spa = f"""<div class="spa"><div><b>SPA для лица Baby face</b><span>1,5 часа ухода за лицом</span></div><span class="s-p">{rub(b['spa'])}</span>{spa_online}<a class="btn ink" href="{e(book)}" data-goal="book_spa" data-text="SPA для лица Baby face, 1,5 часа ({rub(b['spa'])})">{"Через администратора" if spa_online else "Записаться"}</a></div>"""
    others = "".join(f'<a href="{pre}{o["slug"]}/"><b>{e(o["name"])}</b><span>{e(o["address"])}</span></a>' for o in B if o is not b)
    title = f"{b['h1']}, {b['address']}: цены от {rub(min(price.values()))}, запись онлайн | Чувствуй"
    desc = f"Центр массажа «Чувствуй» {where(b)}, {b['address']}. Любой массаж по одной цене: 30 минут {rub(price['30'])}, 50 минут {rub(price['50'])}, 100 минут {rub(price['100'])}. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Ежедневно 10:00–22:00, запись онлайн."
    faq = branch_faq(b)
    extra = lds(branch_ld(b), faq_ld(faq), crumbs_ld([("Главная", "/"), (b["h1"], f"/{b['slug']}/")]))
    quiz_btn = '<button type="button" class="q-open" data-goal="quiz_open"><span>Не знаете, что выбрать?</span><b>Пройдите тест</b><i aria-hidden="true"></i></button>'
    if spp:  # есть СПА-программы: на первом экране новинка, тест уходит вниз страницы
        hero_pill = '<a class="q-open" href="#spa" data-goal="to_spa"><span>Новинка:</span><b>СПА-программы</b><i aria-hidden="true"></i></a>'
        quiz_low = f'<section class="band dark quiz-low"><div class="wrap"><p class="k">Какой массаж выбрать</p>{quiz_btn}</div></section>'
    else:
        hero_pill, quiz_low = quiz_btn, ""
    return head(title, desc, f"/{b['slug']}/", pre, extra, image=b['cover']) + '<body class="branch-page">\n' + loader(pre) + header(pre, b["slug"], "#sess", "book_header") + f"""<main>
  <section class="bhero gal" aria-label="Как у нас внутри">
    <div class="slides" style="view-transition-name:ph-{b['slug']}" tabindex="0">{slides}</div>
    <div class="in">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <p class="gal-k"><span>Как у нас внутри</span><span class="cnt"><b>1</b> / {n}</span><span class="gal-hint">листайте фото<i aria-hidden="true"></i><i aria-hidden="true"></i></span></p>
      <h1>{e(b['h1'])}</h1>
      <ul class="facts">{''.join(facts)}</ul>
      {hero_pill}
      <div class="row">
        <a class="btn lamp" href="#sess" data-goal="to_sess">Выбрать массаж</a>
        <a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a>
        <a class="btn line" href="{e(S['whatsapp'])}" data-goal="write">Написать</a>
        <a class="btn line" href="{e(maps_link(b))}" data-goal="route">Маршрут</a>
      </div>
    </div>
    <div class="gal-nav"><button type="button" class="prev" aria-label="Предыдущее фото"></button><div class="dots">{dots}</div><button type="button" class="next" aria-label="Следующее фото"></button></div>
  </section>

  <section class="band dark" id="sess" data-visit="first">
    <div class="wrap">
      <p class="k">Запись</p>
      <h2 class="h">Выберите время и массаж</h2>
      {visit}
      {women}
      <div class="sessions">{cards}</div>
      {happy}
      {spa}
      {soon}
      <p class="pd-note">Онлайн-запись проходит в сервисе DIKIDI, запись через администратора в WhatsApp, Telegram или MAX. Как мы обрабатываем данные: <a href="{pre}privacy/">политика обработки персональных данных</a>.</p>
    </div>
  </section>

  {spp}

  {passes}

  {cert_block(pre, b)}

  {quiz_low}

  {faq_html(faq, "Частые вопросы о массаже " + where(b))}

  <section class="band" style="padding-top:clamp(40px,6vw,72px)">
    <div class="wrap">
      <p class="k">Виды массажа</p>
      <div class="tlinks">{"".join(f'<a href="{pre}{b["slug"]}/{TECH_SLUG[t["id"]]}/">{e(tech_title(t))} {e(where(b))}</a>' for t in D["techniques"])}</div>
      <p class="k" style="margin-top:28px">Другие филиалы</p>
      <div class="others">{others}</div>
    </div>
  </section>
</main>
<div class="dock"><a class="btn lamp" href="#sess" data-goal="book_dock">Записаться</a><a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
""" + quiz_modal(b['slug']) + cert_modal(b) + quiz_data(b) + footer(pre, b['slug'])


def massage_page():
    pre = "../"
    menu = D["menu"]

    def durs(t):
        return [k for k, v in menu.items() if t["id"] in v["body"] + v["face"]]

    def pair_html(t):
        out = []
        for pid in t["pairs"]:
            p = TECH[pid]
            only100 = p["group"] != t["group"]
            out.append(f'<a href="#{pid}">{e(p["name"])}</a>' + (' <small>в сеансе 100 минут</small>' if only100 else ''))
        return "".join(f"<li>{x}</li>" for x in out)

    def art(t):
        d = durs(t)
        return f"""<article class="tech" id="{t['id']}">
        <div class="ph">{pic(t['img'], t['name'], "(max-width:900px) 100vw, 40vw", pre=pre)}</div>
        <div class="tx">
          <h3><a href="{TECH_SLUG[t['id']]}/">{e(t['name'])}</a></h3>
          <p class="t-short">{e(t['short'])}</p>
          <p>{e(t['long'])}</p>
          <dl>
            <dt>Кому подойдёт</dt><dd>{e(t['for'])}</dd>
            <dt>Ощущения</dt><dd>{e(t['feel'])}</dd>
            <dt>Длительность</dt><dd>{', '.join(x + ' минут' for x in d)}</dd>
          </dl>
          <p class="pairs-l">Хорошо сочетается с</p>
          <ul class="pairs">{pair_html(t)}</ul>
          <p><a class="t-more" href="{TECH_SLUG[t['id']]}/">Подробнее, цены и запись<i aria-hidden="true"></i></a></p>
        </div>
      </article>"""

    body = [t for t in D["techniques"] if t["group"] == "body"]
    face = [t for t in D["techniques"] if t["group"] == "face"]
    nav = "".join(f'<a href="#{t["id"]}">{e(t["name"])}</a>' for t in D["techniques"])
    combos = [("Антицеллюлитный", "Медовый", "для подтянутой кожи бёдер и ягодиц"),
              ("Лимфодренажный", "Антицеллюлитный", "меньше отёков и более гладкая кожа"),
              ("Спортивный", "Массаж спины и шеи", "когда забиты спина и плечи"),
              ("Расслабляющий", "Массаж головы", "полностью выключиться и отдохнуть"),
              ("Массаж лица классический", "Массаж лица лимфодренажный", "свежее лицо и чёткий овал")]
    combo_html = "".join(f"<li><b>{e(a)} + {e(c)}</b><span>{e(w)}</span></li>" for a, c, w in combos)
    branches = "".join(f'<a class="place" href="{pre}{b["slug"]}/"><div class="ph">{pic(b["cover"], "Центр массажа «Чувствуй», " + b["name"], "(max-width:900px) 100vw, 33vw", pre=pre)}</div>'
                       f'<div class="tx"><h3>{e(b["name"])}</h3><span class="addr">{e(b["address"])}</span><span class="go">Цены и запись</span></div></a>' for b in B)
    title = "Виды массажа: антицеллюлитный, лимфодренажный, спортивный, массаж лица. Цены | Чувствуй"
    desc = "Спортивный, лимфодренажный, антицеллюлитный, медовый, расслабляющий, массаж лица. Кому подходит каждая техника, ощущения и удачные сочетания. Тест: какой массаж нужен вам."
    return head(title, desc, "/massazh/", pre, lds(crumbs_ld([("Главная", "/"), ("Виды массажа", "/massazh/")])), image="hands") + '<body class="mpage">\n' + loader(pre) + header(pre, "massazh", "#branches", "book_header") + f"""<main>
  <section class="mhero">
    <div class="wrap">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <h1>Виды массажа</h1>
      <p class="lead">Чем отличаются техники, кому какая подходит и как их совмещать в одном сеансе.</p>
      <div class="row"><a class="btn lamp" href="#test">Пройти тест: какой массаж нужен вам</a></div>
      <nav class="mnav" aria-label="Техники">{nav}</nav>
    </div>
  </section>

  <section class="band" id="rules">
    <div class="wrap">
      <p class="k">Как совмещать</p>
      <h2 class="h">Правила сеанса</h2>
      <div class="rules">
        <div><b>30 минут</b><p>Только массаж тела, до двух техник. На массаж лица за это время не хватает.</p></div>
        <div><b>50 минут</b><p>Массаж тела или массаж лица, до двух техник. Тело и лицо в одном сеансе не совмещаются.</p></div>
        <div><b>100 минут</b><p>До трёх техник, можно совместить тело и лицо. Например, спортивный, массаж головы и массаж лица.</p></div>
        
      </div>
      <h3 class="sub">Удачные сочетания</h3>
      <ul class="combos">{combo_html}</ul>
    </div>
  </section>

  <section class="band" style="padding-top:0">
    <div class="wrap">
      <h2 class="h">Массаж тела</h2>
      <div class="techs">{''.join(art(t) for t in body)}</div>
      <h2 class="h" style="margin-top:clamp(48px,7vw,88px)">Массаж лица</h2>
      <div class="techs">{''.join(art(t) for t in face)}</div>
      <div class="spa-note"><b>SPA для лица Baby face</b><p>Отдельная процедура ухода за лицом на 1,5 часа. Есть в филиалах: {e(", ".join(x["name"] for x in B if x.get("spa")))}.</p></div>
    </div>
  </section>

  <section class="band contra">
    <div class="wrap">
      <p class="k">Важно знать</p>
      <h2 class="h">Когда массаж лучше перенести</h2>
      <p class="lead">Массаж не проводят при повышенной температуре, острых воспалениях и заболеваниях кожи в зоне массажа. При беременности, варикозе и хронических заболеваниях посоветуйтесь с врачом и предупредите администратора при записи.</p>
    </div>
  </section>

  {quiz_block("", dark=True)}

  <section class="band places" id="branches">
    <div class="wrap">
      <p class="k">Запись</p>
      <h2 class="h">Выберите филиал</h2>
      <div class="grid">{branches}</div>
    </div>
  </section>
</main>
""" + quiz_data() + footer(pre)


OPS = D["operators"]


def op_for(slug):
    return next(o for o in OPS if slug in o["branches"])


def op_req(o):
    parts = [e(o["name"])]
    if o["inn"]:
        parts.append(f"ИНН {e(o['inn'])}")
    if o["ogrnip"]:
        parts.append(f"ОГРНИП {e(o['ogrnip'])}")
    if o["address"]:
        parts.append(f"адрес: {e(o['address'])}")
    return ", ".join(parts)


def op_contact(o):
    c = []
    if o["email"]:
        c.append(f'электронная почта <a href="mailto:{e(o["email"])}">{e(o["email"])}</a>')
    c.append(f'телефон <a href="tel:{S["phone"]}">{S["phone_text"]}</a>')
    return ", ".join(c)


def branches_of(o):
    return ", ".join(f"{b['name']} ({b['address']})" for b in B if b["slug"] in o["branches"])


def doc_page(slug, title, h1, lead, body, pre="../"):
    return head(f"{title} | Чувствуй", lead, f"/{slug}/", pre) + '<body class="docpage">\n' + loader(pre) + header(pre, None, f"{pre}#choose", "book_header") + f"""<main>
  <section class="mhero">
    <div class="wrap">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <h1>{e(h1)}</h1>
      <p class="lead">{e(lead)}</p>
    </div>
  </section>
  <section class="band">
    <div class="wrap doc">{body}</div>
  </section>
</main>
""" + footer(pre)


def privacy_page():
    ops = "".join(f"<li><b>{op_req(o)}</b>: филиалы {e(branches_of(o))}.</li>" for o in OPS)
    contacts = "".join(f"<li>{e(o['short'])}: {op_contact(o)}.</li>" for o in OPS)
    body = f"""
<p class="doc-date">Редакция от {S['policy_date']}</p>
<h2>1. Кто обрабатывает данные</h2>
<p>Политика действует для сайта центров массажа «Чувствуй» и составлена по Федеральному закону от 27.07.2006 № 152-ФЗ «О персональных данных». Оператором данных является предприниматель, который ведёт филиал, выбранный посетителем:</p>
<ul>{ops}</ul>
<p>Если посетитель не выбрал филиал, оператором считается ИП Афанасьева Р. А.</p>

<h2>2. Какие данные мы обрабатываем</h2>
<ul>
<li>имя и фамилия;</li>
<li>номер телефона и адрес электронной почты;</li>
<li>сведения о записи: филиал, услуга, дата и время, пожелания к массажу;</li>
<li>сведения о покупке подарочных сертификатов и абонементов: номер, сумма или количество процедур, дата, имя получателя сертификата;</li>
<li>технические данные, если посетитель не отказался от Яндекс Метрики: IP-адрес, сведения о браузере и устройстве, действия на сайте.</li>
</ul>
<p>Мы не обрабатываем специальные категории данных (о здоровье, убеждениях и т. п.) и биометрические данные. Если для массажа важны противопоказания, о них лучше сообщить мастеру лично.</p>

<h2>3. Зачем</h2>
<ul>
<li>запись на услуги и напоминания о визите;</li>
<li>связь с клиентом по его обращению;</li>
<li>продажа, выдача и учёт подарочных сертификатов и абонементов, отправка сертификата покупателю;</li>
<li>исполнение договора оказания услуг, выдача кассовых чеков, бухгалтерский и налоговый учёт;</li>
<li>статистика посещаемости сайта, только с согласия посетителя.</li>
</ul>

<h2>4. На каком основании</h2>
<p>Согласие субъекта персональных данных, исполнение договора, стороной которого является субъект, и исполнение обязанностей оператора по закону (например, о применении контрольно-кассовой техники).</p>

<h2>5. Что мы делаем с данными</h2>
<p>Сбор, запись, систематизация, накопление, хранение, уточнение, извлечение, использование, передача (предоставление, доступ), блокирование, удаление и уничтожение, с использованием средств автоматизации и без них. Запись, хранение и систематизация данных граждан России ведутся в базах данных на территории Российской Федерации.</p>

<h2>6. Кому передаются данные</h2>
<p>Данные передаются только для целей из раздела 3 и только тем, кто помогает их достичь:</p>
<ul>
<li>сервису онлайн-записи DIKIDI, когда посетитель записывается онлайн;</li>
<li>банку и платёжному сервису при оплате на сайте, а также оператору фискальных данных для выдачи чека;</li>
<li>сервису статистики Яндекс Метрика (ООО «Яндекс», серверы в России): обезличенные сведения о посещениях и действиях на сайте. От Метрики можно отказаться кнопкой «Отказаться» в окне о cookie;</li>
<li>администратору филиала, когда посетитель пишет в мессенджер. Мессенджер посетитель выбирает сам, переписка в нём регулируется правилами мессенджера.</li>
</ul>
<p>Данные не продаются и не передаются для рекламы третьих лиц.</p>

<h2>7. Сколько хранятся</h2>
<p>До достижения целей обработки или до отзыва согласия. Сведения о платежах хранятся столько, сколько требует налоговое и бухгалтерское законодательство. После этого данные удаляются или обезличиваются.</p>

<h2>8. Права посетителя</h2>
<p>Посетитель может узнать, какие его данные обрабатываются, потребовать их уточнить, заблокировать или удалить, а также отозвать согласие. Для этого достаточно написать или позвонить оператору (раздел 10). Ответ даётся в течение 10 рабочих дней. Посетитель также вправе обратиться в Роскомнадзор.</p>

<h2>9. Файлы cookie</h2>
<p>Сайт использует только необходимые для работы файлы cookie и хранилище браузера (например, чтобы не показывать экран загрузки при переходе между страницами). Также подключён сервис статистики Яндекс Метрика. Он помогает понять, какие разделы сайта удобны, а где посетители путаются. При первом визите сайт сообщает об этом в окне о cookie. Кнопка «Отказаться» отключает Метрику на следующих страницах и при следующих визитах. Передумать можно, очистив данные сайта в браузере: сайт спросит снова.</p>

<h2>10. Контакты для обращений</h2>
<ul>{contacts}</ul>
<p>Согласие на обработку данных оформлено отдельным документом: <a href="../soglasie/">Согласие на обработку персональных данных</a>.</p>
"""
    return doc_page("privacy", "Политика обработки персональных данных", "Политика обработки персональных данных",
                    "Как центры массажа «Чувствуй» собирают, используют и защищают персональные данные посетителей сайта.", body)


def consent_page():
    ops = "".join(f"<li>{op_req(o)}, если выбран филиал: {e(branches_of(o))};</li>" for o in OPS)
    body = f"""
<p class="doc-date">Редакция от {S['policy_date']}</p>
<p>Отмечая галочку согласия в форме на сайте центров массажа «Чувствуй», я свободно, своей волей и в своём интересе даю согласие на обработку моих персональных данных оператору:</p>
<ul>{ops}</ul>
<h2>Какие данные</h2>
<p>Имя и фамилия, номер телефона, адрес электронной почты, сведения о записи и пожеланиях к услуге, сведения о покупке сертификата или абонемента, имя получателя сертификата.</p>
<h2>Для чего</h2>
<p>Запись на услуги, связь со мной по моему обращению, оформление, оплата, отправка и учёт подарочного сертификата или абонемента, исполнение договора оказания услуг.</p>
<h2>Что можно делать с данными</h2>
<p>Сбор, запись, систематизация, накопление, хранение, уточнение, извлечение, использование, передача (предоставление, доступ) сервису онлайн-записи и платёжному сервису для указанных целей, блокирование, удаление и уничтожение, с использованием средств автоматизации и без них.</p>
<h2>Срок и отзыв</h2>
<p>Согласие действует до достижения целей обработки, но не дольше 3 лет с момента его предоставления. Я могу отозвать согласие в любой момент, написав или позвонив оператору: {op_contact(OPS[0])}. После отзыва оператор прекращает обработку и уничтожает данные в течение 30 дней, кроме данных, которые нужно хранить по закону.</p>
<p>Подробнее о том, как обрабатываются данные: <a href="../privacy/">Политика обработки персональных данных</a>.</p>
"""
    return doc_page("soglasie", "Согласие на обработку персональных данных", "Согласие на обработку персональных данных",
                    "Текст согласия, которое посетитель даёт, отмечая галочку в форме на сайте.", body)


def consent_box(pre, gid):
    """Галочка согласия для любой формы: кнопка отправки неактивна, пока галочка не отмечена."""
    return (f'<label class="consent"><input type="checkbox" data-consent="{gid}"><span>Я даю <a href="{pre}soglasie/" target="_blank">согласие на обработку персональных данных</a> '
            f'и ознакомлен(а) с <a href="{pre}privacy/" target="_blank">политикой обработки персональных данных</a></span></label>')


def wheel_demo(slug):
    """Призы для демо-режима (?demo=1): берём из server/cabinet/index.py, чтобы владельцы видели механику до запуска."""
    src = open("server/cabinet/index.py", encoding="utf-8").read()
    ns = {}
    exec(src[src.index("WHEEL_DEFAULT = {"):src.index("WHEEL_BRANCHES")], ns)
    w = ns["WHEEL_DEFAULT"]
    pr = lambda k: [{"n": p["name"], "w": p["weight"], "now": bool(p.get("now"))} for p in w[k]]
    return {"prizes": pr(slug), "site": pr("site"), "letter": w["letters"][slug], "valid_until": w["valid_until"], "spin_until": w["spin_until"]}


def wheel_page(b):
    """Новогоднее колесо подарков филиала: сюда ведёт QR в салоне (/podarok/<филиал>/) и окно на сайте (?site=1).
    Призы и шансы на сервере (index.py, WHEEL_DEFAULT или settings.json → wheel). Скрипт: assets/wheel.js."""
    pre = "../../"
    cfg = {"api": S.get("cabinet_api", ""), "b": b["slug"], "name": b["name"], "address": b["address"],
           "dikidi": f"https://dikidi.net/{b['dikidi']['company']}", "demo": wheel_demo(b["slug"])}
    return f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="robots" content="noindex, nofollow">
<title>Новогоднее колесо подарков | Чувствуй {e(b['name'])}</title>
<link rel="icon" href="{pre}favicon.ico">
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
{metrika()}
</head><body class="wh">
<div class="wh-snow" aria-hidden="true"></div>
<main class="wh-wrap">
  <p class="wh-k">Чувствуй · {e(b['name'])}</p>
  <h1>Новогоднее колесо подарков</h1>
  <p class="wh-lead wh-l-salon">Спасибо, что пришли к нам. Крутите колесо: подарок гарантирован, забрать его можно в следующий визит.</p>
  <p class="wh-lead wh-l-site" hidden>На сайте колесо дарит скидку 5% на любую услугу, и на первый визит тоже. Остальные подарки разыгрываются в салоне: приходите на любую процедуру до 30.12.2026 и крутите колесо ещё раз.</p>
  <div class="wh-stage">
    <div class="wh-pin" aria-hidden="true"></div>
    <canvas class="wh-wheel" width="720" height="720" aria-label="Колесо подарков"></canvas>
  </div>
  <form class="wh-form" novalidate>
    <label class="c-l" for="wh-phone">Ваш номер телефона</label>
    <input id="wh-phone" class="c-in-f" type="tel" inputmode="tel" autocomplete="tel" placeholder="+7 900 000-00-00">
    <p class="c-hint">С одного номера можно крутить один раз. По номеру мастер узнает ваш подарок.</p>
    {consent_box(pre, "wh")}
    <button type="submit" class="btn lamp wh-go" data-needs-consent="wh">Крутить колесо</button>
    <p class="mk-err wh-err" role="alert"></p>
  </form>
  <section class="wh-res" hidden>
    <p class="wh-k">Ваш подарок</p>
    <h2 class="wh-prize"></h2>
    <p class="wh-code"></p>
    <p class="wh-how"></p>
    <div class="wh-btns">
      <a class="btn lamp wh-book" target="_blank" rel="noopener">Записаться онлайн</a>
      <button type="button" class="btn line wh-copy">Скопировать код</button>
    </div>
    <p class="c-hint wh-copied" hidden>Код скопирован. При онлайн-записи вставьте его в поле «Комментарий».</p>
  </section>
  <p class="wh-foot"><a href="{pre}{b['slug']}/">Цены и запись: {e(b['name'])}</a> · <a href="{pre}privacy/">Политика ПД</a></p>
</main>
<script>window.CV_WHEEL={json.dumps(cfg, ensure_ascii=False)};</script>
<script src="{pre}assets/app.js?v={VER}" defer></script>
<script src="{pre}assets/wheel.js?v={VER}" defer></script>
</body></html>"""


PR = D.get("promo", {})


def dmy(iso):
    return f"{iso[8:10]}.{iso[5:7]}"


def promo_flag():
    """Включает плашку акции на страницах филиалов (app.js), когда promo.live."""
    if not PR.get("live"):
        return ""
    return f"<script>window.CV_PROMO={json.dumps('До ' + dmy(PR['to']) + ' каждому гостю подарок: чай для ванны или чайный набор на выбор.', ensure_ascii=False)};</script>"


def med_block(pre, kind):
    """Медитации под ситуацию. Пока файла нет, пункт показывает «скоро»."""
    items = ""
    for m in PR.get("meditations", []):
        if m.get("file"):
            items += f'<li><button type="button" class="md-play" data-src="{e(m["file"]) if m["file"].startswith("http") else pre + "audio/" + e(m["file"])}" data-goal="med_{m["id"]}"><b>{e(m["title"])}</b><span>{e(m["sub"])}</span></button></li>'
        else:
            items += f'<li><div class="md-play soon"><b>{e(m["title"])}</b><span>{e(m["sub"])}</span><em>Появится {dmy(PR["from"])}</em></div></li>'
    return f"""<section class="band" id="med">
  <div class="wrap narrow">
    <p class="kicker">Медитации</p>
    <h2>Выберите, что сейчас нужно</h2>
    <p>Наденьте наушники или включите тихо. Каждая медитация около 3 минут.</p>
    <ul class="md-list">{items}</ul>
    <audio class="md-audio" controls preload="none" hidden></audio>
  </div>
</section>"""


def gift_page(kind):
    """Лендинг подарка: сюда ведёт QR на карточке в подарке. ?f=<филиал> пишется в Метрику."""
    g = PR["gifts"][kind]
    pre = "../../"
    steps = "".join(f"<li>{e(x)}</li>" for x in g["ritual"])
    br = "".join(f'<a class="btn line" href="{pre}{b["slug"]}/" data-goal="gift_book">{e(b["name"])}</a>' for b in B)
    other = "chay" if kind == "vanna" else "vanna"
    return head(f"{g['title']} | Чувствуй", g["lead"], f"/podarok/{kind}/", pre, noindex=True) + f"""<body class="docpage gift">
{loader(pre)}{header(pre, None, f"{pre}#places", "book_header")}<main>
  <section class="mhero">
    <div class="wrap">
      <p class="kicker">Новогодний подарок от «Чувствуй»</p>
      <h1>{e(g['title'])}</h1>
      <p class="lead">{e(g['lead'])}</p>
      <a class="btn lamp" href="#med" data-goal="gift_med">К медитациям</a>
    </div>
  </section>
  <section class="band">
    <div class="wrap narrow doc">
      <h2>Зачем этот подарок</h2>
      <p>{e(g['why'])}</p>
      <h2>Ваш ритуал на вечер</h2>
      <ol class="gift-steps">{steps}</ol>
    </div>
  </section>
{med_block(pre, kind)}
  <section class="band">
    <div class="wrap narrow doc">
      <h2>Конкурс «Отпусти год»</h2>
      <p>{"Год был непростой? Выговоритесь голосом или прокричите всё, что накопилось. Слышит только ИИ, запись нигде не хранится. Конкурс завершён, победители определены." if voice_closed() else f"Год был непростой? Расскажите об этом голосом, сбросьте всё, что накопилось. До {dmy(PR['contest_to'])} мы разыгрываем массаж среди участников."}</p>
      <a class="btn lamp" href="../golos/" data-goal="gift_contest">{"Выговориться" if voice_closed() else "Участвовать"}</a>
      <h2>Состав и меры предосторожности</h2>
      <p>{e(g['composition'])}</p>
      <p>{e(g['care'])}</p>
      <h2>Когда захочется ещё</h2>
      <p>Мы рядом. Выберите свой филиал, там цены и онлайн-запись.</p>
      <div class="gift-br">{br}</div>
    </div>
  </section>
</main>
""" + footer(pre)


def spa_page():
    """Лендинг набора «Ритуал домашнего SPA»: сюда ведёт QR на вкладыше в каждом пакетике (/spa/?f=card). Закрыт от поиска."""
    g = PR["spa"]
    pre = "../"
    steps = "".join(f"<li>{e(x)}</li>" for x in g["ritual"])
    br = "".join(f'<a class="btn line" href="{pre}{b["slug"]}/" data-goal="spa_book">{e(b["name"])}</a>' for b in B)
    contest = f'<a class="btn lamp" href="{pre}podarok/golos/" data-goal="spa_contest">{"Выговориться" if voice_closed() else "Участвовать"}</a>'
    return head(f"{g['title']} | Чувствуй", g["lead"], "/spa/", pre, noindex=True) + f"""<body class="docpage gift">
{loader(pre)}{header(pre, None, f"{pre}#places", "book_header")}<main>
  <section class="mhero">
    <div class="wrap">
      <p class="kicker">Новогодний подарок от «Чувствуй»</p>
      <h1>{e(g['title'])}</h1>
      <p class="lead">{e(g['lead'])}</p>
      <a class="btn lamp" href="#med" data-goal="spa_med">К медитациям</a>
    </div>
  </section>
  <section class="band">
    <div class="wrap narrow doc">
      <h2>Ваш ритуал на вечер</h2>
      <ol class="gift-steps">{steps}</ol>
    </div>
  </section>
{med_block(pre, "spa")}
  <section class="band">
    <div class="wrap narrow">
      <div class="spa-promo">
        <p class="kicker">{"Конкурс завершён" if voice_closed() else f"Акция до {dmy(PR['contest_to'])}"}</p>
        <h2>«Отпусти этот год»</h2>
        <p>{"Выговоритесь или громко прокричите всё, что накопилось за 2026-й, прямо на сайте. Победители рейтинга уже определены, а выговориться можно и сейчас." if voice_closed() else "Выговоритесь или громко прокричите всё, что накопилось за 2026-й, прямо на сайте. Каждое сказанное слово приносит балл. Самым уставшим дарим массаж: 100, 50 и 30 минут."}</p>
        <p>Анонимно: запись слышит только ИИ, она нигде не хранится.</p>
        {contest}
      </div>
    </div>
  </section>
  <section class="band">
    <div class="wrap narrow doc">
      <h2>Состав чая для ванны</h2>
      <ul>{"".join(f"<li><b>{e(n)}:</b> {e(c)}</li>" for n, c in g.get("blends", []))}</ul>
      <p>{e(g['composition'])}</p>
      <h2>{e(g['tea']['name'])}</h2>
      <p>{e(g['tea']['lead'])}</p>
      <p>{e(g['tea']['comp'])}</p>
      <h2>Меры предосторожности</h2>
      <p>{e(g['care'])}</p>
      <h2>Когда захочется ещё</h2>
      <p>Мы рядом. Выберите свой филиал, там цены и онлайн-запись.</p>
      <div class="gift-br">{br}</div>
    </div>
  </section>
</main>
""" + footer(pre)


def promo_page():
    """Публичная страница акции: /novyy-god/. Ссылки с баннера, Карт, 2ГИС, рассылки."""
    pre = "../"
    br = "".join(f'<a class="btn line" href="{pre}{b["slug"]}/" data-goal="promo_branch">{e(b["name"])}: {e(b["address"])}</a>' for b in B)
    gv, gc = PR["gifts"]["vanna"], PR["gifts"]["chay"]
    return head("Новогодний подарок каждому гостю | Чувствуй",
                f"До {dmy(PR['to'])} после любого массажа в «Чувствуй» подарок на выбор: чай для ванны или чайный набор.",
                "/novyy-god/", pre, image="gift-1", noindex=not PR.get("live")) + f"""<body class="docpage gift">
{loader(pre)}{header(pre, None, f"{pre}#places", "book_header")}<main>
  <section class="mhero">
    <div class="wrap">
      <p class="kicker">С {dmy(PR['from'])} по {dmy(PR['to'])}</p>
      <h1>Новогодний подарок каждому гостю</h1>
      <p class="lead">Спасибо, что вы с нами в этом году. После любого массажа выберите подарок: чай для ванны или чайный набор.</p>
      <a class="btn lamp" href="#br" data-goal="promo_book">Записаться</a>
    </div>
  </section>
  <section class="band">
    <div class="wrap narrow doc">
      <h2>{e(gv['name'])}</h2>
      <p>{e(gv['lead'])}</p>
      <h2>{e(gc['name'])}</h2>
      <p>{e(gc['lead'])}</p>
      <h2>Внутри каждого подарка</h2>
      <p>QR-код с медитациями под ваше настроение: снять напряжение, уснуть, успокоиться, отпустить год. Чтобы расслабление после массажа продолжилось дома.</p>
      <h2>Конкурс «Отпусти год»</h2>
      <p>{"Выговоритесь голосом обо всём, что накопилось за год. Конкурс завершён, победители определены." if voice_closed() else f"До {dmy(PR['contest_to'])} расскажите голосом обо всём, что накопилось за год, и участвуйте в розыгрыше массажа."}</p>
      <a class="btn line" href="{pre}podarok/golos/" data-goal="promo_contest">{"Выговориться" if voice_closed() else "Участвовать в конкурсе"}</a>
      <h2 id="br">Выберите филиал</h2>
      <div class="gift-br">{br}</div>
      <p class="c-hint">Один подарок на гостя, пока подарки есть в филиале. <a href="pravila/">Правила акции</a>.</p>
    </div>
  </section>
</main>
""" + footer(pre)


def promo_rules_page():
    who = "; ".join(o["short"] + " (" + ", ".join(b["name"] for b in B if b["slug"] in o["branches"]) + ")" for o in OPS)
    body = f"""
<h2>Организатор</h2>
<p>{e(who)}. Каждый филиал проводит акцию для своих гостей.</p>
<h2>Сроки</h2>
<p>Подарки выдаём с {dmy(PR['from'])}.2026 по {dmy(PR['to'])}.2026 включительно. Конкурс «Отпусти год» принимает записи до {dmy(PR['contest_to'])}.2026, 23:59 по Москве.</p>
<h2>Подарок</h2>
<ul>
<li>Подарок получает каждый гость, который прошёл любую процедуру в филиале в эти даты.</li>
<li>На выбор: чай для ванны или чайный набор. Один подарок на одного гостя за время акции.</li>
<li>Количество подарков ограничено. Если подарки в филиале закончились, администратор предложит подождать новую партию или выбрать другой подарок.</li>
<li>Подарок не обменивается на деньги и не суммируется с другими подарками этой акции.</li>
</ul>
<h2>Конкурс «Отпусти год»</h2>
<ul>
<li>Записать голосовое может любой гость старше 18 лет. В рейтинг попадают только участники, которые указали имя и телефон.</li>
<li>Балл начисляется за каждое сказанное слово. Записей можно делать сколько угодно, одна запись до 3 минут, не больше 400 баллов в день на один номер.</li>
<li>Призы: 1 место массаж 100 минут, 2 место 50 минут, 3 место 30 минут. Итоги до 05.01.2027, победителям позвоним или напишем.</li>
<li>Записи не публикуются и никому не передаются. В таблице видны только имя и первая буква фамилии.</li>
<li>Запись голоса распознаёт сервис Яндекса (серверы в России), после этого она сразу удаляется. Ни запись, ни её текст мы не храним. Для рейтинга храним имя, баллы и последние 4 цифры телефона до подведения итогов, не позднее 31.01.2027.</li>
</ul>
<p>Участвуя, гость даёт <a href="../../soglasie/">согласие на обработку персональных данных</a>. Подробнее в <a href="../../privacy/">политике</a>.</p>
"""
    return doc_page("novyy-god/pravila", "Правила новогодней акции", "Правила акции",
                    "Подарок каждому гостю и конкурс «Отпусти год».", body, pre="../../")


def voice_closed():
    """Рейтинг «Отпусти год» закрыт после contest_to (по Москве), выговориться можно дальше."""
    import datetime as _d
    return (_d.datetime.utcnow() + _d.timedelta(hours=3)).date().isoformat() > PR["contest_to"]


def contest_page():
    """Конкурс «Отпусти год»: запись голоса, вердикт от нейросети, таблица лидеров. Скрипт assets/golos.js, сервер /voice."""
    pre = "../../"
    meds = {m["id"]: m["title"] for m in PR.get("meditations", [])}
    closed = voice_closed()
    cfg = {"api": S.get("cabinet_api", ""), "meds": meds, "max": 180, "closed": closed}
    if closed:
        steps3 = "<li>Рейтинг закрыт: конкурс шёл до " + dmy(PR['contest_to']) + ". Выговориться можно сколько угодно, без имени и телефона.</li>"
        prize = (f'<div class="vo-prize"><h3>Итоги рейтинга</h3><p>Конкурс «Отпусти год» шёл до {dmy(PR["contest_to"])}. Победители определены, мы свяжемся с ними по номеру, который они оставили.</p>'
                 f'<p>Баллы больше не начисляются, но выговориться и выкричаться можно и сейчас.</p></div>')
        fields = '<input id="vo-name" type="hidden" value=""><input id="vo-phone" type="hidden" value="">'
        top_h = "Итоги рейтинга"
    else:
        steps3 = "<li>Хотите в рейтинг? Оставьте имя и телефон. Это по желанию, выговориться можно и без них.</li>"
        prize = f"""<div class="vo-prize">
        <h3>Рейтинг самых уставших</h3>
        <p>Кому за год накипело больше всех, тот и лидер. Каждое сказанное слово это балл. Записывать можно сколько угодно раз до {dmy(PR['contest_to'])}, баллы складываются (до 400 в день).</p>
        <p><b>{e(PR.get('contest_prizes', ''))}</b></p>
        <p>В таблице видно только имя и первую букву фамилии. Телефон никто не видит, по нему мы найдём победителей.</p>
      </div>"""
        fields = """<h3 class="vo-sub">Участвовать в рейтинге (по желанию)</h3>
        <p class="c-hint">По номеру телефона мы начислим подарочные процедуры, если вы попадёте в тройку лидеров. В таблице видно только имя, телефон никто не видит. Хотите просто выговориться, не заполняйте и сразу жмите «Записать».</p>
        <label class="c-l" for="vo-name">Имя и первая буква фамилии</label>
        <input id="vo-name" class="c-in-f" autocomplete="name" placeholder="Анна К.">
        <label class="c-l" for="vo-phone">Телефон</label>
        <input id="vo-phone" class="c-in-f" type="tel" inputmode="tel" autocomplete="tel" placeholder="+7 900 000-00-00">"""
        top_h = "Таблица лидеров"
    consent = (f'<label class="consent"><input type="checkbox" data-consent="vo"><span>Я старше 18 лет, даю <a href="{pre}soglasie/" target="_blank">согласие на обработку персональных данных</a> '
               f'Запись голоса распознаёт сервис Яндекса на серверах в России, запись и её текст не сохраняются. '
               f'<a href="{pre}novyy-god/pravila/" target="_blank">Правила конкурса</a></span></label>')
    return head("Конкурс «Отпусти год» | Чувствуй", "Расскажите голосом, что накопилось за год, получите новогодний статус и участвуйте в розыгрыше массажа.",
                "/podarok/golos/", pre, noindex=True) + f"""<body class="docpage gift golos">
{loader(pre)}{header(pre, None, f"{pre}#places", "book_header")}<main>
  <section class="mhero">
    <div class="wrap narrow">
      <p class="kicker">{"Конкурс завершён" if closed else "Конкурс до " + dmy(PR['contest_to'])}</p>
      <h1>Отпусти год</h1>
      <p class="lead">Год был непростой? Наговорите всё, что накопилось: работу, пробки, бывших, ремонт. Мы выслушаем и выдадим ваш новогодний статус.</p>
      <p class="vo-anon">Анонимно: запись слышит только ИИ, люди её не слушают. Запись и текст сразу удаляются, мы их не храним.</p>
    </div>
  </section>
  <section class="band">
    <div class="wrap narrow">
      <ol class="gift-steps">
        <li>Нажмите «Записать» и говорите до 3 минут. Можно ругаться на жизнь, мы не обидимся. Вас слышит только ИИ.</li>
        <li>Получите шуточный новогодний статус, советы на вечер и медитацию под настроение.</li>
        {steps3}
      </ol>
      {prize}
      <form class="vo-form" novalidate>
        {fields}
        {consent}
        <div class="vo-rec">
          <button type="button" class="btn lamp vo-go">Записать</button>
          <span class="vo-time" hidden>0:00 / 3:00</span>
        </div>
        <p class="vo-anon sm">Анонимно: запись слышит только ИИ, люди её не слушают. Запись и текст сразу удаляются, мы их не храним.</p>
        <div class="vo-after" hidden>
          <audio class="vo-play" controls></audio>
          <div class="vo-btns"><button type="button" class="btn lamp vo-send">Отправить</button><button type="button" class="btn line vo-again">Записать заново</button></div>
        </div>
        <p class="mk-err vo-err" role="alert"></p>
      </form>
      <section class="vo-res" hidden aria-live="polite">
        <p class="kicker">Ваш новогодний статус</p>
        <h2 class="vo-title"></h2>
        <p class="vo-text"></p>
        <ul class="vo-tips"></ul>
        <p class="vo-score"></p>
        <div class="vo-rank" hidden{" data-closed" if closed else ""}>
          <p><b>Хотите, чтобы эти слова пошли в рейтинг?</b> Оставьте имя и телефон: по номеру мы начислим подарочные процедуры, если попадёте в тройку лидеров. В таблице только имя, запись и текст по-прежнему не сохраняются.</p>
          <label class="c-l" for="vo-name2">Имя и первая буква фамилии</label>
          <input id="vo-name2" class="c-in-f" autocomplete="name" placeholder="Анна К.">
          <label class="c-l" for="vo-phone2">Телефон</label>
          <input id="vo-phone2" class="c-in-f" type="tel" inputmode="tel" autocomplete="tel" placeholder="+7 900 000-00-00">
          <button type="button" class="btn lamp vo-rank-go">Засчитать в рейтинг</button>
          <p class="mk-err vo-err2" role="alert"></p>
        </div>
        <div class="vo-btns"><a class="btn lamp vo-med" href="../../spa/#med">Медитация для вас</a><button type="button" class="btn line vo-more">Записать ещё</button><button type="button" class="btn line vo-share">Поделиться</button></div>
      </section>
      <h2 class="vo-h">{top_h}</h2>
      <ol class="vo-top"><li>Загружаем…</li></ol>
    </div>
  </section>
</main>
<script>window.CV_VO={json.dumps(cfg, ensure_ascii=False)};</script>
<script src="{pre}assets/golos.js?v={VER}" defer></script>
""" + footer(pre)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


write("index.html", home())
for b in B:
    write(f"{b['slug']}/index.html", branch_menu(b) if b.get("menu") else branch(b))
write("massazh/index.html", massage_page())
for t in D["techniques"]:
    write(f"massazh/{TECH_SLUG[t['id']]}/index.html", tech_page(t))
CITY_URLS = []
for b in B:
    for t in D["techniques"]:
        h = tech_city_page(t, b)
        if h:
            write(f"{b['slug']}/{TECH_SLUG[t['id']]}/index.html", h)
            CITY_URLS.append(f"/{b['slug']}/{TECH_SLUG[t['id']]}/")
write("privacy/index.html", privacy_page())
write("soglasie/index.html", consent_page())
write("sertifikat/index.html", cert_rules_page())
write("sertifikat/sdelat/index.html", cert_make_page())
write("master/index.html", master_page())
import shutil
for b in B:  # колесо отменено 10.12.2026: страницы не собираем (wheel_page оставлен на будущее)
    shutil.rmtree(os.path.join(ROOT, f"podarok/{b['slug']}"), ignore_errors=True)
import shutil
PROMO_DIRS = [f"podarok/{k}" for k in PR.get("gifts", {})] + ["novyy-god"]
write("spa/index.html", spa_page())  # QR с вкладыша: страница нужна до старта, без ссылок с сайта
write("podarok/golos/index.html", contest_page())  # конкурс открыт со /spa/
if PR.get("publish"):
    for k in PR.get("gifts", {}):
        write(f"podarok/{k}/index.html", gift_page(k))
    write("podarok/golos/index.html", contest_page())
    write("novyy-god/index.html", promo_page())
    write("novyy-god/pravila/index.html", promo_rules_page())
else:  # акция ещё не опубликована: страниц на сайте нет
    for x in PROMO_DIRS:
        shutil.rmtree(os.path.join(ROOT, x), ignore_errors=True)
import datetime
TODAY = datetime.date.today().isoformat()
urls = [("/", "1.0"), *[(f"/{x['slug']}/", "0.9") for x in B], ("/massazh/", "0.8"),
        *[(f"/massazh/{TECH_SLUG[t['id']]}/", "0.7") for t in D["techniques"]], *[(u, "0.6") for u in CITY_URLS], ("/sertifikat/", "0.5"), ("/privacy/", "0.2"), ("/soglasie/", "0.2")]
write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{S['domain']}{u}</loc><lastmod>{TODAY}</lastmod><priority>{p}</priority></url>\n" for u, p in urls) + "</urlset>\n")
write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /sertifikat/sdelat/\nDisallow: /master/\nDisallow: /podarok/\nDisallow: /spa/\nSitemap: {S['domain']}/sitemap.xml\n")
print("Готово:", ", ".join(["index.html"] + [f"{b['slug']}/index.html" for b in B] + ["massazh/index.html", "privacy/index.html", "soglasie/index.html", "sertifikat/index.html"]))
