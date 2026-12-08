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
VER = "14"  # меняйте, чтобы браузеры подхватили новые стили и скрипт


def rub(n):
    return "уточняйте" if n is None else f"{n:,}".replace(",", " ") + " ₽"


def book_link(b):
    """Куда ведёт «Записаться»: онлайн-запись филиала, иначе WhatsApp администратора."""
    return b["book"] or S["whatsapp"]


def maps_link(b):
    from urllib.parse import quote
    return "https://yandex.ru/maps/?text=" + quote(b["address_full"])


def metrika():
    mid = S["metrika_id"]
    if not mid:
        return ""
    return f"""<script>window.METRIKA_ID={mid};(function(m,e,t,r,i,k,a){{m[i]=m[i]||function(){{(m[i].a=m[i].a||[]).push(arguments)}};m[i].l=1*new Date();k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)}})(window,document,"script","https://mc.yandex.ru/metrika/tag.js","ym");ym({mid},"init",{{clickmap:true,trackLinks:true,accurateTrackBounce:true,webvisor:true}});</script>"""


def head(title, desc, path, pre, extra="", home=False):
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
<meta name="theme-color" content="#0d1210">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@600;700;800&family=Onest:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
<script>(function(d){{d.className+=" js";var k=0;try{{var n=performance.getEntriesByType("navigation")[0];k=sessionStorage.getItem("cv_nav")&&!(n&&n.type==="reload")||(n&&n.type==="back_forward");sessionStorage.removeItem("cv_nav")}}catch(_){{}}if(!k)d.className+=" loading"}})(document.documentElement)</script>
{extra}{metrika()}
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
    cta = cta_href or f"{pre}#places"
    return f"""<header class="top">
  <a class="logo" href="{pre}">ЧУВСТВУЙ</a>
  <nav aria-label="Филиалы">{links}<a class="btn lamp" href="{e(cta)}" data-goal="{cta_goal}">{e(cta_text)}</a></nav>
</header>
"""


