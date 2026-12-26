/* Kartensuche im Katalog (26.12.2026). Laeuft komplett im Browser: Der Index
   (/karten/suche.json, /karten/englisch/suche.json, gebaut von generate_katalog.py)
   wird erst beim ersten Tippen geladen. Bewusst ohne Preise. */
(function () {
  var feld = document.getElementById("ksuche-feld");
  if (!feld) return;
  var box = document.getElementById("ksuche"), ziel = document.getElementById("ksuche-treffer"),
      info = document.getElementById("ksuche-info"), inhalt = document.getElementById("kinhalt");
  var SPRACHE = box.getAttribute("data-sprache"), ANDERE = SPRACHE === "de" ? "en" : "de";
  var PFAD = { de: "/karten/", en: "/karten/englisch/" }, WORT = { de: "deutschen", en: "englischen" };
  var BILD = "https://images.poketrack.de/", SEITE = 48;
  var laden = {}, grenze = SEITE, lauf = 0, uhr;

  function norm(s) {
    return s.toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .replace(/['’.]/g, "").replace(/[^a-z0-9\/♀♂δ]+/g, " ").trim();
  }
  // "004/102" -> "4/102", "TG01" -> "tg1"
  function nummer(s) { return norm(s).replace(/(^|[^0-9])0+(?=[0-9])/g, "$1"); }

  function holen(sprache) {
    if (!laden[sprache]) {
      laden[sprache] = fetch(PFAD[sprache] + "suche.json").then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (sets) {
        var k = [], s = [];
        sets.forEach(function (x) {
          var set = { name: x[0], pfad: PFAD[sprache] + x[1] + "/", logo: x[2], anzahl: x[3].length, worte: norm(x[0]).split(" ") };
          if (set.worte[0] === "base" && set.worte[1] !== "set") set.worte.push("set");  // heisst bei uns nur "Base"
          s.push(set);
          x[3].forEach(function (c) {
            var n = norm(c[0]), z = nummer(c[1]);
            k.push({ name: c[0], nr: c[1], pfad: set.pfad + c[2] + "/", bild: c[3], set: set, n: n, worte: n.split(" "), z: z, z1: z.split("/")[0] });
          });
        });
        return { karten: k, sets: s };
      }).catch(function (f) { delete laden[sprache]; throw f; });
    }
    return laden[sprache];
  }

  function wortTreffer(worte, t) {
    var beste = -1;
    for (var i = 0; i < worte.length; i++) {
      if (worte[i] === t) return 0;
      if (worte[i].indexOf(t) === 0) beste = beste < 0 ? 1 : Math.min(beste, 1);
      else if (t.length > 2 && worte[i].indexOf(t) > 0 && beste < 0) beste = 3;
    }
    return beste;
  }

  function suchen(daten, q) {
    var teile = norm(q).split(" ").filter(function (t) { return t && t !== "nr" && t !== "/"; });
    if (!teile.length) return { karten: [], sets: [] };
    var ganz = teile.join(" "), aus = [];
    daten.karten.forEach(function (c, platz) {
      var punkte = 0, eigen = false;
      for (var i = 0; i < teile.length; i++) {
        var t = teile[i], z = /[0-9]/.test(t) ? nummer(t) : "", p;
        if (z && (z === c.z || z === c.z1)) { eigen = true; continue; }
        p = wortTreffer(c.worte, t);
        if (p >= 0) { eigen = true; punkte += p; continue; }
        p = wortTreffer(c.set.worte, t);
        if (p < 0 || p > 1) return;
        punkte += 2 + p;
      }
      if (!eigen) return;               // nur der Setname passt - dafuer gibt es die Set-Kachel
      if (c.n === ganz) punkte -= 1;
      aus.push([punkte, platz, c]);
    });
    aus.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
    return {
      karten: aus.map(function (x) { return x[2]; }),
      sets: daten.sets.filter(function (s) {
        return teile.every(function (t) { var p = wortTreffer(s.worte, t); return p === 0 || (p === 1 && t.length > 2); });
      }).slice(0, 6)
    };
  }

  function abstand(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return 99;
    var vor2 = [], vor = [], i, j;
    for (j = 0; j <= b.length; j++) vor[j] = j;
    for (i = 1; i <= a.length; i++) {
      var z = [i];
      for (j = 1; j <= b.length; j++) {
        z[j] = Math.min(vor[j] + 1, z[j - 1] + 1, vor[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) z[j] = Math.min(z[j], vor2[j - 2] + 1);
      }
      vor2 = vor; vor = z;
    }
    return vor[b.length];
  }

  // Tippfehler: jedes unbekannte Wort durch das aehnlichste bekannte ersetzen.
  function korrigieren(daten, q) {
    if (!daten.worte) {
      daten.worte = {};
      daten.karten.forEach(function (c) { c.worte.forEach(function (w) { if (w.length > 2) daten.worte[w] = (daten.worte[w] || 0) + 1; }); });
      daten.sets.forEach(function (s) { s.worte.forEach(function (w) { if (w.length > 2) daten.worte[w] = daten.worte[w] || 1; }); });
    }
    var alle = Object.keys(daten.worte), geaendert = false;
    var neu = norm(q).split(" ").map(function (t) {
      if (t.length < 4 || /[0-9]/.test(t) || daten.worte[t]) return t;
      var max = t.length < 6 ? 1 : 2, best = null, d0 = max + 1.5;
      alle.forEach(function (w) {
        var d = abstand(t, w, max) + (w.length === t.length ? 0 : 0.5);   // gleich lange Woerter zuerst
        if (d < d0 || (d === d0 && best && daten.worte[w] > daten.worte[best])) { d0 = d; best = w; }
      });
      if (best) { geaendert = true; return best; }
      return t;
    });
    return geaendert ? neu.join(" ") : null;
  }

  function el(tag, klasse, text) {
    var x = document.createElement(tag);
    if (klasse) x.className = klasse;
    if (text != null) x.textContent = text;
    return x;
  }

  function kachel(c) {
    var a = el("a", "ktile"), b;
    a.href = c.pfad;
    if (c.bild) {
      b = el("img"); b.alt = c.name; b.width = 120; b.height = 167; b.loading = "lazy";
      b.src = c.bild.indexOf("http") === 0 ? c.bild : BILD + c.bild + ".webp";
    } else b = el("div", "kt-noimg");
    a.appendChild(b);
    a.appendChild(el("span", "kt-name", c.name));
    a.appendChild(el("span", "kt-num", c.nr));
    a.appendChild(el("span", "kt-set", c.set.name));
    return a;
  }

  function setKachel(s) {
    var a = el("a", "kset"), l = el("div", "kset-logo"), m = el("span", "kset-meta"), b;
    a.href = s.pfad;
    if (s.logo) { b = el("img"); b.src = s.logo; b.alt = s.name + " Logo"; l.appendChild(b); m.textContent = s.name; }
    else l.appendChild(el("span", "kset-fallback", s.name));
    m.appendChild(el("small", "", s.anzahl + " Karten"));
    a.appendChild(l); a.appendChild(m);
    return a;
  }

  function zeigen(e, q, sprache, korrektur) {
    ziel.textContent = "";
    var n = e.karten.length, text;
    if (!n && !e.sets.length) text = "Nichts gefunden für „" + q + "“. Versuche es mit dem Namen oder der Nummer, zum Beispiel „Glurak 4/102“.";
    else {
      text = n ? n.toLocaleString("de-DE") + (n === 1 ? " Karte" : " Karten") : e.sets.length + (e.sets.length === 1 ? " Set" : " Sets");
      if (korrektur) text = "Meintest du „" + korrektur.charAt(0).toUpperCase() + korrektur.slice(1) + "“? " + text;
      else if (sprache !== SPRACHE) text = "Keine " + WORT[SPRACHE] + " Karten gefunden. Im " + WORT[sprache] + " Katalog: " + text;
    }
    info.textContent = text;
    if (e.sets.length) {
      var sg = el("div", "ksetgrid");
      e.sets.forEach(function (s) { sg.appendChild(setKachel(s)); });
      ziel.appendChild(sg);
    }
    if (n) {
      var g = el("div", "kgrid");
      e.karten.slice(0, grenze).forEach(function (c) { g.appendChild(kachel(c)); });
      ziel.appendChild(g);
    }
    var fuss = el("p", "ksuche-fuss");
    if (n > grenze) {
      var mehr = el("button", "", "Mehr anzeigen"); mehr.type = "button";
      mehr.onclick = function () { grenze += SEITE; zeigen(e, q, sprache, korrektur); };
      fuss.appendChild(mehr);
    }
    if (sprache === SPRACHE) {
      var a = el("a", "", "Auch in " + WORT[ANDERE] + " Karten suchen →");
      a.href = PFAD[ANDERE] + "?q=" + encodeURIComponent(q);
      fuss.appendChild(a);
    }
    ziel.appendChild(fuss);
  }

  function start() {
    var q = feld.value.trim(), nr = ++lauf;
    var aktiv = norm(q).length > 1 || /^[0-9]$/.test(q);
    try { history.replaceState(null, "", aktiv ? "?q=" + encodeURIComponent(q) : location.pathname); } catch (x) {}
    inhalt.hidden = aktiv; ziel.hidden = !aktiv; info.hidden = !aktiv;
    if (!aktiv) { ziel.textContent = ""; info.textContent = ""; return; }
    grenze = SEITE;
    if (!ziel.firstChild) info.textContent = "Suche …";
    holen(SPRACHE).then(function (d) {
      if (nr !== lauf) return;
      var e = suchen(d, q);
      if (e.karten.length || e.sets.length) return zeigen(e, q, SPRACHE);
      return holen(ANDERE).catch(function () { return null; }).then(function (d2) {
        if (nr !== lauf) return;
        var e2 = d2 && suchen(d2, q);
        if (e2 && (e2.karten.length || e2.sets.length)) return zeigen(e2, q, ANDERE);
        var k = korrigieren(d, q), e3 = k && suchen(d, k);
        if (e3 && (e3.karten.length || e3.sets.length)) return zeigen(e3, q, SPRACHE, k);
        zeigen({ karten: [], sets: [] }, q, SPRACHE);
      });
    }).catch(function () {
      if (nr === lauf) { ziel.textContent = ""; info.textContent = "Die Suche ist gerade nicht erreichbar. Bitte versuche es gleich noch einmal."; }
    });
  }

  feld.addEventListener("input", function () { clearTimeout(uhr); uhr = setTimeout(start, 140); });
  feld.addEventListener("focus", function () { holen(SPRACHE).catch(function () {}); });
  box.addEventListener("submit", function (ev) { ev.preventDefault(); clearTimeout(uhr); start(); feld.blur(); });
  var q0 = new URLSearchParams(location.search).get("q");
  if (q0) { feld.value = q0; start(); }
  else if (location.hash === "#suche") feld.focus();
})();
