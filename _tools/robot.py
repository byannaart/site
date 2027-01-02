"""Робот сайта: прибирает за админкой. Запускается сам перед каждой сборкой (build.py).
 – заводит страницы тем, кого вписали в «Нет в списке?», и ставит связь в фильме;
 – уменьшает большие фото, переводит HEIC с айфона в JPG, убирает координаты съёмки;
 – даёт новым страницам читаемые адреса (content/slugs.yml) и ставит новый фильм первым;
 – приводит данные из формы (content/*.yml, текст на русском и переводы рядом) к виду, который понимает сборка.
Нет перевода: имена и названия пишем латиницей, остальной текст на других языках не показываем."""
import re, sys
from pathlib import Path
import yaml

R = Path(__file__).resolve().parent.parent
C, IMG = R / "content", R / "assets/img"
KINDS = ("films", "people", "studios", "festivals", "themes", "making")
PICS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".avif"}
MAX = 2000
LAT = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюя", "a b v g d e e zh z i y k l m n o p r s t u f kh ts ch sh shch - y - e yu ya".split()))
LAT["ъ"] = LAT["ь"] = ""
CYR = re.compile("[а-яё]", re.I)


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, _):
        return True


def dump(d):
    return yaml.dump(d, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=100000)


def clean(v):
    """Пустые поля формы (null, "", []) для сборки всё равно что отсутствуют."""
    if isinstance(v, dict):
        return {k: x for k, x in ((k, clean(x)) for k, x in v.items()) if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [x for x in (clean(x) for x in v) if x not in (None, "", [], {})]
    return v.strip() if isinstance(v, str) else v


def load(p):
    return clean(yaml.safe_load(p.read_text("utf-8")) or {}) if p.exists() else {}


def latin(t):
    out = []
    for c in str(t):
        x = LAT.get(c.lower(), c)
        out.append(x.capitalize() if c.isupper() and c.lower() in LAT else x)
    return re.sub("[«»„“]", "", "".join(out))


def slugify(t):
    return re.sub(r"[^a-z0-9]+", "-", latin(t).lower()).strip("-")[:60].strip("-") or "page"


def norm(t):
    return " ".join(re.sub(r"[^\w]+", " ", str(t or "").lower().replace("ё", "е")).split())


def lst(v):
    return v if isinstance(v, list) else [v] if v else []


# ---------- 1. «Нет в списке?»
def adopt():
    for p in (C / "people").glob("*.yml"):               # студии давно живут в своём списке
        if load(p).get("kind") == "studio":
            p.unlink()
    docs = {k: {p.stem: load(p) for p in (C / k).glob("*.yml")} for k in KINDS}

    def find(kind, name, **extra):
        for s, d in docs[kind].items():
            if norm(name) in [norm(x) for x in (*(d["name"].values() if isinstance(d.get("name"), dict) else [d.get("name")]), d.get("en"), *str(d.get("aliases") or "").split(","))]:
                return s
        base = s = slugify(name)
        n = 1
        while s in docs[kind]:
            n += 1
            s = f"{base}-{n}"
        docs[kind][s] = {"name": name, **extra}
        (C / kind).mkdir(exist_ok=True)
        (C / kind / f"{s}.yml").write_text(dump(docs[kind][s]), "utf-8")
        print("новая страница:", kind, s)
        return s

    for p in (C / "films").glob("*.yml"):
        raw = yaml.safe_load(p.read_text("utf-8")) or {}
        was = dump(raw)
        for row in raw.get("crew") or []:
            new = str(row.pop("who_new", None) or "").strip()
            if new:
                row["who"] = find("people", new)
        for row in raw.get("awards") or []:
            new = str(row.pop("festival_new", None) or "").strip()
            if new:
                row["festival"] = find("festivals", new)
        for field in ("studios", "themes", "making"):
            for new in lst(raw.pop(field + "_new", None)):
                if str(new or "").strip():
                    s = find(field, str(new).strip())
                    raw[field] = lst(raw.get(field)) + ([] if s in lst(raw.get(field)) else [s])
        if dump(raw) != was:
            p.write_text(dump(raw), "utf-8")


# ---------- 2. Фото
def shrink():
    from PIL import Image, ImageOps
    try:
        import pillow_heif
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    moved = {}
    for f in sorted(IMG.iterdir()):
        ext = f.suffix.lower()
        if ext not in PICS:
            continue
        try:
            im = Image.open(f)
            heic, gps = ext in (".heic", ".heif"), bool(im.getexif().get_ifd(0x8825))
            if not (heic or gps or max(im.size) > MAX or (ext != ".png" and f.stat().st_size > 1_500_000)):
                continue
            icc = im.info.get("icc_profile")
            im = ImageOps.exif_transpose(im)
            im.thumbnail((MAX, MAX), Image.LANCZOS)
            to, n = f, 1
            if heic:
                to = f.with_suffix(".jpg")
                while to.exists():
                    n += 1
                    to = f.with_name(f"{f.stem}-{n}.jpg")
            jpg = to.suffix.lower() in (".jpg", ".jpeg")
            if jpg:
                im = im.convert("RGB")
            bare = Image.new(im.mode, im.size)          # новый холст: без координат и прочих сведений о съёмке
            bare.paste(im)
            for q in (85, 75, 65, 50):
                bare.save(to, icc_profile=icc, **({"quality": q, **({"progressive": True, "optimize": True} if jpg else {})} if to.suffix.lower() != ".png" else {}))
                if to.suffix.lower() == ".png" or to.stat().st_size <= 1_500_000:
                    break
            if to != f:
                f.unlink()
                moved[f.name] = to.name
            print("фото уменьшено:", to.name)
        except Exception as e:                           # одно битое фото не останавливает сайт
            print("фото пропущено:", f.name, e)
    if moved:
        for p in C.rglob("*.yml"):
            s = new = p.read_text("utf-8")
            for a, b in moved.items():
                new = new.replace(a, b)
            if new != s:
                p.write_text(new, "utf-8")


# ---------- 3. Адреса и порядок
def address():
    """Файл из админки называется film-20270102…: адрес страницы берём из названия один раз и больше не меняем."""
    f = C / "slugs.yml"
    have = load(f)
    was = dict(have)
    taken = {p.stem for k in KINDS for p in (C / k).glob("*.yml")} | set(have.values())
    for k in KINDS:
        for p in sorted((C / k).glob("*.yml")):
            if p.stem in have or not re.search(r"\d{8,}", p.stem):
                continue
            d = load(p)
            name = (d.get("en") or {}).get("title") if k == "films" else d.get("en")
            name = name or d.get("title") or d.get("name")
            if not name:
                continue
            base = s = slugify(name)
            n = 1
            while s in taken:
                n += 1
                s = f"{base}-{n}"
            taken.add(s)
            have[p.stem] = s
    if have != was:
        f.write_text("# Адреса страниц, созданных в админке. Ведёт робот, руками не менять\n" + dump(have), "utf-8")
    o = C / "order.yml"
    d = yaml.safe_load(o.read_text("utf-8")) or {}
    was = dump(d)
    for k in ("films", "festivals"):
        now = [p.stem for p in sorted((C / k).glob("*.yml"))]
        old = [s for s in dict.fromkeys(lst(d.get(k))) if s in now]
        fresh = [s for s in now if s not in old]
        d[k] = fresh + old if k == "films" else old + fresh
    if dump(d) != was:
        o.write_text(dump(d), "utf-8")
    return have


# ---------- 4. Из формы в данные сайта
def speak(text, tr, name=False):
    """Русский текст и переводы в один словарь языков."""
    if isinstance(text, dict):                           # файл прежнего вида: языки уже внутри
        return text
    d = {"ru": text, **{k: v for k, v in tr.items() if k in ("en", "pt", "es")}}
    if text and not d.get("en"):
        d["en"] = text if not CYR.search(text) else latin(text) if name else None
    return {k: v for k, v in d.items() if v}


def pic(v):
    v = str(v or "").rsplit("/", 1)[-1]
    if v and not (IMG / v).exists():
        print("нет картинки:", v)
        return ""
    return v


def film(s, d, roles, countries):
    if not d.get("title") or not d.get("year"):
        print(f"{s}: нет названия или года, фильм пока не показываю")
        return None
    tr = {k: d.pop(k, None) or {} for k in ("en", "pt", "es")}
    gloss = {k: tr[k]["title"] for k in ("pt", "es") if tr[k].get("title")}
    d["title"] = speak(d["title"], {"en": tr["en"].get("title")}, name=True)
    d["logline"] = speak(d.get("logline"), {k: v.get("logline") for k, v in tr.items()})
    if gloss:
        d["gloss"] = gloss
    d["roles"] = [r for r in lst(d.get("roles")) if r in roles] or ["director"]
    d["countries"] = [c for c in lst(d.get("countries")) if c in countries]
    d["format"] = d.get("format") or "short"
    d["themes"], d["making"] = lst(d.get("themes")), lst(d.get("making"))
    d["crew"] = [[c["role"], c["who"]] for c in d.get("crew", []) if c.get("role") in roles and c.get("who")] + [["production", x] for x in lst(d.pop("studios", None))]
    d["awards"] = [{"festival": a["festival"], "result": a.get("result") or "selection", **({"year": a["year"]} if a.get("year") else {}), **({"prize": p} if (p := speak(a.get("prize"), a)) else {})} for a in d.get("awards", []) if a.get("festival")]
    d["sections"] = [x for x, ok in (("directing", "director" in d["roles"]), ("camera", "cinematographer" in d["roles"]), ("animation", d["format"] == "animation" or "animator" in d["roles"])) if ok] or ["other_work"]
    d["still"], d["cover"] = pic(d.get("still")), pic(d.get("cover"))
    d["frames"] = [x for x in map(pic, lst(d.get("frames"))) if x]
    d["links"] = lst(d.get("links"))
    return {k: v for k, v in d.items() if v or k in ("themes", "making", "crew", "awards", "countries", "logline")}


def item(s, d):
    if not d.get("name"):
        print(f"{s}: нет названия, не показываю")
        return None
    d["name"] = speak(d["name"], {k: d.pop(k, None) for k in ("en", "pt", "es")}, name=True)
    if d.get("photo"):
        d["photo"] = pic(d["photo"])
    return d


def collect(words):
    """Всё наполнение сайта, готовое к сборке."""
    adopt()
    shrink()
    alias = address()

    def swap(v):
        if isinstance(v, dict):
            return {k: swap(x) for k, x in v.items()}
        if isinstance(v, list):
            return [swap(x) for x in v]
        return alias.get(v, v) if isinstance(v, str) else v
    roles = {"director", "writer", "editor", "editing", "cinematographer", "camera", "animator", "designer", "sound", "music", "producer", "production"}
    out = {}
    for k in KINDS:
        out[k] = {}
        for p in sorted((C / k).glob("*.yml")):
            d = swap(load(p))
            d = film(p.stem, d, roles, words) if k == "films" else item(p.stem, d)
            if d and not d.get("hidden"):
                s = alias.get(p.stem, p.stem)
                out[k][s] = {**d, "slug": s}
    for s, f in out["films"].items():                    # ссылки на удалённое просто не показываем
        lose = lambda what, x: print(f"{s}: нет в списках: {what} {x}")
        f["crew"] = [c for c in f["crew"] if c[1] in out["people"] or c[1] in out["studios"] or lose("человек или студия", c[1])]
        f["awards"] = [a for a in f["awards"] if a["festival"] in out["festivals"] or lose("фестиваль", a["festival"])]
        for k in ("themes", "making"):
            f[k] = [x for x in f[k] if x in out[k] or lose(k, x)]
    rest = {n: swap(load(C / f"{n}.yml")) for n in ("about", "order", "site")}
    shots = []
    for p in swap(load(C / "photos.yml")).get("photos", []):
        p["file"] = pic(p.get("file"))
        for k in KINDS:
            if k in p:
                p[k] = [x for x in lst(p[k]) if x in out[k]]
        if p["file"]:
            shots.append(p)
    return out, rest, shots
