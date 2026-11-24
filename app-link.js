/* Android-Handys: App-Store-Links auf Google Play umbiegen (seit 24.11.2026 im Play Store).
   Der ct-Wert des App-Store-Links wird als utm_campaign mitgenommen. */
(function () {
  if (!/android/i.test(navigator.userAgent || "")) return;
  var P = "https://play.google.com/store/apps/details?id=com.pokede.app&referrer=";
  function umbiegen() {
    var links = document.querySelectorAll('a[href*="apps.apple.com"]');
    for (var i = 0; i < links.length; i++) {
      var a = links[i], m = /[?&]ct=([^&]+)/.exec(a.getAttribute("href")), ct = m ? m[1] : "web";
      a.href = P + encodeURIComponent("utm_source=poketrack.de&utm_campaign=" + ct);
      var bild = a.querySelector('img[src*="appstore-badge"]');
      if (bild) { bild.src = "/googleplay-badge.png"; bild.alt = "Jetzt bei Google Play"; bild.width = 182; }
      if (a.getAttribute("aria-label")) a.setAttribute("aria-label", "Jetzt bei Google Play");
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", umbiegen); else umbiegen();
})();
