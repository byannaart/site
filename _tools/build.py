"""Сборка сайта: content/ → _site/ на четырёх языках.
python3 _tools/build.py            обычная сборка
python3 _tools/build.py --preview  ещё и один файл preview.html для закрытого показа
Данные фильма лежат в одном файле. Нет перевода: показываем английский."""
import base64, datetime, hashlib, html, io, json, re, shutil, sys, urllib.error, urllib.request
from collections import OrderedDict
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cv, robot, seo
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

R = Path(__file__).resolve().parent.parent
OUT = R / "_site"
LANGS = ["en", "ru", "pt", "es"]


words = yaml.safe_load((R / "content/words.yml").read_text("utf-8"))
_all, _rest, photos = robot.collect(words)             # робот прибирает за админкой и отдаёт готовые данные
films, people, studios, festivals, themes, making = (_all[x] for x in robot.KINDS)
site, bio, ranks = _rest["site"], _rest["about"], _rest["order"]
for _p in photos:                                      # размеры нужны, чтобы лента не прыгала при загрузке
    from PIL import Image
    _p["w"], _p["h"] = Image.open(R / "assets/img" / _p["file"]).size
order = [s for s in ranks.get("films", []) if s in films]
order = [s for s in films if s not in order] + order          # новый фильм сам встаёт первым


IMG = R / "assets/img"


def fetch(vid, sizes, name):
    """Скачать картинку ролика с YouTube один раз и срезать вшитые чёрные полосы.
    Вернёт имя файла, "" если не вышло, None если YouTube ответил, что такой картинки нет."""
    from PIL import Image
    p, gone = IMG / name, 0
    if p.exists() and Image.open(p).width > 320:
        return name
    for size in sizes:
        try:
            raw = urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/{size}.jpg", timeout=10).read()
        except urllib.error.HTTPError as e:
            gone += e.code == 404
            continue
        except OSError:
            continue
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width <= 120:
            continue
        w, h = im.size
        if abs(w / h - 4 / 3) < .02:
            bar = (h - w * 9 // 16) // 2
            edge = [im.crop((0, 0, w, bar - 4)), im.crop((0, h - bar + 4, w, h))]
            if all(max(x[1] for x in e.getextrema()) < 40 for e in edge):
                im = im.crop((0, bar, w, h - bar))
        im.save(p, quality=90)
        return name
    if p.exists():
        return name
    return None if gone == len(sizes) else ""


def grab(url, name):
    """Скачать кадр с чужого сайта один раз (поле frames_from в файле фильма). Вернёт имя файла или ""."""
    from PIL import Image
    if not (IMG / name).exists():
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "byanna.art"})
            im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGB")
        except OSError:
            print(f"{name}: кадр не скачался, {url}")
            return ""
        im.thumbnail((1600, 1600))
        im.save(IMG / name, quality=86)
    return name


def vimeo_still(u, name):
    """Кадр ролика с Vimeo: адрес картинки спрашиваем у самого Vimeo."""
    if (IMG / name).exists():
        return name
    try:
        req = urllib.request.Request("https://vimeo.com/api/oembed.json?width=1280&url=" + u, headers={"User-Agent": "byanna.art"})
        return grab(json.load(urllib.request.urlopen(req, timeout=15))["thumbnail_url"], name)
    except (OSError, ValueError, KeyError):
        return ""


def pictures(f):
    """pic: свой кадр (still), иначе стоп-кадр ролика, иначе рисунок (cover).
    frames: кадры фильма: свои (frames в файле фильма) и три кадра, которые YouTube сам берёт из ролика."""
    from PIL import Image
    own = list(f.get("frames") or []) + [x for x in (grab(u, f"{f['slug']}-frame-{i}.jpg") for i, u in enumerate(f.get("frames_from") or [], 1)) if x]
    m = re.search(r"(?:youtu\.be/|v=|embed/)([\w-]{11})", f.get("video") or "")
    pic = ""
    if m:
        pic = fetch(m[1], ["maxresdefault", "sddefault", "hqdefault"], f"yt-{m[1]}.jpg")
        if pic is None:
            print(f"{f['slug']}: ролика {m[1]} на YouTube больше нет, кнопку не показываю")
            f["video"] = ""
        else:
            own += [] if own or f.get("still") else [x for x in (fetch(m[1], [f"maxres{n}", f"sd{n}", f"hq{n}"], f"yt-{m[1]}-{n}.jpg") for n in (1, 2, 3)) if x]
    v = re.search(r"vimeo\.com/(\d+)", f.get("video") or "")
    if v and not f.get("still"):
        pic = vimeo_still(f["video"], f"vimeo-{v[1]}.jpg")
    f["pic"] = f.get("still") or pic or f.get("cover") or (own or [""])[0]
    f["shots"] = [dict(file=x, w=Image.open(IMG / x).width, h=Image.open(IMG / x).height) for x in own]


