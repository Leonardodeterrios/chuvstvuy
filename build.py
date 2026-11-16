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
VER = "5"  # меняйте, чтобы браузеры подхватили новые стили и скрипт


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


def head(title, desc, path, pre, extra=""):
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
<meta name="theme-color" content="#0f1110">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Roboto+Flex:wdth,wght@25..151,200..900&family=Onest:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{pre}assets/style.css?v={VER}">
{extra}{metrika()}
</head>
"""


def header(pre, current=None, cta_href=None, cta_goal="book_header"):
    links = "".join(
        f'<a href="{pre}{b["slug"]}/"{" aria-current=page" if b["slug"] == current else ""}>{e(b["name"])}</a>' for b in B
    )
    cta = cta_href or f"{pre}#places"
    return f"""<header class="top">
  <a class="logo" href="{pre}">ЧУВСТВУЙ</a>
  <nav aria-label="Филиалы">{links}<a class="btn lamp" href="{e(cta)}" data-goal="{cta_goal}">Записаться</a></nav>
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


def services_list():
    return "".join(f'<li><b>{e(s["name"])}</b><span>{e(s["text"])}</span></li>' for s in SV)


def spa_block(href, goal):
    spa = B[0]["spa"]
    return f"""<div class="spa dark">
        <div><h3>SPA для лица «Baby face»</h3>
        <p>Полтора часа ухода: очищение, массаж с косметикой под ваш тип кожи, LED-терапия, альгинатная маска и парафинотерапия для рук.</p></div>
        <div><div class="n">{rub(spa)}</div><a class="btn lamp" href="{e(href)}" data-goal="{goal}">Записаться на Baby face</a></div>
      </div>"""


def cert_block():
    href = S["cert_link"] or S["whatsapp"]
    return f"""<section class="band cert" id="cert">
    <div class="wrap grid">
      <div>
        <p class="k">Подарочные сертификаты</p>
        <h2>Подарите время для себя</h2>
        <p class="lead">Сертификат на любой массаж — приятный подарок на праздник или просто так. Действует во всех филиалах.</p>
        <div class="row"><a class="btn ink" href="{e(href)}" data-goal="certificate">Купить сертификат</a><a class="btn line" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
      </div>
      <div class="stage" id="stage">
        <div class="card" id="card" aria-hidden="true">
          <div class="cw">ЧУВСТВУЙ</div>
          <div><div class="cv">Любой массаж</div><div class="cs">50 минут · во всех филиалах</div></div>
        </div>
      </div>
    </div>
  </section>"""


ZONES = [
    {"id": "head", "name": "Лицо и голова", "t": "Массаж лица", "d": "Классический или лимфодренажный: расслабляет мимические мышцы, уменьшает отёчность. Для полного ухода — SPA-программа Baby face.", "pr": "50 минут · {p}"},
    {"id": "neck", "name": "Шея и плечи", "t": "Нейрорелаксация", "d": "Медленный глубокий массаж, который снимает зажим в шее и плечах после работы за компьютером и стресса.", "pr": "50 минут · {p}"},
    {"id": "back", "name": "Спина и поясница", "t": "Спортивный массаж", "d": "Глубокое давление для забитых мышц спины и поясницы. Если хочется мягче — общий оздоравливающий.", "pr": "50 минут · {p}"},
    {"id": "arms", "name": "Руки", "t": "Общий оздоравливающий", "d": "Проработка всего тела, включая руки и кисти: уходит усталость, возвращается лёгкость.", "pr": "50 минут · {p}"},
    {"id": "hips", "name": "Бёдра и ягодицы", "t": "Антицеллюлитный или медовый", "d": "Работа с целлюлитом, отёками и тонусом кожи бёдер и ягодиц.", "pr": "50 минут · {p}"},
    {"id": "legs", "name": "Ноги", "t": "Лимфодренажный массаж", "d": "Мягкая техника, которая разгоняет лимфу: уходят отёки и тяжесть в ногах.", "pr": "50 минут · {p}"},
]


def plist(b):
    out = []
    for r in b["price_rows"]:
        note = f'<small>{e(r["note"])}</small>' if r.get("note") else ""
        old = f' <s>{rub(r["old"])}</s>' if r.get("old") else ""
        out.append(f'<li><span>{e(r["label"])}{note}</span><b>{rub(r["price"])}{old}</b></li>')
    return '<ul class="plist">' + "".join(out) + "</ul>"


def sessions(n):
    return f"{n} сеанса" if n in (2, 3, 4) else f"{n} сеансов"


