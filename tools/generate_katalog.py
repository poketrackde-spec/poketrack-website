# ============================================================
# generate_katalog.py – Erzeugt den statischen Karten-Katalog fuer poketrack.de
#   (Phase 1: oeffentliche SEO-Seiten, gebaut aus assets/db.json).
#
# Ausgabe (relativ zu OUT):
#   karten/index.html                          – alle Sets (nach Aera)
#   karten/katalog.css                         – geteilte Styles
#   karten/<set>/index.html                    – Set-Seite (Karten-Grid)
#   karten/<set>/<nr>-<name>/index.html        – Karten-Detailseite
#   karten/sitemap.xml                         – alle Katalog-URLs (erzeugt,
#                                                aber seit 08.09.2026 nicht
#                                                mehr in robots.txt angemeldet)
#   karten/sitemap-sets.xml                    – nur Katalog- und Set-Seiten
#                                                (das ist die angemeldete)
#
# Preise:
#   - Sondervarianten (Pokeball/Masterball) werden aus variant_preise GEBACKEN
#     (SEO: Preis steht im HTML) – konsistent mit der App.
#   - Normaler Referenzpreis wird CLIENT-SEITIG vom Backend geladen (gleiche
#     Quelle wie die App), sobald CORS aktiv ist.
#
# Dieses Skript laeuft an zwei Orten und muss deshalb ohne lokale Pfade auskommen:
#   1. lokal ueber poketrack-scraper/deploy.py (nach einem Scrape)
#   2. naechtlich in .github/workflows/katalog.yml (Kartendaten aus /cards)
# Alle drei Eingaben sind darum ueber Umgebungsvariablen ueberschreibbar.
# ============================================================

import hashlib
import json
import os
import shutil
import re
import html
import datetime
import time
import urllib.request
import urllib.parse

DB = os.environ.get("KATALOG_DB") or r"C:\Users\danie\Documents\Pokemon App\assets\db.json"
# Englischer Katalog (seit 23.10.2026): /cards?sprache=en&stufe=2, lokal die App-Kopie.
DB_EN = os.environ.get("KATALOG_DB_EN") or r"C:\Users\danie\Documents\Pokemon App\assets\db_en.json"
SETMETA_TS = (os.environ.get("KATALOG_SETMETA")
              or r"C:\Users\danie\Documents\Pokemon App\src\data\setMetadata.ts")
# Ausgabewurzel (Website-Repo-Root); ueber KATALOG_OUT ueberschreibbar.
OUT = os.environ.get("KATALOG_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "katalog")


def load_set_meta():
    """Liest Era-Reihenfolge + Logo/Era pro Set aus der App-Datei setMetadata.ts
    (Wahrheitsquelle), damit die Web-Uebersicht 1:1 der App entspricht."""
    txt = open(SETMETA_TS, encoding="utf-8").read()
    m = re.search(r"ERA_ORDER\s*=\s*\[(.*?)\]", txt, re.S)
    era_order = re.findall(r"'([^']+)'", m.group(1)) if m else []
    meta = {}
    for key, body in re.findall(r"'([^']+)':\s*\{([^}]*)\}", txt):
        era_m = re.search(r"era:\s*'([^']*)'", body)
        logo = None
        lm = re.search(r"logo:\s*'([^']*)'", body)
        if lm:
            logo = lm.group(1)
        else:
            tm = re.search(r"logo:\s*TCG\('([^']*)'\)", body)  # TCG('id') -> volle URL
            if tm:
                logo = f"https://images.poketrack.de/logos/{tm.group(1)}.webp"
        rt_m = re.search(r"reverseTypes:\s*\[([^\]]*)\]", body)
        rtypes = re.findall(r"'([^']+)'", rt_m.group(1)) if rt_m else None
        meta[key] = {"era": era_m.group(1) if era_m else "Weitere Sets",
                     "logo": logo, "reverseTypes": rtypes}
    return era_order, meta
BACKEND = "https://poketrack-backend-production.up.railway.app"
# Kampagnen-Link (ct): Apple zaehlt Downloads je Link (01.11.2026)
APPSTORE = "https://apps.apple.com/de/app/id6790953375?pt=129170544&amp;ct=web-katalog&amp;mt=8"
VORSCHAUBILD = "https://poketrack.de/bilder/poketrack-app-vorschau.png"
BASE = "https://poketrack.de"
MORE_LIMIT = 12
# name -> [(set_name, card)] ueber ALLE Sets (auch bei Einzel-Set-Generierung),
# damit "Mehr Karten von X" set-uebergreifend verlinkt. In main() befuellt.
NAME_INDEX = {}

# db.json-Setname weicht vom Schluessel in setMetadata.ts ab (Umbenennungen) ->
# fuer Era/Logo-Zuordnung aufloesen. Angezeigt wird weiter der db.json-Name.
SET_ALIAS = {
    "Chaos Rising": "Wachsendes Chaos",
    "Fatale Flammen (Mega)": "Fatale Flammen",
}


def _meta(set_meta, set_name):
    m = set_meta.get(SET_ALIAS.get(set_name, set_name))
    if not m and set_name.endswith(" 1. Edition"):
        # Eigene 1.-Edition-Sets (App 1.4.3) stehen nicht in setMetadata.ts -
        # wie in der App gelten Era und Logo des Originals.
        m = set_meta.get(set_name[:-len(" 1. Edition")])
    return m or {}


def card_reverse_variants(card, set_reverse_types):
    """Reverse-Varianten-Keys einer Karte – 1:1 wie App variants.ts::cardReverseTypes.
    Gate inklusiv (has_reverse ODER hat_reverse), damit Sonder-Varianten-Sets wie
    Erhabene Helden (has_reverse=false, hat_reverse=true, reverse_typ='beide') erfasst
    werden. set_reverse_types = reverseTypes des Sets (Default ['reverse'])."""
    if not (card.get("has_reverse") or card.get("hat_reverse")):
        return []
    st = set_reverse_types or ["reverse"]
    typ = card.get("reverse_typ")
    if not typ or typ == "beide":     return st
    if typ == "pokeball":             return [rt for rt in st if "pokeball" in rt]
    if typ == "energie":              return [rt for rt in st if "energie" in rt]
    if typ == "normal":               return ["reverse"]
    if typ == "team_rocket":          return ["reverse_team_rocket"]
    if typ == "energie_team_rocket":  return [rt for rt in st if "energie" in rt] + ["reverse_team_rocket"]
    if typ == "pb_mb_normal":         return ["reverse_pokeball", "reverse_masterball", "reverse"]
    if typ == "pb_normal":            return ["reverse_pokeball", "reverse"]
    return st

# Set -> Aera (kompakt gehalten; unbekannte -> "Weitere Sets")
try:
    import sys
    sys.path.insert(0, os.path.dirname(DB))
except Exception:
    pass

UMLAUT = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "É": "E"}
VARIANT_NAME = {
    "reverse": "Reverse Holo", "reverse_pokeball": "Pokéball Reverse",
    "reverse_masterball": "Masterball Reverse", "reverse_energie": "Energie Reverse",
    "reverse_team_rocket": "Team-Rocket Reverse",
}

# Kartentyp: englischer db.json-Wert -> deutscher Anzeigename (wie in der App)
TYPE_DE = {
    "Fire": "Feuer", "Water": "Wasser", "Grass": "Pflanze", "Lightning": "Elektro",
    "Psychic": "Psycho", "Fighting": "Kampf", "Darkness": "Finsternis", "Metal": "Metall",
    "Dragon": "Drachen", "Fairy": "Fee", "Colorless": "Farblos",
}
# Typ-Farben (aufgehellt, damit sie auf dem dunklen Hintergrund lesbar sind)
TYPE_COLOR = {
    "Feuer": "#FF7043", "Wasser": "#42A5F5", "Pflanze": "#66BB6A", "Elektro": "#FFCA28",
    "Psycho": "#C77DD6", "Kampf": "#D98A4B", "Finsternis": "#A78BC0", "Metall": "#A8B3BF",
    "Drachen": "#E0B84C", "Fee": "#F06FA8", "Farblos": "#C2CAD6",
}


def slug(s):
    s = (s or "").strip().lower()
    for a, b in UMLAUT.items():
        s = s.replace(a, b.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "x"


def num_slug(nummer):
    return slug((nummer or "").split("/")[0])


# Wie formatCardNumber in der App (src/utils/format.ts): bei diesen Sets fuehrende
# Nullen entfernen (8/102 statt 008/102). Alle anderen Sets: Nummer unveraendert.
SET_NUMBER_FORMAT = {
    "Basisset", "Dschungel", "Fossil", "Team Rocket", "Neo Genesis", "Neo Entdeckung",
    "Neo Revelation", "Neo Destiny", "Expedition", "EX Rubin & Saphir", "EX Sandsturm",
}


def fmt_num(nummer, set_name):
    """Anzeige-Nummer wie in der App. NUR fuer Anzeige - URL/Backend-Query bleiben roh."""
    if not nummer:
        return ""
    if set_name not in SET_NUMBER_FORMAT:
        return nummer
    teile = []
    for part in nummer.split("/"):
        try:
            teile.append(str(int(part)))
        except ValueError:
            teile.append(part)
    return "/".join(teile)


def e(s):
    return html.escape(str(s if s is not None else ""))


def euro(v):
    # Deutsches Format mit Tausenderpunkt: 2900.64 -> "2.900,64 €"
    s = f"{v:,.2f}"  # US-Format 2,900.64 -> dann Trennzeichen tauschen
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def datum_de(iso):
    """'2026-08-04' -> '4.8.2026'. Unbekanntes Format bleibt unveraendert."""
    try:
        j, m, t = str(iso).split("-")
        return f"{int(t)}.{int(m)}.{j}"
    except Exception:
        return str(iso)


# Cardmarket-Zustandsstufen auf Deutsch (dieselben Bezeichnungen wie im Scraper).
KONDITION_DE = {
    "nm": "Near Mint", "excellent": "Excellent", "good": "Good",
    "light_played": "Light Played", "played": "Played", "poor": "Poor",
}


# Inline-SVG-Flagge statt Emoji: 🇩🇪 rendert auf Windows nur als "DE".
FLAG_DE = ('<svg class="kflag" viewBox="0 0 5 3" role="img" aria-label="Deutschland">'
           '<rect width="5" height="3" fill="#FFCE00"/>'
           '<rect width="5" height="2" fill="#DD0000"/>'
           '<rect width="5" height="1" fill="#000000"/></svg>')


FLAG_EN = ('<svg class="kflag" viewBox="0 0 60 36" role="img" aria-label="Englisch">'
           '<rect width="60" height="36" fill="#012169"/>'
           '<path d="M0,0 L60,36 M60,0 L0,36" stroke="#fff" stroke-width="7.2"/>'
           '<path d="M0,0 L60,36 M60,0 L0,36" stroke="#C8102E" stroke-width="4.3"/>'
           '<path d="M30,0 V36 M0,18 H60" stroke="#fff" stroke-width="12"/>'
           '<path d="M30,0 V36 M0,18 H60" stroke="#C8102E" stroke-width="7.2"/></svg>')

# ── Sprachprofile ───────────────────────────────────────────────────────────
# Der Katalog wird zweimal gebaut: deutsch unter /karten/, englisch unter
# /karten/englisch/ (seit 23.10.2026). Alles, was sich zwischen beiden
# unterscheidet (Pfad, Preisquelle, Texte), steht hier; SP zeigt waehrend eines
# Laufs auf das aktuelle Profil. Die Seiten bleiben deutschsprachig - die
# Zielgruppe sind deutschsprachige Sammler, die auch englische Karten haben.
SPRACHEN = {
    "de": {
        "code": "de", "pfad": "karten", "flag": FLAG_DE,
        "wort_gross": "Deutsch", "sets_wort": "deutschen",
        "quelle": "günstigstes deutsches Angebot, Near Mint",
        "quelle_satz": "die günstigsten deutschen Angebote in Zustand Near Mint",
        "ref_label": "Referenzpreis (Normal)",
        "notiz": "Preise sind die günstigsten deutschen Angebote im Zustand Near Mint und dienen als Orientierung.",
        "fakt_label": "Günstigstes Angebot", "fakt_zusatz": "(Near Mint, deutsch)",
        "preis_wort": "aktueller Preis",
        "such_beispiel": "Karte suchen, z. B. Glurak 4/102",
    },
    "en": {
        "code": "en", "pfad": "karten/englisch", "flag": FLAG_EN,
        "wort_gross": "Englisch", "sets_wort": "englischen",
        "quelle": "TCGplayer-Marktpreis, in Euro umgerechnet",
        "quelle_satz": "TCGplayer-Marktpreise (USA), täglich zum EZB-Kurs in Euro umgerechnet",
        "ref_label": "Marktpreis (TCGplayer, in €)",
        "notiz": "Preise sind TCGplayer-Marktpreise für englische Karten, täglich zum EZB-Kurs in Euro umgerechnet, und dienen als Orientierung.",
        "fakt_label": "Marktpreis", "fakt_zusatz": "(TCGplayer, in € umgerechnet)",
        "preis_wort": "Marktpreis",
        "such_beispiel": "Karte suchen, z. B. Charizard 4/102",
    },
}
SP = SPRACHEN["de"]
# Gleiches Set in der anderen Sprache: {(sprache, set_name): (url, name)}
GEGENSTUECK = {}


def kpfad():
    """'/karten' bzw. '/karten/englisch' - Wurzel des laufenden Katalogs."""
    return "/" + SP["pfad"]


# Sets, deren Preise nicht abrufbar waren. Lokal ist das ein Hinweis, in der
# naechtlichen Action ein Abbruchgrund: ein Katalog ohne Preise ist genau der
# "minderwertige Inhalt", den AdSense beanstandet hat.
PREIS_FEHLER = []

# Letzter veroeffentlichter Stand: {"/karten/<set>/<karte>/": [preis|null, "YYYY-MM-DD"]}
# Wird mitveroeffentlicht, damit der naechste Lauf weiss, welche Preise sich wirklich
# geaendert haben - siehe stand_laden().
STAND_DATEI = "karten/stand.json"   # deutsch; je Sprache siehe stand_datei()


def stand_datei():
    return f"{SP['pfad']}/stand.json"


def stand_laden():
    """Den zuletzt VEROEFFENTLICHTEN Stand holen - bevorzugt von der Live-Seite.

    Warum nicht aus dem Arbeitsordner: In der GitHub-Action ist der bei jedem Lauf
    frisch ausgecheckt, das eingecheckte karten/ ist eingefroren. Der einzige Ort,
    der zuverlaessig sagt, was Google zuletzt gesehen hat, ist die Seite selbst.
    Lokal ist die Live-Seite ebenfalls die richtige Bezugsgroesse: Baue ich zweimal
    ohne Deploy, hat sich fuer Google zwischendurch nichts geaendert.
    """
    # User-Agent ist PFLICHT: GitHub Pages beantwortet den Standardkopf von
    # urllib ("Python-urllib/3.x") mit 403. Ohne den Header schlaegt das Laden
    # jede Nacht fehl, der Vergleich findet nie einen Vorstand - und die Sitemap
    # meldet Google wieder jeden Tag 19.000 Aenderungen.
    anfrage = urllib.request.Request(f"{BASE}/{stand_datei()}",
                                     headers={"User-Agent": "poketrack-katalog"})
    try:
        with urllib.request.urlopen(anfrage, timeout=30) as r:
            daten = json.loads(r.read().decode())
            if isinstance(daten, dict) and daten:
                print(f"  Vorstand: {len(daten)} URLs von {BASE} geladen")
                return daten
    except Exception as e:
        print(f"  Vorstand: Live-Abruf fehlgeschlagen ({type(e).__name__}: {e})")
    pfad = os.path.join(OUT, stand_datei())        # Notnagel: letzter lokaler Lauf
    try:
        with open(pfad, encoding="utf-8") as f:
            daten = json.load(f)
        print(f"  Vorstand: {len(daten)} URLs aus {stand_datei()} (lokal)")
        return daten
    except Exception:
        print("  Vorstand: keiner gefunden - alle lastmod bekommen das heutige Datum")
        return {}


def preis_gleich(a, b):
    """Preisvergleich fuer die Sitemap. Beide ohne Preis = unveraendert."""
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) < 0.005