for _f in films.values():
    pictures(_f)


for _p in people.values():                            # ролики на страницах людей: кадр для карточки
    for _m in _p.get("more", []):
        _u = _m.get("video") or ""
        _y = re.search(r"(?:youtu\.be/|v=|embed/)([\w-]{11})", _u)
        if _y:
            _m["pic"] = fetch(_y[1], ["maxresdefault", "sddefault", "hqdefault"], f"yt-{_y[1]}.jpg")
            if _m["pic"] is None:
                print(f"{_m['title']['en']}: ролика на YouTube больше нет")
                _m["video"] = ""
        elif "vimeo.com/" in _u:
            _m["pic"] = vimeo_still(_u, f"vimeo-{_u.rsplit('/', 1)[1]}.jpg")

for _k, _p in people.items():                          # фото: поле photo или файл assets/img/person-<имя>.jpg
    _p["photo"] = _p.get("photo") or next((x.name for x in sorted(IMG.glob(f"person-{_k}.*"))), "")
    _p["cut"] = _p["photo"].endswith(".webp") and (IMG / _p["photo"]).read_bytes()[12:16] == b"VP8X" and bool((IMG / _p["photo"]).read_bytes()[20] & 16)   # фото без фона: остаётся цветным
    _p["jobs"] = _p.get("jobs") or list(dict.fromkeys("cinematographer" if r == "camera" else r for f in films.values() for r, p in f.get("crew", []) if p == _k)) or [x for x in [_p.get("role")] if x in words]


def site_name(u, w):
    h = re.sub(r"^www\.", "", u.split("/")[2])
    if "elenalaskari.ru/?" in u:
        return w["laskari_page"]
    known = {"verzio.org": "Verzió", "kinopoisk.ru": w["kinopoisk"], "imdb.com": "IMDb", "dafilms.com": "DAFilms", "kinoglaz.fr": "Kinoglaz", "docnomads.eu": "DocNomads", "vimeo.com": "Vimeo", "moscowfilmschool.ru": "Moscow Film School", "youtube.com": "YouTube", "youtu.be": "YouTube", "elenalaskari.ru": w["website"], "vk.com": "VK Видео" if w["website"] == "Сайт" else "VK Video", "vkvideo.ru": "VK Видео" if w["website"] == "Сайт" else "VK Video", "rutube.ru": "Rutube", "artdoc.media": "Artdoc", "whilewerehere.be": "While We’re Here", "lafabricanocturna.com": "La Fabrica Nocturna"}
    return known.get(h, h)


def pick(v, lang):
    return (v or {}).get(lang) or (v or {}).get("en") or ""


def weaver(lang, t):
    """Названия фильмов и имена в биографии сами становятся ссылками."""
    names = {t(f["title"]): f"films/{s}/" for s, f in films.items()} | {t(p["name"]): f"people/{s}/" for s, p in people.items()}
    rx = re.compile("|".join(re.escape(html.escape(n)) for n in sorted(names, key=len, reverse=True)))
    to = {html.escape(n): u for n, u in names.items()}
    return lambda text: Markup(rx.sub(lambda m: f'<a href="{base(lang)}{to[m[0]]}">{m[0]}</a>', html.escape(text or "")))


def base(lang):
    return "/" if lang == "en" else f"/{lang}/"


def embed(u):
    m = re.search(r"(?:youtu\.be/|v=|embed/)([\w-]{11})", u or "")
    if m:
        return f"https://www.youtube-nocookie.com/embed/{m[1]}?autoplay=1&playsinline=1&rel=0"
    m = re.search(r"vimeo\.com/(\d+)", u or "")
    if m:
        return f"https://player.vimeo.com/video/{m[1]}?autoplay=1&dnt=1"
    m = re.search(r"rutube\.ru/(?:video|play/embed)/(\w+)", u or "")
    if m:
        return f"https://rutube.ru/play/embed/{m[1]}"
    m = re.search(r"(?:vk\.com|vkvideo\.ru)/.*?video(-?\d+)_(\d+)", u or "")
    return f"https://vk.com/video_ext.php?oid={m[1]}&id={m[2]}&autoplay=1" if m else ""


