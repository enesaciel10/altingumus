import re

import requests
from bs4 import BeautifulSoup


def parse_price_tl(text):
    m = re.search(r"(\d[\d\.\s]*,\d{2}|\d[\d\.]*)\s*(?:TL|₺)?", text.strip(), re.I)
    if not m:
        return None
    raw = m.group(1).replace(" ", "")
    if "," in raw:
        raw = raw.replace(".", "").replace(",", ".")
    elif raw.count(".") > 1 or len(raw.split(".")[-1]) == 3:
        raw = raw.replace(".", "")
    try:
        val = float(raw)
        return val if val > 0 else None
    except ValueError:
        return None


def temiz(el):
    return " ".join(el.get_text(" ", strip=True).split())


def extract_price_from_html(html, kaynak):
    haric = [t.lower() for t in kaynak.get("haric_tut", ["havale", "eft"])]
    is_rima = "rima" in (kaynak.get("id", "") + kaynak.get("url", "")).lower()
    if is_rima:
        haric += ["gel-al", "gel al", "mağazadan teslim", "teslim noktası"]

    def blocked(text):
        t = " ".join((text or "").lower().split())
        return any(bad in t for bad in haric)

    m = re.search(r'id=["\']credit-card-price["\'][^>]*>(.*?)</', html, re.S | re.I)
    if m:
        txt = " ".join(re.sub(r"<[^>]+>", " ", m.group(1)).split())
        val = parse_price_tl(txt) if txt and not blocked(txt) else None
        if val:
            return val, "OK (#credit-card-price)"

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    el = soup.select_one("#credit-card-price, .credit-card-box .price-value")
    if el:
        txt = temiz(el)
        val = parse_price_tl(txt) if txt and not blocked(txt) else None
        if val:
            return val, "OK (css selector)"

    if is_rima:
        for tr in soup.find_all("tr"):
            cells = [temiz(c) for c in tr.find_all(["th", "td"])]
            row = " ".join(cells).lower()
            if "sigortalı kargo" in row and not blocked(row):
                for cell in cells[1:]:
                    low = cell.lower()
                    if "havale" in low or "eft" in low or blocked(cell):
                        continue
                    val = parse_price_tl(cell)
                    if val:
                        return val, "OK (Rima Sigortalı Kargo - K.Kartı)"

    adaylar = []
    for el in soup.find_all(["div", "section", "article", "tr", "li"]):
        txt = temiz(el)
        low = txt.lower()
        if not txt or len(txt) > 500:
            continue
        if not any(k in low for k in ["kredi kartı", "tek çekim", "k.kartı", "kartla"]):
            continue
        if "havale" in low or "eft" in low or blocked(txt):
            continue
        price = parse_price_tl(txt)
        if price:
            adaylar.append((len(txt), price))
    if adaylar:
        return min(adaylar, key=lambda x: x[0])[1], "OK"

    for tag in soup.find_all(string=re.compile(r"kredi\s*kartı|tek\s*çekim|k\.\s*kartı", re.I)):
        base = tag.find_parent(["div", "section", "article", "li", "td"]) or tag.parent
        scopes = [s for s in (tag.parent, base, base.parent if base else None) if s is not None]
        if any(blocked(temiz(s)) for s in scopes):
            continue
        for scope in scopes:
            txt = temiz(scope)
            if txt and len(txt) <= 600:
                val = parse_price_tl(txt)
                if val:
                    return val, "OK (Etiket-fiyat yakınlığı)"

    return None, "Kredi kartı/tek çekim (Rima için sigortalı kargo) seçeneği bulunamadı"


def fetch_html_playwright(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=25000)
        try:
            page.wait_for_function(
                "() => { const el = document.querySelector('#credit-card-price');"
                " return el && /\\d/.test(el.textContent || ''); }", timeout=8000)
        except Exception:
            page.wait_for_timeout(2000)
        html = page.content()
        browser.close()
        return html


def check_source(kaynak):
    url = kaynak.get("url", "")
    method = kaynak.get("cekme_yontemi", "auto")
    html, hata = None, None
    if method in ("auto", "requests"):
        try:
            r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200 and r.text.strip():
                html = r.text
            else:
                hata = f"HTTP {r.status_code}"
        except Exception as exc:
            hata = f"requests hatası: {exc}"
    if (html is None or method == "playwright") and method != "requests":
        try:
            html = fetch_html_playwright(url)
        except Exception as exc:
            return None, f"Playwright başarısız ({hata or 'zorunlu'}): {exc}"
    if not html:
        return None, hata or "HTML alınamadı"
    price, reason = extract_price_from_html(html, kaynak)
    if price is None:
        return None, reason
    return price + float(kaynak.get("ek_maliyet_tl", 0) or 0), reason
