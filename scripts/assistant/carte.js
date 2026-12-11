// Carte : module commun des cartes Leaflet de la page (« Où aller » : ou_aller.js ; « Parcourir » : gabarit). Recopié dans
// trouver-sa-demarche.html entre ses marqueurs (« carte:début », « carte:fin ») par scripts/assistant/assembler_page.py, comme
// moteur.js et ou_aller.js. Seul endroit de la page qui charge Leaflet, crée une carte (L.map) et pose un fond (L.tileLayer) : test_moteur.js
// (règle CA) le vérifie sur la page assemblée et sur le gabarit.
// - Carte.leaflet() : Leaflet 1.9.4 (cdnjs, empreintes SRI), chargé une fois, à la première carte ouverte ;
// - Carte.creer(el, options) : une carte, avec son fond ; Carte.fond(carte) : Plan IGN (Géoplateforme), OpenStreetMap après
//   trois tuiles en erreur ;
// - Carte.marqueur(carte, o) : un marqueur divIcon SVG, focalisable (Tab), Entrée ou Espace comme un clic, titre et aria-label ;
// - Carte.legende(couches) : forme, libellé et nombre de points de chaque couche ; la couleur ne fait que doubler la forme.
const Carte = (() => {
  const LEAFLET = { js: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js", css: "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css" };
  const SRI = { js: "sha512-puJW3E/qXDqYp9IfhAI54BJEaWIfloJ7JWs7OeD5i6ruC9JZL1gERT1wjtwXFlh7CjE7ZJ+/vcRZRkIYIb6p4g==", css: "sha512-h9FcoyWjHcOcmEVkxOfTLnmZFWIH0iZhZT1H2TbOq55xssQGEJHEaIm+PgoUaZbRvQTNTluNOEfb1ZRy6D3BOw==" };
  const IGN = "https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&FORMAT=image/png&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}";
  const OSM = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  let chargement = null;
  // Une seule fois pour toute la page ; en cas d'échec, la carte suivante réessaie.
  const leaflet = () => chargement || (chargement = window.L ? Promise.resolve(window.L) : new Promise((ok, ko) => {
    const l = document.createElement("link"); l.rel = "stylesheet"; l.href = LEAFLET.css; l.integrity = SRI.css; l.crossOrigin = "anonymous"; document.head.appendChild(l);
    const s = document.createElement("script"); s.src = LEAFLET.js; s.integrity = SRI.js; s.crossOrigin = "anonymous";
    s.onload = () => ok(window.L); s.onerror = () => { chargement = null; ko(new Error("Leaflet")); }; document.head.appendChild(s);
  }));
  function fond(carte) {
    const L = window.L, ign = L.tileLayer(IGN, { maxZoom: 19, attribution: "Plan IGN (Géoplateforme)" }); let erreurs = 0;
    ign.on("tileerror", () => { if (++erreurs === 3 && carte.hasLayer(ign)) { carte.removeLayer(ign); L.tileLayer(OSM, { maxZoom: 19, attribution: "© OpenStreetMap" }).addTo(carte); } });
    ign.addTo(carte);
    return carte;
  }
  const creer = (el, options) => fond(window.L.map(el, Object.assign({ scrollWheelZoom: false }, options)));
  // Formes (viewBox 20 × 20) et couleur de renfort de chacune : contraste d'au moins 3:1 sur le blanc et les teintes claires du
  // Plan IGN ; liseré blanc pour les fonds sombres.
  const TRACES = {
    cercle: ["circle", 'cx="10" cy="10" r="7.5"'],
    losange: ["path", 'd="M10 1.5 18.5 10 10 18.5 1.5 10Z"'],
    triangle: ["path", 'd="M10 2 18.5 17.5H1.5Z"'],
    carre: ["rect", 'x="1.5" y="1.5" width="17" height="17" rx="2"'],
    hexagone: ["path", 'd="M10 1.2 17.6 5.6V14.4L10 18.8 2.4 14.4V5.6Z"'],
    etoile: ["path", 'd="M10 .6 13.2 6.8 19.4 10 13.2 13.2 10 19.4 6.8 13.2.6 10 6.8 6.8Z"'],
    repere: ["path", 'd="M7.6 1.8h4.8v5.8h5.8v4.8h-5.8v5.8H7.6v-5.8H1.8V7.6h5.8Z"'],
    // pentagone en forme de maison (pointe en haut) : points d'accueil numériques des préfectures (régime « étrangers »)
    maison: ["path", 'd="M10 1.4 18.6 8.6V18.6H1.4V8.6Z"'] };
  const COULEURS = { cercle: "#0B5D52", losange: "#1F4D7A", triangle: "#6B3FA0", carre: "#A14A06", hexagone: "#1F4D7A", etoile: "#6B3FA0", repere: "#555A60", maison: "#8A1C3B" };
  // o.pointilles : lieu itinérant (même forme que sa couche, contour en pointillés, intérieur blanc) ; o.nombre : chiffre dans la forme.
  function svg(forme, o = {}) {
    const [el, geo] = TRACES[forme], c = o.couleur || COULEURS[forme];
    const trace = o.pointilles
      ? `<${el} ${geo} fill="#fff" stroke="#fff" stroke-width="4"/><${el} ${geo} fill="#fff" stroke="${c}" stroke-width="2.2" stroke-dasharray="3 2"/>`
      : `<${el} ${geo} fill="${c}" stroke="#fff" stroke-width="2"/>`;
    const n = o.nombre ? `<text x="10" y="14" text-anchor="middle" font-size="11" font-weight="700" fill="${o.pointilles ? c : "#fff"}" stroke="none">${o.nombre > 9 ? "9+" : o.nombre}</text>` : "";
    return `<svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true" focusable="false">${trace}${n}</svg>`;
  }
  // o : lat, lon, forme, titre (titre et aria-label), et au choix couleur, pointilles, nombre, bulle (info-bulle), activer
  // (clic, Entrée, Espace ; sans lui, Entrée et Espace ouvrent l'info-bulle, que Leaflet ouvre déjà au focus), k (data-k).
  function marqueur(carte, o) {
    const L = window.L;
    const m = L.marker([o.lat, o.lon], { icon: L.divIcon({ className: "mq", html: svg(o.forme, o), iconSize: [20, 20], iconAnchor: [10, 10] }), keyboard: true, title: o.titre, riseOnHover: true });
    if (o.bulle) m.bindTooltip(o.bulle);
    const activer = o.activer || (() => m.openTooltip());
    // Leaflet ne crée l'élément du marqueur qu'une fois la vue de la carte posée : il est armé à son ajout.
    const armer = () => {
      const el = m.getElement(); if (!el || el.dataset.forme) return;
      el.dataset.forme = o.forme + (o.pointilles ? "-pointilles" : ""); el.setAttribute("role", "button"); el.setAttribute("aria-label", o.titre);
      if (o.k !== undefined) el.dataset.k = o.k;
      // Entrée ou Espace : comme un clic (Leaflet ne réagit qu'à « keypress » Entrée).
      el.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); ev.stopPropagation(); activer(); } });
    };
    m.on("add", armer); m.addTo(carte); armer();
    if (o.activer) m.on("click", o.activer);
    return m;
  }
  // couches : [{ forme, libelle, n, couleur?, pointilles?, nombre? }] ; une ligne par couche qui a au moins un point.
  const legende = (couches) => `<ul class="legende" aria-label="Légende de la carte">${couches.filter((c) => c.n > 0).map((c) =>
    `<li data-forme="${c.forme}${c.pointilles ? "-pointilles" : ""}" data-n="${c.n}"><span class="forme">${svg(c.forme, c)}</span>${c.libelle}&nbsp;: ${c.n}</li>`).join("")}</ul>`;
  return { leaflet, creer, fond, svg, marqueur, legende, COULEURS, FORMES: Object.keys(TRACES) };
})();