def group(kind, src):
    """Каждому человеку, фестивалю и теме: его фильмы в общем порядке."""
    g = OrderedDict((s, []) for s in src)
    for s in order:
        f = films[s]
        keys = {"people": [p for _, p in f.get("crew", []) if p in people], "studios": [p for _, p in f.get("crew", []) if p in studios], "festivals": [a["festival"] for a in f.get("awards", [])], "themes": f.get("themes", []), "making": f.get("making", [])}[kind]
        for k in dict.fromkeys(keys):
            g[k].append(s)
    return OrderedDict(sorted(((k, v) for k, v in g.items() if v or any(k in (p.get(kind) or []) for p in photos)), key=lambda x: -len(x[1])))


def related(s):
    f, score = films[s], {}
    for o in order:
        if o != s:
            g = films[o]
            n = 2 * len(set(f.get("themes", [])) & set(g.get("themes", []))) + len({p for _, p in f.get("crew", [])} & {p for _, p in g.get("crew", [])})
            if n:
                score[o] = n
    return sorted(score, key=lambda o: -score[o])


def honours(p, found):
    """Награды человека одним списком, свежие сверху: общие с Анной (со ссылками) и его собственные."""
    yr = {m["title"].get("ru"): m.get("year") for m in p.get("more", [])}
    out = [dict(year=a.get("year"), by=a.get("year") or films[s]["year"], fest=festivals[a["festival"]]["name"], to=f"festivals/{a['festival']}/", prize=a.get("prize"), result=a["result"], film=films[s]["title"], film_to=f"films/{s}/")
           for s in found for a in films[s].get("awards", []) if a["result"] != "selection"]
    out += [dict(year=a.get("year"), by=a.get("year") or yr.get(a["film"].get("ru")) or 0, fest=a["fest"], prize=a.get("prize"), result="prize" if a.get("prize") else "selection", film=a["film"]) for a in p.get("own_awards", [])]
    return sorted(out, key=lambda a: (-a["by"], a["result"] == "selection"))


