"""É Pra Você global site: dependency-free publishing regression gate."""
from pathlib import Path
from html.parser import HTMLParser
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://idelta775-hash.github.io/e-pra-voce-mensagens/"
LOCALES = {"pt-BR":"", "en":"en", "es":"es", "fr":"fr", "it":"it", "de":"de",
           "ja":"ja", "ko":"ko", "zh-CN":"zh-cn", "hi":"hi", "ar":"ar", "id":"id"}

class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang = self.direction = None
        self.alts, self.canonical, self.nav, self.articles, self.heading = {}, [], [], 0, 0
        self.in_nav = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang, self.direction = a.get("lang"), a.get("dir")
        if tag == "link" and a.get("rel") == "alternate":
            k, v = a.get("hreflang"), a.get("href")
            assert k not in self.alts, f"Repeated hreflang: {k}"
            self.alts[k] = v
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical.append(a.get("href"))
        if tag == "nav": self.in_nav = True
        if tag == "a" and self.in_nav: self.nav.append(a.get("href"))
        if tag == "article": self.articles += 1
        if tag == "h1": self.heading += 1
    def handle_endtag(self, tag):
        if tag == "nav": self.in_nav = False

def main():
    checked = []
    for lang, slug in LOCALES.items():
        page_path = ROOT / slug / "index.html" if slug else ROOT / "index.html"
        assert page_path.exists(), str(page_path)
        html = page_path.read_text(encoding="utf-8")
        p = Scan(); p.feed(html)
        url = BASE + (slug + "/" if slug else "")
        assert p.lang == lang, (lang, p.lang)
        assert p.direction == ("rtl" if lang == "ar" else None), lang
        assert p.heading == 1, f"Missing or repeated h1: {lang}"
        assert p.canonical == [url], f"Canonical mismatch: {lang}"
        assert len(p.nav) == len(LOCALES), f"Navigation count: {lang}"
        assert len(p.alts) == len(LOCALES)+1, f"Hreflang count: {lang}"
        for other_lang, other_slug in LOCALES.items():
            target = BASE + (other_slug + "/" if other_slug else "")
            assert p.alts.get(other_lang) == target, (lang, other_lang)
            relative = ("../" if slug else "")+(other_slug+"/" if other_slug else "")
            assert relative in p.nav, (lang, relative)
        assert p.alts.get("x-default") == BASE, lang
        if slug: assert p.articles == 3, f"Card count: {lang}"
        checked.append(lang)
    entries = ET.parse(ROOT / "sitemap.xml").getroot()
    urls = [e.text for e in entries.iter() if e.tag.endswith("loc")]
    assert len(urls) == len(set(urls)), "Duplicate sitemap URLs"
    for slug in LOCALES.values():
        assert BASE + (slug+"/" if slug else "") in urls
    print(f"PASS: {len(checked)} locales, {len(LOCALES)+1} hreflang values each, sitemap unique, multilingual navigation")

if __name__ == "__main__":
    main()