def home():
    zones = [dict(z, pr=z["pr"].format(p="цена на странице филиала")) for z in ZONES]
    pick = "".join(
        f'<a href="{b["slug"]}/"><b>{e(b["name"])}</b><span>{e(b["address"])}</span><i>{rub(b["lead_price"])}<small>{e(b["lead_label"])}</small></i></a>' for b in B)
    cards = "".join(
        f'<div class="pcard"><h3>{e(b["name"])}</h3><p class="addr">{e(b["address"])}</p>{plist(b)}<a class="btn ink" href="{b["slug"]}/" data-goal="to_branch">Запись в этот филиал</a></div>' for b in B)
    title = "Массаж в Реутове, Люберцах и Некрасовке — любой массаж по одной цене | Чувствуй"
    desc = "Центры массажа «Чувствуй»: любой массаж по единой цене филиала, сеансы 30, 50 и 100 минут. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Подарочные сертификаты."
    return head(title, desc, "/", "") + "<body>\n" + header("") + f"""<main>
  <section class="hero dark">
    <h1 class="sr">Центры массажа «Чувствуй» в Реутове, Люберцах и Некрасовке</h1>
    <div class="word" id="word" aria-hidden="true"></div>
    <p class="hint" id="hint">Проведите пальцем по слову</p>
    <div class="offer">
      <div>
        <div class="claim">Любой массаж — одна цена</div>
        <p><b>Технику выбираете в день визита</b> вместе с мастером. Цена от неё не зависит.</p>
      </div>
      <div>
        <p class="pick-l">Выберите филиал — покажем цены и запись</p>
        <div class="pick">{pick}</div>
      </div>
    </div>
  </section>

  <section class="band dark heat" id="heat">
    <div class="wrap grid">
      <div>
        <p class="k">Подбор массажа</p>
        <h2>Где напряжение?</h2>
        <p class="lead">Нажмите на зону, которая беспокоит, — подскажем, какой массаж выбрать. Окончательно решите вместе с мастером.</p>
        <ul class="zones" id="zones"></ul>
        <div class="rec" id="rec" aria-live="polite"><p class="t" style="color:var(--dsoft)">Выберите зону</p><p>Нажмите на фигуру или на кнопку выше.</p></div>
      </div>
      <div class="body" id="body"><canvas id="thermal" aria-hidden="true"></canvas><span class="scale">напряжение<i></i>тепло</span></div>
    </div>
    <script type="application/json" id="zones-data">{json.dumps(zones, ensure_ascii=False)}</script>
  </section>

  <section class="band fix" id="price">
    <div class="wrap">
      <div class="top-row">
        <div>
          <p class="k">Цены</p>
          <h2>Любой массаж. Одна цена.</h2>
        </div>
        <p class="meta">Не нужно разбираться в техниках заранее и бояться, что навяжут дорогую процедуру: мастер подскажет на месте, а цена не изменится. Цены в филиалах разные.</p>
      </div>
      <div class="pcards">{cards}</div>
      <h3 class="sub">Что входит в «любой массаж»</h3>
      <ul class="svc">{services_list()}</ul>
      {spa_block("#places", "book_spa")}
    </div>
  </section>

  {cert_block()}

  <section class="band places" id="places">
    <div class="wrap">
      <p class="k">Филиалы</p>
      <h2>Рядом с домом</h2>
      {"".join(f'<a class="place" href="{b["slug"]}/"><h3>{e(b["name"])}</h3><span class="addr">{e(b["address"])}</span><span class="go">Цены и запись</span></a>' for b in B)}
    </div>
  </section>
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
        facts.append(f"<li>★ <b>{e(b['rating'])}</b> на Яндекс Картах · {b['reviews']} оценки</li>")
    passes = ""
    if b["passes"]:
        groups = "".join(
            f'<div class="pcard"><h3>{e(g["title"])}</h3><ul class="plist">'
            + "".join(f'<li><span>{sessions(i["n"])}<small>по {rub(round(i["price"] / i["n"]))} за сеанс</small></span><b>{rub(i["price"])}</b></li>' for i in g["items"])
            + "</ul></div>" for g in b["passes"])
        passes = f'<h3 class="sub">Абонементы</h3><div class="pcards two">{groups}</div>'
    offers = ""
    if b["offers"]:
        offers = '<ul class="offers">' + "".join(f"<li>{e(o)}</li>" for o in b["offers"]) + "</ul>"
    others = "".join(f'<a href="{pre}{o["slug"]}/"><b>{e(o["name"])}</b><span>{e(o["address"])}</span></a>' for o in B if o is not b)
    title = f"{b['h1']} — любой массаж, {b['lead_label']} {lead} | Чувствуй"
    desc = f"Центр массажа «Чувствуй» — {b['city']}, {b['address']}. Любой массаж по одной цене: {b['lead_label']} — {lead}. Антицеллюлитный, лимфодренажный, спортивный, массаж лица. Онлайн-запись."
    ld = {
        "@context": "https://schema.org", "@type": "HealthAndBeautyBusiness",
        "name": f"Центр массажа «Чувствуй» — {b['name']}",
        "url": f"{S['domain']}/{b['slug']}/", "telephone": S["phone"], "priceRange": lead,
        "address": {"@type": "PostalAddress", "streetAddress": b["address"], "addressLocality": b["city"], "addressCountry": "RU"},
    }
    if b["hours"] == "Ежедневно 10:00–22:00":
        ld["openingHours"] = "Mo-Su 10:00-22:00"
    if b["rating"]:
        ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": b["rating"].replace(",", "."), "reviewCount": b["reviews"]}
    extra = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>\n'
    return head(title, desc, f"/{b['slug']}/", pre, extra) + '<body class="branch-page">\n' + header(pre, b["slug"], book, "book_header") + f"""<main>
  <section class="band dark bhead">
    <div class="wrap">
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
      <h2 class="ph">Любой массаж — одна цена</h2>
      <div class="pmain">{plist(b)}{offers}</div>
      {passes}
      <h3 class="sub">Что входит в «любой массаж»</h3>
      <ul class="svc">{services_list()}</ul>
      {spa_block(book, "book_spa")}
    </div>
  </section>

  {cert_block()}

  <section class="band">
    <div class="wrap">
      <p class="k">Другие филиалы</p>
      <div class="others">{others}</div>
    </div>
  </section>
</main>
<div class="dock"><a class="btn lamp" href="{e(book)}" data-goal="book_dock">Записаться</a><a class="btn milk" href="tel:{S['phone']}" data-goal="call">Позвонить</a></div>
""" + footer(pre)


def write(rel, text):
    path = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)


write("index.html", home())
for b in B:
    write(f"{b['slug']}/index.html", branch(b))
urls = ["/"] + [f"/{b['slug']}/" for b in B]
write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{S['domain']}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {S['domain']}/sitemap.xml\n")
print("Готово:", ", ".join(["index.html"] + [f"{b['slug']}/index.html" for b in B]))