# Lockvogel-Karten je Set (vom Backend, Namen stehen bewusst nirgends im Code).
# Sie bekommen eine Kartenseite (noindex, nicht in der Sitemap) und eine fuer
# Besucher unsichtbare Kachel - nur wer die Seiten automatisch absaugt, nimmt sie mit.
KOEDER = {}


def fetch_set_prices(set_name):
    """Preise + Preisverlauf ALLER Karten eines Sets in einem Aufruf (/set-prices).

    Frueher lief das ueber /price pro Karte. Seit die Kartenseiten auch den Verlauf
    zeigen, waeren das zwei Abrufe je Karte - bei ~19.000 Karten also ~38.000 pro Lauf.
    Jetzt ist es einer pro Set.

    -> {nummer: {"avg": float|None, "stand": "YYYY-MM-DD"|None, "history": [...]}}
    Leeres Dict, wenn das Backend nicht erreichbar ist: dann bleiben die Seiten ohne
    gebackenen Preis, statt dass der Lauf abbricht. Ein Ausfall wird aber in
    PREIS_FEHLER vermerkt - unbeaufsichtigt darf daraus kein Deploy werden.
    """
    q = urllib.parse.urlencode({"set_name": set_name, "sprache": SP["code"]})
    for _ in range(3):
        try:
            # Seit 02.11.2026 nur mit Schluessel (GitHub-Geheimnis WERKZEUG_SCHLUESSEL)
            req = urllib.request.Request(f"{BACKEND}/set-prices?{q}",
                                         headers={"X-Werkzeug": os.environ.get("WERKZEUG_SCHLUESSEL", "")})
            with urllib.request.urlopen(req, timeout=90) as r:
                antwort = json.loads(r.read().decode())
                KOEDER[set_name] = antwort.get("koeder") or []
                return antwort.get("cards") or {}
        except Exception:
            time.sleep(2)
    print(f"      ! Preise fuer '{set_name}' nicht abrufbar - Seiten ohne Preis")
    PREIS_FEHLER.append(set_name)
    return {}


def preis_von(pdata):
    """Normalpreis aus einem /set-prices-Eintrag, oder None."""
    avg = (pdata or {}).get("avg")
    return avg if isinstance(avg, (int, float)) else None


def verlauf_kennzahlen(history):
    """-> (punkte, tief, hoch, veraenderung_prozent|None) aus der Preishistorie."""
    werte = [h["avg_price"] for h in (history or [])
             if isinstance(h.get("avg_price"), (int, float))]
    if not werte:
        return 0, None, None, None
    delta = None
    if len(werte) >= 2 and werte[0]:
        delta = (werte[-1] - werte[0]) / werte[0] * 100
    return len(werte), min(werte), max(werte), delta


def _kurzpreis(v):
    """Achsenbeschriftung: knapp halten, aber ohne den Wert zu verfaelschen.
    0.08 -> '0,08 €'   12.5 -> '12,50 €'   1550 -> '1.550 €'"""
    s = f"{v:,.0f}" if v >= 100 else f"{v:,.2f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".") + " €"


def _kurzdatum(iso):
    """'2026-08-04' -> '4.8.'  (Jahr weglassen, die Tabelle darunter hat es voll)"""
    try:
        _, m, t = str(iso).split("-")
        return f"{int(t)}.{int(m)}."
    except Exception:
        return str(iso)


