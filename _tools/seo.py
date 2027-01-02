"""Что видят поисковики: заголовки, описания, разметка и какие страницы им показывать.
Русские страницы пишем под Яндекс (полные русские слова запроса: «документальный фильм», «режиссёр», «оператор»),
английские, португальские и испанские под Google (коротко: название, год, жанр, имя)."""

KIND = {"doc": {"en": "documentary", "ru": "документальный фильм", "pt": "documentário", "es": "documental"},
        "animation": {"en": "animated film", "ru": "анимационный фильм", "pt": "filme de animação", "es": "película de animación"}}
HOME = {
    "en": ("{name}, documentary and animation director, cinematographer",
           "{name} is a documentary and animation director and cinematographer, a graduate of VGIK and DocNomads. Her films have screened at Visions du Réel, Hot Docs and Doclisboa. She also teaches documentary directing."),
    "ru": ("{name} – режиссёр документального и анимационного кино, оператор",
           "{name}, режиссёр документального и анимационного кино, оператор. Выпускница ВГИКа и DocNomads. Фильмы, видео, награды, биография. Преподаёт режиссуру документального кино."),
    "pt": ("{name}, realizadora de cinema documental e de animação, diretora de fotografia",
           "{name} é realizadora de cinema documental e de animação e diretora de fotografia, formada no VGIK e no DocNomads. Os seus filmes passaram por Doclisboa, Visions du Réel e Hot Docs. Ensina realização de documentário."),
    "es": ("{name}, directora de cine documental y de animación, directora de fotografía",
           "{name} es directora de cine documental y de animación y directora de fotografía, formada en el VGIK y en DocNomads. Sus películas han pasado por Visions du Réel, Hot Docs y Doclisboa. Enseña dirección de documentales.")}
ABOUT = {"en": "{name}: biography, filmography, awards, teaching", "ru": "{name}: биография, фильмография, награды режиссёра документального кино",
         "pt": "{name}: biografia, filmografia, prémios, ensino", "es": "{name}: biografía, filmografía, premios, enseñanza"}
PEOPLE = {"en": "People {name} makes films with", "ru": "Съёмочная группа: с кем снимает {name}", "pt": "Pessoas com quem {name} faz filmes", "es": "Personas con las que {name} hace cine"}
PERSON = {"en": "{who}, {job}: films, awards, video", "ru": "{who}, {job} документального кино: фильмы, награды, видео", "pt": "{who}, {job}: filmes, prémios, vídeo", "es": "{who}, {job}: películas, premios, vídeo"}
JOB = {"director": {"en": "documentary director", "ru": "режиссёр", "pt": "realização de documentários", "es": "dirección de documentales"},
       "cinematographer": {"en": "documentary cinematographer and director", "ru": "оператор и режиссёр", "pt": "fotografia e realização de documentários", "es": "fotografía y dirección de documentales"}}
LISTS = {
    "people": {"en": "{x}: films with {name}", "ru": "{x}: фильмы с Анной Артемьевой", "pt": "{x}: filmes com {name}", "es": "{x}: películas con {name}"},
    "studios": {"en": "{x}: films with {name}", "ru": "{x}: документальные фильмы с Анной Артемьевой", "pt": "{x}: filmes com {name}", "es": "{x}: películas con {name}"},
    "festivals": {"en": "{x}: films by {name} at the festival", "ru": "{x}: фильмы Анны Артемьевой на фестивале", "pt": "{x}: filmes de {name} no festival", "es": "{x}: películas de {name} en el festival"},
    "themes": {"en": "{x}: documentaries by {name}", "ru": "{x}: документальные фильмы Анны Артемьевой", "pt": "{x}: documentários de {name}", "es": "{x}: documentales de {name}"},
    "making": {"en": "{x}: films by {name}", "ru": "{x}: фильмы Анны Артемьевой", "pt": "{x}: filmes de {name}", "es": "{x}: películas de {name}"}}
MORE_RU = "Видео, кадры, награды и съёмочная группа."
LOCALE = {"en": "en_GB", "ru": "ru_RU", "pt": "pt_PT", "es": "es_ES"}
ENOUGH = {"people": 2, "studios": 2, "festivals": 3, "themes": 2, "making": 2}     # меньше фильмов: страница есть, но поисковикам не нужна
ALSO = ["Anna Artemyeva", "Анна Артемьева", "Anna Artemeva", "Anna Artemieva"]


def indexable(tpl, data):
    return tpl != "list" or bool(data["item"].get("lead")) or len(data["found"]) >= ENOUGH[data["kind"]]