def main():
    from PIL import Image
    env = Environment(loader=FileSystemLoader(R / "_templates"), autoescape=True, trim_blocks=True, lstrip_blocks=True)
    env.filters["extract"] = lambda k, d: d[k]
    links = {k: group(k, src) for k, src in (("people", people), ("studios", studios), ("festivals", festivals), ("themes", themes), ("making", making))}
    rank = ranks.get("festivals", [])       # важные фестивали первыми, новые в конец
    links["festivals"] = dict(sorted(links["festivals"].items(), key=lambda x: rank.index(x[0]) if x[0] in rank else len(rank)))
    src = {"people": people, "studios": studios, "festivals": festivals, "themes": themes, "making": making}

    def around(kind, slug, found):
        """С чем ещё связана страница: люди, студии, фестивали и темы её фильмов, со счётчиками."""
        out = {}
        for k, g in links.items():
            n = {s: len(set(v) & set(found)) for s, v in g.items() if (k, s) != (kind, slug)}
            n = {s: c for s, c in sorted(n.items(), key=lambda x: -x[1]) if c}
            if n:
                out[k] = n
        return out
    pages = [("", "home", {})]
    pages += [(f"films/{s}/", "film", {"f": films[s], "related": related(s), "next": films[order[(i + 1) % len(order)]]}) for i, s in enumerate(order)]
    prizes = [{**a, "film": f} for f in films.values() for a in f.get("awards", []) if a["result"] == "prize"]
    prizes.sort(key=lambda a: (-(a.get("year") or a["film"]["year"]), a["festival"]))
    pages.append(("about/", "about", {"bio": bio, "prizes": prizes}))
    pages.append(("people/", "people", {}))
    for k, g in links.items():
        pages += [(f"{k}/{s}/", "list", {"item": src[k][s], "kind": k, "found": v, "around": around(k, s, v), "honours": honours(people[s], v) if k == "people" and people[s].get("own_awards") else [], "did": {f: [r for r, p in films[f].get("crew", []) if p == s] for f in v} if k == "people" else {}}) for s, v in g.items()]
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(R / "assets", OUT / "assets")
    frags, urls, total, papers = {}, [], 0, {}
    best = [f for f in (films[s] for s in order) if f.get("featured")]
    best = sorted(best, key=lambda f: "director" not in f["roles"])[:6]       # в резюме сначала её режиссёрские работы
    for lang in LANGS:
        t = lambda v, l=lang: pick(v, l)
        w = {k: pick(v, lang) for k, v in words.items()}
        num = lambda n, l=lang: str(n).rstrip("0").rstrip(".").replace(".", "." if l == "en" else ",") if isinstance(n, float) else str(n)
        common = dict(t=t, w=w, num=num, lang=lang, base=base(lang), langs=LANGS, names={"en": "English", "ru": "Русский", "pt": "Português", "es": "Español"}, site=site, films=films, order=order, people=people, studios=studios, festivals=festivals, themes=themes, making=making, src=src, links=links, embed=embed, photos=photos, site_name=lambda u, w=w: site_name(u, w), weave=weaver(lang, t))
        for kind in ("phone", "a4"):
            papers[lang, kind] = env.get_template("cv.html").render({**common, "kind": kind, "bio": bio, "prizes": prizes, "best": best, "shrunk": cv.shrunk, "today": datetime.date.today().strftime("%d.%m.%Y")})
        for path, tpl, data in pages:
            url = base(lang) + path
            ctx = {**common, **data, "path": path, "alts": {l: site["url"] + base(l) + path for l in LANGS}, "alt_paths": {l: base(l) + path for l in LANGS}, "url": site["url"] + url}
            name, role = t(site["name"]), t(site["role"])
            u, here, image, nodes, trail = site["url"], ctx["url"], "", [], []
            if tpl == "film":
                f = data["f"]
                title, desc = seo.film(f, lang, t, name, people, w)
                image = f"/assets/img/{f['pic']}" if f["pic"] and not f["pic"].endswith(".svg") else ""
                nodes, trail = [seo.movie(f, here, lang, t, site, people, studios, festivals, w)], [(w["films"], u + base(lang) + "#films"), (t(f["title"]), here)]
            elif tpl == "list":
                it, x = data["item"], t(data["item"]["name"])
                title = seo.PERSON[lang].format(who=x, job=seo.job(it, w, lang)) if it.get("lead") else seo.LISTS[data["kind"]][lang].format(x=x, name=name)
                desc = t(it["lead"]) if it.get("lead") else f"{title}. " + ", ".join(t(films[k]["title"]) for k in data["found"]) + "."
                trail = [(w[data["kind"]], u + base(lang) + ("people/" if data["kind"] == "people" else "")), (x, here)]
                if it.get("photo"):
                    image = f"/assets/img/{it['photo']}"
                if it.get("lead"):
                    nodes = [{"@type": "ProfilePage", "url": here, "mainEntity": {"@type": "Person", "name": x, "alternateName": [v for v in it["name"].values() if v != x], "jobTitle": seo.job(it, w, lang), "url": here, "image": u + image, "description": t(it["lead"]), "sameAs": it.get("links", [])}}]
            elif tpl == "about":
                title, desc, image = seo.ABOUT[lang].format(name=name), t(bio["lead"]), f"/assets/img/{site['portrait']}"
                nodes, trail = [{"@type": "ProfilePage", "url": here, "mainEntity": seo.anna(site, t, lang)}], [(w["about"], here)]
            elif tpl == "people":
                title, desc, trail = seo.PEOPLE[lang].format(name=name), w["people_lead"] + " " + ", ".join(t(people[k]["name"]) for k in list(links["people"])[:6]) + ".", [(w["people"], here)]
            else:
                title, desc = (v.format(name=name) for v in seo.HOME[lang])
                image = f"/assets/img/{site['portrait']}"
                nodes = [{"@type": "WebSite", "@id": u + "/#site", "name": "By Anna Art", "alternateName": [name, "byanna.art"], "url": u + "/", "inLanguage": list(LANGS)}, seo.anna(site, t, lang)]
            if trail:
                nodes.append(seo.crumbs(name, u + base(lang), trail))
            show = seo.indexable(tpl, data)
            ctx.update(noindex=not show, locale=seo.LOCALE, twitter="summary_large_image" if tpl == "film" and image else "summary")
            ld = {"@context": "https://schema.org", "@graph": nodes}
            ctx.update(title=title, desc=desc, image=image, ld=json.dumps(ld, ensure_ascii=False).replace("<", "\\u003c") if ld else "")
            body = env.get_template(tpl + ".html").render(ctx)
            full = env.get_template("base.html").render({**ctx, "body": body})
            out = OUT / url.lstrip("/") / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(full, "utf-8")
            if show:
                urls.append((site["url"] + url, ctx["alts"]))
            total += 1
            frags[url] = {"t": title, "l": lang, "h": env.get_template("shell.html").render({**ctx, "body": body})}
    w = {k: pick(v, "en") for k, v in words.items()}
    (OUT / "404.html").write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>404</title><link rel="stylesheet" href="/assets/style.css"><main class="list"><header><h1>{w["not_found"]}</h1><p><a href="/">{pick(site["name"], "en")}</a></p></header></main></html>', "utf-8")
    sm = "".join(f"<url><loc>{u}</loc>" + "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{a}"/>' for l, a in alts.items()) + "</url>" for u, alts in urls)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{sm}</urlset>', "utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\n" + ("Disallow: /\n" if site.get("draft") else f"Allow: /\nSitemap: {site['url']}/sitemap.xml\n"), "utf-8")
    (OUT / "CNAME").write_text(site["url"].split("//")[1] + "\n", "utf-8")
    (OUT / ".nojekyll").write_text("", "utf-8")
    icon = Image.new("RGB", (120, 120), (17, 16, 16))
    icon.paste((236, 234, 231), (22, 34, 98, 86))
    icon.save(OUT / "favicon.png")
    icon.resize((48, 48)).save(OUT / "favicon.ico")
    cv.make(OUT, papers, site["url"], site["portrait"])
    # метка версии в адресах: браузер сразу берёт новые стили и фото, а не старые из памяти
    tags = {}
    def stamp(m):
        f = OUT / m[1].lstrip("/")
        if m[1] not in tags:
            tags[m[1]] = "?v=" + hashlib.md5(f.read_bytes()).hexdigest()[:8] if f.is_file() else ""
        return f'="{m[1]}{tags[m[1]]}"'
    for f in OUT.rglob("*.html"):
        f.write_text(re.sub(r'="(/assets/[^"?]+)"', stamp, f.read_text("utf-8")), "utf-8")
    print(f"Готово: {total} страниц, {len(films)} фильмов, поисковикам: {len(urls)}")
    if "--preview" in sys.argv:
        preview(frags)