def preischart(history, breite=640, hoehe=240):
    """Preisverlauf als Inline-SVG mit beschrifteten Achsen.

    Kein JavaScript, keine externe Bibliothek - der Graph steht im HTML und ist
    auch ohne JS sichtbar. Bewusst OHNE preserveAspectRatio="none": sonst wird das
    SVG in die Breite gezogen und die Beschriftungen werden mitverzerrt.
    """
    punkte = [(h["date"], h["avg_price"]) for h in (history or [])
              if isinstance(h.get("avg_price"), (int, float))]
    if len(punkte) < 2:
        return ""
    werte = [p[1] for p in punkte]
    lo, hi = min(werte), max(werte)
    # Etwas Luft nach oben und unten, damit die Linie nicht am Rand klebt.
    if hi == lo:
        lo, hi = lo * 0.9 or 0, (hi * 1.1) or 1
    else:
        luft = (hi - lo) * 0.12
        lo, hi = lo - luft, hi + luft
    spanne = (hi - lo) or 1

    li, re_, ob, un = 62, 16, 16, 34   # Platz links fuer Preise, unten fuer Daten
    pb, ph = breite - li - re_, hoehe - ob - un

    def _x(i):
        return li + i * pb / (len(punkte) - 1)

    def _y(v):
        return ob + ph - (v - lo) / spanne * ph

    # Y-Achse: drei Marken (unten / Mitte / oben)
    y_teile = []
    for anteil in (0, 0.5, 1):
        wert = lo + spanne * anteil
        y = _y(wert)
        y_teile.append(
            f'<line x1="{li}" y1="{y:.1f}" x2="{breite - re_}" y2="{y:.1f}" '
            f'stroke="#2E4A6A" stroke-width="1" />'
            f'<text x="{li - 8}" y="{y + 4:.1f}" text-anchor="end" class="kc-lab">'
            f'{e(_kurzpreis(wert))}</text>')

    # X-Achse: erster, mittlerer und letzter Messpunkt
    x_teile = []
    for i in dict.fromkeys([0, len(punkte) // 2, len(punkte) - 1]):
        x_teile.append(
            f'<text x="{_x(i):.1f}" y="{hoehe - 12}" text-anchor="middle" class="kc-lab">'
            f'{e(_kurzdatum(punkte[i][0]))}</text>')

    linie = " ".join(f"{_x(i):.1f},{_y(v):.1f}" for i, v in enumerate(werte))
    flaeche = f"{li},{ob + ph} {linie} {breite - re_},{ob + ph}"
    # Jeder Messwert bekommt einen Punkt - so ist sichtbar, wie oft gemessen wurde.
    kreise = "".join(
        f'<circle cx="{_x(i):.1f}" cy="{_y(v):.1f}" r="3" fill="#F0B429">'
        f'<title>{e(datum_de(punkte[i][0]))}: {e(euro(v))}</title></circle>'
        for i, v in enumerate(werte))

    return (
        f'<svg class="kchart" viewBox="0 0 {breite} {hoehe}" role="img" '
        f'aria-label="Preisverlauf vom {e(datum_de(punkte[0][0]))} bis '
        f'{e(datum_de(punkte[-1][0]))}, zwischen {e(euro(min(werte)))} und {e(euro(max(werte)))}">'
        + "".join(y_teile)
        + f'<polygon points="{flaeche}" fill="rgba(240,180,41,.14)" />'
        f'<polyline points="{linie}" fill="none" stroke="#F0B429" stroke-width="2" '
        f'stroke-linejoin="round" stroke-linecap="round" />'
        + kreise + "".join(x_teile) + "</svg>")


# ── Werbung (Side-Rails) ─────────────────────────────────────────────────────
# Web-Ads laufen ueber Google AdSense (NICHT AdMob – das ist app-only). Sobald die
# Seite live UND von AdSense freigegeben ist, hier IDs eintragen -> echte Anzeigen
# statt Platzhalter-Box. Leer lassen = Platzhalter.
ADSENSE_CLIENT = "ca-pub-8432575775521548"  # Publisher-ID (AdMob+AdSense, ca-pub- fuers Web)
ADSENSE_SLOT_LEFT = ""   # Ad-Unit-ID linker Rail – erst NACH AdSense-Freigabe anlegen
ADSENSE_SLOT_RIGHT = ""  # Ad-Unit-ID rechter Rail – erst NACH AdSense-Freigabe anlegen


def ad_head():
    """AdSense fuer den <head>: ohne Anzeigenblock nur die Inhaberangabe.

    Das Werbeskript selbst laedt erst, wenn es Anzeigen gibt (Slots gesetzt) -
    und dann nur zusammen mit einer Einwilligungsabfrage. Bis 25.12.2026 lud es
    auf jeder Seite mit, ohne Anzeige und ohne Einwilligung. Zum Bestaetigen der
    Website reicht Google das Meta-Tag (bzw. die ads.txt).
    """
    if ADSENSE_CLIENT and not (ADSENSE_SLOT_LEFT or ADSENSE_SLOT_RIGHT):
        return f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}" />'
    if ADSENSE_CLIENT:
        return ('<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
                f'?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>')
    return ""


def ad_rail(slot_id, seite):
    """Anzeigen-Spalte (160x600 Wide Skyscraper) - oder GAR NICHTS.

    Frueher stand hier ohne konfigurierten Slot ein leerer grauer Kasten mit der
    Aufschrift "Werbung". Das rahmte jede der 19.000 Seiten mit zwei leeren
    Werbeflaechen ein und liess sie wie eine fuer Anzeigen gebaute Seite aussehen -
    genau der Eindruck, den die AdSense-Beanstandung "minderwertige Inhalte"
    beschreibt. Ohne Slot wird die Spalte jetzt weggelassen, der Inhalt bekommt
    den Platz.
    """
    if not (ADSENSE_CLIENT and slot_id):
        return ""
    return (f'<aside class="kad kad-{seite}"><span class="kad-tag">Anzeige</span>'
            f'<ins class="adsbygoogle" style="display:block;width:160px;height:600px" '
            f'data-ad-client="{ADSENSE_CLIENT}" data-ad-slot="{slot_id}"></ins>'
            f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></aside>')


# ── eBay-Partnerlink ────────────────────────────────────────────────────────
# Dieselbe Kampagne wie in der App. Die Statistik trennt beide ueber die
# Herkunftsdomain - die Links duerfen darum KEIN rel="noreferrer" tragen.
# "web" vor der Kartennummer macht Website-Klicks zusaetzlich an der Kennung sichtbar.
EPN_CAMPAIGN_ID = "5339177989"


def ebay_link(name, nummer):
    q = urllib.parse.urlencode({
        "_nkw": f"{name} {nummer}".strip(), "_sacat": "183454",   # Sammelkarten: Einzelkarten
        "mkevt": "1", "mkcid": "1", "mkrid": "707-53477-19255-0", "campid": EPN_CAMPAIGN_ID,
        "toolid": "10001", "customid": "web" + re.sub(r"[^A-Za-z0-9]", "", nummer or "")[:60]})
    return "https://www.ebay.de/sch/i.html?" + q


# ── HTML-Bausteine ───────────────────────────────────────────────────────────
def klein(c):
    """Kleine Fassung (rund 80 KB) fuer Listen - das grosse Bild hat bis zu 1,3 MB,
    eine Set-Seite kam damit auf ueber 100 MB (25.12.2026)."""
    return c.get("bild_klein_url") or c.get("bild_url") or ""


def css_version():
    """Kennung aus dem Inhalt: Cloudflare haelt jede Adresse 4 Stunden fest, eine von
    Hand gezaehlte Nummer kann dort schon mit der alten Fassung liegen (25.12.2026)."""
    return hashlib.sha1(CSS.encode("utf-8")).hexdigest()[:8]


def suche_version():
    """Wie css_version(): neue Adresse, sobald sich suche.js aendert (Cloudflare haelt .js 4 h)."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "suche.js"), encoding="utf-8") as f:
        return hashlib.sha1(f.read().encode()).hexdigest()[:8]


BILDSERVER = "https://images.poketrack.de/"


def suchindex(db, set_meta):
    """Index fuer suche.js: [[Set, Pfadteil, Logo, [[Name, Nummer, Pfadteil, Bild], ...]], ...].

    Ohne Preise und ohne die Lockvogel-Karten (KOEDER) - die stehen gar nicht in db.
    Bild ohne Server und Endung, das spart rund ein Drittel."""
    aus = []
    for sn, cards in db["sets"].items():
        zeilen = []
        for c in cards:
            bild = klein(c) or ""
            if bild.startswith(BILDSERVER) and bild.endswith(".webp"):
                bild = bild[len(BILDSERVER):-5]
            zeilen.append([c["name"], fmt_num(c["nummer"], sn), c["_url"].strip("/").split("/")[-1], bild])
        aus.append([sn, slug(sn), _meta(set_meta, sn).get("logo") or "", zeilen])
    return json.dumps(aus, ensure_ascii=False, separators=(",", ":"))


LUPE = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" '
        'stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/></svg>')


def head(title, desc, canonical, og_image=None, noindex=False):
    # Ohne eigenes Bild das PokeTrack-Vorschaubild, damit Vorschauen und KI-Antworten unser Bild zeigen
    og = (f'<meta property="og:image" content="{e(og_image or VORSCHAUBILD)}" />'
          f'<meta property="og:site_name" content="PokéTrack" />')
    # noindex fuer Karten, zu denen wir gar nichts wissen (kein Preis, kein Verlauf,
    # keine Variante). Solche Seiten haetten ausser Name und Bild keinen Inhalt und
    # zaehlen bei Google als minderwertig - sie sollen den Rest nicht mit runterziehen.
    robots = '<meta name="robots" content="noindex,follow" />' if noindex else ""
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}" />{robots}
<link rel="canonical" href="{e(canonical)}" />
<meta property="og:type" content="website" />
<meta property="og:title" content="{e(title)}" />
<meta property="og:description" content="{e(desc)}" />
<meta property="og:locale" content="de_DE" />{og}
<link rel="stylesheet" href="/karten/katalog.css?v={css_version()}" />{ad_head()}
<link rel="icon" href="/favicon.ico" sizes="any" /><link rel="icon" type="image/png" href="/favicon.png" sizes="192x192" /><link rel="apple-touch-icon" href="/apple-touch-icon.png" />
</head>
<body>
<nav class="kn"><a href="/" class="kn-logo">Poké<span>Track</span></a>
<div class="kn-links"><a class="kn-suche" href="{kpfad()}/#suche" aria-label="Karte suchen">{LUPE}</a><a class="kn-m" href="{kpfad()}/">Katalog</a><a class="kn-s" href="/karten/">Deutsch</a><a class="kn-s" href="/karten/englisch/">Englisch</a><a href="/magazin/">Magazin</a><a href="{APPSTORE}" class="kn-cta">App laden</a></div></nav>
<div class="kpage">{ad_rail(ADSENSE_SLOT_LEFT, "left")}
"""


FOOT = f"""{ad_rail(ADSENSE_SLOT_RIGHT, "right")}</div>
<footer class="kf">
<p>PokéTrack ist keine offizielle Pokémon-App und steht in keiner Verbindung zu Nintendo, The Pokémon Company International Inc., Creatures Inc. oder GAME FREAK inc. Alle Rechte an „Pokémon" gehören © 1995–2026 The Pokémon Company International Inc. / Nintendo / Creatures Inc. / GAME FREAK inc.</p>
<p><a href="/karten/">Deutsche Sets</a> · <a href="/karten/englisch/">Englische Sets</a> · <a href="/ueber-uns.html">Über uns</a> · <a href="/datenschutz.html">Datenschutz</a> · <a href="/impressum.html">Impressum</a></p>
</footer><script src="/app-link.js" defer></script></body></html>"""


def breadcrumb(items):
    # items: list of (label, href or None)
    parts = []
    for label, href in items:
        if href:
            parts.append(f'<a href="{e(href)}">{e(label)}</a>')
        else:
            parts.append(f"<span>{e(label)}</span>")
    return '<div class="kbc">' + " › ".join(parts) + "</div>"


def card_url(set_name, c):
    # _url wird in main() eindeutig vergeben (Kollisions-Suffix bei ???-Nummern)
    return c.get("_url") or f"{kpfad()}/{slug(set_name)}/{num_slug(c['nummer'])}-{slug(c['name'])}/"


# ── Seiten ───────────────────────────────────────────────────────────────────
def verlauf_rumpf(history, caption):
    """Text + Chart + Kennzahlen + Tabelle EINER Zeitreihe.

    Ausgelagert, weil es die Reihe inzwischen mehrfach je Karte gibt: Normalpreis,
    Reverse Holo und ggf. Pokeball/Masterball/Energie. Gibt "" zurueck, wenn die
    Reihe zu kurz fuer eine Aussage ist (< 2 Messpunkte).
    """
    n_punkte, tief, hoch, delta = verlauf_kennzahlen(history)
    if n_punkte < 2:
        return ""
    # ALLE Messwerte, nicht nur die letzten zehn - sie stecken im Aufklapper und
    # stoeren die Optik nicht mehr.
    zeilen = "".join(
        f"<tr><td>{e(datum_de(h['date']))}</td><td>{euro(h['avg_price'])}</td></tr>"
        for h in reversed(history)
        if isinstance(h.get("avg_price"), (int, float)))
    if delta is None or abs(delta) < 0.5:
        trend = "in diesem Zeitraum nahezu unverändert geblieben"
    else:
        prozent = f"{abs(delta):.1f}".replace(".", ",")
        trend = (f"in diesem Zeitraum um {prozent} % "
                 f"{'gestiegen' if delta > 0 else 'gefallen'}")
    text = (f"Seit dem {datum_de(history[0]['date'])} wurden {n_punkte} Tagespreise "
            f"erfasst. Der Preis lag zwischen {euro(tief)} und {euro(hoch)} und ist "
            f"{trend}.")
    aktuell = history[-1]["avg_price"]
    if delta is None or abs(delta) < 0.5:
        d_text, d_klasse = "±0 %", ""
    else:
        d_text = f"{'+' if delta > 0 else '−'}{abs(delta):.1f}".replace(".", ",") + " %"
        d_klasse = " kv-up" if delta > 0 else " kv-down"
    kennzahlen = (
        '<div class="kv-zahlen">'
        f'<div class="kv-z"><span>Aktuell</span><b>{euro(aktuell)}</b></div>'
        f'<div class="kv-z"><span>Tiefstand</span><b>{euro(tief)}</b></div>'
        f'<div class="kv-z"><span>Höchststand</span><b>{euro(hoch)}</b></div>'
        f'<div class="kv-z"><span>Veränderung</span><b class="{d_klasse.strip()}">{d_text}</b></div>'
        '</div>')
    return f"""<p class="kv-text">{text}</p>
  {preischart(history)}
  {kennzahlen}
  <details class="kv-details">
    <summary>Alle {n_punkte} erfassten Tagespreise anzeigen</summary>
    <table class="kv-tab">
      <caption>{e(caption)}</caption>
      <thead><tr><th>Datum</th><th>Preis</th></tr></thead>
      <tbody>{zeilen}</tbody>
    </table>
  </details>"""


def render_card(set_name, c, prev_c=None, next_c=None, set_reverse_types=None,
                pdata=None, set_info=None):
    name = c["name"]
    nummer = c["nummer"]
    nummer_disp = fmt_num(nummer, set_name)  # Anzeige-Nummer wie in der App
    canonical = BASE + card_url(set_name, c)
    img = c.get("bild_url") or ""
    rarity = c.get("seltenheit") or ""
    vp = c.get("variant_preise") or {}

    normal = preis_von(pdata)
    history = (pdata or {}).get("history") or []
    stand = (pdata or {}).get("stand")
    n_punkte, tief, hoch, delta = verlauf_kennzahlen(history)

    title = f"{name} {nummer_disp} – {set_name} | Wert & Preis | PokéTrack"
    if normal is not None:
        desc = (f"{name} ({nummer_disp}) aus {set_name} kostet aktuell {euro(normal)} "
                f"({SP['quelle']}). Preisverlauf, Reverse-Varianten "
                f"und Seltenheit im Ueberblick.")
    else:
        desc = (f"{name} ({nummer_disp}) aus {set_name}: Seltenheit, Varianten und "
                f"Preisentwicklung. Sammlung verwalten mit PokéTrack.")

    # Reverse-Varianten wie in der App: aus reverse_typ + Set-reverseTypes ableiten.
    # Jede Variante zeigt den gescrapten variant_preise-Preis ODER faellt (client-
    # seitig) auf den Normalpreis zurueck – genau wie die App.
    variant_rows = ""
    fb_ids = []       # Varianten ohne eigenen Preis -> per JS, NUR wenn auch der
                      # Normalpreis fehlt (sonst backen wir ihn unten direkt ein).
    variant_fakten = []  # (Label, Preis, Angebote, Kondition) fuer den Faktenblock
    for vk in card_reverse_variants(c, set_reverse_types):
        label = VARIANT_NAME.get(vk, "Reverse")
        vpr = vp.get(vk) or {}
        if isinstance(vpr.get("preis"), (int, float)):
            variant_rows += (f'<div class="kp-row"><span>{e(label)}</span>'
                             f'<b>{euro(vpr["preis"])}</b></div>')
            variant_fakten.append((label, vpr["preis"], vpr.get("angebote"), vpr.get("kondition")))
        elif normal is not None:
            # Kein eigener Reverse-Preis -> Naeherung ueber den Normalpreis. Frueher
            # stand hier "lädt…" und der Wert kam per JS; damit sah Google auf JEDER
            # Seite eine leere Preiszeile. Jetzt steht die Zahl im HTML.
            variant_rows += (f'<div class="kp-row"><span>{e(label)}</span>'
                             f'<b>{euro(normal)}</b> <span class="kp-hint">≈ Normalpreis</span></div>')
        else:
            vid = "kpv-" + vk
            fb_ids.append(vid)
            variant_rows += (f'<div class="kp-row"><span>{e(label)}</span>'
                             f'<b><span id="{vid}">lädt…</span></b></div>')

    rarity_badge = f'<span class="kbadge">{e(rarity)}</span>' if rarity else ""
    typ_de = TYPE_DE.get(c.get("typ") or "")
    type_tag = (f'<span class="ktype" style="color:{TYPE_COLOR.get(typ_de, "#8A9EB8")}">{e(typ_de)}</span>'
                if typ_de else "")
    img_tag = (f'<img src="{e(img)}" alt="{e(name)} {e(nummer_disp)} {e(set_name)}" '
               f'width="300" height="418" loading="lazy" />') if img else ""

    # "Mehr Karten von <Name>" – gleiche Karte in anderen Sets (set-uebergreifend)
    more = [(sn, cc) for sn, cc in NAME_INDEX.get(name, [])
            if not (sn == set_name and cc["nummer"] == nummer)]
    more_section = ""
    if more:
        mtiles = ""
        for sn, cc in more[:MORE_LIMIT]:
            img2 = klein(cc)
            it = (f'<img src="{e(img2)}" alt="{e(name)} – {e(sn)}" width="120" height="167" loading="lazy" />'
                  if img2 else '<div class="kt-noimg"></div>')
            mtiles += (f'<a class="ktile" href="{e(card_url(sn, cc))}">{it}'
                       f'<span class="kt-name">{e(sn)}</span>'
                       f'<span class="kt-num">{e(fmt_num(cc["nummer"], sn))}</span></a>')
        more_section = (f'<section class="kmore"><h2>Mehr Karten von {e(name)}</h2>'
                        f'<div class="kgrid">{mtiles}</div></section>')

    # ── Preisverlauf ────────────────────────────────────────────────────────
    # Graph als Inline-SVG UND als Tabelle. Die Tabelle ist der eigentliche Punkt:
    # Suchmaschinen lesen Text, keine Kurven - und datierte Messwerte sind Inhalt,
    # den es sonst nirgends gibt.
    # Eine Reihe je Variante mit eigener Zeitreihe. Der Reverse-Verlauf kommt seit
    # heute gebuendelt aus /set-prices mit ("variants") - vorher zeigte die Seite
    # bei einer Reverse-Karte den Normalpreis-Verlauf, was bei Karten wie
    # EX Smaragd 70/106 (0,19 EUR normal, 200 EUR reverse) grob irrefuehrend war.
    reihen = []
    rumpf_normal = verlauf_rumpf(history, SP["quelle"])
    if rumpf_normal:
        reihen.append(("Normal", rumpf_normal))
    vhist = (pdata or {}).get("variants") or {}
    for vk in card_reverse_variants(c, set_reverse_types):
        vlabel = VARIANT_NAME.get(vk, "Reverse")
        rumpf = verlauf_rumpf(vhist.get(vk) or [], f"{SP['quelle']}, {vlabel}")
        if rumpf:
            reihen.append((vlabel, rumpf))
    # Das CSS deckt kv-p0 bis kv-p4 ab. Aktuell hat kein Set mehr als drei
    # Reverse-Varianten (also hoechstens vier Reihen), aber lieber abschneiden
    # als ein Panel bauen, das sich nicht einblenden laesst.
    reihen = reihen[:5]

    verlauf_block = ""
    if len(reihen) == 1:
        verlauf_block = f"""
<section class="kverlauf">
  <h2>Preisentwicklung von {e(name)} {e(nummer_disp)}</h2>
  {reihen[0][1]}
</section>"""
    elif reihen:
        # Umschalter ohne JavaScript: versteckte Radios, die per :checked das
        # zugehoerige Panel einblenden. Die Panels bleiben dabei im HTML stehen -
        # Suchmaschinen lesen also alle Tabellen, nicht nur die sichtbare.
        radios = "".join(
            f'<input class="kv-radio kv-r{i}" type="radio" name="kvtab" '
            f'id="kv-{i}"{" checked" if i == 0 else ""}>'
            for i, _ in enumerate(reihen))
        labels = "".join(f'<label for="kv-{i}">{e(lbl)}</label>'
                         for i, (lbl, _) in enumerate(reihen))
        panels = "".join(f'<div class="kv-panel kv-p{i}">{rumpf}</div>'
                         for i, (_, rumpf) in enumerate(reihen))
        verlauf_block = f"""
<section class="kverlauf kv-tabbed">
  <h2>Preisentwicklung von {e(name)} {e(nummer_disp)}</h2>
  {radios}
  <div class="kv-leiste">{labels}</div>
  <div class="kv-panels">{panels}</div>
</section>"""

    # ── Faktenblock ─────────────────────────────────────────────────────────
    fakten = [("Set", set_name), ("Kartennummer", nummer_disp)]
    if rarity:
        fakten.append(("Seltenheit", rarity))
    if typ_de:
        fakten.append(("Kartentyp", typ_de))
    if set_info and set_info.get("anzahl"):
        fakten.append(("Karten im Set", f"{set_info['anzahl']}"))
    if set_info and set_info.get("era"):
        fakten.append(("Ära", set_info["era"]))
    if normal is not None:
        fakten.append((SP["fakt_label"], f"{euro(normal)} {SP['fakt_zusatz']}"))
    for label, preis, angebote, kondition in variant_fakten:
        wert = euro(preis)
        zusatz = []
        if angebote:
            zusatz.append(f"{angebote} Angebot{'e' if angebote != 1 else ''}")
        if kondition:
            zusatz.append(f"Zustand {KONDITION_DE.get(str(kondition).lower(), kondition)}")
        if zusatz:
            wert += " (" + ", ".join(zusatz) + ")"
        fakten.append((label, wert))
    if stand:
        fakten.append(("Preisstand", datum_de(stand)))
    fakten_block = (
        '<section class="kfakten"><h2>Kartendaten im Überblick</h2><dl>'
        + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in fakten)
        + "</dl></section>")

    # Ohne Preis, ohne Verlauf und ohne Variantenpreis bliebe nur Name + Bild uebrig.
    leer = normal is None and n_punkte == 0 and not variant_fakten

    # Client-seitiger Preis-Abruf - nur noch als Notnagel fuer Karten ohne
    # gebackenen Preis. Bei allen anderen steht der Wert jetzt im HTML.
    price_js = "" if normal is not None else f"""<script>
(function(){{
  var fb={json.dumps(fb_ids)};
  var setFb=function(t){{fb.forEach(function(id){{var x=document.getElementById(id);if(x)x.textContent=t;}});}};
  var q=new URLSearchParams({{name:{json.dumps(name)},number:{json.dumps(nummer)},set_name:{json.dumps(set_name)},sprache:{json.dumps(SP["code"])}}});
  fetch({json.dumps(BACKEND)}+"/price?"+q).then(function(r){{return r.json();}}).then(function(d){{
    var el=document.getElementById("kprice");
    if(d&&typeof d.avg==="number"){{
      var s=d.avg.toLocaleString("de-DE",{{minimumFractionDigits:2,maximumFractionDigits:2}})+" €";
      el.textContent=s; setFb(s);
    }}else{{el.textContent="Derzeit kein Angebot";el.classList.add("kp-none");setFb("—");}}
  }}).catch(function(){{document.getElementById("kprice").textContent="—";setFb("—");}});
}})();
</script>"""

    # Prev/Next innerhalb des Sets (Reihenfolge = db.json-Liste)
    def _cnav(cc, direction):
        if not cc:
            return '<span class="kcnav-empty"></span>'
        arrow_l = "<b>‹</b>" if direction == "prev" else ""
        arrow_r = "<b>›</b>" if direction == "next" else ""
        return (f'<a class="kcnav-link kcnav-{direction}" rel="{direction}" '
                f'href="{e(card_url(set_name, cc))}">{arrow_l}<span>{e(cc["name"])}</span> '
                f'<small>{e(fmt_num(cc["nummer"], set_name))}</small>{arrow_r}</a>')
    card_nav = (f'<nav class="kcnav" aria-label="Karten-Navigation">'
                f'{_cnav(prev_c, "prev")}{_cnav(next_c, "next")}</nav>')

    preis_zelle = (f'<b id="kprice">{euro(normal)}</b>' if normal is not None
                   else '<b id="kprice">lädt…</b>')

    return head(title, desc, canonical, img, noindex=leer) + f"""
<main class="kwrap">
{breadcrumb([("Katalog " + SP["wort_gross"], kpfad() + "/"), (set_name, f"{kpfad()}/{slug(set_name)}/"), (f"{name} {nummer_disp}", None)])}
{card_nav}
<div class="kcard">
  <div class="kcard-img">{img_tag}</div>
  <div class="kcard-info">
    <h1>{e(name)} {e(nummer_disp)}</h1>
    <div class="ktags">{rarity_badge}{type_tag}</div>
    <p class="ksub">{SP["flag"]} {e(set_name)} · Nr. {e(nummer_disp)}</p>
    <div class="kprice-box">
      <div class="kp-row"><span>{SP["ref_label"]}</span>{preis_zelle}</div>
      {variant_rows}
    </div>
    <p class="knote">{SP["notiz"]}</p>
    <div class="kaktion">
      <a class="kappbtn" href="{APPSTORE}">In der App öffnen</a>
      <a class="kebay" href="{e(ebay_link(name, "" if "?" in nummer else nummer))}" target="_blank" rel="sponsored noopener" referrerpolicy="origin">Bei eBay suchen<span aria-hidden="true">↗</span></a>
    </div>
    <p class="kebay-hinweis">eBay-Link ist eine Anzeige: Bei einem Kauf erhalten wir eine Provision.</p>
  </div>
</div>
{verlauf_block}
{fakten_block}
{more_section}
</main>
{price_js}
{FOOT}"""


def render_set(set_name, cards, total=None, priced=0, reverse_total=None, reverse_priced=0, prices=None):
    canonical = BASE + f"{kpfad()}/{slug(set_name)}/"
    zusatz_titel = " (englisch)" if SP["code"] == "en" else ""
    title = f"{set_name}{zusatz_titel} – alle Karten & Preise | PokéTrack"
    desc = (f"Alle {len(cards)} Karten aus dem Set {set_name} mit aktuellen Preisen "
            f"({SP['quelle']}). Sammlung tracken mit PokéTrack.")
    total = total or 0
    reverse_total = reverse_total or 0
    total_box = ""
    if reverse_total > 0:
        # Set hat Reverse-Karten -> Aufschluesselung Normal / Reverse / Gesamt
        total_box = (
            f'<div class="ktotal">'
            f'<span class="ktotal-label">Gesamtwert des Sets</span>'
            f'<div class="ktotal-rows">'
            f'<div class="ktotal-line"><span>Normal</span><b>{euro(total)}</b></div>'
            f'<div class="ktotal-line"><span>Reverse Holo</span><b>{euro(reverse_total)}</b></div>'
            f'<div class="ktotal-line ktotal-sum"><span>Gesamt</span><b>{euro(total + reverse_total)}</b></div>'
            f'</div>'
            f'<span class="ktotal-note">Normal: {priced} von {len(cards)} Karten · '
            f'Reverse Holo: {reverse_priced} Karten · '
            f'{SP["quelle"]}.</span></div>')
    elif total > 0:
        # Set ohne Reverse (z.B. Vintage-Basissets) -> nur ein Gesamtwert
        total_box = (
            f'<div class="ktotal">'
            f'<span class="ktotal-label">Gesamtwert des Sets</span>'
            f'<span class="ktotal-value">{euro(total)}</span>'
            f'<span class="ktotal-note">Summe der Preise ({SP["quelle"]}) '
            f'von {priced} der {len(cards)} Karten</span></div>')
    tiles = ""
    for i, c in enumerate(cards):
        p = prices[i] if prices else None
        img = klein(c)
        it = (f'<img src="{e(img)}" alt="{e(c["name"])}" width="120" height="167" loading="lazy" />'
              if img else '<div class="kt-noimg"></div>')
        tiles += (f'<a class="ktile" href="{e(card_url(set_name, c))}">{it}'
                  f'<span class="kt-name">{e(c["name"])}</span>'
                  f'<span class="kt-num">{e(fmt_num(c["nummer"], set_name))}</span>'
                  f'<span class="kt-preis">{euro(p) if p else "–"}</span></a>')
    for k in KOEDER.get(set_name, []):
        tiles += (f'<a class="ktile" href="{e(card_url(set_name, k))}" style="display:none" '
                  f'aria-hidden="true" tabindex="-1" rel="nofollow"><div class="kt-noimg"></div>'
                  f'<span class="kt-name">{e(k["name"])}</span>'
                  f'<span class="kt-num">{e(fmt_num(k["nummer"], set_name))}</span><span class="kt-preis">–</span></a>')
    # Kurzer Einordnungstext aus den Daten des Sets - kein Fuelltext, sondern das,
    # was ein Sammler wissen will: Umfang, Seltenheitsverteilung, Reverse, Wert.
    selten = {}
    for c in cards:
        s = c.get("seltenheit")
        if s:
            selten[s] = selten.get(s, 0) + 1
    top_selten = sorted(selten.items(), key=lambda x: -x[1])[:4]
    n_rev = sum(1 for c in cards if c.get("has_reverse") or c.get("hat_reverse"))
    saetze = [f"Das Set {e(set_name)} umfasst {len(cards)} Karten."]
    if top_selten:
        saetze.append("Am häufigsten vertreten sind "
                      + ", ".join(f"{e(s)} ({n})" for s, n in top_selten) + ".")
    if n_rev:
        saetze.append(f"Von {n_rev} Karten existiert zusätzlich eine Reverse-Holo-Variante, "
                      f"die separat bepreist wird.")
    if priced:
        saetze.append(f"Für {priced} der {len(cards)} Karten liegt ein "
                      f"{SP['preis_wort']} vor; die Summe ergibt {euro(total)}.")
    intro = ('<section class="kintro"><h2>Über dieses Set</h2><p>'
             + " ".join(saetze) + f"</p><p>Alle Preise sind {SP['quelle_satz']} und werden "
             "täglich aktualisiert. Ein Klick auf eine Karte zeigt ihren Preisverlauf.</p></section>")
    # Dasselbe Set in der anderen Sprache - fuer Sammler, die beides haben.
    gegen = GEGENSTUECK.get((SP["code"], set_name))
    if gegen:
        andere = "auf Englisch" if SP["code"] == "de" else "auf Deutsch"
        intro += (f'<p class="kanders">Dieses Set gibt es auch {andere}: '
                  f'<a href="{e(gegen[0])}">{e(gegen[1])} →</a></p>')

    return head(title, desc, canonical) + f"""
<main class="kwrap">
{breadcrumb([("Katalog " + SP["wort_gross"], kpfad() + "/"), (set_name, None)])}
<h1 class="kh1">{e(set_name)} {SP["flag"]}</h1>
<p class="ksub">{len(cards)} Karten · Preise: {SP["quelle"]}</p>
{total_box}
{intro}
<div class="kgrid">{tiles}</div>
</main>
{FOOT}"""


def render_index(sets_items, set_meta, era_order):
    canonical = BASE + kpfad() + "/"
    n_sets = len(sets_items)
    n_k = f"{sum(len(c) for _, c in sets_items):,}".replace(",", ".")
    if SP["code"] == "en":
        title = "Englische Pokémon-Karten – alle Sets & Preise | PokéTrack"
        desc = (f"Alle {n_sets} englischen Pokémon-Sets mit {n_k} Karten und aktuellen "
                "Marktpreisen in Euro. Sammlung & Werte tracken mit der PokéTrack-App.")
    else:
        title = "Pokémon-Karten-Katalog (deutsch) – alle Sets & Preise | PokéTrack"
        desc = (f"Durchsuche alle {n_sets} deutschen Pokémon-Sets mit {n_k} Karten und aktuellen "
                "Preisen. Sammlung & Werte tracken mit der PokéTrack-App.")

    # Nach Aera gruppieren, db.json-Reihenfolge der Sets beibehalten
    by_era = {}
    for set_name, cards in sets_items:
        era = _meta(set_meta, set_name).get("era", "Weitere Sets")
        by_era.setdefault(era, []).append((set_name, cards))
    ordered = [x for x in era_order if x in by_era] + [x for x in by_era if x not in era_order]

    sections = ""
    for era in ordered:
        tiles = ""
        for set_name, cards in by_era[era]:
            logo = _meta(set_meta, set_name).get("logo")
            if logo:
                inner = f'<img src="{e(logo)}" alt="{e(set_name)} Logo" loading="lazy" />'
                meta_line = f"{e(set_name)}<small>{len(cards)} Karten</small>"
            else:
                inner = f'<span class="kset-fallback">{e(set_name)}</span>'
                meta_line = f"<small>{len(cards)} Karten</small>"
            tiles += (f'<a class="kset" href="{kpfad()}/{slug(set_name)}/">'
                      f'<div class="kset-logo">{inner}</div>'
                      f'<span class="kset-meta">{meta_line}</span></a>')
        sections += (f'<section class="kera"><h2 class="kera-h">{SP["flag"]} {e(era)}</h2>'
                     f'<div class="ksetgrid">{tiles}</div></section>')

    n_karten = f"{sum(len(c) for _, c in sets_items):,}".replace(",", ".")
    if SP["code"] == "en":
        intro = f"""<section class="kintro">
<h2>Was dieser Katalog enthält</h2>
<p>Hier sind {n_karten} Karten aus {len(sets_items)} englischen Pokémon-Sets erfasst —
von Base Set aus dem Jahr 1999 bis zu den aktuellen Erweiterungen, die Wizards-Sets
auch als 1st Edition. Zu jeder Karte findest du Kartennummer, Seltenheit, Kartentyp
und den aktuellen Marktpreis.</p>
<p>Die Preise sind TCGplayer-Marktpreise aus den USA, wo englische Karten am meisten
gehandelt werden. Wir rechnen sie täglich zum Referenzkurs der Europäischen Zentralbank
in Euro um und zeichnen für jede Karte den Preisverlauf auf.</p>
<p>Deutsche Karten findest du im <a href="/karten/">deutschen Katalog</a> mit
den günstigsten deutschen Angeboten. In der PokéTrack-App liegen beide Sprachen in einer Sammlung.</p>
</section>"""
    else:
        intro = f"""<section class="kintro">
<h2>Was dieser Katalog enthält</h2>
<p>Hier sind {n_karten} Karten aus {len(sets_items)} auf Deutsch erschienenen
Pokémon-Sets erfasst — von der Basisserie aus dem Jahr 1999 bis zu den aktuellen
Erweiterungen. Zu jeder Karte findest du die Kartennummer, die Seltenheit, den
Kartentyp und das günstigste deutsche Angebot in Zustand Near Mint.</p>
<p>Die Preise werden täglich neu erhoben. Wo eine Karte
zusätzlich als Reverse Holo existiert — oder in Sonderformen wie Pokéball- und
Masterball-Muster — wird diese Variante getrennt bepreist, weil sich ihr Wert
deutlich vom normalen Druck unterscheiden kann. Für jede Karte zeichnen wir
außerdem den Preisverlauf auf, sodass sichtbar wird, ob ein Wert steigt oder
fällt.</p>
<p>Der Katalog ist die offene Fassung der PokéTrack-App, mit der du deine eigene
Sammlung verwalten und ihren Wert verfolgen kannst. Englische Karten findest du im
<a href="/karten/englisch/">englischen Katalog</a>.</p>
</section>"""

    return head(title, desc, canonical) + f"""
<main class="kwrap">
<h1 class="kh1">{"Englische Pokémon-Karten" if SP["code"] == "en" else "Pokémon-Karten-Katalog"} {SP["flag"]}</h1>
<p class="ksub">Alle {len(sets_items)} {SP["sets_wort"]} Sets mit aktuellen Preisen ({SP["quelle"]}) — nach Ära sortiert wie in der App.</p>
<p class="ksprachen"><a href="/karten/"{' class="aktiv"' if SP["code"] == "de" else ""}>{FLAG_DE} Deutsch</a><a href="/karten/englisch/"{' class="aktiv"' if SP["code"] == "en" else ""}>{FLAG_EN} Englisch</a></p>
<form class="ksuche" id="ksuche" role="search" action="{kpfad()}/" data-sprache="{SP["code"]}">
{LUPE}<input id="ksuche-feld" name="q" type="search" placeholder="{SP["such_beispiel"]}" aria-label="Karte oder Set suchen" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" />
</form>
<p class="ksuche-info" id="ksuche-info" aria-live="polite" hidden></p>
<div id="ksuche-treffer" hidden></div>
<div id="kinhalt">
{sections}
{intro}
</div>
</main>
<script src="/suche.js?v={suche_version()}" defer></script>
{FOOT}"""


CSS = """/* PokéTrack Katalog – nutzt die Farben der Hauptseite */
:root{--primary:#1E3A5F;--dark:#0F1F33;--accent:#F0B429;--text:#E8EFF7;--muted:#8A9EB8;--surface:#162D4A;--border:#2E4A6A;--r:12px}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--dark);color:var(--text);line-height:1.6}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.kn{position:sticky;top:0;z-index:10;display:flex;justify-content:space-between;align-items:center;height:60px;padding:0 20px;background:rgba(15,31,51,.92);backdrop-filter:blur(12px);border-bottom:1px solid var(--border)}
.kn-logo{font-weight:800;font-size:20px;color:var(--text)}.kn-logo span{color:var(--accent)}
.kn-links{display:flex;gap:16px;align-items:center}.kn-links a{color:var(--muted);font-size:14px;font-weight:600}
.kn-cta{background:var(--accent);color:var(--dark)!important;padding:6px 14px;border-radius:100px}
.kn-cta{white-space:nowrap}@media(max-width:480px){.kn{padding:0 14px}.kn-links{gap:12px}.kn-links a{font-size:13px}.kn-links a[href="/magazin/"]{display:none}}
.kwrap{max-width:1000px;margin:0 auto;padding:24px 20px 60px}
/* Werbung: Side-Rails links/rechts, zentrierter Inhalt in der Mitte */
.kpage{display:flex;justify-content:center;align-items:flex-start;gap:28px;width:100%}
.kpage>.kwrap{flex:0 1 1000px;min-width:0;margin:0}
.kad{flex:0 0 160px;position:sticky;top:80px;align-self:flex-start;display:flex;flex-direction:column;align-items:center;gap:4px;padding-top:24px}
.kad-box{width:160px;height:600px;background:var(--surface);border:1px dashed var(--border);border-radius:var(--r);display:flex;align-items:center;justify-content:center}
.kad-tag{color:var(--muted);font-size:10px;text-transform:uppercase;letter-spacing:1.5px}
@media(max-width:1400px){.kad{display:none}}
.kbc{font-size:13px;color:var(--muted);margin-bottom:20px}.kbc a{color:var(--muted)}.kbc span{color:var(--text)}
/* Prev/Next-Kartennavigation */
.kcnav{display:flex;justify-content:space-between;gap:12px;margin:0 0 20px}
.kcnav-empty{flex:1}
.kcnav-link{flex:1;min-width:0;display:flex;align-items:center;gap:4px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;font-size:13px;font-weight:600;color:var(--text);overflow:hidden;white-space:nowrap;text-overflow:ellipsis;transition:border-color .15s}
.kcnav-link:hover{border-color:var(--accent);text-decoration:none}
.kcnav-link{gap:8px}.kcnav-link span{overflow:hidden;text-overflow:ellipsis;min-width:0}.kcnav-link small{color:var(--muted);font-size:12px;flex:none}.kcnav-link b{color:var(--accent);flex:none}
@media(max-width:560px){.kcnav-link small{display:none}}
.kcnav-prev{justify-content:flex-start}
.kcnav-next{justify-content:flex-end;text-align:right}
.kh1{font-size:clamp(24px,4vw,34px);font-weight:800;letter-spacing:-.5px}
.ksub{color:var(--muted);margin:6px 0 24px}
.ktotal{display:flex;flex-direction:column;gap:3px;background:rgba(240,180,41,.10);border:1px solid rgba(240,180,41,.45);border-radius:var(--r);padding:16px 20px;margin:0 0 26px}
.ktotal-label{font-size:11px;text-transform:uppercase;letter-spacing:1.2px;font-weight:700;color:var(--muted)}
.ktotal-value{font-size:30px;font-weight:800;color:var(--accent);line-height:1.1}
.ktotal-note{font-size:12px;color:var(--muted)}
.ktotal-rows{display:flex;flex-direction:column;gap:5px;margin:2px 0 4px}
.ktotal-line{display:flex;justify-content:space-between;align-items:baseline;gap:16px}
.ktotal-line span{font-size:14px;color:var(--muted)}
.ktotal-line b{font-size:19px;font-weight:700;color:var(--text);font-variant-numeric:tabular-nums}
.ktotal-sum{border-top:1px solid rgba(240,180,41,.35);padding-top:7px;margin-top:2px}
.ktotal-sum span{color:var(--text);font-weight:700;font-size:15px}
.ktotal-sum b{font-size:26px;font-weight:800;color:var(--accent)}
/* Index: Sets nach Aera gruppiert, mit Logos */
.kera{margin-bottom:44px}
.kera-h{font-size:14px;font-weight:800;text-transform:uppercase;letter-spacing:1.5px;color:var(--text);margin-bottom:18px;border-bottom:1px solid var(--border);padding-bottom:10px;display:flex;align-items:center;gap:8px}
.kflag{height:0.72em;width:auto;border-radius:2px;vertical-align:baseline;box-shadow:0 0 0 1px rgba(255,255,255,.18)}
.ksetgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}
.kset{display:flex;flex-direction:column;align-items:center;text-align:center;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:18px 14px 14px}
.kset:hover{border-color:var(--accent);transform:translateY(-3px);text-decoration:none;transition:.15s}
.kset-logo{height:72px;width:100%;display:flex;align-items:center;justify-content:center;margin-bottom:12px}
.kset-logo img{max-height:72px;max-width:92%;object-fit:contain}
@media(max-width:560px){.ksetgrid{grid-template-columns:repeat(2,1fr);gap:10px}.kset{padding:14px 8px 12px}.kset-logo{height:56px;margin-bottom:8px}.kset-logo img{max-height:56px}}
.kset-fallback{font-weight:800;color:var(--text);font-size:16px;line-height:1.2}
.kset-meta{font-size:13px;color:var(--text);font-weight:700;line-height:1.3}.kset-meta small{display:block;margin-top:2px;font-size:12px;font-weight:500;color:var(--muted)}
/* Set-Seite: Karten-Grid */
.kgrid{display:grid;grid-template-columns:repeat(5,1fr);gap:18px}
@media(max-width:700px){.kgrid{grid-template-columns:repeat(3,1fr);gap:12px}}
@media(max-width:430px){.kgrid{grid-template-columns:repeat(2,1fr)}}
.ktile{display:flex;flex-direction:column;align-items:center;text-align:center;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:10px}
.ktile:hover{border-color:var(--accent);transform:translateY(-2px);text-decoration:none;transition:.15s}
.ktile img{width:100%;height:auto;border-radius:6px}
.kt-noimg{width:100%;aspect-ratio:5/7;background:var(--border);border-radius:6px}
.kt-name{font-size:12px;font-weight:600;color:var(--text);margin-top:6px;line-height:1.25}.kt-num{font-size:11px;color:var(--muted)}
.kt-preis{font-size:13px;font-weight:800;color:var(--accent);margin-top:3px;font-variant-numeric:tabular-nums}
.kmore{margin-top:40px}.kmore h2{font-size:20px;font-weight:800;margin-bottom:16px}
/* Karten-Detail */
.kcard{display:flex;gap:28px;flex-wrap:wrap;background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:24px}
.kcard-img{flex:0 0 300px;max-width:100%}.kcard-img img{width:100%;height:auto;border-radius:12px}
.kcard-info{flex:1;min-width:260px}
.kcard-info h1{font-size:26px;font-weight:800;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.kbadge{background:var(--accent);color:var(--dark);font-size:10px;font-weight:800;text-transform:uppercase;letter-spacing:.5px;padding:4px 8px;border-radius:6px}
.ktags{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:10px 0}
.ktype{border:1px solid currentColor;border-radius:100px;padding:3px 12px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px}
.kprice-box{margin:18px 0;border:1px solid var(--border);border-radius:12px;overflow:hidden}
.kp-row{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;border-top:1px solid var(--border)}
.kp-row:first-child{border-top:none}.kp-row span{color:var(--muted);font-size:14px}
.kp-row b{font-size:20px;font-weight:800;color:var(--accent)}.kp-none{color:var(--muted)!important;font-size:15px!important}
.kp-approx{font-size:12px;font-weight:600;color:var(--muted)}
.knote{font-size:12px;color:var(--muted);margin-bottom:18px}
.kappbtn{display:inline-block;background:var(--accent);color:var(--dark);font-weight:700;padding:12px 20px;border-radius:12px}
.kappbtn:hover{text-decoration:none;opacity:.9}
.kaktion{display:flex;flex-wrap:wrap;gap:10px}
.kaktion a{flex:1 1 180px;display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:48px;padding:0 10px;border-radius:12px;font-size:15px;font-weight:700;text-align:center}
.kebay{background:rgba(255,255,255,.04);border:1px solid var(--border);color:var(--text)}
.kebay span{color:var(--muted);font-size:13px}
.kebay:hover{text-decoration:none;border-color:var(--accent)}
.kebay-hinweis{color:var(--muted);opacity:.8;font-size:10.5px;line-height:1.4;margin-top:8px}
.kf{border-top:1px solid var(--border);padding:30px 20px;text-align:center;max-width:800px;margin:0 auto;color:var(--muted);font-size:12px}
.kf p{margin-bottom:8px}.kf a{color:var(--muted)}
/* Preisverlauf + Faktenblock */
.kverlauf,.kfakten,.kintro{margin-top:32px;background:var(--surface);border:1px solid var(--border);border-radius:var(--r);padding:20px}
.kverlauf h2,.kfakten h2{font-size:18px;margin-bottom:10px}
.kv-text{color:var(--muted);font-size:14px;margin-bottom:14px}
.kchart{display:block;width:100%;height:auto;max-width:640px;margin:0 auto 16px}
.kc-lab{fill:#8A9EB8;font-size:13px;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;font-variant-numeric:tabular-nums}
.kv-zahlen{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--border);border:1px solid var(--border);border-radius:10px;overflow:hidden}
.kv-z{background:var(--surface);padding:10px 12px;display:flex;flex-direction:column;gap:2px}
.kv-z span{color:var(--muted);font-size:12px}
.kv-z b{font-size:16px;font-variant-numeric:tabular-nums}
.kv-up{color:#5FD38D}.kv-down{color:#F07A7A}
/* Varianten-Umschalter im Preisverlauf - reines CSS, kein JavaScript.
   Die Radios bleiben fokussierbar (nur transparent), damit der Umschalter
   auch per Tastatur bedienbar ist; display:none wuerde das kaputt machen. */
.kv-radio{position:absolute;opacity:0;width:0;height:0}
.kv-leiste{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}
.kv-leiste label{cursor:pointer;padding:6px 14px;border:1px solid var(--border);border-radius:999px;font-size:13px;font-weight:600;color:var(--muted);background:var(--dark);user-select:none}
.kv-leiste label:hover{color:var(--text)}
.kv-panel{display:none}
.kv-r0:checked~.kv-panels>.kv-p0,.kv-r1:checked~.kv-panels>.kv-p1,
.kv-r2:checked~.kv-panels>.kv-p2,.kv-r3:checked~.kv-panels>.kv-p3,
.kv-r4:checked~.kv-panels>.kv-p4{display:block}
.kv-r0:checked~.kv-leiste label[for="kv-0"],.kv-r1:checked~.kv-leiste label[for="kv-1"],
.kv-r2:checked~.kv-leiste label[for="kv-2"],.kv-r3:checked~.kv-leiste label[for="kv-3"],
.kv-r4:checked~.kv-leiste label[for="kv-4"]{background:var(--accent);border-color:var(--accent);color:#0B1220}
.kv-r0:focus-visible~.kv-leiste label[for="kv-0"],.kv-r1:focus-visible~.kv-leiste label[for="kv-1"],
.kv-r2:focus-visible~.kv-leiste label[for="kv-2"],.kv-r3:focus-visible~.kv-leiste label[for="kv-3"],
.kv-r4:focus-visible~.kv-leiste label[for="kv-4"]{outline:2px solid var(--accent);outline-offset:2px}
.kv-details{margin-top:14px}
.kv-details summary{cursor:pointer;color:var(--accent);font-size:14px;font-weight:600;padding:6px 0;list-style-position:inside}
.kv-details summary:hover{text-decoration:underline}
.kv-details[open] summary{margin-bottom:6px}
.kv-tab{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}
.kv-tab caption{caption-side:top;text-align:left;color:var(--muted);font-size:12px;padding-bottom:8px}
.kv-tab th,.kv-tab td{padding:6px 8px;border-bottom:1px solid var(--border);text-align:left}
.kv-tab th{color:var(--muted);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.kv-tab td:last-child,.kv-tab th:last-child{text-align:right}
.kfakten dl{display:grid;grid-template-columns:minmax(120px,auto) 1fr;gap:8px 20px;font-size:14px}
.kfakten dt{color:var(--muted)}.kfakten dd{font-weight:600}
.kp-hint{color:var(--muted);font-size:12px;font-weight:400;margin-left:4px}
.kintro p{color:var(--muted);font-size:14px}.kintro p+p{margin-top:10px}
.kintro h2{font-size:18px;margin-bottom:10px;color:var(--text)}
.ksprachen{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 30px}.ksprachen a{display:inline-flex;align-items:center;gap:8px;padding:7px 14px;border-radius:100px;border:1px solid var(--border);background:var(--surface);color:var(--text);font-weight:600;font-size:14px;text-decoration:none}.ksprachen a.aktiv{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent) inset}
.ksuche{position:relative;display:flex;align-items:center;margin:0 0 30px}.ksuche svg{position:absolute;left:18px;color:var(--muted);pointer-events:none}
.ksuche input{width:100%;height:52px;padding:0 18px 0 48px;border-radius:100px;border:1px solid var(--border);background:var(--surface);color:var(--text);font:inherit;font-size:16px;-webkit-appearance:none;appearance:none}
.ksuche input::placeholder{color:var(--muted)}.ksuche input:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 3px rgba(240,180,41,.18)}
.ksuche-info{color:var(--muted);font-size:14px;margin:-14px 0 16px}#ksuche-treffer .kgrid{margin-top:16px}
.kt-set{display:block;color:var(--muted);font-size:11px;line-height:1.3;margin-top:4px}
.ksuche-fuss{display:flex;flex-wrap:wrap;gap:14px 24px;align-items:center;justify-content:center;margin-top:28px;font-size:14px;font-weight:600}
.ksuche-fuss button{font:inherit;font-weight:700;color:var(--dark);background:var(--accent);border:0;border-radius:100px;padding:10px 22px;cursor:pointer}
.kn-suche{display:flex;padding:6px}.kn-suche:hover{color:var(--text)}.kn-links .kn-m{display:none}
@media(max-width:480px){.kn-links .kn-s{display:none}.kn-links .kn-m{display:inline}}
.kgrid{margin-top:28px}.kmore .kgrid{margin-top:0}
.kanders{margin-top:16px;font-size:14px;color:var(--muted)}.kanders a{font-weight:700}
@media(max-width:560px){.kcard-img{flex-basis:100%}.kfakten dl{grid-template-columns:1fr;gap:2px 0}.kfakten dd{margin-bottom:8px}.kv-zahlen{grid-template-columns:repeat(2,1fr)}}
"""


_CHANGED = set()  # relative Pfade, deren Inhalt sich ggue. dem deployten Stand geaendert hat


ARTIKEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "artikel")

