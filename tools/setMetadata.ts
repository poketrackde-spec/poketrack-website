// Era groupings and logo URLs for German Pokémon sets.
// Logos auf images.poketrack.de/logos (scraper/logos_spiegeln.py), seit 26.12.2026 nicht mehr von pokemontcg.io.
// Era order matches pokemonkarte.de cycles.

const TCG = (id: string) => `https://images.poketrack.de/logos/${id}.webp`;

export interface SetMeta {
  era: string;
  logo?: string;
  logoScale?: number;
  reverseTypes?: string[]; // undefined → ['reverse']; explizite Liste für Sets mit mehreren Reverse-Varianten
}

export const ERA_ORDER = [
  'Mega Entwicklung',
  'Karmesin & Purpur',
  'Schwert & Schild',
  'Sonne & Mond',
  'XY',
  'Schwarz & Weiß',
  'HeartGold & SoulSilver',
  'Platin',
  'Diamant & Perl',
  'EX-Serie',
  'E-Karten',
  'Neo',
  'Grundserie',
];

export const SET_METADATA: Record<string, SetMeta> = {
  // ── Karmesin & Purpur ───────────────────────────────────────────────
  'Schwarze Blitze':                        { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/schwarze-blitze.png', reverseTypes: ['reverse_pokeball', 'reverse_masterball', 'reverse'] },
  'Weiße Flammen':                            { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/weisse-flammen.png', reverseTypes: ['reverse_pokeball', 'reverse_masterball', 'reverse'] },
  'Ewige Rivalen':                            { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/ewige-rivalen.png' },
  'Reisegefährten':                           { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/reisgefahrten.png' },
  'Prismatische Entwicklungen':               { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/prismatische-entwicklungen.png', reverseTypes: ['reverse_pokeball', 'reverse_masterball', 'reverse'] },
  'Stürmische Funken':                        { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/Sturmischen-Funken.png' },
  'Stellarkrone':                             { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/stellarkrone.png' },
  'Nebel der Sagen':                          { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/Nebel-der-Sagen-logo.png' },
  'Maskerade im Zwielicht':                   { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/Maskerade-im-Zwielicht-logo.png' },
  'Gewalten der Zeit':                        { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/Gewalten_der_Zeit-2.png' },
  'Paldeas Schicksale':                       { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/Paldeas-Schicksale-2.png' },
  'Paradoxrift':                              { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/paradoxrift.png' },
  'Pokémon 151':                              { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/pokemon-151.png' },
  'Obsidianflammen':                          { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/obsidian-flammen.png' },
  'Entwicklungen in Paldea':                  { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/entwicklungen-in-paldea.png' },
  'Karmesin & Purpur':                        { era: 'Karmesin & Purpur', logo: 'https://images.poketrack.de/karmesin-purpur.png' },
  'Karmesin & Purpur Promos':                 { era: 'Karmesin & Purpur', logo: TCG('svp') },

  // ── Mega Entwicklung ────────────────────────────────────────────────
  // Erscheint am 06.11.2026 - bis dahin steht es als Platzhalter im Sets-Tab
  // (services/kommendeSets.ts). Der Eintrag hier sorgt dafuer, dass es danach
  // mit Logo in der richtigen Aera landet.
  // Erscheint am 06.02.2027, bis dahin Vorab-Set mit den ersten Karten.
  'Flinke Fäuste':                            { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/flinke-faeuste.png' },
  'Delta-Herrschaft':                         { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/delta-herrschaft.png' },
  'Wachsendes Chaos':                         { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/wachsendes-chaos.png' },
  'Optimale Ordnung':                         { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/optimale_ordnung.png' },
  'Erhabene Helden':                          { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/erhabene-helden.png', reverseTypes: ['reverse_energie', 'reverse_pokeball'] },
  'Fatale Flammen':                           { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/Fatale-Flammen-Logo.png' },
  'Mega-Entwicklung':                         { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/Mega-Entwicklung.png' },
  'Dunkelnacht':                              { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/dunkel-nacht-1781868747.png' },
  // Beide Jubilaeumssets teilen sich dasselbe Logo - die Quelle liefert fuer
  // Haupt- und Subset dieselbe Bilddatei (byte-identisch geprueft).
  '30 Jahre':                                 { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/30-jahre.png' },
  '30 Jahre - Klassische Sammlung':           { era: 'Mega Entwicklung', logo: 'https://images.poketrack.de/30-jahre.png' },
  'Mega Entwicklung Promos':                  { era: 'Mega Entwicklung', logo: TCG('svp') },  // eigenes Logo gibt es nicht - wie Karmesin & Purpur Promos

  // ── Schwert & Schild ────────────────────────────────────────────────
  'Zenit der Könige':                         { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/zenit-der-konige-erweiterung.png' },
  'Zenit der Könige - Galar-Galerie':         { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/zenit-der-konige-erweiterung.png' },
  'Silberne Sturmwinde':                      { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/silberne-sturmwinde-erweiterung-1.png' },
  'Silberne Sturmwinde - Trainergalerie':     { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/silberne-sturmwinde-erweiterung-1.png' },
  'Verlorener Ursprung':                      { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/verlorener-ursprung-erweiterung-1.png' },
  'Verlorener Ursprung - Trainergalerie':     { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/verlorener-ursprung-erweiterung-1.png' },
  'Pokémon GO':                               { era: 'Schwert & Schild', logo: TCG('pgo') },
  'Astralglanz':                              { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/astralglanz-erweiterung.png' },
  'Astralglanz - Trainergalerie':             { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/astralglanz-erweiterung.png' },
  'Strahlende Sterne':                        { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/strahlende-sterne.png' },
  'Strahlende Sterne - Trainergalerie':       { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/strahlende-sterne.png' },
  'Fusionsangriff':                           { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/fusions.png' },
  'Celebrations':                             { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/celebrations-en-set-1.png' },
  'Celebrations - Klassische Sammlung':       { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/celebrations-classic-collection-en-set.png' },
  'Drachenwandel':                            { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/Drachenwandel.png' },
  'Schaurige Herrschaft':                     { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/s-hersschaft.png' },
  'Kampfstile':                               { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/kampfstile.png' },
  'Glänzendes Schicksal':                     { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/glanzendes-schicksal.png' },
  'Glänzendes Schicksal - Schillernde Schatzkammer': { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/glanzendes-schicksal.png' },
  'Farbenschock':                             { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/farbenschock.png' },
  'Weg des Champs':                           { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/weg-des-champs.png' },
  'Flammende Finsternis':                     { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/flammende-finsternis.png' },
  'Clash der Rebellen':                       { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/rebellen.png' },
  'Schwert & Schild':                         { era: 'Schwert & Schild', logo: 'https://images.poketrack.de/schwert.png' },
  'Schwert & Schild Promos':                  { era: 'Schwert & Schild', logo: TCG('swshp') },

  // ── Sonne & Mond ────────────────────────────────────────────────────
  'Welten im Wandel':                         { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/welten-im-wandel-erweiterung-1.png' },
  'Verborgenes Schicksal':                    { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/verborgenes-schicksal-erweiterung.png' },
  'Verborgenes Schicksal - Schillernde Schatzkammer': { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/verborgenes-schicksal-erweiterung.png' },
  'Bund der Gleichgesinnten':                 { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/bund-der-gleichgesinnten-erweiterung-1.png' },
  'Kräfte im Einklang':                       { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/Krafte_im_Einklang.png' },
  'Meisterdetektiv Pikachu':                  { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/meisterdetektiv-pikachu-erweiterung-1.png' },
  'Teams sind Trumpf':                        { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/teams-sind-trumpf-erweiterung.png' },
  'Echo des Donners':                         { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/echo-des-donners-erweiterung.png' },
  'Majestät der Drachen':                     { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/Majestat_der_Drachen.png' },
  'Sturm am Firmament':                       { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/sturm-am-firmament-erweiterung.png' },
  'Grauen der Lichtfinsternis':               { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/grauen-der-lichtfinsternis-erweiterung-1.png' },
  'Ultraprisma':                              { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/ultra-prisma-erweiterung.png' },
  'Aufziehen der Sturmröte':                  { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/Aufziehen_der_Sturmrote-1.png' },
  'Schimmernde Legenden':                     { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/schimmernde-legenden-erweiterung-1.png' },
  'Nacht in Flammen':                         { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/nacht-in-flammen-erweiterung.png' },
  'Stunde der Wächter':                       { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/Stunde-der-wachter-1.png' },
  'Sonne & Mond':                             { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/sonne-mond-erweiterung-1.png' },
  'Sonne & Mond Promos':                      { era: 'Sonne & Mond', logo: 'https://images.poketrack.de/sonne-mond-erweiterung-1.png' },

  // ── XY-Serie ────────────────────────────────────────────────────────
  'Evolution':                                { era: 'XY', logo: 'https://images.poketrack.de/evolution-erweiterung-1.png' },
  'Dampfkessel':                              { era: 'XY', logo: 'https://images.poketrack.de/dampfkessel-erweiterung-1.png' },
  'Schicksalsschmiede':                       { era: 'XY', logo: 'https://images.poketrack.de/schicksalsschmiede-erweiterung.png' },
  'Generationen':                             { era: 'XY', logo: 'https://images.poketrack.de/generationen-erweiterung-1.png' },
  'TURBOfieber':                              { era: 'XY', logo: 'https://images.poketrack.de/turbofieber-erweiterung.png' },
  'TURBOstart':                               { era: 'XY', logo: 'https://images.poketrack.de/turbostart-erweiterung.png' },
  'Ewiger Anfang':                            { era: 'XY', logo: 'https://images.poketrack.de/ewiger-anfang-erweiterung.png' },
  'Drachenleuchten':                          { era: 'XY', logo: 'https://images.poketrack.de/drachenleuchten-erweiterung-1.png' },
  'Protoschock':                              { era: 'XY', logo: 'https://images.poketrack.de/protoschock-erweiterung.png' },
  'Phantomkräfte':                            { era: 'XY', logo: 'https://images.poketrack.de/Phantomkrafte.png' },
  'Fliegende Fäuste':                         { era: 'XY', logo: 'https://images.poketrack.de/Fliegende_Fauste-1.png' },
  'Flammenmeer':                              { era: 'XY', logo: 'https://images.poketrack.de/flammenmeer-erweiterung-1.png' },
  'XY':                                       { era: 'XY', logo: TCG('xy1') },
  'Willkommen in Kalos':                      { era: 'XY', logo: 'https://images.poketrack.de/willkommen-in-kalos-erweiterung.png' },
  'XY Promos':                                { era: 'XY', logo: TCG('xyp') },

  // ── Schwarz & Weiß ──────────────────────────────────────────────────

  'Plasma-Blaster':                           { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/plasma-blaster-erweiterung-1.png' },
  'Plasma-Frost':                             { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/plasma-frost-erweiterung-1.png' },
  'Plasma-Sturm':                             { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/plasma-sturm-erweiterung-1.png' },
  'Überschrittene Schwellen':                 { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/Uberschrittene_Schwellen-1.png' },

  'Hoheit der Drachen':                       { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/hoheit-der-drachen-erweiterung.png' },
  'Erforscher der Finsternis':                { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/erforscher-der-finsternis-erweiterung-1-1.png' },
  'Kommende Schicksale':                      { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/kommende-schicksale-erweiterung-1.png' },
  'Königliche Siege':                         { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/Konigliche_Siege-1.png' },
  'Aufstreben der Mächte':                    { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/Aufstreben_der_Machtigen-1-1.png' },
  'Schwarz & Weiß':                           { era: 'Schwarz & Weiß', logo: 'https://images.poketrack.de/schwarz-weiss-erweiterung-1-1.png' },
  'Schwarz & Weiß Promos':                    { era: 'Schwarz & Weiß', logo: TCG('bwp') },

  // ── HeartGold & SoulSilver ──────────────────────────────────────────
  'Ruf der Legenden':                         { era: 'HeartGold & SoulSilver', logo: 'https://images.poketrack.de/ruf.png' },
  'Triumph':                                  { era: 'HeartGold & SoulSilver', logo: 'https://images.poketrack.de/triumph.png' },
  'Unerschrocken':                            { era: 'HeartGold & SoulSilver', logo: 'https://images.poketrack.de/unerschrocken.png' },
  'Entfesselt':                               { era: 'HeartGold & SoulSilver', logo: 'https://images.poketrack.de/entfesselt.png' },
  'HeartGold & SoulSilver Promos':            { era: 'HeartGold & SoulSilver', logo: 'https://images.poketrack.de/hgss-promos-1-1.png' },
  'HeartGold & SoulSilver':                   { era: 'HeartGold & SoulSilver', logo: TCG('hgss1') },

  // ── Platin-Serie ────────────────────────────────────────────────────
  'Arceus':                                   { era: 'Platin', logo: 'https://images.poketrack.de/Platin-Arceus.webp', logoScale: 2 },
  'Ultimative Sieger':                        { era: 'Platin', logo: 'https://images.poketrack.de/ulti-siege.png' },
  'Aufstieg der Rivalen':                     { era: 'Platin', logo: 'https://images.poketrack.de/aufstieg-der-rivalen.png' },
  'Platin':                                   { era: 'Platin', logo: 'https://images.poketrack.de/platin.png' },

  // ── Diamant & Perl ──────────────────────────────────────────────────
  'Sturmtief':                                { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/sturmtief.png' },
  'Erwachte Legenden':                        { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/erwachte-legenden.png' },
  'Majestätischer Morgen':                    { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/m-morgen.png' },
  'Epische Begegnungen':                      { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/epische-begegnungen.png' },
  'Rätselhafte Wunder':                       { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/ratselhafte-wunder.png' },
  'Geheimnisvolle Schätze':                   { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/geh-schatze.png' },
  'Diamant & Perl Promos':                    { era: 'Diamant & Perl', logo: TCG('dpp') },
  'Diamant & Perl':                           { era: 'Diamant & Perl', logo: 'https://images.poketrack.de/diamant-perl.png' },

  // ── EX-Serie ────────────────────────────────────────────────────────
  'EX Power Keepers':                         { era: 'EX-Serie', logo: TCG('ex16') },
  'EX Dragon Frontiers':                      { era: 'EX-Serie', logo: TCG('ex15') },
  'EX Crystal Guardians':                     { era: 'EX-Serie', logo: TCG('ex14') },
  'EX Holo Phantoms':                         { era: 'EX-Serie', logo: TCG('ex13') },
  'EX Legend Maker':                          { era: 'EX-Serie', logo: TCG('ex12') },
  'EX Delta Species':                         { era: 'EX-Serie', logo: 'https://images.poketrack.de/delta-species-en-set-1.png' },
  'EX Verborgene Mächte':                     { era: 'EX-Serie', logo: 'https://images.poketrack.de/verborgene-machte.png' },
  'EX Smaragd':                               { era: 'EX-Serie', logo: 'https://images.poketrack.de/smaragd.png' },
  'EX Deoxys':                                { era: 'EX-Serie', logo: 'https://images.poketrack.de/deoxys-en-set-1.png' },
  'EX Feuerrot & Blattgrün':                  { era: 'EX-Serie', logo: 'https://images.poketrack.de/feuerrot%20%26%20blatgr%C3%BCn.png' },
  'EX Team Magma vs Team Aqua':               { era: 'EX-Serie', logo: TCG('ex4') },
  'EX Drache':                                { era: 'EX-Serie', logo: 'https://images.poketrack.de/Drache.png' },
  'EX Sandsturm':                             { era: 'EX-Serie', logo: 'https://images.poketrack.de/sandsturm.png' },
  'EX Rubin & Saphir':                        { era: 'EX-Serie', logo: 'https://images.poketrack.de/rubin%20%26%20saphir.png' },

  // ── E-Karten ────────────────────────────────────────────────────────
  'Skyridge':                                 { era: 'E-Karten', logo: 'https://images.poketrack.de/skyridge-en-set-1.png' },
  'Aquapolis':                                { era: 'E-Karten', logo: 'https://images.poketrack.de/aquapolis-en-set-1.png' },
  'Expedition':                               { era: 'E-Karten', logo: 'https://images.poketrack.de/expedition-en-set-1.png' },

  // ── Neo-Serie ───────────────────────────────────────────────────────
  'Neo Genesis':                              { era: 'Neo', logo: TCG('neo1') },
  'Neo Entdeckung':                           { era: 'Neo', logo: 'https://images.poketrack.de/neo-entdeckung.png' },
  'Neo Revelation':                           { era: 'Neo', logo: TCG('neo3') },
  'Neo Destiny':                              { era: 'Neo', logo: TCG('neo4') },

  // ── Grundserie ──────────────────────────────────────────────────────
  'Team Rocket':                              { era: 'Grundserie', logo: TCG('base5') },
  'Fossil':                                   { era: 'Grundserie', logo: TCG('base3') },
  'Dschungel':                                { era: 'Grundserie', logo: TCG('base2') },
  'Basisset':                                 { era: 'Grundserie', logo: TCG('base1') },
};

/**
 * Englischer Setname -> deutsches Gegenstueck, fuer die Sets mit Sonder-Reverse.
 *
 * Dieselbe physische Karte hat in jeder Sprache dieselben Druckvarianten. Statt
 * die reverseTypes zu verdoppeln (und beim naechsten Set zwei Stellen pflegen zu
 * muessen), zeigt der englische Name auf den bestehenden deutschen Eintrag.
 */
const EN_SET_ALIAS: Record<string, string> = {
  'Ascended Heroes':      'Erhabene Helden',
  'Prismatic Evolutions': 'Prismatische Entwicklungen',
  'Black Bolt':           'Schwarze Blitze',
  'White Flare':          'Weiße Flammen',
};

/**
 * Karten, die nur zum Master Set zaehlen: Im normalen Set werden sie weder
 * angezeigt noch mitgezaehlt (Kachel, Fortschritt, "bis komplett"). Schluessel
 * ist der Setname aus dem Katalog, Werte die Kartennummern wie im Katalog.
 */
const NUR_MASTER: Record<string, string[]> = {
  // Die drei RGB-Mew - Sonderkarten ausserhalb der Setnummerierung.
  '30th Celebration': ['R/RGB', 'G/RGB', 'B/RGB'],
  // Deutsches Set: seit 13.12.2026 nur Grand Master (siehe NUR_GRAND).
};

/**
 * Sonderdrucke mit Buchstaben-Nummer ('143a'): Turnier-/Liga-Versionen und
 * Karten aus Kollektionen. Fuer den User Sondervarianten (01.11.2026) - seit
 * 1.4.8 zaehlen sie nur noch zum Grand Master Set, nicht zu Normal oder Master.
 */
const NUR_GRAND: Record<string, string[]> = {
  'Cosmic Eclipse': ['143a'],
  'Unified Minds': ['191a', '206a', '79a'],
  'Unbroken Bonds': ['182a', '182b', '189a', '195a'],
  'Team Up': ['152a', '152b'],
  'Lost Thunder': ['172a', '187a', '188a', '189a'],
  'Dragon Majesty': ['40a', '60a'],
  'Celestial Storm': ['10a', '123a', '148a', '177a'],
  'Forbidden Light': ['102a', '112a', '113a', '2a'],
  'Ultra Prism': ['119a', '122a', '125a', '135a', '153a'],
  'Crimson Invasion': ['63a', '84a'],
  'Shining Legends': ['10a', '68a', '77a'],
  'Burning Shadows': ['105a', '112a', '115a', '116a', '18a', '39a', '88a', '92a'],
  'Guardians Rising': ['121a', '124a', '125a', '128a', '130a', '157a', '19a', '21a', '51a', '60a', '92a'],
  'Sun & Moon': ['101a'],
  'Fates Collide': ['105a', '111a', '43a', '54a'],
  'Generations': ['28a/83', '73a/83'],
  'BREAKpoint': ['107a', '98a', '98b'],
  'BREAKthrough': ['146a'],
  'Ancient Origins': ['75a'],
  'Roaring Skies': ['77a', '92a'],
  'Phantom Forces': ['24a', '65a'],
  'Furious Fists': ['55a'],
  'Flashfire': ['88a'],
  'Generationen': ['28a/83', '73a/83'],
  // Die drei RGB-Mew im deutschen Set: nur Grand Master (User, Link-Excel 13.12.2026).
  '30 Jahre': ['R/RGB', 'G/RGB', 'B/RGB'],
};

/** Gehoert NICHT zum normalen Set (Master- oder Grand-Master-Sonderkarte). */
export function istNurMaster(setName: string | null | undefined, nummer: string | null | undefined): boolean {
  return !!setName && !!nummer
    && ((NUR_MASTER[setName]?.includes(nummer) ?? false) || (NUR_GRAND[setName]?.includes(nummer) ?? false));
}

/** Gehoert nur zum Grand Master Set (Buchstaben-Sonderdrucke wie 143a). */
export function istNurGrand(setName: string | null | undefined, nummer: string | null | undefined): boolean {
  return !!setName && !!nummer && (NUR_GRAND[setName]?.includes(nummer) ?? false);
}

/** Anzahl der Karten, die nicht zum normalen Set zaehlen. */
export function nurMasterAnzahl(setName: string): number {
  return (NUR_MASTER[setName]?.length ?? 0) + (NUR_GRAND[setName]?.length ?? 0);
}

/**
 * "1. Edition"-Sets: eigene Sets im Katalog, eine Kopie des Originals unter
 * eigenem Namen ('Basisset 1. Edition', 'Base 1st Edition' - angelegt vom
 * Scraper-Skript erste_edition.py). Erkannt werden sie allein am Namenszusatz;
 * Aera, Logo und Platz kommen vom Original.
 *
 * -> Name des Originals, oder null fuer ein gewoehnliches Set.
 */
const ERSTE_EDITION_ZUSAETZE = [' 1. Edition', ' 1st Edition'];

export function ersteEditionVon(setName: string | null | undefined): string | null {
  if (!setName) return null;
  for (const zusatz of ERSTE_EDITION_ZUSAETZE) {
    if (setName.endsWith(zusatz)) return setName.slice(0, -zusatz.length);
  }
  return null;
}

export function getSetMeta(setName: string): SetMeta {
  const original = ersteEditionVon(setName);
  if (original) return getSetMeta(original);
  const treffer = SET_METADATA[setName];
  if (treffer) return treffer;
  // Bewusst NUR die reverseTypes uebernehmen. Aera und Logo kommen bei
  // englischen Sets aus dem Katalog selbst (sets_cache.logo_url bzw. series);
  // wuerde der Alias den deutschen Eintrag komplett durchreichen, saehe ein
  // englisches Set ploetzlich das deutsche Logo und die deutsche Aera.
  const deName = EN_SET_ALIAS[setName];
  if (deName) return { era: 'Weitere Sets', reverseTypes: SET_METADATA[deName]?.reverseTypes };
  return { era: 'Weitere Sets' };
}

/**
 * Die Aeren-Namen auf Englisch.
 *
 * Die Aera wird intern immer deutsch gefuehrt - sie ist der Schluessel, nach
 * dem gruppiert und sortiert wird (ERA_ORDER), und der englische Importer
 * uebernimmt sie vom deutschen Gegenstueck. Uebersetzt wird deshalb erst beim
 * Zeichnen; wuerde man die Werte selbst umbenennen, fiele die Gruppierung
 * auseinander.
 *
 * Was fehlt, bleibt stehen: 'XY', 'Neo' und 'HeartGold & SoulSilver' heissen in
 * beiden Sprachen gleich.
 */
const AERA_ENGLISCH: Record<string, string> = {
  'Mega Entwicklung': 'Mega Evolution',
  'Karmesin & Purpur': 'Scarlet & Violet',
  'Schwert & Schild': 'Sword & Shield',
  'Sonne & Mond': 'Sun & Moon',
  'Schwarz & Weiß': 'Black & White',
  'Platin': 'Platinum',
  'Diamant & Perl': 'Diamond & Pearl',
  'EX-Serie': 'EX Series',
  'E-Karten': 'e-Card Series',
  'Grundserie': 'Base Series',
};

// Japanische Sets bekommen die englischen Aera-Namen: Der Katalog fuehrt
// ohnehin englische Kartennamen, eine deutsche Aera darueber waere ein Bruch.
export function aeraName(era: string, sprache: 'de' | 'en' | 'jp'): string {
  return sprache === 'de' ? era : (AERA_ENGLISCH[era] ?? era);
}
