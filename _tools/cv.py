"""Резюме в PDF: для телефона (одна длинная страница) и А4, на каждом языке. Печатает Chrome с собранных страниц.
Не вышло: берём прошлые файлы с живого сайта, чтобы кнопки не сломались."""
import functools, re, shutil, threading, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def shrunk(name):
    """Адрес уменьшенной копии картинки для резюме: её сделает make()."""
    return f"/assets/img/{name}" if name.endswith(".svg") else f"/_cv/img/{name}.jpg"


def copies(out, pages, portrait):
    """Кадры в общем тоне сайта и небольшие: PDF легко отправить письмом."""
    from PIL import Image, ImageOps
    (out / "_cv/img").mkdir(parents=True, exist_ok=True)
    for name in {n for p in pages.values() for n in re.findall(r'"/_cv/img/([^"]+)\.jpg"', p)}:
        im = Image.open(out / "assets/img" / name).convert("RGBA")
        bg = Image.new("RGBA", im.size, (17, 16, 16, 255))
        im = Image.alpha_composite(bg, im).convert("RGB")
        im.thumbnail((760, 760))
        if name != portrait:
            im = ImageOps.colorize(ImageOps.grayscale(im), (0, 0, 0), (255, 252, 243))
        im.save(out / "_cv/img" / f"{name}.jpg", quality=84)


def make(out, pages, live, portrait):
    """pages: {(язык, вид): html}. Кладёт PDF в assets/cv."""
    to, tmp = out / "assets/cv", out / "_cv"
    to.mkdir(parents=True, exist_ok=True)
    tmp.mkdir(exist_ok=True)
    copies(out, pages, portrait)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(out)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(channel="chrome", args=["--no-sandbox"])
            for (lang, kind), page in pages.items():
                (tmp / f"{lang}-{kind}.html").write_text(page, "utf-8")
                g = b.new_page(viewport={"width": 390 if kind == "phone" else 794, "height": 900})
                g.emulate_media(media="screen")
                g.goto(f"http://127.0.0.1:{srv.server_port}/_cv/{lang}-{kind}.html", wait_until="load")
                g.evaluate("document.fonts.ready")
                f = str(to / f"anna-artemyeva-{lang}-{kind}.pdf")
                if kind == "phone":
                    h = g.evaluate("Math.ceil(document.body.getBoundingClientRect().height)") + 2
                    g.pdf(path=f, print_background=True, width="390px", height=f"{h}px")
                else:
                    g.add_style_tag(content="@page{size:A4;margin:12mm 0 10mm}@page:first{margin-top:0}")
                    g.pdf(path=f, print_background=True, prefer_css_page_size=True)
                g.close()
            b.close()
        print("резюме:", len(pages), "файлов")
    except Exception as e:
        print("резюме не собралось, беру прошлое:", str(e).splitlines()[0])
        for lang, kind in pages:
            n = f"anna-artemyeva-{lang}-{kind}.pdf"
            try:
                (to / n).write_bytes(urllib.request.urlopen(f"{live}/assets/cv/{n}", timeout=20).read())
            except OSError:
                print("нет файла", n)
    finally:
        srv.shutdown()
        shutil.rmtree(tmp)