def preview(frags):
    """Весь сайт одним файлом: страницы переключает маленький скрипт."""
    uri = lambda p, m: f"data:{m};base64," + base64.b64encode(p.read_bytes()).decode()
    css = re.sub(r"url\((fonts/[^)]+)\)", lambda m: "url(" + uri(R / "assets" / m[1], "font/woff2") + ")", (R / "assets/style.css").read_text("utf-8"))
    imgs = {f"/assets/img/{p.name}": uri(p, {".svg": "image/svg+xml", ".png": "image/png", ".webp": "image/webp"}.get(p.suffix, "image/jpeg")) for p in (R / "assets/img").iterdir()}
    frags = {k: {**v, "h": v["h"].replace('href="/assets/cv/', f'target="_blank" href="{site["url"]}/assets/cv/')} for k, v in frags.items()}
    j = lambda x: json.dumps(x, ensure_ascii=False).replace("<", "\\u003c")
    js = (R / "assets/site.js").read_text("utf-8")
    router = """
var P=%s,I=%s,app=document.getElementById('app');
function go(u,push){var m=u.split('#'),p=P[m[0]]||P['/'];app.innerHTML=p.h.replace(/src="(\\/assets\\/img\\/[^"]+)"/g,function(a,b){return 'src="'+I[b]+'"'});
document.title=p.t;document.documentElement.lang=p.l;byannaStart(app);if(push){try{history.pushState(u,'')}catch(e){}}
var a=m[1]&&document.getElementById(m[1]);if(a)a.scrollIntoView();else scrollTo(0,0)}
document.addEventListener('click',function(e){var a=e.target.closest('a');if(!a)return;var h=a.getAttribute('href');if(h&&h[0]==='#'){var g=document.getElementById(h.slice(1));if(g){e.preventDefault();g.scrollIntoView()}return}if(h&&h[0]==='/'){e.preventDefault();go(h,true)}});
addEventListener('popstate',function(e){go(e.state||'/',false)});go('/',false);
""" % (j(frags), j(imgs))
    (R.parent / "preview.html").write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>byanna.art, черновик</title><meta name="claude:search" content="Draft of a dark portfolio website for a documentary filmmaker: a full-screen film carousel, looping reels, film pages and an index linking films by people, festivals and themes, in four languages."><style>{css}</style></head><body><div id="app"></div><script>window.byannaPreview=true</script><script>{js}</script><script>{router}</script></body></html>', "utf-8")
    print("preview.html:", (R.parent / "preview.html").stat().st_size // 1024, "КБ")


main()
