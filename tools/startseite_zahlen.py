"""Traegt die Zahlen der Startseite ein (User 27.12.2026: jede Nacht neu).

Laeuft im naechtlichen Bau (katalog.yml) nach dem Katalog und aendert dort nur
die veroeffentlichte Fassung von index.html und llms.txt. Die Fassung im Repo ist
der Rueckfall: Ist das Backend nicht erreichbar oder ein Wert unplausibel, bleiben
dort die alten Zahlen stehen - die Website wird trotzdem gebaut.

Lokal: python tools/startseite_zahlen.py [zahlen.json]   (schreibt ins Repo)
Bei Textaenderungen auf der Startseite muessen die Muster unten weiter passen;
sonst steht im Lauf "Muster nicht gefunden".
"""
import datetime
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
BACKEND = os.environ.get("BACKEND", "https://poketrack-backend-production.up.railway.app")
MIN_QUOTE = 90   # darunter nur die Zahl der Scans zeigen, keine Quote

Z = r"[\d.]+"


def rund(n):
    """72632 -> '72.600'"""
    return f"{round(n / 100) * 100:,}".replace(",", ".")


def zeitraum(von, bis):
    a, b = datetime.date.fromisoformat(von), datetime.date.fromisoformat(bis)
    return f"{a:%d.%m.}{a.year if a.year != b.year else ''}–{b:%d.%m.%Y}"


def warnung(text):
    print(f"::warning::Startseite: {text}")


def ersetze(text, muster, neu, anzahl, wo):
    text, n = re.subn(muster, neu, text, flags=re.S)
    if n != anzahl:
        warnung(f"Muster nicht gefunden ({wo}): {n} statt {anzahl} Stellen")
    return text


def kataloge(html, llms, k):
    s = {x: k[x]["sets"] for x in ("de", "en", "jp")}
    c = {x: k[x]["karten"] for x in ("de", "en", "jp")}
    if s["de"] < 140 or s["en"] < 180 or s["jp"] < 440 or c["de"] < 19000 or c["en"] < 21000 or c["jp"] < 30000:
        warnung(f"Katalogzahlen unplausibel: {k}")
        return html, llms
    sets, karten = sum(s.values()), rund(sum(c.values()))
    html = ersetze(html, rf'(stat-number">){Z}(</span>\s*<div class="stat-label">Sets<)', rf"\g<1>{sets}\2", 1, "Sets")
    html = ersetze(html, rf'(stat-number">){Z}(</span>\s*<div class="stat-label">Karten<)', rf"\g<1>{karten}\2", 1, "Karten")
    html = ersetze(html, rf"{Z} Sets, rund {Z} Karten", f"{sets} Sets, rund {karten} Karten", 1, "Vorschautext")
    html = ersetze(html, rf"{Z} deutsche Sets \({Z} Karten\) · {Z} englische \({Z}\) · {Z} japanische \({Z}\)",
                   f"{s['de']} deutsche Sets ({rund(c['de'])} Karten) · {s['en']} englische ({rund(c['en'])}) · "
                   f"{s['jp']} japanische ({rund(c['jp'])})", 1, "Aufteilung")
    html = ersetze(html, rf"{Z} deutsche, {Z} englische und {Z} japanische Sets, zusammen {Z} Sets mit rund {Z} Karten",
                   f"{s['de']} deutsche, {s['en']} englische und {s['jp']} japanische Sets, zusammen {sets} Sets mit rund {karten} Karten",
                   2, "Fragen")
    llms = ersetze(llms, rf"{Z} Sets mit rund {Z} Karten\. Davon {Z} deutsche Sets \(ca\. {Z} Karten\), {Z} englische \(ca\. {Z}\) und {Z} japanische \(ca\. {Z}\)",
                   f"{sets} Sets mit rund {karten} Karten. Davon {s['de']} deutsche Sets (ca. {rund(c['de'])} Karten), "
                   f"{s['en']} englische (ca. {rund(c['en'])}) und {s['jp']} japanische (ca. {rund(c['jp'])})", 1, "llms Kataloge")
    return html, llms


def sealed(html, llms, n):
    if not isinstance(n, int) or n < 2000:
        warnung(f"Sealed-Zahl unplausibel: {n}")
        return html, llms
    z = rund(n)
    html = ersetze(html, rf"rund {Z} (Sealed-Produkte|versiegelte Produkte|Produkte mit Tagespreis)", rf"rund {z} \1", 4, "Sealed")
    llms = ersetze(llms, rf"rund {Z} versiegelte Produkte", f"rund {z} versiegelte Produkte", 1, "llms Sealed")
    return html, llms


def scanner(html, s):
    quote, scans = s.get("quote"), s.get("scans") or 0
    if quote is None or not 50 <= quote <= 100 or scans < 2000 or s.get("tage", 0) < 26:
        warnung(f"Scannerzahlen unplausibel: {s}")
        return html
    html = ersetze(html, rf'(stat-number">){Z}(</span>\s*<div class="stat-label">Karten gescannt)', rf"\g<1>{rund(scans)}\2", 1, "Scans")
    html = ersetze(html, r"(Scanner: Durchschnitt der letzten 4 Wochen \()[^)]*\)", rf"\g<1>{zeitraum(s['von'], s['bis'])})", 1, "Zeitraum")
    if quote < MIN_QUOTE:
        print(f"Quote {quote} % unter {MIN_QUOTE} % - wird ausgeblendet")
        html = ersetze(html, r"<!--quote-->.*?<!--/quote-->", "", 2, "Quote ausblenden")
        return ersetze(html, "Scanner: Durchschnitt der letzten 4 Wochen", "Scanner: letzte 4 Wochen", 1, "Quellenzeile")
    q = int(quote)   # abrunden, nie schoener als gemessen
    html = ersetze(html, r'(stat-number">)\d+ %(</span>\s*<div class="stat-label">der Scans)', rf"\g<1>{q} %\2", 1, "Quote")
    return ersetze(html, r"fanden \d+ % aller Scans", f"fanden {q} % aller Scans", 1, "Quote im Text")


def main():
    try:
        if len(sys.argv) > 1:
            d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        else:
            anfrage = urllib.request.Request(BACKEND + "/website-zahlen", headers={"User-Agent": "poketrack-website"})
            with urllib.request.urlopen(anfrage, timeout=60) as r:
                d = json.loads(r.read().decode())
    except Exception as e:
        warnung(f"Zahlen nicht abrufbar ({type(e).__name__}) - alte bleiben stehen")
        return
    ph, pl = WURZEL / "index.html", WURZEL / "llms.txt"
    html, llms = ph.read_bytes().decode("utf-8"), pl.read_bytes().decode("utf-8")
    for name, schritt in (("kataloge", lambda h, l: kataloge(h, l, d["kataloge"])),
                          ("sealed", lambda h, l: sealed(h, l, d["sealed"])),
                          ("scanner", lambda h, l: (scanner(h, d["scanner"]), l))):
        try:
            html, llms = schritt(html, llms)
        except Exception as e:
            warnung(f"{name}: {type(e).__name__}")
    ph.write_bytes(html.encode("utf-8"))
    pl.write_bytes(llms.encode("utf-8"))
    print("Startseite:", json.dumps(d, ensure_ascii=False))


if __name__ == "__main__":
    main()