def job(p, w, lang):
    j = (p.get("jobs") or [""])[0]
    return JOB[j][lang] if j in JOB else w.get(j, "").lower()


def film(f, lang, t, name, people, w):
    """Заголовок и описание фильма: кто что сделал, коротко и правдиво."""
    kind = KIND["animation" if f.get("format") == "animation" else "doc"][lang]
    own, gl, x = "director" in f["roles"], (f.get("gloss") or {}).get(lang), t(f["title"])
    if not own and "cinematographer" not in f["roles"]:      # Анна здесь и не режиссёр, и не оператор: называем её работу как есть
        did = w[f["roles"][0]]
        return f"{x}, {kind}, {f['year']}, {did.lower()}: {name}", " ".join(s for s in (t(f.get("logline")), f"{did}: {name}.") if s)
    if lang == "ru":
        x = x if "«" in x else f"«{x}»"
        title = f"{x} – {kind} {f['year']} года, {'режиссёр' if own else 'оператор'} {name}"
    elif lang == "en":
        title = f"{x} ({f['year']}), {kind}{' by' if own else ', cinematography by'} {name}"
    else:
        title = f"{x}{f' ({gl})' if gl else ''}, {kind}, {f['year']}{', ' if own else (', fotografia: ' if lang == 'pt' else ', fotografía: ')}{name}"
    boss = next((t(people[p]["name"]) for r, p in f.get("crew", []) if r == "director" and p in people), "")
    who = {"en": (f"Directed by {boss or name}." if own or boss else "") + ("" if own else f" Cinematography by {name}."), "ru": f"Режиссёр {boss or name}." if own else f"Режиссёр {boss}, оператор {name}." if boss else f"Оператор {name}.",
           "pt": (f"Realização: {boss or name}." if own or boss else "") + ("" if own else f" Fotografia: {name}."), "es": (f"Dirección: {boss or name}." if own or boss else "") + ("" if own else f" Fotografía: {name}.")}[lang]
    desc = " ".join(s for s in (t(f.get("logline")), who, MORE_RU if lang == "ru" and f.get("video") else "") if s)
    return title, desc


def anna(site, t, lang):
    u = site["url"]
    return {"@type": "Person", "@id": u + "/#anna", "name": t(site["name"]), "alternateName": [a for a in ALSO if a != t(site["name"])], "jobTitle": t(site["role"]), "url": u + "/",
            "image": f"{u}/assets/img/{site['portrait']}", "email": site["email"], "alumniOf": [{"@type": "CollegeOrUniversity", "name": n} for n in ("VGIK", "DocNomads")],
            "knowsAbout": ["documentary film", "cinematography", "cut-out animation"], "sameAs": site.get("same_as", [])}


def movie(f, url, lang, t, site, people, studios, festivals, words):
    d = {"@type": "Movie", "@id": url + "#film", "name": t(f["title"]), "url": url, "dateCreated": str(f["year"]), "genre": KIND["animation" if f.get("format") == "animation" else "doc"][lang],
         "description": t(f.get("logline")), "countryOfOrigin": [{"@type": "Country", "name": words[c]} for c in f.get("countries", [])]}
    alt = [v for v in [(f.get("gloss") or {}).get(lang), f["title"].get("ru"), f["title"].get("en")] if v and v != d["name"]]
    if alt:
        d["alternateName"] = alt
    if f.get("pic"):
        d["image"] = f"{site['url']}/assets/img/{f['pic']}"
    if f.get("minutes"):
        d["duration"] = f"PT{int(f['minutes'])}M"
    me = {"@type": "Person", "@id": site["url"] + "/#anna", "name": t(site["name"])}
    crew = lambda r: [{"@type": "Person", "name": t(people[p]["name"])} for x, p in f.get("crew", []) if x == r and p in people]
    d["director"] = me if "director" in f["roles"] else crew("director")
    if "director" not in f["roles"]:
        d["contributor"] = me
    for key, role in (("producer", "producer"), ("musicBy", "music")):
        if crew(role):
            d[key] = crew(role)
    firm = [{"@type": "Organization", "name": t(studios[p]["name"])} for x, p in f.get("crew", []) if p in studios]
    if firm:
        d["productionCompany"] = firm
    won = [f"{t(festivals[a['festival']]['name'])}: {t(a.get('prize')) or words['prize']}" for a in f.get("awards", []) if a["result"] == "prize"]
    if won:
        d["award"] = won
    if f.get("links"):
        d["sameAs"] = f["links"]
    return {k: v for k, v in d.items() if v}


def crumbs(home, start, trail):
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate([(home, start)] + trail, 1)]}