def footer(pre):
    br = "".join(f'<li><a href="{pre}{b["slug"]}/">{e(b["name"])} — {e(b["address"])}</a></li>' for b in B)
    tg = f'<li><a href="{e(S["telegram"])}" data-goal="telegram">Telegram</a></li>' if S["telegram"] else ""
    return f"""<footer class="band dark">
  <div class="wrap">
    <div><a class="flogo" href="{pre}">ЧУВСТВУЙ</a><p>Центры массажа в Реутове, Люберцах и Москве</p></div>
    <div><p>Филиалы</p><ul>{br}</ul></div>
    <div><p>Администратор</p><ul>
      <li><a href="tel:{S['phone']}" data-goal="call">{S['phone_text']}</a></li>
      <li><a href="{e(S['whatsapp'])}" data-goal="whatsapp">WhatsApp</a></li>{tg}
    </ul></div>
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


def cert_block(pre=""):
    href = S["cert_link"] or S["whatsapp"]
    return f"""<section class="band cert" id="cert">
    <div class="wrap grid">
      <div>
        <p class="k">Подарочные сертификаты</p>
        <h2 class="h">Подарите время для себя</h2>
        <p class="lead">Сертификат на массаж — подарок, который точно пригодится. Подскажем номинал и оформим за пару минут.</p>
        <div class="row"><a class="btn ink" href="{e(href)}" data-goal="certificate">Купить сертификат</a><a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
      </div>
      <div class="ph">{pic("master-1", "Мастер центра «Чувствуй» за работой", "(max-width:900px) 100vw, 50vw", pre=pre)}</div>
    </div>
  </section>"""


def home():
    cards = "".join(
        f'<a class="bcard" href="{b["slug"]}/" style="--i:{i}" data-goal="to_branch">'
        f'<div class="ph" style="view-transition-name:ph-{b["slug"]}">{pic(b["cover"], "Центр массажа «Чувствуй», " + b["name"], "(max-width:900px) 100vw, 34vw", lazy=False)}</div>'
        f'<div class="tx"><span class="num">0{i + 1}</span><h2>{e(b["name"])}</h2>'
        f'<p class="addr">{e(b["address"])}</p>'
        f'<p class="meta">{e(b["hours"])}</p>'
        f'<div class="foot"><span class="price">{rub(b["lead_price"])}<small>{e(b["lead_label"])}</small></span><span class="go">Цены и запись<i aria-hidden="true"></i></span></div></div></a>'
        for i, b in enumerate(B))
    title = "Массаж в Реутове, Люберцах и Некрасовке — любой массаж по одной цене | Чувствуй"
    desc = "Центры массажа «Чувствуй»: любой массаж по единой цене филиала, сеансы 30, 50 и 100 минут. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Подарочные сертификаты."
    return head(title, desc, "/", "", home=True) + "<body class=\"home\">\n" + loader() + header("", cta_href=f"tel:{S['phone']}", cta_goal="call", cta_text="Позвонить") + f"""<main class="choose" id="choose">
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
    ld = {
        "@context": "https://schema.org", "@type": "HealthAndBeautyBusiness",
        "name": f"Центр массажа «Чувствуй» — {b['name']}",
        "url": f"{S['domain']}/{b['slug']}/", "telephone": S["phone"], "priceRange": lead,
        "image": f"{S['domain']}/img/{b['cover']}-1600.jpg",
        "address": {"@type": "PostalAddress", "streetAddress": b["address"], "addressLocality": b["city"], "addressCountry": "RU"},
    }
    if b["hours"] == "Ежедневно 10:00–22:00":
        ld["openingHours"] = "Mo-Su 10:00-22:00"
    if b["rating"]:
        ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": b["rating"].replace(",", "."), "reviewCount": b["reviews"]}
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return head(title, desc, f"/{b['slug']}/", pre, extra) + '<body class="branch-page">\n' + loader(pre) + header(pre, b["slug"], book, "book_header") + f"""<main>
  <section class="bhero">
    <div class="liquid" style="view-transition-name:ph-{b['slug']}">{pic(b["cover"], "", "100vw", lazy=False, pre=pre)}</div>
    <div class="in">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <h1>{e(b['h1'])}</h1>
      <ul class="facts">{''.join(facts)}</ul>
      <div class="row">
        <a class="btn lamp" href="{e(book)}" data-goal="book">Записаться онлайн</a>
        <a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a>
        <a class="btn line" href="{e(S['whatsapp'])}" data-goal="whatsapp">WhatsApp</a>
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


def session_card(b, mins, price, note, best=False):
    m = D["menu"][mins]
    chips = "".join(f'<button type="button" class="chip" aria-pressed="false">{e(x)}</button>' for x in m["items"])
    sid = f"s{mins}"
    extra = ' best' if best else ''
    return f"""<div class="sess{extra}" data-branch="{e(b['name'])}" data-dur="{mins} минут" data-price="{rub(price)}" data-max="{m['max']}">
        <div class="s-head"><b>{mins} минут</b><span class="s-p">{rub(price)}</span></div>
        <p class="s-note">{e(note)}</p>
        <button type="button" class="pick-btn" aria-expanded="false" aria-controls="{sid}"><span>Выберите массаж</span><i aria-hidden="true"></i></button>
        <div class="s-body" id="{sid}"><div>
          <div class="chips">{chips}</div>
          <p class="s-hint">Можно совместить до {m['max']} видов. Окончательно решите с мастером на месте.</p>
        </div></div>
        <a class="btn lamp s-go" href="{e(book_link(b))}" data-goal="book_{mins}">Записаться на {mins} минут</a>
      </div>"""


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
    price = {r["label"].split()[0]: r["price"] for r in b["price_rows"]}
    m = D["menu"]
    cards = (session_card(b, "30", price["30"], m["30"]["note"])
             + session_card(b, "50", price["50"], m["50"]["note"])
             + session_card(b, "100", price["100"], m["100"]["note"] + ". Выгоднее двух сеансов по 50 минут.", best=True))
    spa = ""
    if b.get("spa"):
        spa = f"""<div class="spa"><div><b>SPA для лица Baby face</b><span>1,5 часа ухода за лицом</span></div><span class="s-p">{rub(b['spa'])}</span><a class="btn ink" href="{e(book)}" data-goal="book_spa" data-text="SPA для лица Baby face, 1,5 часа ({rub(b['spa'])})">Записаться</a></div>"""
    others = "".join(f'<a href="{pre}{o["slug"]}/"><b>{e(o["name"])}</b><span>{e(o["address"])}</span></a>' for o in B if o is not b)
    title = f"{b['h1']} — любой массаж, {b['lead_label']} {lead} | Чувствуй"
    desc = f"Центр массажа «Чувствуй» — {b['city']}, {b['address']}. Массаж 30, 50 и 100 минут: выберите технику и запишитесь онлайн. От {rub(price['30'])} за 30 минут."
    ld = {
        "@context": "https://schema.org", "@type": "HealthAndBeautyBusiness",
        "name": f"Центр массажа «Чувствуй» — {b['name']}",
        "url": f"{S['domain']}/{b['slug']}/", "telephone": S["phone"], "priceRange": f"{rub(price['30'])} – {rub(price['100'])}",
        "image": f"{S['domain']}/img/{b['cover']}-1600.jpg",
        "address": {"@type": "PostalAddress", "streetAddress": b["address"], "addressLocality": b["city"], "addressCountry": "RU"},
    }
    if b["hours"] == "Ежедневно 10:00–22:00":
        ld["openingHours"] = "Mo-Su 10:00-22:00"
    if b["rating"]:
        ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": b["rating"].replace(",", "."), "reviewCount": b["reviews"]}
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return head(title, desc, f"/{b['slug']}/", pre, extra) + '<body class="branch-page">\n' + loader(pre) + header(pre, b["slug"], "#sess", "book_header") + f"""<main>
  <section class="bhero gal" aria-label="Как у нас внутри">
    <div class="slides" style="view-transition-name:ph-{b['slug']}" tabindex="0">{slides}</div>
    <div class="in">
      <a class="crumb" href="{pre}">← Все филиалы</a>
      <p class="gal-k"><span>Как у нас внутри</span><span class="cnt"><b>1</b> / {n}</span></p>
      <h1>{e(b['h1'])}</h1>
      <ul class="facts">{''.join(facts)}</ul>
      <div class="row">
        <a class="btn lamp" href="#sess" data-goal="to_sess">Выбрать массаж</a>
        <a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a>
        <a class="btn line" href="{e(S['whatsapp'])}" data-goal="whatsapp">WhatsApp</a>
        <a class="btn line" href="{e(maps_link(b))}" data-goal="route">Маршрут</a>
      </div>
    </div>
    <div class="gal-nav"><button type="button" class="prev" aria-label="Предыдущее фото"></button><div class="dots">{dots}</div><button type="button" class="next" aria-label="Следующее фото"></button></div>
  </section>

  <section class="band" id="kinds">
    <div class="wrap">
      <p class="k">Виды массажа</p>
      <h2 class="h">Любой массаж по одной цене</h2>
      <p class="lead">Цена зависит только от длительности. Технику выбираете сами, мастер подскажет на месте.</p>
      <ul class="svc">{services_list()}</ul>
    </div>
  </section>

  <section class="band dark" id="sess">
    <div class="wrap">
      <p class="k">Запись</p>
      <h2 class="h">Выберите время и массаж</h2>
      <div class="sessions">{cards}</div>
      {spa}
    </div>
  </section>

  {cert_block(pre)}

  <section class="band" style="padding-top:clamp(40px,6vw,72px)">
    <div class="wrap">
      <p class="k">Другие филиалы</p>
      <div class="others">{others}</div>
    </div>
  </section>
</main>
<div class="dock"><a class="btn lamp" href="#sess" data-goal="book_dock">Записаться</a><a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
""" + footer(pre)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


write("index.html", home())
for b in B:
    write(f"{b['slug']}/index.html", branch_menu(b) if b.get("menu") else branch(b))
urls = ["/"] + [f"/{b['slug']}/" for b in B]
write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{S['domain']}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {S['domain']}/sitemap.xml\n")
print("Готово:", ", ".join(["index.html"] + [f"{b['slug']}/index.html" for b in B]))