DATUM_LANG = ["", "Januar", "Februar", "März", "April", "Mai", "Juni",
              "Juli", "August", "September", "Oktober", "November", "Dezember"]


def artikel_bauen(sterne, reverse_daten, teuerste=(), set_daten=()):
    """Schreibt die Magazin-Artikel mit den Preisen des heutigen Laufs.

    Der Prosatext steht in tools/artikel/ und ist handgeschrieben; ersetzt werden
    nur die {{PLATZHALTER}} - Galerie, Tabellen, Kennzahlen, Datum.

    Faellt die Preisabfrage aus, bleibt die bereits veroeffentlichte Datei stehen,
    statt mit leeren Tabellen ueberschrieben zu werden: Ein Artikel mit gestrigen
    Preisen ist deutlich besser als einer ohne.
    """
    heute = datetime.date.today()
    stand = f"{heute.day}. {DATUM_LANG[heute.month]} {heute.year}"

    def _tsd(n):
        """12345 -> '12.345'"""
        return f"{n:,}".replace(",", ".")

    # ── 1. Edition und Seltenheiten (25.12.2026) ─────────────────────────────
    artikel_erste_edition(teuerste, stand, heute.isoformat())
    artikel_seltenheiten(teuerste, set_daten, stand, heute.isoformat())

    # ── Teuerste Karten ─────────────────────────────────────────────────────
    if len(teuerste) < 500:
        print(f"  ⚠ Artikel Bestenliste uebersprungen: nur {len(teuerste)} Preise")
    else:
        rang = sorted(teuerste, key=lambda d: -d["preis"])
        zeilen = "".join(
            f'<tr><td class="z">{i}</td>'
            f'<td><span class="mini"><img src="{e(d.get("klein") or d["bild"])}" alt="{e(d["name"])} '
            f'{e(d["nummer"])} aus {e(d["set"])}" loading="lazy" width="44" height="61">'
            f'<a href="{e(d["url"])}">{e(d["name"])} {e(d["nummer"])}</a></span></td>'
            f'<td><a href="/karten/{slug(d["set"])}/">{e(d["set"])}</a></td>'
            f'<td>{e(d["seltenheit"]) or "–"}</td>'
            f'<td class="z">{euro(d["preis"])}</td></tr>'
            for i, d in enumerate(rang[:25], 1))
        bestenliste = (
            '<div class="tabelle">\n<table>\n'
            f'<caption>Die 25 teuersten deutschen Karten im Katalog, Stand {stand}</caption>\n'
            '<thead><tr><th class="z">#</th><th>Karte</th><th>Set</th>'
            '<th>Seltenheit</th><th class="z">Preis</th></tr></thead>\n'
            f'<tbody>{zeilen}</tbody>\n</table>\n</div>')

        werte = [d["preis"] for d in rang]
        # Verteilung je Set unter den ersten 100 - zeigt, wo die teuren Karten sitzen.
        je_set = {}
        for d in rang[:100]:
            je_set[d["set"]] = je_set.get(d["set"], 0) + 1
        sz = "".join(
            f'<tr><td><a href="/karten/{slug(s)}/">{e(s)}</a></td>'
            f'<td class="z">{n}</td></tr>'
            for s, n in sorted(je_set.items(), key=lambda kv: -kv[1])[:10])
        sets_tabelle = (
            '<div class="tabelle">\n<table>\n'
            '<caption>Aus welchen Sets die 100 teuersten Karten stammen</caption>\n'
            '<thead><tr><th>Set</th><th class="z">Karten in den Top 100</th></tr></thead>\n'
            f'<tbody>{sz}</tbody>\n</table>\n</div>')

        spitze = rang[0]
        artikel_schreiben("teuerste-karten.html", {
            "STAND": stand, "STAND_ISO": heute.isoformat(),
            "TK_ANZAHL": _tsd(len(rang)),
            "TK_TABELLE": bestenliste, "TK_SETS": sets_tabelle,
            "TK_TOP_NAME": spitze["name"], "TK_TOP_SET": spitze["set"],
            "TK_TOP_NUMMER": spitze["nummer"], "TK_TOP_PREIS": euro(spitze["preis"]),
            "TK_TOP_BILD": spitze["bild"], "TK_TOP_URL": spitze["url"],
            "TK_UEBER100": _tsd(sum(1 for p in werte if p >= 100)),
            "TK_UEBER1000": _tsd(sum(1 for p in werte if p >= 1000)),
            "TK_MEDIAN": euro(sorted(werte)[len(werte) // 2]),
            "TK_UNTER1": _tsd(sum(1 for p in werte if p < 1)),
        })

    # ── Was ein komplettes Set kostet ───────────────────────────────────────
    #
    # Nur Sets, bei denen mindestens vier von fuenf Karten einen Preis haben.
    # Sonst waere die Summe eine Untergrenze, die wie eine Gesamtsumme aussieht -
    # und ein halb bepreistes Set stuende faelschlich als "guenstig" ganz unten.
    brauchbar = [s for s in set_daten
                 if s["anzahl"] and s["bepreist"] >= s["anzahl"] * 0.8 and s["teuerste"]]
    if len(brauchbar) < 20:
        print(f"  ⚠ Artikel Komplettpreise uebersprungen: nur {len(brauchbar)} Sets")
    else:
        nach_summe = sorted(brauchbar, key=lambda s: -s["summe"])
        zeilen = "".join(
            f'<tr><td><a href="{e(s["url"])}">{e(s["set"])}</a></td>'
            f'<td class="z">{s["anzahl"]}</td>'
            f'<td class="z">{s["bepreist"] * 100 // s["anzahl"]} %</td>'
            f'<td class="z">{euro(s["summe"])}</td>'
            f'<td><a href="{e(s["teuerste"]["url"])}">{e(s["teuerste"]["name"])}</a> '
            f'<span class="mut">{euro(s["teuerste"]["preis"])}</span></td></tr>'
            for s in nach_summe)
        komplett = (
            '<div class="tabelle">\n<table>\n'
            f'<caption>Summe aller Kartenpreise je Set, Stand {stand}</caption>\n'
            '<thead><tr><th>Set</th><th class="z">Karten</th><th class="z">bepreist</th>'
            '<th class="z">Summe</th><th>teuerste Karte</th></tr></thead>\n'
            f'<tbody>{zeilen}</tbody>\n</table>\n</div>')

        teuerstes, guenstigstes = nach_summe[0], nach_summe[-1]
        artikel_schreiben("set-komplettpreise.html", {
            "STAND": stand, "STAND_ISO": heute.isoformat(),
            "SK_SETS": str(len(brauchbar)),
            "SK_TABELLE": komplett,
            "SK_GESAMT": euro(sum(s["summe"] for s in brauchbar)),
            "SK_TEUER_NAME": teuerstes["set"], "SK_TEUER_SUMME": euro(teuerstes["summe"]),
            "SK_TEUER_KARTEN": str(teuerstes["anzahl"]),
            "SK_TEUER_TOP": teuerstes["teuerste"]["name"],
            "SK_TEUER_TOP_PREIS": euro(teuerstes["teuerste"]["preis"]),
            "SK_TEUER_BILD": teuerstes["teuerste"]["bild"],
            "SK_GUENSTIG_NAME": guenstigstes["set"],
            "SK_GUENSTIG_SUMME": euro(guenstigstes["summe"]),
            "SK_GUENSTIG_KARTEN": str(guenstigstes["anzahl"]),
        })

    # ── Gold Stars ──────────────────────────────────────────────────────────
    mit_preis = [s for s in sterne if s["preis"]]
    if len(mit_preis) < 10:
        print(f"  ⚠ Artikel Gold Stars uebersprungen: nur {len(mit_preis)} Preise")
    else:
        sortiert = sorted(sterne, key=lambda s: -(s["preis"] or 0))
        karten = "\n".join(
            f'  <figure class="gs-karte">\n'
            f'    <img src="{e(s.get("klein") or s["bild"])}" alt="{e(s["name"])} ☆ {e(s["nummer"])} aus {e(s["set"])}"'
            f' loading="lazy" width="245" height="342">\n'
            f'    <figcaption>\n'
            f'      <b><a href="{e(s["url"])}">{e(s["name"])} ☆</a></b>\n'
            f'      <span>{e(s["set"])} · {e(s["nummer"])}</span>\n'
            f'      <strong class="gs-preis">{euro(s["preis"]) if s["preis"] else "kein Angebot"}</strong>\n'
            f'    </figcaption>\n  </figure>' for s in sortiert)
        itemlist = json.dumps({
            "@context": "https://schema.org", "@type": "ItemList",
            "name": "Gold Stars der EX-Ära", "numberOfItems": len(sortiert),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1,
                 "name": f'{s["name"]} ☆ ({s["set"]} {s["nummer"]})',
                 "url": s["url"]}
                for i, s in enumerate(sortiert)],
        }, ensure_ascii=False)

        ohne = [s for s in sortiert if not s["preis"]]
        if ohne:
            namen = ", ".join(f'{s["name"]} ☆ aus {s["set"]}' for s in ohne)
            titel = "Ohne Angebot" if len(ohne) > 1 else f'Ohne Angebot: {ohne[0]["name"]} ☆'
            text = (f"Für {namen} gibt es derzeit kein einziges deutsches "
                    f"Angebot. Das ist kein Datenfehler, sondern der Normalzustand bei "
                    f"Karten dieser Seltenheit: Es kommt vor, dass wochenlang kein "
                    f"Exemplar auf dem Markt ist.")
        else:
            titel = "Aktuell sind alle Sterne zu haben"
            text = ("Derzeit steht für jede Gold Star mindestens ein deutsches Angebot. "
                    "Das ist nicht selbstverständlich — bei Karten dieser Seltenheit "
                    "kommt es vor, dass einzelne wochenlang gar nicht handelbar sind.")

        # Beide aus der sortierten Liste: mit_preis steht in Quellreihenfolge,
        # dessen letzter Eintrag ist irgendeine Karte, nicht die guenstigste.
        bepreist = [s for s in sortiert if s["preis"]]
        teuerste, guenstigste = bepreist[0], bepreist[-1]
        artikel_schreiben("gold-stars-ex-aera.html", {
            "STAND": stand, "STAND_ISO": heute.isoformat(),
            "GS_ANZAHL": str(len(sortiert)),
            "GS_GALERIE": f'<div class="gs-galerie">\n{karten}\n</div>',
            "GS_ITEMLIST": itemlist,
            "GS_MAX_NAME": f'{teuerste["name"]} ☆',
            "GS_MAX_PREIS": euro(teuerste["preis"]),
            "GS_MAX_BILD": teuerste["bild"],
            "GS_MIN_NAME": f'{guenstigste["name"]} ☆',
            "GS_MIN_PREIS": euro(guenstigste["preis"]),
            "GS_OHNE_TITEL": titel, "GS_OHNE_TEXT": text,
        })

    # ── Reverse Holo ────────────────────────────────────────────────────────
    if len(reverse_daten) < 200:
        print(f"  ⚠ Artikel Reverse uebersprungen: nur {len(reverse_daten)} Preise")
        return

    preise = sorted(d["reverse"] for d in reverse_daten)
    median = preise[len(preise) // 2]
    unter5 = sum(1 for p in preise if p < 5)

    mit_verhaeltnis = sorted(
        (d for d in reverse_daten if d["normal"] and d["normal"] > 0),
        key=lambda d: -(d["reverse"] / d["normal"]))
    top = mit_verhaeltnis[:8]
    zeilen = "".join(
        f'<tr><td><span class="mini"><img src="{e(d.get("klein") or d["bild"])}" alt="{e(d["name"])} '
        f'{e(d["nummer"])} aus {e(d["set"])}" loading="lazy" width="44" height="61">'
        f'<a href="{e(d["url"])}">{e(d["name"])} {e(d["nummer"])}</a></span></td>'
        f'<td>{e(d["set"])}</td><td class="z">{euro(d["normal"])}</td>'
        f'<td class="z">{euro(d["reverse"])}</td>'
        f'<td class="z">{d["reverse"] / d["normal"]:.0f}×</td>'
        f'<td class="z">{d["angebote"] or "–"}</td></tr>' for d in top)
    abstaende = (
        '<div class="tabelle">\n<table>\n'
        f'<caption>Größte Preisabstände Reverse zu Normal, deutsche Karten, Stand {stand}</caption>\n'
        '<thead><tr><th>Karte</th><th>Set</th><th class="z">Normal</th>'
        '<th class="z">Reverse</th><th class="z">Faktor</th><th class="z">Angebote</th></tr></thead>\n'
        f'<tbody>{zeilen}</tbody>\n</table>\n</div>')

    je_set = {}
    for d in reverse_daten:
        je_set.setdefault(d["set"], []).append(d["reverse"])
    reihen = sorted(((s, len(v), sorted(v)[len(v) // 2], max(v))
                     for s, v in je_set.items()), key=lambda r: -r[2])
    mz = "".join(
        f'<tr><td><a href="/karten/{slug(s)}/">{e(s)}</a></td><td class="z">{n}</td>'
        f'<td class="z">{euro(med)}</td><td class="z">{euro(mx)}</td></tr>'
        for s, n, med, mx in reihen)
    mediane = (
        '<div class="tabelle">\n<table>\n'
        '<caption>Reverse-Preise je Set: Anzahl erfasster Karten, Median und Höchstwert</caption>\n'
        '<thead><tr><th>Set</th><th class="z">Karten</th><th class="z">Median</th>'
        '<th class="z">Maximum</th></tr></thead>\n'
        f'<tbody>{mz}</tbody>\n</table>\n</div>')

    spitze = mit_verhaeltnis[0]
    artikel_schreiben("reverse-holo-ex-aera.html", {
        "STAND": stand, "STAND_ISO": heute.isoformat(),
        "RV_ANZAHL": f"{len(reverse_daten):,}".replace(",", "."),
        "RV_SETS": str(len(je_set)),
        "RV_MEDIAN": euro(median), "RV_UNTER5": str(unter5),
        "RV_ABSTAENDE": abstaende, "RV_MEDIANE": mediane,
        "RV_TOP_NAME": spitze["name"], "RV_TOP_SET": spitze["set"],
        "RV_TOP_NORMAL": euro(spitze["normal"]), "RV_TOP_REVERSE": euro(spitze["reverse"]),
        "RV_TOP_BILD": spitze["bild"],
    })


def _karten_tabelle(titel, kopf, zeilen):
    return ('<div class="tabelle">\n<table>\n' f'<caption>{titel}</caption>\n<thead><tr>'
            + "".join(f'<th{" class=" + chr(34) + "z" + chr(34) if rechts else ""}>{k}</th>' for k, rechts in kopf)
            + f'</tr></thead>\n<tbody>{"".join(zeilen)}</tbody>\n</table>\n</div>')


def _mini(d):
    return (f'<span class="mini"><img src="{e(d.get("klein") or d["bild"])}" alt="{e(d["name"])} {e(d["nummer"])} aus {e(d["set"])}" '
            f'loading="lazy" width="44" height="61"><a href="{e(d["url"])}">{e(d["name"])} {e(d["nummer"])}</a></span>')


def _median(werte):
    w = sorted(werte)
    return w[len(w) // 2] if len(w) % 2 else (w[len(w) // 2 - 1] + w[len(w) // 2]) / 2


def _faktor(x):
    return f"{x:.1f}".replace(".0", "").replace(".", ",") if x < 20 else f"{x:.0f}"


def artikel_erste_edition(karten, stand, iso):
    """Aufschlag der 1. Edition: jede Karte gegen dieselbe Nummer ohne Stempel."""
    je_set = {}
    for d in karten:
        je_set.setdefault(d["set"], {})[d["nummer"]] = d
    paare, zeilen_set = [], []
    for s, erste in je_set.items():
        if not s.endswith(" 1. Edition"):
            continue
        normal = je_set.get(s[:-len(" 1. Edition")], {})
        hier = [(d["preis"] / normal[n]["preis"], d, normal[n]) for n, d in erste.items() if n in normal]
        if len(hier) >= 20:
            paare += hier
            zeilen_set.append((_median([x[0] for x in hier]), s, len(hier)))
    if len(paare) < 200 or len(zeilen_set) < 4:
        print(f"  ⚠ Artikel 1. Edition uebersprungen: nur {len(paare)} Paare")
        return
    zeilen_set.sort(reverse=True)
    kurz = lambda s: s[:-len(" 1. Edition")]
    t_sets = _karten_tabelle(f"Mittlerer Aufschlag der 1. Edition, Stand {stand}",
        [("Set", 0), ("Verglichene Karten", 1), ("Mittlerer Aufschlag", 1)],
        [f'<tr><td><a href="/karten/{slug(s)}/">{e(kurz(s))}</a></td><td class="z">{n}</td>'
         f'<td class="z">{_faktor(m)}-fach</td></tr>' for m, s, n in zeilen_set])
    kopf = [("Karte", 0), ("Set", 0), ("Unlimitiert", 1), ("1. Edition", 1), ("Faktor", 1)]
    zeile = lambda x: (f'<tr><td>{_mini(x[1])}</td><td>{e(kurz(x[1]["set"]))}</td><td class="z">'
                       f'<a href="{e(x[2]["url"])}">{euro(x[2]["preis"])}</a></td>'
                       f'<td class="z">{euro(x[1]["preis"])}</td><td class="z">{_faktor(x[0])}</td></tr>')
    top = sorted((x for x in paare if x[1]["preis"] >= 10), key=lambda x: -x[0])[:15]
    teuer = sorted(paare, key=lambda x: -x[1]["preis"])[:10]
    artikel_schreiben("erste-edition-aufschlag.html", {
        "STAND": stand, "STAND_ISO": iso, "EE_PAARE": str(len(paare)), "EE_SETS": str(len(zeilen_set)),
        "EE_MEDIAN": _faktor(_median([x[0] for x in paare])), "EE_BILD": teuer[0][1]["bild"],
        "EE_TABELLE_SETS": t_sets,
        "EE_TABELLE_TOP": _karten_tabelle("Größter Aufschlag der 1. Edition (ab 10 Euro)", kopf, [zeile(x) for x in top]),
        "EE_TABELLE_TEUER": _karten_tabelle("Die zehn teuersten Karten der 1. Edition", kopf, [zeile(x) for x in teuer]),
        "EE_MAX_SET": kurz(zeilen_set[0][1]), "EE_MAX_FAKTOR": _faktor(zeilen_set[0][0]),
        "EE_MIN_SET": kurz(zeilen_set[-1][1]), "EE_MIN_FAKTOR": _faktor(zeilen_set[-1][0]),
        "EE_BILLIGER": str(sum(1 for x in paare if x[0] < 1)),
    })


# Reihenfolge = aufsteigende Seltenheit; Namen wie im Katalog.
SELTENHEITEN_MODERN = ["Common", "Uncommon", "Rare", "Double Rare", "Illustration Rare", "Ultra Rare",
                       "Special Illustration Rare", "Hyper Rare", "Mega Hyper Rare"]


def artikel_seltenheiten(karten, set_daten, stand, iso):
    """Preise je Seltenheitsstufe in den Sets ab Karmesin & Purpur, ohne Promos."""
    modern = {s["set"] for s in set_daten
              if s["era"] in ("Karmesin & Purpur", "Mega Entwicklung") and "Promo" not in s["set"]}
    je = {}
    for d in karten:
        if d["set"] in modern and d["seltenheit"] in SELTENHEITEN_MODERN:
            je.setdefault(d["seltenheit"], []).append(d)
    if any(len(je.get(k, [])) < 50 for k in ("Common", "Uncommon", "Double Rare", "Illustration Rare", "Special Illustration Rare")):
        print("  ⚠ Artikel Seltenheiten uebersprungen: zu wenige Preise")
        return
    med = {k: _median([d["preis"] for d in v]) for k, v in je.items()}
    spitze = {k: max(v, key=lambda d: d["preis"]) for k, v in je.items()}
    tab = _karten_tabelle(f"Deutsche Karten nach Seltenheit, Stand {stand}",
        [("Stufe", 0), ("Karten", 1), ("Median", 1), ("Teuerste Karte", 0), ("Preis", 1)],
        [f'<tr><td>{e(k)}</td><td class="z">{len(je[k])}</td><td class="z">{euro(med[k])}</td>'
         f'<td><a href="{e(spitze[k]["url"])}">{e(spitze[k]["name"])}</a></td>'
         f'<td class="z">{euro(spitze[k]["preis"])}</td></tr>' for k in SELTENHEITEN_MODERN if k in je])
    def rang(k, titel):
        return _karten_tabelle(titel, [("Karte", 0), ("Set", 0), ("Preis", 1)],
            [f'<tr><td>{_mini(d)}</td><td><a href="/karten/{slug(d["set"])}/">{e(d["set"])}</a></td>'
             f'<td class="z">{euro(d["preis"])}</td></tr>' for d in sorted(je[k], key=lambda d: -d["preis"])[:10]])
    sir, ir, dr = je["Special Illustration Rare"], je["Illustration Rare"], je["Double Rare"]
    n = sum(len(v) for v in je.values())
    artikel_schreiben("seltenheiten-preise.html", {
        "STAND": stand, "STAND_ISO": iso, "SE_ANZAHL": f"{n:,}".replace(",", "."),
        "SE_SETS": str(len({d["set"] for v in je.values() for d in v})), "SE_BILD": spitze["Special Illustration Rare"]["bild"],
        "SE_TABELLE": tab, "SE_TABELLE_SIR": rang("Special Illustration Rare", "Die zehn teuersten Special Illustration Rares"),
        "SE_TABELLE_IR": rang("Illustration Rare", "Die zehn teuersten Illustration Rares"),
        "SE_DR": euro(med["Double Rare"]), "SE_SIR": euro(med["Special Illustration Rare"]),
        "SE_C": euro(med["Common"]), "SE_U": euro(med["Uncommon"]),
        "SE_FAKTOR": _faktor(med["Special Illustration Rare"] / med["Double Rare"]),
        "SE_SIR_MIN": euro(min(d["preis"] for d in sir)), "SE_SIR_MAX": euro(max(d["preis"] for d in sir)),
        "SE_IR_UNTER10": str(sum(1 for d in ir if d["preis"] < 10)), "SE_IR_ANZAHL": str(len(ir)),
        "SE_DR_UNTER1": str(sum(1 for d in dr if d["preis"] < 1)), "SE_DR_ANZAHL": str(len(dr)),
    })


def artikel_schreiben(datei, werte):
    pfad = os.path.join(ARTIKEL_DIR, datei)
    if not os.path.exists(pfad):
        print(f"  ⚠ Vorlage fehlt: {pfad}")
        return
    html = open(pfad, encoding="utf-8").read()
    for k, v in werte.items():
        html = html.replace("{{" + k + "}}", str(v))
    offen = re.findall(r"\{\{[A-Z_0-9]+\}\}", html)
    if offen:
        print(f"  ⚠ {datei}: unbefuellte Platzhalter {sorted(set(offen))} - nicht geschrieben")
        return
    write(f"magazin/{datei}", html)
    print(f"  Magazin: {datei} mit tagesaktuellen Preisen geschrieben")


def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    # Echte Inhaltsaenderung erkennen (LF-normalisiert, da Git-Checkout ggf. CRLF hat)
    # -> nur geaenderte Seiten bekommen spaeter ein neues <lastmod> in der Sitemap.
    old = None
    if os.path.exists(full):
        try:
            with open(full, encoding="utf-8") as f:
                old = f.read()
        except Exception:
            old = None
    if old is None or old.replace("\r\n", "\n") != content:
        _CHANGED.add(path)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def _meta_en(db_en):
    """Era/Logo der englischen Sets - stehen in db_en.json unter set_meta. Die
    Aera ist dort (wie in der App) der deutsche Name, damit ERA_ORDER passt."""
    return {name: {"era": m.get("aera") or "Weitere Sets", "logo": m.get("logo"),
                   "reverseTypes": None}
            for name, m in (db_en.get("set_meta") or {}).items()}


def main(only_set=None, sprachen=("de", "en")):
    global SP, GEGENSTUECK, PREIS_FEHLER
    with open(DB, encoding="utf-8-sig") as f:
        db = json.load(f)
    era_order, set_meta = load_set_meta()
    db_en = None
    if "en" in sprachen:
        try:
            with open(DB_EN, encoding="utf-8-sig") as f:
                db_en = json.load(f)
        except FileNotFoundError:
            print(f"  ! {DB_EN} fehlt - englischer Katalog wird nicht gebaut")

    # Querverweise: Die englischen Sets kennen ihren deutschen Namen (de_name).
    GEGENSTUECK = {}
    if db_en:
        for en_name, m in (db_en.get("set_meta") or {}).items():
            de_name = m.get("de_name")
            if de_name and de_name in db["sets"] and en_name in db_en["sets"]:
                GEGENSTUECK[("de", de_name)] = (f"/karten/englisch/{slug(en_name)}/", en_name)
                GEGENSTUECK[("en", en_name)] = (f"/karten/{slug(de_name)}/", de_name)

    write("karten/katalog.css", CSS)
    fehler = []
    for code in sprachen:
        if code == "en" and not db_en:
            continue
        SP = SPRACHEN[code]
        PREIS_FEHLER = []
        print(f"\n=== Katalog {SP['wort_gross']} -> /{SP['pfad']}/ ===")
        if code == "de":
            bauen(db, set_meta, era_order, only_set)
        else:
            bauen(db_en, _meta_en(db_en), era_order, only_set)
        fehler.append((code, list(PREIS_FEHLER)))
    SP = SPRACHEN["de"]
    # Der Abbruch unten in bauen() greift je Sprache; hier nur die Bilanz.
    for code, liste in fehler:
        if liste:
            print(f"  ! {code}: Preise fehlten fuer {len(liste)} Sets")


def bauen(db, set_meta, era_order, only_set=None):

    # Eindeutige URL je Karte VORHER vergeben (ueber ALLE Sets). Bei gleichem
    # Slug im selben Set (v.a. ???-Nummern) -> Zaehler-Suffix -2/-3. Stabil, damit
    # Writer und "Mehr Karten"-Links denselben Pfad nutzen.
    for sn, cards in db["sets"].items():
        used = {}
        for c in cards:
            base = f"{num_slug(c['nummer'])}-{slug(c['name'])}"
            used[base] = used.get(base, 0) + 1
            suffix = "" if used[base] == 1 else f"-{used[base]}"
            c["_url"] = f"{kpfad()}/{slug(sn)}/{base}{suffix}/"

    # Namens-Index ueber ALLE Sets (fuer "Mehr Karten von X"), unabhaengig von only_set
    global NAME_INDEX
    NAME_INDEX = {}
    for sn, cards in db["sets"].items():
        for c in cards:
            NAME_INDEX.setdefault(c["name"], []).append((sn, c))

    sets = list(db["sets"].items())
    if only_set:
        sets = [(n, c) for n, c in sets if n == only_set]

    write(f"{SP['pfad']}/index.html", render_index(list(db["sets"].items()), set_meta, era_order))
    write(f"{SP['pfad']}/suche.json", suchindex(db, set_meta))

    urls = [f"{BASE}{kpfad()}/"]
    preis_je_url = {}
    stand_alt = stand_laden()
    n_cards = 0
    n_noindex = 0
    # Rohdaten fuer die Magazin-Artikel, waehrend des Laufs eingesammelt - so
    # braucht es keinen zweiten Durchgang durch alle Sets.
    artikel_sterne = []
    artikel_reverse = []
    # Anders als die beiden EX-Artikel werten diese hier ALLE Sets aus.
    artikel_teuerste = []   # jede bepreiste Karte - fuer Bestenliste und Verteilung
    artikel_sets = []       # je Set ein Aggregat - fuer die Komplettpreise
    for si, (set_name, cards) in enumerate(sets, 1):
        meta = _meta(set_meta, set_name)
        set_rt = meta.get("reverseTypes") or ["reverse"]
        set_info = {"anzahl": len(cards), "era": meta.get("era")}
        # Preise + Verlauf des ganzen Sets in EINEM Abruf. Backend nicht erreichbar
        # -> leeres Dict -> Seiten ohne gebackenen Preis, aber der Lauf laeuft weiter.
        preise = fetch_set_prices(set_name)
        prices = [preis_von(preise.get(c["nummer"])) for c in cards]
        vals = [p for p in prices if p]
        total, priced = sum(vals), len(vals)
        # Reverse: gescrapter Wert (variant_preise['reverse']) ODER Fallback Normalpreis.
        rev_vals = []
        for c, p in zip(cards, prices):
            if not (c.get("has_reverse") or c.get("hat_reverse")):
                continue
            rp = (c.get("variant_preise") or {}).get("reverse") or {}
            val = rp["preis"] if isinstance(rp.get("preis"), (int, float)) else p
            if val:
                rev_vals.append(val)
        reverse_total, reverse_priced = sum(rev_vals), len(rev_vals)
        print(f"  [{si}/{len(sets)}] {set_name}: {priced}/{len(cards)} bepreist, "
              f"Normal {total:.2f} + Reverse {reverse_total:.2f} EUR")

        # Rohdaten fuer die set-uebergreifenden Artikel (Bestenliste,
        # Komplettpreise). Hier zaehlt jedes Set, nicht nur die EX-Aera.
        teuerste_im_set = None
        for c, p in zip(cards, prices):
            if not p:
                continue
            eintrag = {"set": set_name, "nummer": c["nummer"], "name": c["name"],
                       "bild": c.get("bild_url") or "", "klein": klein(c), "preis": p,
                       "seltenheit": c.get("seltenheit") or "",
                       "url": BASE + card_url(set_name, c)}
            artikel_teuerste.append(eintrag)
            if teuerste_im_set is None or p > teuerste_im_set["preis"]:
                teuerste_im_set = eintrag
        artikel_sets.append({
            "set": set_name, "url": f"{kpfad()}/{slug(set_name)}/",
            "anzahl": len(cards), "bepreist": priced, "summe": total,
            "era": meta.get("era") or "", "teuerste": teuerste_im_set})

        # Rohdaten fuer die Magazin-Artikel. Nur die EX-Aera - genau darueber
        # schreiben beide Artikel. "Star" trifft sonst auch die Prism-Star-Karten
        # der modernen Sets, die nichts mit Gold Stars zu tun haben.
        if set_name.startswith("EX ") and SP["code"] == "de":
            for c, p in zip(cards, prices):
                anzeige = "EX Holon Phantoms" if set_name == "EX Holo Phantoms" else set_name
                u = BASE + card_url(set_name, c)
                if "Star" in (c.get("seltenheit") or ""):
                    artikel_sterne.append({
                        "set": anzeige, "nummer": c["nummer"], "name": c["name"],
                        "bild": c.get("bild_url") or "", "klein": klein(c), "url": u, "preis": p})
                rp = (c.get("variant_preise") or {}).get("reverse") or {}
                if isinstance(rp.get("preis"), (int, float)):
                    artikel_reverse.append({
                        "set": anzeige, "nummer": c["nummer"], "name": c["name"],
                        "bild": c.get("bild_url") or "", "klein": klein(c), "url": u,
                        "reverse": rp["preis"], "normal": p,
                        "angebote": rp.get("angebote")})

        write(f"{SP['pfad']}/{slug(set_name)}/index.html",
              render_set(set_name, cards, total, priced, reverse_total, reverse_priced, prices))
        urls.append(f"{BASE}{kpfad()}/{slug(set_name)}/")
        for i, c in enumerate(cards):
            prev_c = cards[i - 1] if i > 0 else None
            next_c = cards[i + 1] if i < len(cards) - 1 else None
            seite = render_card(set_name, c, prev_c, next_c, set_rt,
                                preise.get(c["nummer"]), set_info)
            write(c["_url"].strip("/") + "/index.html", seite)
            # Seiten auf noindex gehoeren nicht in die Sitemap - sonst melden wir
            # Google genau die Seiten an, von denen wir sagen, er soll sie ignorieren.
            if 'name="robots"' in seite:
                n_noindex += 1
            else:
                urls.append(BASE + c["_url"])
                preis_je_url[c["_url"]] = prices[i]   # Schluessel = Pfad, wie in stand.json
            n_cards += 1
        # Lockvoegel: eigene Seite, immer noindex, nie in Sitemap/Stand/Artikeln
        for k in KOEDER.get(set_name, []):
            seite = render_card(set_name, k, None, None, set_rt, preise.get(k["nummer"]), set_info)
            if 'name="robots"' not in seite:
                seite = seite.replace("<head>", '<head>\n<meta name="robots" content="noindex,nofollow" />', 1)
            write(card_url(set_name, k).strip("/") + "/index.html", seite)

    # Die Magazin-Artikel werten den deutschen Markt aus.
    if SP["code"] == "de":
        artikel_bauen(artikel_sterne, artikel_reverse, artikel_teuerste, artikel_sets)

    # Sitemap – <lastmod> nur bumpen, wenn sich der PREIS geaendert hat.
    #
    # Frueher zaehlte jede HTML-Aenderung. Das ging, solange von Hand deployt wurde.
    # Seit die Action naechtlich baut, haengt an jeder Karte ein neuer Verlaufspunkt,
    # das HTML aendert sich also IMMER - wir wuerden Google jede Nacht 19.000
    # "Aenderungen" melden und unser Crawl-Budget in Rauschen verbrennen.
    # Der Preis ist das, was die Seite inhaltlich ausmacht; nur er zaehlt.
    #
    # Seiten ohne Preis (Katalog- und Set-Seiten) behalten die alte Regel.
    today = datetime.date.today().isoformat()
    old_lastmod = {}
    sm_path = os.path.join(OUT, f"{SP['pfad']}/sitemap.xml")
    if os.path.exists(sm_path):
        for m in re.finditer(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>",
                             open(sm_path, encoding="utf-8").read()):
            old_lastmod[m.group(1)] = m.group(2)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    # Kleine Sitemap NUR mit Katalog- und Set-Seiten. Seit 08.09.2026 ist das
    # die EINZIGE angemeldete Katalog-Sitemap (siehe robots.txt).
    #
    # Sie war urspruenglich nur zur Messung gedacht: Die Search Console weist
    # Abdeckung je Sitemap aus, und in einer Datei mit 18.800 Karten geht unter,
    # ob die 138 Set-Seiten ankommen - genau die haben das groessere Suchvolumen
    # und die schwaechere Konkurrenz. Die Messung hat dann geliefert, warum sie
    # jetzt die Hauptrolle spielt: 18.401 URLs standen auf "Gefunden - zurzeit
    # nicht indexiert", nur 11 auf "Gecrawlt". Google hat die Kartenseiten nie
    # abgerufen, weil das Crawl-Budget einer jungen Domain 18.437 URLs nicht
    # hergibt.
    #
    # Die grosse Datei wird weiter geschrieben - sie haelt die lastmod-Historie
    # der Set-Seiten (old_lastmod oben liest sie), und ohne sie bekaemen beim
    # Zurueckdrehen alle 18.437 URLs auf einen Schlag das heutige Datum.
    sm_sets = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    stand_neu = {}
    n_neu = n_karten_url = 0
    for u in urls:
        pfad = u[len(BASE):]
        if pfad in preis_je_url:                       # Kartenseite -> Preisvergleich
            n_karten_url += 1
            neu = preis_je_url[pfad]
            alt = stand_alt.get(pfad) or [None, None]
            alt_preis = alt[0] if len(alt) > 0 else None
            alt_datum = alt[1] if len(alt) > 1 else None
            if alt_datum and preis_gleich(alt_preis, neu):
                lastmod = alt_datum
            else:
                lastmod, n_neu = today, n_neu + 1
            stand_neu[pfad] = [neu, lastmod]
        else:                                          # Katalog-/Set-Seite
            datei = pfad.strip("/") + "/index.html"
            if datei in _CHANGED:
                lastmod, n_neu = today, n_neu + 1
            else:
                lastmod = old_lastmod.get(u, today)
            sm_sets.append(f"<url><loc>{u}</loc><lastmod>{lastmod}</lastmod></url>")
        sm.append(f"<url><loc>{u}</loc><lastmod>{lastmod}</lastmod></url>")
    sm.append("</urlset>")
    sm_sets.append("</urlset>")
    write(f"{SP['pfad']}/sitemap.xml", "\n".join(sm))
    write(f"{SP['pfad']}/sitemap-sets.xml", "\n".join(sm_sets))
    write(stand_datei(), json.dumps(stand_neu, separators=(",", ":")))
    print(f"  Sitemap: {n_neu}/{len(urls)} URLs mit neuem lastmod ({today}), "
          f"Rest behaelt altes Datum")
    print(f"  Set-Sitemap: {len(sm_sets) - 3} Katalog-/Set-Seiten "
          f"-> {SP['pfad']}/sitemap-sets.xml")
    print(f"  Stand fortgeschrieben: {len(stand_neu)} Kartenpreise -> {stand_datei()}")

    print(f"Generiert: {len(sets)} Sets, {n_cards} Karten, {len(urls)} URLs -> {OUT}")
    print(f"  Ohne jede Preisinfo (noindex, nicht in der Sitemap): {n_noindex} Karten")

    # Notbremse fuer den unbeaufsichtigten Lauf: Waren zu viele Sets nicht abrufbar,
    # steht auf zu vielen Seiten kein Preis. Lieber den alten Stand online lassen,
    # als eine halbe Website zu veroeffentlichen.
    if PREIS_FEHLER:
        anteil = len(PREIS_FEHLER) / max(len(sets), 1)
        print(f"  ! Preise fehlten fuer {len(PREIS_FEHLER)} von {len(sets)} Sets: "
              f"{', '.join(PREIS_FEHLER[:6])}{' ...' if len(PREIS_FEHLER) > 6 else ''}")
        if anteil > 0.05:
            raise SystemExit(
                f"ABBRUCH: {len(PREIS_FEHLER)} Sets ohne Preise ({anteil:.0%}) - "
                f"Backend nicht erreichbar? Es wird nichts veroeffentlicht.")

    if not only_set:
        alte_seiten_entfernen(db)


# Hoechstens so viele Seiten auf einmal loeschen - mehr heisst eher ein kaputter
# Katalog als echte Umbenennungen, dann lieber nichts anfassen.
_MAX_LOESCHEN = 1500


def alte_seiten_entfernen(db):
    """Seiten von Karten und Sets loeschen, die es im Katalog nicht mehr gibt
    (seit 10.11.2026). Nach einer Umbenennung blieb sonst die alte Seite stehen,
    z. B. 164-virizion-v neben 164-viridium-v, oder ganze Sets unter altem Namen
    (chaos-rising neben wachsendes-chaos) - fuer Google doppelter Inhalt.

    Angefasst werden nur Ordner mit einer index.html (also gebaute Seiten), nie
    CSS, Bilder oder der englische Katalog unter dem deutschen."""
    wurzel = os.path.join(OUT, SP["pfad"])
    if not os.path.isdir(wurzel):
        return
    set_slugs = {slug(sn) for sn in db["sets"]}
    soll = {c["_url"] for cards in db["sets"].values() for c in cards}
    for sn, koeder in KOEDER.items():
        soll.update(card_url(sn, k) for k in koeder)
    weg = []
    for s in os.listdir(wurzel):
        set_ordner = os.path.join(wurzel, s)
        if not os.path.isdir(set_ordner) or (SP["code"] == "de" and s == "englisch"):
            continue
        if s not in set_slugs:
            if os.path.exists(os.path.join(set_ordner, "index.html")):
                weg.append(set_ordner)
            continue
        for k in os.listdir(set_ordner):
            karte = os.path.join(set_ordner, k)
            if (os.path.isdir(karte) and os.path.exists(os.path.join(karte, "index.html"))
                    and f"{kpfad()}/{s}/{k}/" not in soll):
                weg.append(karte)
    if not weg:
        print("  Alte Seiten: keine")
        return
    if len(weg) > _MAX_LOESCHEN:
        print(f"  ! {len(weg)} alte Seiten gefunden - mehr als {_MAX_LOESCHEN}, es wird NICHTS geloescht")
        return
    for p in weg:
        shutil.rmtree(p)
    print(f"  Alte Seiten entfernt: {len(weg)} "
          f"({', '.join(os.path.relpath(p, OUT).replace(os.sep, '/') for p in weg[:5])}"
          f"{' ...' if len(weg) > 5 else ''})")


if __name__ == "__main__":
    import sys
    main(only_set=sys.argv[1] if len(sys.argv) > 1 else None)
