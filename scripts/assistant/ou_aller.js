// « Où aller » : code postal → commune (API Géo), service local compétent (Annuaire de l'administration, DILA),
// France services la plus proche (liste ANCT), réunis dans la carte « Où aller » de la réponse. assembler_page.py le
// recopie dans la page FORM et dans la version avec assistant, après le script du gabarit, dont il emploie $, esc, IX,
// DATA, ajouterLien, rechercheSimple et afficherResultats.
// Lieux de justice : justice.json (Annuaire, adresses et compétences du ministère de la Justice) ; site officiel d'une
// collectivité : sites_collectivites/<département>.json (présence numérique des territoires, ANCT) ; parcours de prise de
// rendez-vous du département : rdv_solidarites.json. Carte des lieux listés, à la demande : carte.js (Leaflet, Plan IGN).
// Ce qui part du navigateur : le code postal (API Géo) ; le code de la commune et le type de guichet déduit de la question
// (Annuaire) ; la zone affichée quand une carte est ouverte (IGN, OpenStreetMap en secours). Jamais le texte de la question
// (test_requetes.py). Dans la version avec assistant sur claude.ai (window.FORM_SANS_API), aucune API extérieure n'est appelée : la commune vient de la question
// (communes.json), le code postal est masqué, et « Où aller » renvoie vers la recherche de l'Annuaire pour la commune.
(function () {
  const GEO = "https://geo.api.gouv.fr/communes";
  const AN = "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/";
  const JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
  const SEMAINE = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"];
  const PLM = new Set(["75056", "69123", "13055"]); // Paris, Lyon, Marseille : l'arrondissement est retenu
  let COMMUNE = null, TABLE = null, FS = null, LISTE = [];
  // Code postal saisi (champ « code postal », ou lien profond &cp=) : en mémoire seulement, jamais envoyé ; il classe les France
  // services (celles de ce code d'abord). Vide quand la commune vient d'ailleurs (question, pastille, liste).
  let CP = "";
  // Origine de la liste affichée, donnée par le gabarit : « simple » (recherche simple, classement brut du moteur) ou
  // « citee » (réponse préparée ou conversation : démarches déjà retenues par l'assistant).
  const origine = () => window.ORIGINE_RESULTATS || "simple";
  // Une précision de lieu relance la recherche simple ; une réponse citée garde sa liste et se redécore.
  // La page donne la réponse à rejouer (recherche simple, ligne de l'accueil) dans window.relancerReponse.
  const relancer = () => { if (typeof window.relancerReponse === "function") window.relancerReponse(); else decorer(); };
  const reponseAffichee = () => !$("vue-reponse").hidden;
  const cache = new Map();
  const SANS_API = !!window.FORM_SANS_API;
  // Centre de chaque commune (communes.json) : la France services la plus proche se calcule sans appel à une API.
  const CENTRES = new Map(), NOMS = new Map();   // NOMS : nom normalisé → communes (lieux d'aide d'un encart d'urgence)

  const norm = (s) => (s || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[’`]/g, "'").replace(/\s+/g, " ");
  const motEntier = (txt, idx) => new RegExp("(^|[^a-z0-9])" + norm(idx).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "($|[^a-z0-9])").test(txt);
  const hm = (s) => (s || "").slice(0, 5);
  const memo = (k, f) => { if (!cache.has(k)) cache.set(k, f().catch((e) => { cache.delete(k); throw e; })); return cache.get(k); };
  // Encart d'urgence affiché (violences, urgence.js) : aucune requête automatique vers l'API Géo ni l'Annuaire (décision du
  // 26 décembre 2026). Le verrou est ici, avant tout envoi ; seul lieuxAide, après le clic, passe « demande ».
  const sousEncart = () => reponseAffichee() && !!$("urgence") && !$("urgence").hidden;
  const json = (u, demande) => !demande && (u.startsWith(GEO) || u.startsWith(AN)) && sousEncart() ? Promise.reject(new Error("encart d'urgence : rien n'est envoyé sans clic")) : fetch(u, demande ? { signal: AbortSignal.timeout(10000) } : undefined).then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); });
  const lit = (v) => { if (typeof v !== "string") return v || []; try { return JSON.parse(v); } catch (e) { return v; } };
  const carte = (lat, lon) => `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=17/${lat}/${lon}`;

  fetch(DATA + "types_guichets.json").then((r) => r.json()).then((t) => { TABLE = t; decorer(); }).catch(() => {});
  // Communes, pour que le moteur reconnaisse un lieu dans la question (Moteur.lieux) et que la page le propose.
  const COMMUNES_PRETES = fetch(DATA + "communes.json").then((r) => r.json()).then((d) => {
    Moteur.chargerCommunes(d);
    const C = Object.fromEntries(d.champs.map((k, i) => [k, i]));
    for (const c of d.communes) { const n = c[C.nom_normalise]; if (!NOMS.has(n)) NOMS.set(n, []); NOMS.get(n).push({ nom: c[C.nom], code: c[C.code], dep: c[C.departement], pop: c[C.population], lat: c[C.lat], lon: c[C.lon] }); }
    if (C.lat !== undefined) for (const c of d.communes) if (c[C.lat] !== null) CENTRES.set(c[C.code], [c[C.lat], c[C.lon]]);
    decorer();
  }).catch(() => {});

  // ---------- 1. Code postal → commune
  const cp = $("cp"), choix = $("commune"), etat = $("cp-etat");
  if (SANS_API) { cp.closest("label").hidden = true; choix.hidden = true; document.querySelectorAll(".perso-cp").forEach((e) => (e.hidden = true)); }
  // Le bloc « Préciser le public ou le lieu » s'ouvre tout seul quand un lieu est proposé ou qu'un filtre est actif.
  function ouvrirFiltres() { const f = $("filtres"); if (f) f.open = true; }
  ["pub", "dep"].forEach((id) => $(id).addEventListener("change", () => { if ($(id).value) ouvrirFiltres(); }));
  // Un département ou un code postal choisi remplace une région choisie.
  $("dep").addEventListener("change", () => { if ($("dep").value) Moteur.region = null; });
  // Lieu retenu pour « Où aller » : la commune posée ; « Comment j'ai cherché » le cite.
  function poser(c, sansFiltre, cpSaisi = "") {
    COMMUNE = c; CP = c ? cpSaisi : ""; window.LIEU_CONNU = c ? `${c.nom} (${c.dep})` : ""; majLiensCarte(); if (c && !sansFiltre) { Moteur.region = null; ouvrirFiltres(); }
    if (c && sansFiltre) { decorer(); return; }
    if (c) { $("dep").value = c.dep; etat.textContent = `${c.nom} (${c.dep})`; } else etat.textContent = "";
    decorer();
  }
  /** Communes d'un code postal (API Géo) ; Paris, Lyon et Marseille : l'arrondissement. */
  async function communesDuCp(v, demande) {
    let l = await json(`${GEO}?codePostal=${v}&type=arrondissement-municipal,commune-actuelle&fields=nom,code,codeDepartement,codeEpci,centre&format=json`, demande);
    if (l.some((c) => !PLM.has(c.code) && /arrondissement/i.test(c.nom))) l = l.filter((c) => !PLM.has(c.code));
    return l.map((c) => ({ nom: c.nom, code: c.code, dep: c.codeDepartement, epci: c.codeEpci || "", lon: c.centre.coordinates[0], lat: c.centre.coordinates[1] }));
  }
  cp.addEventListener("input", async () => {
    const v = cp.value.replace(/\D/g, "").slice(0, 5);
    if (v !== cp.value) cp.value = v;
    choix.hidden = true; if ($("commune-res")) $("commune-res").hidden = true; etatPastille("");
    if (v.length < 5) { if (COMMUNE) poser(null); return; }
    etat.textContent = "Recherche de la commune…";
    let l;
    try { l = await communesDuCp(v); }
    catch (e) { etat.textContent = "Commune introuvable pour l'instant (API Géo indisponible)."; etatPastille(etat.textContent); return; }
    if (cp.value !== v) return;
    if (!l.length) { etat.textContent = "Aucune commune pour ce code postal."; poser(null); etatPastille(etat.textContent); return; }
    if (l.length === 1) { poser(l[0], false, v); return; }
    choix.innerHTML = `<option value="">— choisissez votre commune —</option>` + l.map((c, i) => `<option value="${i}">${esc(c.nom)}</option>`).join("");
    choix.onchange = () => poser(choix.value === "" ? null : l[+choix.value], false, v);
    choix.hidden = false; etat.textContent = ""; COMMUNE = null; CP = "";
    if (new Set(l.map((c) => c.dep)).size === 1) $("dep").value = l[0].dep;
    choixPastille(l, v);
  });
  // Après une réponse, le code postal se tape dans la pastille (#cp-res) : la vue d'accueil, où sont #commune et #cp-etat,
  // est masquée. Plusieurs communes : la liste de choix s'affiche dans la pastille, et le choix relance la recherche.
  function choixPastille(l, v) {
    const c2 = $("cp-res"); if (!c2 || !reponseAffichee()) return;
    let s = $("commune-res");
    if (!s) { s = document.createElement("select"); s.id = "commune-res"; s.className = "cp-res"; s.setAttribute("aria-label", "Votre commune"); c2.insertAdjacentElement("afterend", s); }
    s.innerHTML = `<option value="">— choisissez votre commune —</option>` + l.map((c, i) => `<option value="${i}">${esc(c.nom)}</option>`).join("");
    s.hidden = false;
    s.onchange = () => { if (s.value === "") return; poser(l[+s.value], false, v); relancer(); };
    etatPastille(`${l.length} communes pour ce code postal : choisissez la vôtre.`);
  }
  function etatPastille(t) {
    const c2 = $("cp-res"); if (!c2 || !reponseAffichee()) return;
    let e = $("cp-res-etat");
    if (!e) { e = document.createElement("span"); e.id = "cp-res-etat"; e.className = "meta"; e.setAttribute("role", "status"); c2.parentNode.appendChild(e); }
    e.textContent = t ? " " + t : "";
  }
  $("dep").addEventListener("change", () => { if (COMMUNE && $("dep").value !== COMMUNE.dep) { cp.value = ""; choix.hidden = true; poser(null); } });

  // ---------- 2. Où aller : table de correspondance, puis Annuaire
  function regle(r) {
    if (!TABLE) return null;
    if (Moteur.titreIdentite && Moteur.titreIdentite(r)) return { identite: true };   // titres_identite.json
    const txt = norm(r.k === "dn" ? r.o : r.t + " " + (r.th || ""));
    return TABLE.regles.find((g) => g.indices.some((i) => motEntier(txt, i))) || null;
  }
  function services(insee, types) {
    return memo(insee + "|" + types.join(","), async () => {
      const ou = `code_insee_commune="${insee}" AND code_type_service_local IN (${types.map((t) => `"${t}"`).join(",")})`;
      const comp = await json(`${AN}api-lannuaire-administration-locale-competence-geographique/records?where=${encodeURIComponent(ou)}&select=code_type_service_local,id_service_local&limit=20`);
      const ids = [];
      for (const t of types) { const x = comp.results.find((c) => c.code_type_service_local === t); const l = x ? lit(x.id_service_local) : []; if (l[0]) ids.push(l[0]); }
      if (!ids.length) return [];
      const ou2 = ids.map((i) => `id="${i}"`).join(" OR ");
      const sv = await json(`${AN}api-lannuaire-administration/records?where=${encodeURIComponent(ou2)}&select=id,nom,siren,adresse,plage_ouverture,telephone,adresse_courriel,url_service_public,site_internet&limit=20`);
      return ids.map((i) => sv.results.find((s) => s.id === i)).filter(Boolean);
    });
  }
  function horairesAnnuaire(plages) {
    const sem = Object.fromEntries(SEMAINE.map((j) => [j, []]));
    for (const p of lit(plages)) {
      const a = SEMAINE.indexOf(norm(p.nom_jour_debut)), b = SEMAINE.indexOf(norm(p.nom_jour_fin || p.nom_jour_debut));
      if (a < 0) continue;
      const h = [[p.valeur_heure_debut_1, p.valeur_heure_fin_1], [p.valeur_heure_debut_2, p.valeur_heure_fin_2]].filter(([d, f]) => d && f).map(([d, f]) => `${hm(d)}–${hm(f)}`).join(", ");
      for (let i = a; i <= (b < a ? a : b); i++) if (h) sem[SEMAINE[i]].push(h);
    }
    return Object.fromEntries(SEMAINE.map((j) => [j, sem[j].join(", ")]));
  }
  function blocHoraires(sem) {
    if (!Object.values(sem).some(Boolean)) return `<div class="ou-h">Horaires non publiés : voir la fiche officielle.</div>`;
    const j = JOURS[new Date().getDay()];
    return `<div class="ou-h"><b>Aujourd'hui (${j})&nbsp;:</b> ${esc(sem[j] || "fermé")}</div><details><summary>Horaires de la semaine</summary><ul>${SEMAINE.map((d) => `<li>${d}&nbsp;: ${esc(sem[d] || "fermé")}</li>`).join("")}</ul></details>`;
  }
  const lienTel = (t) => { const m = t.match(/^([+\d][\d .]*\d)(.*)$/); return m ? `<a href="tel:${esc(m[1].replace(/[^\d+]/g, ""))}">${esc(m[1])}</a>${esc(m[2])}` : esc(t); };
  const lienMail = (m) => `<a href="mailto:${esc(m)}">${esc(m)}</a>`;
  // Les contacts affichés viennent de deux sources officielles seulement, toujours nommées sous le contact.
  function contacts(tels, mails, source, fiche) {
    const l = [];
    if (tels.length) l.push("Tél.&nbsp;: " + tels.map(lienTel).join(", "));
    if (mails.length) l.push("Courriel&nbsp;: " + mails.map(lienMail).join(", "));
    const signaler = fiche ? ` · <a class="signaler" href="${esc(fiche)}" target="_blank" rel="noopener">Signaler une erreur</a>` : "";
    return (l.length ? `<div class="ou-c">${l.join(" · ")}</div>` : "") + `<div class="ou-src">Source&nbsp;: ${source}${signaler}</div>`;
  }
  function htmlService(s) {
    const a = lit(s.adresse)[0] || {};
    const adr = [a.numero_voie, a.complement1, a.complement2, [a.code_postal, a.nom_commune].filter(Boolean).join(" ")].filter(Boolean).join(", ");
    const tels = lit(s.telephone).filter((t) => t.valeur).map((t) => t.valeur + (t.description ? ` (${t.description})` : ""));
    const mails = (s.adresse_courriel || "").split(/[;,\s]+/).filter((m) => m.includes("@"));
    const liens = [a.latitude && a.longitude ? `<a href="${carte(a.latitude, a.longitude)}" target="_blank" rel="noopener">Voir sur la carte ↗</a>` : "",
      s.url_service_public ? `<a href="${esc(s.url_service_public)}" target="_blank" rel="noopener">Fiche officielle du service ↗</a>` : ""].filter(Boolean).join("");
    if (s.url_service_public) ajouterLien(s.nom, s.url_service_public, "Annuaire de l'administration (DILA)");
    return `<div class="ou-s"><strong>${esc(s.nom)}</strong>${adr ? `<div>${esc(adr)}</div>` : ""}${blocHoraires(horairesAnnuaire(s.plage_ouverture))}${contacts(tels, mails, "Annuaire de l'administration (DILA)", s.url_service_public)}<div class="links">${liens}</div></div>`;
  }
  // Portée d'une démarche en ligne (champ « po » de l'index) ; un index plus ancien, sans ce champ, confond nationale et inconnue.
  const portee = (r) => r.po || (Moteur.depEffectif(r) ? "dep" : "nat");
  // Une démarche en ligne n'a de guichet local que si elle relève du département de l'usager : une démarche nationale
  // ou d'un autre département n'est pas reçue par le service de sa commune.
  const duDepartement = (r, c) => r.k === "dn" && !!Moteur.depEffectif(r) && Moteur.depEffectif(r) === c.dep;
  // Sans API : lien vers la recherche officielle de l'Annuaire pour la commune (résultats classés par distance).
  const lienAnnuaireUrl = (c, quoi) => `https://lannuaire.service-public.gouv.fr/recherche?whoWhat=${encodeURIComponent(quoi || "")}&where=${encodeURIComponent(c.nom + " (" + c.dep + ")")}`;
  function lienAnnuaire(c, quoi) {
    const u = `https://lannuaire.service-public.gouv.fr/recherche?whoWhat=${encodeURIComponent(quoi || "")}&where=${encodeURIComponent(c.nom + " (" + c.dep + ")")}`;
    ajouterLien(`Annuaire de l'administration : ${quoi ? quoi + ", " : ""}${c.nom}`, u, "Annuaire de l'administration (DILA)");
    return `<p><a href="${esc(u)}" target="_blank" rel="noopener">Trouver le guichet compétent sur l'Annuaire de l'administration</a>${quoi ? ` <span class="meta">(${esc(quoi)}, ${esc(c.nom)})</span>` : ""}</p>`;
  }

  // ---------- 2 bis. Service local : la première des cartes en tête de réponse (votre démarche, aussi pour vous,
  // comprendre ; window.CARTES_TETE, donné par le gabarit) qui a un guichet dans la table. Une démarche en ligne n'en a que si elle relève du département de l'usager.
  // ---------- « Contacts utiles », à la fin de la réponse : les services à contacter, une ligne par service (nom, lien vers son
  // site ou sa page de contact, adresse, téléphone, courriel, horaires publiés). Aucun contact écrit à la main ; ordre des
  // sources dans contactsUtiles.
  const ANNUAIRE = "https://lannuaire.service-public.gouv.fr/";
  const dateFrCourte = (d) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(d || ""); return m ? `${m[3]}/${m[2]}/${m[1]}` : (d || ""); };
  function ligneContact(s) {
    const c = Moteur.contactAnnuaire(s);
    if (c && c.fiche) ajouterLien(c.nom, c.fiche, "Annuaire de l'administration (DILA)");
    return Moteur.ligneContactHtml(c);
  }
  // Préfectures extraites de l'Annuaire (prefectures.json, publié à côté de la page) : la version avec assistant, qui ne peut
  // appeler aucune API, y lit la préfecture du département.
  const chargerPrefectures = () => memo("prefectures", () => json(DATA + "prefectures.json"));
  // Lieux de justice (justice.json) : lieux avec coordonnées, et compétences par commune (tribunal judiciaire, de proximité,
  // conseil de prud'hommes, cour d'appel), lues une fois.
  const chargerJustice = () => memo("justice", () => json(DATA + "justice.json").then((d) => {
    const C = Object.fromEntries(d.champs.map((k, i) => [k, i]));
    const lieux = d.lieux.map((l) => ({ type: l[C.type], nom: l[C.nom], adresse: l[C.adresse], insee: l[C.insee], lat: l[C.lat], lon: l[C.lon], tel: l[C.tel], site: l[C.fiche], fiche: l[C.fiche] }));
    const champs = d.competences_champs.slice(0, -1), comp = new Map();
    for (const g of d.competences) { const v = Object.fromEntries(champs.map((k, i) => [k, g[i]])); for (const code of g[g.length - 1].split(" ")) comp.set(code, v); }
    return { d, lieux, comp };
  }));
  const chargerSites = (dep) => memo("sites|" + dep, () => json(DATA + "sites_collectivites/" + encodeURIComponent(dep) + ".json"));
  const chargerRdv = () => memo("rdv", () => json(DATA + "rdv_solidarites.json"));
  const depDe = (insee) => (insee || "").startsWith("97") ? insee.slice(0, 3) : (insee || "").slice(0, 2);
  // Lieux de justice de la règle : compétents pour la commune (ministère de la Justice) ; le CDAD, celui du département.
  async function lieuxJustice(g, c, dep) {
    const J = await chargerJustice(), l = [];
    for (const k of g.justice) {
      if (k === "cdad") { const x = J.lieux.find((x) => x.type === "cdad" && depDe(x.insee) === dep); if (x) l.push(x); continue; }
      const v = c && J.comp.get(c.code); if (v && v[k] !== null && v[k] !== undefined && J.lieux[v[k]]) l.push(J.lieux[v[k]]);
    }
    return l;
  }
  // Maisons de justice et points-justice situés dans la commune (Annuaire, en direct) : sans adresse publiée, pas d'épingle.
  const accesDroit = (c) => memo("ad|" + c.code, async () => {
    const ou = `code_insee_commune="${c.code}" AND (search(pivot,"mjd") OR search(pivot,"point_justice"))`;
    // Les points-justice des établissements pénitentiaires reçoivent les personnes détenues, pas le public.
    return (await json(`${AN}api-lannuaire-administration/records?where=${encodeURIComponent(ou)}&select=id,nom,adresse,telephone,url_service_public,site_internet&limit=20`)).results
      .filter((s) => !/p[ée]nitentiaire|d[ée]tention|maison d'arr[êe]t/i.test(s.nom || "")).slice(0, 6);
  });
  // Site officiel déclaré de la collectivité dont relève la démarche (présence numérique des territoires) ; à défaut, la
  // fiche de l'Annuaire.
  async function siteCollectivite(g, c, dep, s) {
    let S = null; try { S = await chargerSites(dep); } catch (e) { return ""; }
    if (g.collectivite === "commune") return (c && S.communes[c.code]) || "";
    if (g.collectivite === "epci") return S.epci[(s && s.siren) || (c && c.epci) || ""] || "";
    if (g.collectivite === "departement") return S.departement || "";
    return "";
  }
  // Parcours public de prise de rendez-vous du département (RDV Solidarités), si l'un de ses intitulés répond à la règle.
  async function ligneRdv(g, dep) {
    if (!g || !g.rdv || !dep) return "";
    let D = null; try { D = await chargerRdv(); } catch (e) { return ""; }
    const l = (D.departements || {})[dep]; if (!l) return "";
    if (!l.some((x) => g.rdv.some((m) => motEntier(norm(x), m)))) return "";
    const u = D.url.replace("{departement}", encodeURIComponent(dep));
    ajouterLien("Rendez-vous en ligne avec le département (RDV Solidarités)", u, "RDV Solidarités");
    return `<li><a href="${esc(u)}" target="_blank" rel="noopener">Rendez-vous en ligne avec le département</a><span class="adr">RDV Solidarités</span></li>`;
  }
  // Ligne d'un lieu, et son point sur la carte s'il a des coordonnées.
  function ligneLieu(x) {
    if (x.lat !== null && x.lat !== undefined) LIEUX.contacts.push({ nom: x.nom, lat: +x.lat, lon: +x.lon, justice: true });
    if (x.fiche) ajouterLien(x.nom, x.fiche, x.type ? "Annuaire de l'administration (DILA), ministère de la Justice" : "Annuaire de l'administration (DILA)");
    return Moteur.ligneContactHtml(x);
  }
  function coordonnees(s) { const a = (lit(s.adresse) || []).find((x) => x && x.latitude) || {}; return a.latitude ? { lat: +a.latitude, lon: +a.longitude } : {}; }
  // Contact publié pour la démarche elle-même : Démarche Numérique (contacts_dn/<nn>.json, page publique de la démarche) ;
  // fiche service-public (contacts_sp.json, « Où s'adresser » : lieux nationaux, centres de contact, lien vers l'outil
  // officiel de recherche ; un lieu à guichet local donne son type de l'Annuaire, « pivot »).
  const chargerContactsDn = (k) => memo("cdn|" + k, () => json(DATA + "contacts_dn/" + k + ".json"));
  const chargerContactsSp = () => memo("csp", () => json(DATA + "contacts_sp.json"));
  async function contactsPublies(r) {
    const vide = { lignes: [], pivots: [], src: "" };
    try {
      if (r.k === "dn" && /^DN-\d+$/.test(r.id)) {
        const D = await chargerContactsDn(String(+r.id.slice(3) % 20).padStart(2, "0")), v = D.demarches[r.id];
        if (!v) return vide;
        const x = Object.fromEntries(D.champs.map((k, i) => [k, v[i]]));
        if (x.contact) ajouterLien(x.nom || "Contact du service", x.contact, "Démarche Numérique");
        return { lignes: [Moteur.ligneContactHtml({ nom: x.nom || r.ov || r.o || "Service gestionnaire", site: x.contact, adresse: x.adresse, tel: x.tel, courriel: x.courriel, horaires: x.horaires })],
          pivots: [], src: `Démarche Numérique, page de la démarche (${dateFrCourte(D.date_extraction)})`, dn: true,
          pt: x.lat !== undefined && x.lat !== "" ? { nom: x.nom || r.ov || r.o || "Service gestionnaire", lat: +x.lat, lon: +x.lon } : null,
          // Une ligne (décision du 29 novembre) : service, téléphone, courriel ; l'adresse et les horaires vont au niveau 3.
          compact: [x.contact ? `<a href="${esc(x.contact)}" target="_blank" rel="noopener">${esc(x.nom || r.ov || r.o || "Service gestionnaire")}</a>` : esc(x.nom || r.ov || r.o || "Service gestionnaire"),
            x.tel ? `<a href="tel:${esc(x.tel.replace(/[^\d+]/g, ""))}">${esc(x.tel)}</a>` : "", x.courriel ? `<a href="mailto:${esc(x.courriel)}">${esc(x.courriel)}</a>` : ""].filter(Boolean).join(" · ") };
      }
      if (r.k !== "sp") return vide;
      const S = await chargerContactsSp(), l = Moteur.contactsRetenus(r.id, $("q").value, (S.fiches[r.id] || []).map((i) => S.lieux[i]));
      // Un guichet local (type de l'Annuaire, lien vers l'Annuaire, ou même intitulé qu'un lieu à type) relève de (b), pas de (a).
      const guichets = new Set(l.filter((e) => e.pivot).map((e) => norm(e.t)));
      const lignes = l.filter((e) => !e.pivot && !guichets.has(norm(e.t)) && !/^https?:\/\/lannuaire\.service-public\.gouv\.fr\//.test(e.url || "")).map((e) => {
        if (e.url) ajouterLien(e.t, e.url, "service-public.gouv.fr");
        const ch = (e.ch || []).map((c) => `<span class="adr">${c[0] ? esc(c[0]) + "&nbsp;: " : ""}${esc(c[1])}${c[2] ? ` <a href="${esc(c[2])}" target="_blank" rel="noopener">${esc(c[2].replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""))}</a>` : ""}</span>`).join("");
        return `<li>${e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.t)}</a>` : esc(e.t)}${ch}</li>`;
      });
      const compact = l.filter((e) => !e.pivot && !guichets.has(norm(e.t)) && !/^https?:\/\/lannuaire\.service-public\.gouv\.fr\//.test(e.url || ""))
        .map((e) => (e.url ? `<a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.t)}</a>` : esc(e.t))).join(" · ");
      return { lignes, compact, pivots: [...new Set(l.flatMap((e) => e.pivot || []))], guichet: (l.find((e) => e.pivot) || {}).t || "", src: lignes.length ? `service-public.gouv.fr (DILA), «&nbsp;Où s'adresser&nbsp;» (${dateFrCourte(S.date_export)})` : "" };
    } catch (e) { return vide; }
  }
  let CONTACTS_N = 0;
  // « Contacts utiles », dans l'ordre : (a) le contact publié pour la démarche (Démarche Numérique ou fiche service-public) ;
  // (b) le guichet de l'Annuaire pour la commune (table des guichets, à défaut le type de guichet de la fiche) ou la
  // préfecture du département ; (c) le lien vers l'Annuaire, seulement si ni (a) ni (b) ne donne rien. Une démarche de
  // Démarche Numérique locale qui publie son contact n'a pas de (b) : son service est celui qui la gère.
  // « mairie de Limoges » (window.MAIRIE_DEMANDEE, donné par la page) : la mairie de cette commune, avec ou sans démarche en
  // ligne ; la commune choisie dans la pastille l'emporte entre homonymes. Annuaire injoignable : son lien de recherche.
  // Jamais pour une carte d'identité ou un passeport (mairie équipée au choix) : la question ne nomme alors pas que la mairie.
  const TYPE_MAIRIE = ["mairie"];
  async function contactMairie(el, M, n) {
    const c = COMMUNE && (M.candidats || []).some((x) => x.code === COMMUNE.code) ? COMMUNE : M;
    let l = [], site = ""; if (!SANS_API) { try { l = await services(c.code, TYPE_MAIRIE); } catch (e) { l = []; } }
    if (l.length) { try { site = await siteCollectivite({ collectivite: "commune" }, c, c.dep, l[0]); } catch (e) { site = ""; } }
    if (n !== CONTACTS_N) return;
    LIEUX.contacts = l.map((s) => ({ nom: s.nom, ...coordonnees(s) })).filter((x) => x.lat);
    const lignes = l.map((s) => { const x = Moteur.contactAnnuaire(s); x.site = site || x.site; if (x.fiche) ajouterLien(x.nom, x.fiche, "Annuaire de l'administration (DILA)"); return Moteur.ligneContactHtml(x); });
    el.innerHTML = `<h2 id="h-contacts">Contact de la mairie</h2><ul>${lignes.join("") || `<li><a href="${esc(lienAnnuaireUrl(c, "Mairie"))}" target="_blank" rel="noopener">Mairie, ${esc(c.nom)} (${esc(c.dep)})</a><span class="adr">adresse sur l'Annuaire de l'administration</span></li>`}</ul>`
      + (lignes.length ? `<p class="ou-src">Source${site ? "s" : ""}&nbsp;: Annuaire de l'administration (DILA)${site ? " · présence numérique des territoires (ANCT)" : ""}</p>` : "") + `<div class="contacts-carte" id="contacts-carte"></div>`;
    el.hidden = false; majCarte();
  }
  async function contactsUtiles() {
    const el = $("contacts"); if (!el) return; const n = ++CONTACTS_N; el.hidden = true; el.innerHTML = ""; LIEUX.contacts = []; TETE = null; majCarte();
    if (sousEncart()) return;   // encart d'urgence : le bouton de l'encart remplace « Contacts utiles »
    if (window.MAIRIE_DEMANDEE) return contactMairie(el, window.MAIRIE_DEMANDEE, n);
    // Toute réponse qui cite une démarche, sauf les titres d'identité (mairie équipée au choix, carte de l'ANTS) et « Vos démarches » sans guichet.
    const tete = ((window.CARTES_TETE && window.CARTES_TETE.length ? window.CARTES_TETE : null) || LISTE.slice(0, 3)).find(Boolean);
    if (!tete || window.BESOINS_SANS_LIEU || (regle(tete) && regle(tete).identite)) return;
    TETE = tete;
    const titre = `<h2 id="h-contacts">Contacts utiles</h2>`, ANNUAIRE_DILA = "Annuaire de l'administration (DILA)";
    // Commune nommée dans la question et sans homonyme : mêmes guichets que si elle était saisie. Aucun guichet connu pour la
    // démarche : le lien vers l'Annuaire, jamais la préfecture par défaut. Homonyme ou département seul : la préfecture.
    // window.GUICHET_COMMUNE (donné par la page : brocante dans la rue, accord de la mairie ; décès) : la commune nommée dans la question
    // suffit à donner sa mairie ; sans commune, le lien vers l'Annuaire, jamais la préfecture.
    const mairie = !!window.GUICHET_COMMUNE, L = lieuNomme($("q").value), nommee = !!COMMUNE && !!L && L.codes.length === 1 && L.codes[0] === COMMUNE.code;
    const c = COMMUNE && (!COMMUNE.devine || mairie || nommee) ? COMMUNE : null;
    const dep = $("dep").value || (Moteur.departementConnu ? Moteur.departementConnu($("q").value, "") : "") || (c ? c.dep : "");
    const g = regle(tete), A = await contactsPublies(tete); if (n !== CONTACTS_N) return;
    let types = null, lieu = null;
    if (c) { types = g && g.types ? g.types : A.pivots.length ? A.pivots : null; lieu = c; }
    else if (dep && !mairie && Moteur.communePrincipale) { types = ["prefecture"]; if (g && g.collectivite === "departement") types = g.types; lieu = L && L.codes.length === 1 && L.deps[0] === dep ? { nom: L.nom, code: L.codes[0], dep } : Moteur.communePrincipale(dep); }   // commune nommée et sans homonyme, sinon ville principale
    const rdv = await ligneRdv(g, dep); if (n !== CONTACTS_N) return;
    const sources = A.src ? [A.src] : [];
    // (a) est affiché dans le bloc de la démarche (remplirContactsDemarches) : ici, (b) et, en dernier recours, (c). Si (a)
    // existe et que (b) ne donne rien, « Contacts utiles » ne s'affiche pas.
    const afficher = (b, srcB, repli) => {
      if (!b.length && A.lignes.length && !rdv) { el.hidden = true; el.innerHTML = ""; majCarte(); return; }
      const lignes = b; sources.length = 0;
      if (srcB && b.length) sources.push(srcB);
      el.innerHTML = titre + `<ul>${lignes.length ? lignes.join("") : A.lignes.length ? "" : repli || `<li><a href="${esc(ANNUAIRE)}" target="_blank" rel="noopener">Annuaire de l'administration</a></li>`}${rdv}</ul>`
        + (lignes.length && sources.length ? `<p class="ou-src">Source${sources.length > 1 ? "s" : ""}&nbsp;: ${sources.join(" · ")}</p>` : "") + `<div class="contacts-carte" id="contacts-carte"></div>`;
      el.hidden = false; majCarte();
    };
    // Démarche locale : son service est celui qui la gère. Démarche nationale : le guichet de la commune s'ajoute.
    if (A.dn && portee(tete) !== "nat") return afficher([]);
    // Sans API (version avec assistant) : la préfecture d'un département sans commune, lue dans prefectures.json (seulement
    // sans guichet connu ou pour la préfecture : une démarche de la Caf ou du département renvoie à l'Annuaire) ; sinon le
    // service est cherché sur l'Annuaire lui-même, pour le territoire connu (rien n'est écrit à la main).
    if (SANS_API && !c && dep && !mairie && (!g || (g.types || []).includes("prefecture"))) {
      let P = null; try { P = await chargerPrefectures(); } catch (e) { P = null; }
      if (n !== CONTACTS_N) return;
      const p = P && (P.prefectures || []).find((x) => x.dep === dep);
      if (p) return afficher([ligneContact(p)], `${ANNUAIRE_DILA}, extrait du ${esc(dateFrCourte(P.date_extraction))}`);
    }
    if (SANS_API && lieu && types) {
      const quoi = !c && types.includes("prefecture") ? "Préfecture" : g ? g.libelle : (c && A.guichet) || "Préfecture";
      return afficher([`<li><a href="${esc(lienAnnuaireUrl(lieu, quoi))}" target="_blank" rel="noopener">${esc(quoi)}</a><span class="adr">${esc(c ? c.nom + " (" + c.dep + ")" : (DEPNAME[dep] || dep) + " (" + dep + ")")} · adresse sur l'Annuaire de l'administration</span></li>`]);
    }
    if (!types || !lieu || SANS_API) return afficher([], "", `<li><a href="${esc(c || lieu ? lienAnnuaireUrl(c || lieu, "") : ANNUAIRE)}" target="_blank" rel="noopener">Annuaire de l'administration</a></li>`);
    // Lieux de justice (règle « justice ») : compétents pour la commune ; maisons de justice et points-justice de la commune.
    if (g && g.justice) {
      let l = [], ad = [];
      try { l = await lieuxJustice(g, c, dep || lieu.dep); } catch (e) { l = []; }
      if (g.acces_droit && c) { try { ad = await accesDroit(c); } catch (e) { ad = []; } }
      if (n !== CONTACTS_N) return;
      LIEUX.contacts = [];
      return afficher(l.map(ligneLieu).concat(ad.map(ligneContact)), `${ANNUAIRE_DILA} · ministère de la Justice`,
        `<li><a href="${esc(lienAnnuaireUrl(lieu, g.libelle))}" target="_blank" rel="noopener">${esc(g.libelle)}</a><span class="adr">adresse sur l'Annuaire de l'administration</span></li>`);
    }
    let l; try { l = await services(lieu.code, types); } catch (e) { l = []; }
    // Démarche d'une collectivité : le nom mène à son site officiel déclaré, à défaut à sa fiche de l'Annuaire.
    const sites = g && g.collectivite ? await Promise.all(l.map((s) => siteCollectivite(g, c, dep || lieu.dep, s))) : [];
    if (n !== CONTACTS_N) return;
    LIEUX.contacts = l.map((s) => ({ nom: s.nom, ...coordonnees(s) })).filter((x) => x.lat);
    const lignes = l.map((s, i) => { if (!g || !g.collectivite) return ligneContact(s); const x = Moteur.contactAnnuaire(s); x.site = sites[i] || x.fiche || x.site; if (x.fiche) ajouterLien(x.nom, x.fiche, ANNUAIRE_DILA); return Moteur.ligneContactHtml(x); });
    afficher(lignes, g && g.collectivite && sites.some(Boolean) ? `${ANNUAIRE_DILA} · présence numérique des territoires (ANCT)` : ANNUAIRE_DILA);
  }
  async function serviceLocal(el, c) {
    el.innerHTML = "";
    // Les services à contacter sont dans « Contacts utiles », à la fin de la réponse ; « Où aller » garde l'aide (CCAS, France services).
    if (document.getElementById("contacts")) { majOu(); return; }
    if (!c || !TABLE) return;
    const r = (window.CARTES_TETE || LISTE.slice(0, 3)).find((x) => x && portee(x) !== "inc" && regle(x) && (x.k !== "dn" || duDepartement(x, c)));
    if (!r) return;
    const g = regle(r);
    // Carte d'identité, passeport : pré-demande en ligne, puis n'importe quelle mairie équipée ; pas de guichet par commune
    // (la ligne « Ensuite… » de la carte le dit ; titres_identite.json).
    if (g.identite) { el.innerHTML = ""; majOu(); return; }
    if (SANS_API) { el.innerHTML = lienAnnuaire(c, g.libelle); majOu(); return; }
    // Le type de la table ne sert qu'à choisir le guichet : la carte affiche le nom que renvoie l'Annuaire.
    el.innerHTML = `<p class="ou-src">Recherche dans l'Annuaire de l'administration…</p>`; majOu();
    let l;
    try { l = await services(c.code, g.types); } catch (e) { el.innerHTML = `<p class="ou-src">L'Annuaire de l'administration ne répond pas pour l'instant.</p>`; return; }
    if (COMMUNE !== c) return;
    el.innerHTML = l.length ? `${l.map(htmlService).join("")}` : "";
    majOu();
  }

  // ---------- 3. France services la plus proche
  // Une fois la liste chargée, le cadre « Ce que la démo couvre » du gabarit affiche le nombre de structures.
  // France services et lieux d'accompagnement d'une commune (PR E2) : fichiers du département de la commune et de ses voisins
  // (lieuxCommune, plus bas), chacun lu une seule fois ; repli sur les fichiers complets si une distance utilisée dépasse R.
  // window.NFS (nombre de France services, cadre « Ce que la démo couvre ») : total de voisins_departements.json.
  const lire = (chemin) => memo("j|" + chemin, () => json(DATA + chemin));
  const chargerLieux = (c, cp) => memo("lieux|" + c.code + "|" + c.lat + "|" + c.lon + "|" + cp, () => lieuxCommune(c, cp, lire, km).then((l) => {
    window.NFS = l.nfs; if (typeof window.majCadre === "function") window.majCadre(window.NFS); return l; }));
  function km(a, b, c, d) {
    const R = 6371, r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2;
    return 2 * R * Math.asin(Math.sqrt(x));
  }
  // France services à montrer (consigne du 1er décembre 2026) : la liste en garde 3, la carte jusqu'à 5. Code postal saisi :
  // d'abord celles de ce code (au plus 3 ; les structures fixes avant les itinérantes — bus, structure itinérante, dont le point
  // est la base —, puis par distance au centre de la commune), complétées par les plus proches, sans doublon ; sans code
  // postal, les plus proches. La carte ajoute les suivantes par distance. « commune » : celles de la commune (code INSEE).
  const LISTE_FS = 3, CARTE_FS = 5, CARTE_POINTS = 6, COMMUNE_FS = 4, TOUTES_FS = 8;
  const itinerante = (f, C) => /itin|bus/i.test(f[C.format] || "");
  function choisirFS(S, C, c, cp, dist) {
    const tous = S.filter((f) => f[C.lat] !== "" && f[C.lon] !== "" && f[C.lat] != null).map((f) => [dist(c.lat, c.lon, +f[C.lat], +f[C.lon]), f]).sort((a, b) => a[0] - b[0]);
    const liste = cp ? tous.filter(([, f]) => f[C.code_postal] === cp).sort((a, b) => (itinerante(a[1], C) - itinerante(b[1], C)) || a[0] - b[0]).slice(0, LISTE_FS) : [];
    for (const x of tous) { if (liste.length >= LISTE_FS) break; if (!liste.includes(x)) liste.push(x); }
    const carte = liste.slice();
    for (const x of tous) { if (carte.length >= CARTE_FS) break; if (!carte.includes(x)) carte.push(x); }
    return { liste, carte, commune: tous.filter(([, f]) => f[C.insee] === c.code) };
  }
  // Points de la carte : au-delà de CARTE_POINTS lieux (service, CCAS, France services, médiation ; la commune en plus), les
  // France services hors de la liste partent d'abord, les plus éloignées en premier.
  function plafonner(pts) {
    const l = pts.slice(), extra = l.filter((p) => p.fs && !p.med && !p.liste).sort((a, b) => b.d - a.d);
    while (l.length > CARTE_POINTS && extra.length) l.splice(l.indexOf(extra.shift()), 1);
    return l;
  }
  // ---------- Lieux par département (carte par département, PR E2). voisins_departements.json (lieux_departements.py) : pour
  // chaque département D, ses voisins (un point à moins de R + 2 km d'une commune de D), R, les totaux, et les départements
  // des France services de chaque code postal. Une commune de D lit france_services/<d>.json et mediation_numerique/<d>.json
  // de D, de ses voisins, du département de son code INSEE et de ceux des France services du code postal saisi, plus les
  // _sans_dep.json, réunis dans l'ordre du fichier complet (champ « rang ») : à distance égale, même ordre qu'avant.
  // Un point non lu est à plus de R + 2 km de toute commune de D : si toutes les distances utilisées (les France services de
  // la carte, dont celles de la liste et du code postal ; le lieu d'accompagnement le plus proche) sont d'au plus R, le
  // résultat est celui des fichiers complets. Sinon, ou si un fichier manque : tout vient des fichiers complets (repli).
  const depDeCode = (code) => (!code ? "" : /^9[78]/.test(code) ? code.slice(0, 3) : code.slice(0, 2));
  function plusProcheMed(L, M, c, dist) {
    return L.reduce((best, l) => { const d = dist(c.lat, c.lon, l[M.lat], l[M.lon]); return !best || d < best[0] ? [d, l] : best; }, null);
  }
  function reunir(parts, cle) {
    const p0 = parts[0], k = p0.champs.length - 1, tous = parts.flatMap((p) => p[cle]).sort((a, b) => a[k] - b[k]).map((x) => x.slice(0, k));
    return Object.assign({}, p0, { champs: p0.champs.slice(0, k), [cle]: tous });
  }
  async function lieuxCommune(c, cp, lire, dist) {
    const complets = async (motif) => { const [fs, med] = await Promise.all([lire("france_services.json"), lire("mediation_numerique.json")]);
      return { fs, med, repli: motif, nfs: fs.structures.length }; };
    let V; try { V = await lire("voisins_departements.json"); } catch (e) { return complets("table de voisinage illisible"); }
    const D = c.dep || depDeCode(c.code); if (!V.voisins[D]) return complets("département inconnu de la table");
    const deps = new Set([D, depDeCode(c.code), ...V.voisins[D], ...(cp && V.cp_fs[cp] ? [].concat(V.cp_fs[cp]) : [])]);
    const fichiers = (jeu) => [...V.fichiers[jeu].filter((d) => deps.has(d)).map((d) => jeu + "/" + d + ".json"), jeu + "/_sans_dep.json"];
    let fsP, medP;
    try { [fsP, medP] = await Promise.all([Promise.all(fichiers("france_services").map(lire)), Promise.all(fichiers("mediation_numerique").map(lire))]); }
    catch (e) { return complets("fichier par département illisible"); }
    const fs = reunir(fsP, "structures"), med = reunir(medP, "lieux");
    const C = Object.fromEntries(fs.champs.map((k, i) => [k, i])), M = Object.fromEntries(med.champs.map((k, i) => [k, i]));
    const choix = choisirFS(fs.structures, C, c, cp, dist), p = plusProcheMed(med.lieux, M, c, dist);
    if (choix.carte.length < CARTE_FS || choix.carte.some(([d]) => d > V.R_km)) return complets("France services au-delà de R");
    if (!p || p[0] > V.R_km) return complets("lieu d'accompagnement au-delà de R");
    return { fs, med, repli: "", nfs: V.totaux.france_services };
  }
  // Invitation à préciser la commune (France services), sauf collectivité, association, titre d'identité, besoins sans lieu.
  const inviterFS = ({ pub, identite, sansLieu }) => !(pub === "collectivite" || pub === "association" || identite || sansLieu);
  // Lieux d'accompagnement au numérique (libellé affiché, décision du 29 novembre : tous ne sont pas des lieux de médiation au
  // sens strict) qui aident aux démarches (mediation_numerique.json, Cartographie nationale, hors France
  // services) : le plus proche de la commune, sans filtre de département, à côté des France services.
  function htmlMed(l, M, d) {
    const v = (k) => l[M[k]];
    const adr = [v("adresse"), [v("code_postal"), v("commune")].filter(Boolean).join(" ")].filter(Boolean).join(", ");
    const tel = v("tel") ? ` · <a href="tel:${esc(v("tel").replace(/[^\d+]/g, ""))}">${esc(v("tel").replace(/^\+33/, "0").replace(/(\d{2})(?=\d)/g, "$1 ").trim())}</a>` : "";
    const plus = [v("itinerant") ? "lieu itinérant" : "", v("payant") ? "payant" : "", v("aidants_connect") ? "Aidants Connect (démarche faite pour vous)" : ""].filter(Boolean);
    if (v("site")) ajouterLien(v("nom"), v("site"), "Lieux de médiation numérique (Cartographie nationale)");
    return `<div class="ou-s"><strong>${v("site") ? `<a href="${esc(v("site"))}" target="_blank" rel="noopener">${esc(v("nom"))}</a>` : esc(v("nom"))}</strong> <span class="meta">à ${d.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km${plus.length ? " · " + esc(plus.join(" · ")) : ""}</span>`
      + `<div>${esc(adr)}${tel}</div>`
      + `<div class="links"><a href="${carte(v("lat"), v("lon"))}" target="_blank" rel="noopener">Voir sur la carte ↗</a>${v("rdv") ? `<a href="${esc(v("rdv"))}" target="_blank" rel="noopener">Prendre rendez-vous ↗</a>` : ""}</div></div>`;
  }
  async function blocMed(c) {
    let D; try { D = (await chargerLieux(c, CP)).med; } catch (e) { return ""; }
    if (COMMUNE !== c) return "";
    const M = Object.fromEntries(D.champs.map((k, i) => [k, i]));
    const p = plusProcheMed(D.lieux, M, c, km);
    if (!p) return "";
    LIEUX.fs = LIEUX.fs.filter((x) => !x.med).concat([{ nom: p[1][M.nom], lat: +p[1][M.lat], lon: +p[1][M.lon], fs: true, med: true }]); majCarte();
    return `<div class="ou-t">Un lieu d'accompagnement au numérique</div>${htmlMed(p[1], M, p[0])}<p class="ou-src">Lieux de médiation numérique (Cartographie nationale, ${esc((D.date || "").split("-").reverse().join("/"))}), hors France services · distance à vol d'oiseau.</p>`;
  }
  function htmlFS(f, C, d) {
    const v = (k) => f[C[k]];
    const sem = Object.fromEntries(FS.jours.map((j, i) => [j, (v("horaires")[i] || "").replace(/ - /g, "–").replace(/ \/ /g, ", ")]));
    const nature = /itin|bus/i.test(v("format")) ? " · structure itinérante" : "";
    if (v("fiche")) ajouterLien(v("nom"), v("fiche"), "France services (ANCT)");
    const adr = [v("adresse"), v("complement"), v("code_postal") + " " + v("commune")].filter(Boolean).join(", ");
    return `<div class="ou-s"><strong>${esc(v("nom"))}</strong> <span class="meta">à ${d.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km${nature}</span><div>${esc(adr)}</div>${blocHoraires(sem)}`
      + (v("rdv") === "Oui" ? `<div class="meta">Prise de rendez-vous possible.</div>` : "")
      + contacts(v("telephone") ? [v("telephone")] : [], (v("courriel") || "").split(/[;,\s]+/).filter((m) => m.includes("@")), "France services (ANCT)", v("fiche"))
      + `<div class="links"><a href="${carte(v("lat"), v("lon"))}" target="_blank" rel="noopener">Voir sur la carte ↗</a>`
      + (v("fiche") ? `<a href="${esc(v("fiche"))}" target="_blank" rel="noopener">Fiche officielle ↗</a>` : "") + `</div></div>`;
  }
  // ---------- Régimes d'accompagnement (champ « rg » de l'index, scripts/assistant/regimes.py ; décisions du 10 décembre 2026).
  // Seules les démarches « etr » (étrangers) et « asi » (asile) changent ; toute autre démarche passe par le chemin habituel.
  // « etr » : ni France services ni lieu d'accompagnement au numérique ; les points d'accueil numériques de la préfecture
  // du département de l'usager (commune, sinon département choisi, sinon département de la démarche), préfecture en tête
  // puis sous-préfectures, jamais un lieu réservé au permis ou à la carte grise (objet « permis_carte_grise ») ; le site de
  // la préfecture (prefectures.json) ; le formulaire de contact de l'ANEF ; la mention datée. Ni horaires ni liens de 2019.
  // Département sans point (Savoie, Mayotte) : la préfecture seulement. « asi » : la préfecture seulement, aucun autre texte.
  const ANEF_CONTACT = "https://administration-etrangers-en-france.interieur.gouv.fr/usagers/#/contact";
  const LIEN_ANEF = `<a href="${ANEF_CONTACT}" target="_blank" rel="noopener">Contacter l'ANEF (formulaire en ligne)</a>`;
  const MENTION_PAN = "Points d'accueil numériques : liste du ministère de l'Intérieur du 28 mars 2019. Vérifiez les modalités d'accueil auprès de la préfecture.";
  const TYPE_PAN = { prefecture: "Préfecture", sous_prefecture: "Sous-préfecture", maison_etat: "Maison de l'État", mairie: "Mairie" };
  const rgDe = (r) => (r && (r.rg === "etr" || r.rg === "asi") ? r.rg : "");
  // Tête de la réponse : PRINCIPAL ou première carte ; sinon la première démarche de la liste, seulement si elle est affichée
  // (une liste écartée par la pertinence ne doit pas faire changer « Où aller » : cas « RECE » du rejeu).
  const affichee = (r) => !!(r && r.id && document.querySelector(`[data-id="${CSS.escape(r.id)}"]`));
  const teteRegime = () => window.PRINCIPAL || (window.CARTES_TETE || [])[0] || (affichee(LISTE[0]) ? LISTE[0] : null);
  const depRegime = (r) => (COMMUNE ? COMMUNE.dep : "") || $("dep").value || (r && Moteur.depEffectif ? Moteur.depEffectif(r) || "" : "");
  // Seul lecteur de points_numeriques_prefectures.json : pointsPAN, appelé pour une démarche « etr » seulement.
  const chargerPAN = () => memo("pan", () => json(DATA + "points_numeriques_prefectures.json"));
  async function pointsPAN(dep) {
    let P; try { P = await chargerPAN(); } catch (e) { return []; }
    const K = Object.fromEntries(P.champs.map((k, i) => [k, i])), rang = { prefecture: 0, sous_prefecture: 1 };
    return P.lieux.map((x, i) => ({ dep: x[K.dep], ville: x[K.ville], type: x[K.type], lieu: x[K.lieu], adresse: x[K.adresse], lat: x[K.lat], lon: x[K.lon], objet: x[K.objet], i }))
      .filter((q) => q.dep === dep && !q.objet && q.lat !== "" && q.lon !== "")
      .sort((a, b) => ((rang[a.type] ?? 2) - (rang[b.type] ?? 2)) || a.i - b.i);
  }
  // Prise de rendez-vous dans un point d'accueil numérique : démarches de Démarche Numérique dont le titre le dit
  // (« accueil numérique », « PAN » ; ni « ANEF » ni « rendez-vous » seuls : les rendez-vous « hors ANEF » ne passent pas par le
  // point d'accueil). Département réel du lieu (Moteur.depEffectif). Signal local et à jour, qui s'ajoute à la liste de 2019
  // sans la remplacer ni la confirmer (décision du 10 décembre 2026).
  const estRdvPAN = (t) => /accueil num[ée]rique/i.test(t || "") || /\bPAN\b/.test(t || "");
  const lienDN = (r) => (/^https?:/.test(r.u || "") ? r.u : "https://demarche.numerique.gouv.fr/commencer/" + encodeURIComponent(r.u || ""));
  const rdvPAN = (dep) => (dep ? IX.recs.filter((q) => q.k === "dn" && q.u && estRdvPAN(q.t) && Moteur.depEffectif(q) === dep) : []);
  const nomPAN = (p) => `${TYPE_PAN[p.type] || p.lieu || "Point d'accueil numérique"} — ${p.ville}`;
  function htmlPAN(p, c) {
    const d = c ? ` <span class="meta">à ${km(c.lat, c.lon, +p.lat, +p.lon).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km</span>` : "";
    return `<div class="ou-s"><strong>${esc(nomPAN(p))}</strong>${d}${p.adresse ? `<div>${esc(p.adresse)}</div>` : ""}<div class="links"><a href="${carte(p.lat, p.lon)}" target="_blank" rel="noopener">Voir sur la carte ↗</a></div></div>`;
  }
  async function prefectureDe(dep) {
    if (!dep) return null;
    try { return ((await chargerPrefectures()).prefectures || []).find((q) => q.dep === dep) || null; } catch (e) { return null; }
  }
  const recDeLi = (li) => { const x = li.closest("ul") && li.closest("ul").querySelector("[data-id]"), i = x ? IX.byId.get(x.dataset.id) : undefined; return i === undefined ? null : IX.recs[i]; };
  // « Se faire aider » (Avant de commencer) d'une démarche d'un régime : marquée tout de suite (le chemin France services
  // la laisse), remplie ensuite.
  function aidesRegime() {
    for (const li of document.querySelectorAll("li.aide-dem")) {
      const r = recDeLi(li), rg = rgDe(r); if (!rg) continue;
      li.dataset.rg = rg; li.innerHTML = "";
      if (rg !== "etr") continue;
      const dep = depRegime(r);
      (dep ? pointsPAN(dep) : Promise.resolve([])).then((l) => {
        if (!li.isConnected) return;
        li.innerHTML = `${ICO_HTML("map-pin")}<span>Se faire aider&nbsp;: ${l.length ? `point d'accueil numérique de la préfecture (${esc(l[0].ville)}, liste de 2019) · ` : ""}${LIEN_ANEF}</span>`;
      });
    }
  }
  let REGIME_N = 0;
  async function accompagnementRegime(el, rg, tete) {
    const n = ++REGIME_N, c = COMMUNE, dep = depRegime(tete);
    LIEUX.fs = []; majCarte();
    const [P, pan] = await Promise.all([prefectureDe(dep), rg === "etr" && dep ? pointsPAN(dep) : Promise.resolve([])]);
    if (n !== REGIME_N || COMMUNE !== c) return;
    const pref = P ? `<ul class="ou-pref">${ligneContact(P)}</ul>` : "";
    const anef = rg === "etr" ? `<p>${LIEN_ANEF}</p>` : "";
    if (pan.length) {
      LIEUX.fs = c ? pan.map((p) => ({ nom: nomPAN(p), lat: +p.lat, lon: +p.lon, pan: true })) : [];
      el.className = "fs-fort";
      el.innerHTML = `<div class="ou-t">Un point d'accueil numérique de la préfecture peut vous aider</div>${pan.map((p) => htmlPAN(p, c)).join("")}`
        + `<p class="ou-src">${esc(MENTION_PAN)}</p>`
        + rdvPAN(dep).map((q) => `<p class="ou-rdv">Prendre rendez-vous&nbsp;: <a href="${esc(lienDN(q))}" target="_blank" rel="noopener">${esc(q.t)}</a> (démarche en ligne de la préfecture)</p>`).join("")
        + (pref ? `<p class="meta">Site de la préfecture&nbsp;:</p>${pref}` : "") + anef;
    } else if (P) {
      el.className = "fs-fort";
      el.innerHTML = `<div class="ou-t">Renseignez-vous auprès de votre préfecture</div>${pref}${anef}`;
    } else {
      // Département inconnu : la commune est demandée, sans promettre de point d'accueil numérique.
      const champ = SANS_API ? "" : $("cp-res") ? ` <button type="button" class="lien" id="fs-vers-cp">Saisir mon code postal</button>` : ` ${CHAMP_CP("code postal&nbsp;:")}`;
      const invite = SANS_API ? `Indiquez votre commune dans votre question (par exemple «&nbsp;… à Tours&nbsp;») pour trouver votre préfecture.`
        : `Indiquez votre code postal pour trouver votre préfecture.${champ}`;
      el.className = "fs-fort";
      el.innerHTML = `<div class="ou-t">Renseignez-vous auprès de votre préfecture</div><p class="fs-invite">${invite}</p>${anef}`;
      const b = $("fs-vers-cp"); if (b) b.addEventListener("click", () => { const f = $("cp-res"); if (f) { f.scrollIntoView({ block: "center" }); f.focus(); } });
      if (!SANS_API && !$("fs-vers-cp")) brancherCp();
    }
    majCarte(); majOu();
    // Autres démarches de la réponse, hors régime : leur « Se faire aider » garde la France services la plus proche.
    const autres = [...document.querySelectorAll("li.aide-dem")].filter((li) => !li.dataset.rg);
    if (!autres.length || !c) return;
    let F; try { F = (await chargerLieux(c, CP)).fs; } catch (e) { return; }
    if (n !== REGIME_N || COMMUNE !== c) return;
    FS = F; const C = Object.fromEntries(F.champs.map((k, i) => [k, i])), proches = choisirFS(F.structures, C, c, CP, km).liste;
    if (proches.length) aidesFS(autres, proches[0][1], C, proches[0][0]);
  }
  function aidesFS(lis, f, C, d) {
    lis.forEach((li) => { li.innerHTML = `${ICO_HTML("map-pin")}<span>Se faire aider&nbsp;: <a href="${esc(f[C.fiche] || carte(f[C.lat], f[C.lon]))}" target="_blank" rel="noopener">${esc(f[C.nom])}</a> (${d.toLocaleString("fr-FR", { maximumFractionDigits: 1 })}&nbsp;km)</span>`; });
  }
  async function franceServices(el) {
    // Public : encadré ou ligne pour un particulier ou un public non précisé ; ligne seulement pour une entreprise ;
    // rien pour une collectivité ou une association.
    const pub = $("pub").value;
    el.className = ""; el.innerHTML = ""; REGIME_N++;
    aidesRegime();
    if (pub === "collectivite" || pub === "association") return;
    const teteR = teteRegime(), rgT = rgDe(teteR);
    if (rgT) return accompagnementRegime(el, rgT, teteR);
    // « Aucune démarche en ligne pertinente » : parmi les 5 premiers résultats, aucune démarche nationale (po « nat ») ni du
    // département de l'usager (sans département connu : d'aucun département) qui soit pertinente pour la question, au sens
    // de Moteur.pertinence (moitié du meilleur score, deux termes de la question repris). Une démarche de département
    // inconnu ne compte pas. Le seuil sert à cette règle seulement : il ne change ni le classement ni l'affichage.
    const dep = COMMUNE ? COMMUNE.dep : $("dep").value;
    // Le seuil de pertinence ne vaut que pour la recherche simple : une démarche citée par l'assistant est déjà retenue.
    const P = origine() === "simple" ? Moteur.pertinence(IX, $("q").value, { pub, dep }) : { pertinente: () => true };
    const enLigne = pub === "entreprise" || LISTE.slice(0, 5).some((r) => r && r.k === "dn" && (portee(r) === "nat" || (portee(r) === "dep" && (!dep || Moteur.depEffectif(r) === dep))) && P.pertinente(r.id));
    el.className = enLigne ? "fs-pied" : "fs-fort"; LIEUX.fs = []; majCarte();
    const c = COMMUNE;
    if (!c) {
      if (sousEncart()) { majOu(); return; }   // la commune n'est demandée que par le bouton de l'encart
      // Carte d'identité, passeport en tête : on ne demande pas la commune (titres_identite.json).
      const tete = (window.CARTES_TETE || [])[0];
      if (!inviterFS({ pub, identite: !!(tete && Moteur.titreIdentite && Moteur.titreIdentite(tete)), sansLieu: !!window.BESOINS_SANS_LIEU })) { majOu(); return; }
      // Invitation à préciser la commune (aussi quand seul le département est connu) ; discrète pour une démarche en ligne.
      // Page FORM : le champ code postal existant (une seule saisie sur la page) ; version avec assistant : la commune se dit
      // dans la question.
      const champ = SANS_API ? "" : $("cp-res") ? ` <button type="button" class="lien" id="fs-vers-cp">Saisir mon code postal</button>` : ` ${CHAMP_CP("code postal&nbsp;:")}`;
      const invite = SANS_API ? `Indiquez votre commune dans votre question (par exemple «&nbsp;… à Tours&nbsp;») pour voir les France services les plus proches.`
        : `Indiquez votre code postal pour voir les France services les plus proches, sur la carte et dans la liste.${champ}`;
      el.innerHTML = enLigne ? `<p class="fs-invite">${invite}</p>`
        : `<div class="ou-t">Une France services peut vous aider à faire cette démarche</div><p class="fs-invite">${invite}</p><p>Ou consultez la <a href="https://www.france-services.gouv.fr/" target="_blank" rel="noopener">carte des France services</a>.</p>`;
      const b = $("fs-vers-cp"); if (b) b.addEventListener("click", () => { const f = $("cp-res"); if (f) { f.scrollIntoView({ block: "center" }); f.focus(); } });
      if (!SANS_API && !$("fs-vers-cp")) brancherCp();
      majOu(); return;
    }
    try { FS = (await chargerLieux(c, CP)).fs; } catch (e) { return; }
    if (COMMUNE !== c) return;
    const C = Object.fromEntries(FS.champs.map((k, i) => [k, i]));
    const choix = choisirFS(FS.structures, C, c, CP, km), proches = choix.liste;
    if (!proches.length) return;
    LIEUX.fs = choix.carte.map(([d, f], i) => ({ nom: f[C.nom], lat: +f[C.lat], lon: +f[C.lon], fs: true, liste: i < LISTE_FS, itin: itinerante(f, C), d })); majCarte();
    // Commune bien dotée (4 France services ou plus) : le nombre, et la liste complète à déplier (au plus 8).
    const nc = choix.commune.length;
    const toutes = nc >= COMMUNE_FS ? `<details class="fs-toutes"><summary>${nc} France services dans votre commune · voir toutes</summary>${choix.commune.slice(0, TOUTES_FS).map(([d2, f2]) => htmlFS(f2, C, d2)).join("")}</details>` : "";
    const src = `<p class="ou-src" title="Liste des structures labellisées France services (ANCT, data.gouv.fr${FS.date ? ", " + esc(FS.date.split("-").reverse().join("/")) : ""}), depuis le centre de ${esc(c.nom)}">Distance à vol d'oiseau.</p>`;
    const [d, f] = proches[0], premiere = htmlFS(f, C, d);
    const suivantes = proches.slice(1).map(([d2, f2]) => htmlFS(f2, C, d2)).join("");
    const med = await blocMed(c); if (COMMUNE !== c) return;
    // « Se faire aider » (Avant de commencer) porte la France services la plus proche ; « Où aller » ne la répète pas
    // (décision du 29 novembre). Sans cette ligne (pas de bloc « Avant de commencer »), « Où aller » la garde.
    const aides = document.querySelectorAll("li.aide-dem"), horsRegime = [...aides].filter((li) => !li.dataset.rg);
    if (horsRegime.length) {
      aidesFS(horsRegime, f, C, d);
      el.className = ""; el.innerHTML = toutes + med; majOu(); return;
    }
    if (enLigne) {
      el.innerHTML = `<details><summary><b>Besoin d'aide pour faire la démarche&nbsp;?</b> La France services la plus proche&nbsp;: ${esc(f[C.nom])}, à ${d.toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km.</summary>${premiere}${suivantes}${toutes}${src}${med}</details>`;
    } else {
      el.innerHTML = `<div class="ou-t">Une France services peut vous aider à faire cette démarche</div>${premiere}<details><summary>Les deux suivantes</summary>${suivantes}</details>${toutes}${src}${med}`;
    }
    majOu();
  }

  // ---------- CCAS : une fois par réponse, si (1) le public est particulier ou non précisé, (2) la question ou le premier
  // résultat relève des impayés, de l'énergie, de l'eau, d'une aide financière ou sociale, d'un secours ou de la précarité
  // (« logement » ou « facture » seuls ne suffisent pas), (3) une commune est connue.
  const THEMES_CCAS = /(^| )(impaye|impayes|energi|energie|electr|electricite|gaz|chauffage|fioul|eau|aide financiere|aides financieres|aide sociale|aides sociales|action sociale|secours|precarite|precaire)( |$)/;
  async function ccas(el) {
    el.innerHTML = ""; LIEUX.ccas = [];
    const c = COMMUNE, pub = $("pub").value, q = $("q").value;
    if (!c || (pub && pub !== "particulier") || sousEncart()) return;
    const termes = Moteur.analyse ? [...Moteur.analyse(q).termes.values()].flatMap((g) => [...g]).join(" ") : "";
    const N = Moteur.norm, premier = LISTE[0] ? N(LISTE[0].t + " " + (LISTE[0].th || "")) : "";
    if (![N(q) + " " + termes, premier].some((s) => THEMES_CCAS.test(s))) return;
    if (SANS_API) { el.innerHTML = `<div class="ou-t">Aide sociale de votre commune</div>` + lienAnnuaire(c, "CCAS"); majOu(); return; }
    let l; try { l = await services(c.code, ["ccas"]); } catch (e) { return; }
    if (COMMUNE !== c || !l.length) return;
    LIEUX.ccas = l.map((s) => ({ nom: s.nom, ...coordonnees(s) })).filter((x) => x.lat); majCarte();
    el.innerHTML = `<div class="ou-t">Aide sociale de votre commune</div>${l.map(htmlService).join("")}`;
    majOu();
  }

  // ---------- Carte « Où aller » : service local, CCAS, France services ; masquée si aucune des trois n'a de contenu.
  function carteOu() {
    const el = $("carte-ou");
    if (!$("ou-service")) el.innerHTML = `<h2 id="h-ou">Où aller</h2><p class="org" id="ou-pour"></p><div id="ou-service"></div><div id="ccas-ou"></div><div id="fs-aide"></div>`;
    $("ou-pour").textContent = COMMUNE ? `Pour ${COMMUNE.nom} (${COMMUNE.dep})` : "";
    return el;
  }
  // ---------- Carte des lieux listés (« Contacts utiles », France services, CCAS), en complément de la liste, à la demande :
  // bouton « Voir sur la carte » à la fin de « Contacts utiles ». Page FORM : dès qu'une commune est connue (sinon, le code
  // postal est demandé sous la question, seul endroit où il l'est). Version avec assistant (aucune API, pas de carte) : le bouton ouvre la page FORM
  // dans un nouvel onglet, par un lien profond qui ne porte que le numéro de la démarche et le code de la commune
  // (#d=DN-69348&c=44109), construit au clic ; la page FORM affiche alors la démarche, « Contacts utiles » et la carte.
  const LIEUX = { contacts: [], fs: [], ccas: [] };
  const REPERTOIRE = window.FORM_REPERTOIRE_URL || "https://emsnytech.github.io/form2026/trouver-sa-demarche.html";
  let CARTE = null, TETE = null, OUVRIR_CARTE = false, BLOCS_PRETS = false;
  // Version avec assistant : lien profond vers la page FORM (#d=<démarche>&c=<code commune>), écrit en entier dans href dès
  // l'affichage et réécrit à chaque changement d'état (l'hôte de l'artefact peut lire href avant l'écouteur « click » du lien,
  // constat du 1er décembre 2026). Sans démarche connue : l'adresse de la page, jamais « #d= » vide.
  // &cp=<5 chiffres> seulement si le code postal saisi est connu (même motif que ouvrirLienProfond).
  const lienCarte = (id) => !id ? REPERTOIRE : REPERTOIRE + "#d=" + encodeURIComponent(id) + (COMMUNE && COMMUNE.code ? "&c=" + encodeURIComponent(COMMUNE.code) + (/^\d{5}$/.test(CP) ? "&cp=" + CP : "") : "");
  const idLienCarte = (a) => (a.id === "voir-carte" ? (TETE ? TETE.id : "") : a.dataset.carteId);
  function majLiensCarte() {
    if (!SANS_API || typeof document === "undefined") return;
    document.querySelectorAll("a.voir-carte").forEach((a) => { a.href = lienCarte(idLienCarte(a)); });
  }
  // Rafraîchi encore juste avant le clic (pointeur, clavier, survol), et au clic en dernier filet.
  function armerLienCarte(a) { const f = () => { a.href = lienCarte(idLienCarte(a)); }; ["pointerdown", "focus", "mouseover", "click"].forEach((e) => a.addEventListener(e, f)); }
  const pointsCarte = () => { const vus = new Set(); return plafonner([...LIEUX.contacts, ...LIEUX.ccas, ...LIEUX.fs].filter((p) => p.lat && p.lon && !vus.has(p.nom) && vus.add(p.nom))); };
  // Marqueurs et légende (carte.js) : une forme par couche, la couleur ne fait que la doubler ; lieu itinérant : même forme,
  // contour en pointillés, « itinérant » dans le libellé de la légende et dans le nom du marqueur.
  const COUCHES = {
    // libelle, itin : légende (pluriel) ; un, unItin : nom de chaque marqueur.
    service: { forme: "cercle", libelle: "Service (lieu de traitement)", itin: "Service itinérant", un: "Service (lieu de traitement)", unItin: "Service itinérant" },
    fs: { forme: "hexagone", libelle: "France services", itin: "France services itinérante", un: "France services", unItin: "France services itinérante" },
    med: { forme: "etoile", libelle: "Lieux d'accompagnement au numérique", itin: "Lieux d'accompagnement au numérique itinérants",
      un: "Lieu d'accompagnement au numérique", unItin: "Lieu d'accompagnement au numérique itinérant" },
    commune: { forme: "repere", libelle: "Centre de la commune", un: "Centre de la commune" },
    pan: { forme: "maison", libelle: "Points d'accueil numérique de la préfecture (liste de 2019)", un: "Point d'accueil numérique de la préfecture (liste de 2019)" } };
  const coucheDe = (p) => (p.pan ? "pan" : p.med ? "med" : p.fs ? "fs" : "service");
  const bulle = (p) => p.nom + (p.itin ? " — structure itinérante" : "");
  const nomMarqueur = (p) => { const c = COUCHES[coucheDe(p)]; return (p.itin ? c.unItin : c.un) + " : " + p.nom; };
  // Une ligne par couche présente, avec son nombre de points (commune comprise, si elle est sur la carte).
  function legende(pts, c) {
    const n = (k, itin) => pts.filter((p) => coucheDe(p) === k && !!p.itin === itin).length, l = [];
    for (const k of ["service", "fs", "med"]) {
      const C = COUCHES[k];
      l.push({ forme: C.forme, libelle: C.libelle, n: n(k, false) }, { forme: C.forme, pointilles: true, libelle: C.itin, n: n(k, true) });
    }
    const np = n("pan", false);   // points d'accueil numériques (régime « étrangers ») : libellé au singulier pour un seul point
    l.push({ forme: COUCHES.pan.forme, libelle: np === 1 ? COUCHES.pan.un : COUCHES.pan.libelle, n: np });
    if (c) l.push({ forme: "repere", libelle: COUCHES.commune.libelle, n: 1 });
    return Carte.legende(l);
  }
  function poserMarqueurs(carte, pts, c) {
    if (c) Carte.marqueur(carte, { lat: c.lat, lon: c.lon, forme: "repere", titre: COUCHES.commune.un + " : " + c.nom, bulle: c.nom });
    for (const p of pts) Carte.marqueur(carte, { lat: p.lat, lon: p.lon, forme: COUCHES[coucheDe(p)].forme, pointilles: !!p.itin, titre: nomMarqueur(p), bulle: bulle(p) });
  }
  function blocCarte() {
    let b = $("carte-lieux");
    if (!b) {
      b = document.createElement("div"); b.id = "carte-lieux"; b.className = "carte-lieux"; b.hidden = true;
      b.innerHTML = `<div id="carte-lieux-map" role="region" aria-label="Carte des lieux listés dans « Contacts utiles »"></div><p class="ou-src" id="carte-lieux-src"></p>`;
      $("contacts").after(b);
    }
    return b;
  }
  function ouvrirCarte(ouvrir) {
    const b = blocCarte(), bt = $("voir-carte"); b.hidden = !ouvrir;
    if (bt) { bt.setAttribute("aria-expanded", String(ouvrir)); bt.textContent = ouvrir ? "Masquer la carte" : "Voir sur la carte"; }
    if (ouvrir) { dessinerCarte(); b.scrollIntoView({ block: "nearest" }); }
  }
  function majCarte() {
    if (typeof document === "undefined" || !$("contacts")) return;
    const slot = $("contacts-carte"), b = SANS_API ? null : blocCarte();
    if (!slot || $("contacts").hidden || !reponseAffichee()) { if (b) b.hidden = true; return; }
    if (SANS_API) {
      if (!TETE) { slot.innerHTML = ""; return; }   // démarche inconnue : pas de bouton
      if (!slot.innerHTML) {
        slot.innerHTML = `<a class="voir-carte" id="voir-carte" href="${esc(lienCarte(TETE.id))}" target="_blank" rel="noopener">Voir sur la carte<span class="sr-only"> (nouvel onglet)</span></a>`;
        armerLienCarte($("voir-carte"));
      }
      majLiensCarte();
      return;
    }
    // Sans commune, pas de bouton : le code postal se demande à un seul endroit, sous la question (pastille).
    if (!COMMUNE) { b.hidden = true; slot.innerHTML = ""; return; }
    const pts = pointsCarte();
    if (!pts.length) { slot.innerHTML = ""; b.hidden = true; return; }
    if (!$("voir-carte")) {
      slot.innerHTML = `<button type="button" class="voir-carte" id="voir-carte" aria-controls="carte-lieux" aria-expanded="false">Voir sur la carte</button>`;
      $("voir-carte").addEventListener("click", () => ouvrirCarte(blocCarte().hidden));
    }
    const date = FS && FS.date ? " " + FS.date.split("-").reverse().join("/") : "";
    const srcFs = LIEUX.fs.some((p) => p.pan) ? "points d'accueil numériques des préfectures (ministère de l'Intérieur, liste du 28 mars 2019)" : `France services (ANCT${esc(date)})`;
    $("carte-lieux-src").innerHTML = legende(pts, COMMUNE) + `Distance à vol d'oiseau · fond&nbsp;: Plan IGN (Géoplateforme) · lieux&nbsp;: Annuaire de l'administration (DILA), ${srcFs}`
      + (LIEUX.contacts.some((p) => p.justice) ? ", ministère de la Justice" : "") + (LIEUX.fs.some((p) => p.med) ? ", lieux d'accompagnement au numérique (Cartographie nationale de la médiation numérique)" : "") + ` · <a href="${esc((window.FORM_COMMENT_URL || "trouver-sa-demarche-comment.html") + "#lieux")}">Notes</a>`;
    if (OUVRIR_CARTE && BLOCS_PRETS) { OUVRIR_CARTE = false; ouvrirCarte(true); }
    else if (CARTE_OUVERTE()) ouvrirCarte(true);
  }
  const CARTE_OUVERTE = () => $("carte-lieux") && !$("carte-lieux").hidden;
  // Lien profond (page FORM) : #d=<démarche>&c=<code commune>. Appelé par le gabarit une fois l'index prêt.
  window.ouvrirLienProfond = async function () {
    const m = /^#d=((?:DN|SP)-[A-Z]?\d+)(?:&c=([0-9][0-9AB][0-9]{3})(?:&cp=(\d{5}))?)?$/.exec(location.hash || "");
    if (!m || SANS_API || typeof IX === "undefined" || !IX) return;
    const i = IX.byId.get(m[1]), r = i === undefined ? null : IX.recs[i]; if (!r) return;
    OUVRIR_CARTE = true;
    if (m[2]) {
      try { const g = await json(`${GEO}/${encodeURIComponent(m[2])}?fields=nom,code,codeDepartement,codeEpci,centre&format=json`);
        COMMUNE = { nom: g.nom, code: g.code, dep: g.codeDepartement, epci: g.codeEpci || "", lon: g.centre.coordinates[0], lat: g.centre.coordinates[1] }; CP = m[3] || "";
        $("dep").value = COMMUNE.dep; etat.textContent = `${COMMUNE.nom} (${COMMUNE.dep})`; window.LIEU_CONNU = etat.textContent;
      } catch (e) { /* commune introuvable : la carte du bloc reste possible */ }
    }
    if (typeof poserQuestion === "function") poserQuestion(r.t);
    afficherResultats([r], r.t, "citee", r);
    const el = $("contacts"); if (el) setTimeout(() => el.scrollIntoView({ block: "start" }), 300);
  };
  async function dessinerCarte() {
    let L; try { L = await Carte.leaflet(); } catch (e) { $("carte-lieux-map").textContent = "Carte indisponible."; return; }
    const pts = pointsCarte(), c = COMMUNE; if (!pts.length || !c) return;
    if (CARTE) { CARTE.remove(); CARTE = null; }
    CARTE = Carte.creer("carte-lieux-map");
    // Vue posée avant les marqueurs : sans elle, Leaflet ne crée leurs éléments qu'au premier cadrage.
    CARTE.fitBounds(L.latLngBounds([[c.lat, c.lon], ...pts.map((p) => [p.lat, p.lon])]), { padding: [24, 24], maxZoom: 15 });
    poserMarqueurs(CARTE, pts, c);
  }
  // ---------- Contact dans le bloc de chaque démarche (« Votre démarche », « Démarches possibles ») : le contact publié pour la
  // démarche (a), et « Voir sur la carte » quand son adresse est géocodée. Page FORM : carte dans le bloc (le service, et,
  // si la commune est connue, la commune et ses France services). Version avec assistant : lien profond vers la page FORM.
  const CARTES_DEM = new Map();
  const ICO_HTML = (id) => `<svg class="ico" aria-hidden="true" focusable="false"><use href="#ti-${id}"/></svg>`;
  async function dessinerDans(div, pts, c) {
    let L; try { L = await Carte.leaflet(); } catch (e) { div.textContent = "Carte indisponible."; return; }
    if (CARTES_DEM.has(div)) { CARTES_DEM.get(div).remove(); }
    const m = Carte.creer(div); CARTES_DEM.set(div, m);
    const b = [...(c ? [[c.lat, c.lon]] : []), ...pts.map((p) => [p.lat, p.lon])];
    if (b.length === 1) m.setView(b[0], 15); else m.fitBounds(L.latLngBounds(b), { padding: [24, 24], maxZoom: 15 });
    poserMarqueurs(m, pts, c);
    const leg = div.parentElement && div.parentElement.querySelector(".carte-leg"); if (leg) leg.innerHTML = legende(pts, c);
  }
  // ---------- Niveau 2 (« Avant de commencer ») : durée de remplissage, public visé, liens déclarés (cadre juridique, DPO,
  // notice, site), liste exacte des pièces, description complète. details_dn/<nn>.json (Démarche Numérique) et
  // details_sp.json (références juridiques des fiches) ; rien d'affiché quand la donnée manque (règle des niveaux).
  const chargerDetailsDn = (k) => memo("ddn|" + k, () => json(DATA + "details_dn/" + k + ".json"));
  const chargerDetailsSp = () => memo("dsp", () => json(DATA + "details_sp.json"));
  const PUBLIC_CAT = { particulier: "particuliers", entreprise: "entreprises", collectivite: "collectivités", association: "associations", mixte: "particuliers et personnes morales", personne_morale: "personnes morales" };
  async function detailsDe(r) {
    try {
      if (r.k === "dn" && /^DN-\d+$/.test(r.id)) {
        const D = await chargerDetailsDn(String(+r.id.slice(3) % 100).padStart(2, "0")), v = D.demarches[r.id];
        return v ? Object.fromEntries(D.champs.map((k, i) => [k, v[i]])) : null;
      }
      if (r.k === "sp") { const S = await chargerDetailsSp(); return { cadre: (S.cadre[r.id] || [])[0] || "" }; }
    } catch (e) { /* rien */ }
    return null;
  }
  const premierePhrase = (t) => { const m = /^([\s\S]{10,160}?[.!?])(\s|$)/.exec((t || "").trim()); const x = m ? m[1] : (t || "").trim(); return x.length > 160 ? x.slice(0, 160).replace(/\s+\S*$/, "") + "…" : x; };
  const lienL = (ic, texte, url, titre) => `<a href="${esc(url)}"${/^mailto:/.test(url) ? "" : ` target="_blank" rel="noopener"`}${titre ? ` title="${esc(titre)}"` : ""}>${ICO_HTML(ic)}${esc(texte)}</a>`;
  async function remplirDetails() {
    for (const li of document.querySelectorAll("li.duree-dem[data-id]")) {
      const i = IX.byId.get(li.dataset.id), r = i === undefined ? null : IX.recs[i]; if (!r) continue;
      const d = await detailsDe(r) || {}, bloc = li.closest("ul");
      li.innerHTML = d.duree_min ? `${ICO_HTML("stopwatch")}<span title="${d.duree_source === "page" ? "Durée affichée par la page de la démarche" : "Durée calculée selon la règle de la plateforme"}">Remplissage&nbsp;: environ ${esc(String(d.duree_min))}&nbsp;min</span>` : "";
      const cible = premierePhrase(d.cible) || (r.k === "dn" ? PUBLIC_CAT[r.cat] || "" : (r.aud || "").toLowerCase());
      const lc = bloc.querySelector("li.cible-dem"); if (lc) lc.innerHTML = cible ? `${ICO_HTML("users")}<span>Pour&nbsp;: ${esc(cible)}</span>` : "";
      const liens = [d.cadre ? lienL("scale", "Cadre juridique", d.cadre) : "", d.dpo ? lienL("lock", "DPO", d.dpo, /^mailto:/.test(d.dpo) ? d.dpo.slice(7) : "") : "",
        d.notice ? lienL("file-info", "Guide de la démarche", d.notice) : "", d.site ? lienL("world", (d.site.replace(/^https?:\/\/(www\.)?/, "").split("/")[0]), d.site) : ""].filter(Boolean);
      const ll = bloc.querySelector("li.liens-dem"); if (ll) ll.innerHTML = liens.length ? `<span class="liens-l">${liens.join("")}</span>` : "";
      // Liste exacte des pièces (descriptif) à la place de celle de l'index.
      const lp = bloc.querySelector("li.pieces-dem");
      if (lp && (d.pieces || []).length) { lp.querySelector("details ul").innerHTML = d.pieces.map((x) => `<li>${esc(x)}</li>`).join("");
        lp.querySelector("summary span").textContent = `${d.pieces.length} pièce${d.pieces.length > 1 ? "s" : ""} à joindre`;
        // Le titre du bloc (nombre de l'index, limité à 8) prend le nombre exact.
        const su = li.closest("details.avant") && li.closest("details.avant").querySelector(":scope > summary");
        if (su) su.textContent = su.textContent.replace(/\d+\u00a0pièces?/, `${d.pieces.length}\u00a0pièce${d.pieces.length > 1 ? "s" : ""}`); }
    }
    // Bloc créé masqué faute de ligne du moteur : affiché s'il a reçu au moins une ligne.
    document.querySelectorAll("details.avant[data-vide]").forEach((d) => { d.hidden = ![...d.querySelectorAll(":scope > ul > li")].some((li) => li.innerHTML.trim()); });
    // Description complète de la démarche, à l'ouverture (Démarche Numérique).
    document.querySelectorAll("details.desc[data-id]").forEach((dd) => {
      if (dd.dataset.branche) return; dd.dataset.branche = "1";
      // Repli : le titre reste cliquable (« Réduire » une fois ouvert) ; un clic sur le texte déplié le referme aussi.
      dd.querySelector(".desc-txt").addEventListener("click", () => { dd.open = false; });
      dd.addEventListener("toggle", async () => {
        if (!dd.open || dd.dataset.plein) return;
        const i = IX.byId.get(dd.dataset.id), r = i === undefined ? null : IX.recs[i]; if (!r || r.k !== "dn") return;
        const d = await detailsDe(r); if (d && d.description) { dd.querySelector(".desc-txt").textContent = d.description; dd.dataset.plein = "1"; }
      });
    });
  }
  let BLOCS_N = 0;
  async function remplirContactsDemarches() {
    const n = ++BLOCS_N; BLOCS_PRETS = false;
    const blocs = [...document.querySelectorAll(".contact-dem[data-id]")];
    for (const el of blocs) {
      const i = IX.byId.get(el.dataset.id), r = i === undefined ? null : IX.recs[i]; if (!r) continue;
      const A = await contactsPublies(r); if (n !== BLOCS_N) return;
      if (!A.lignes.length) { el.innerHTML = ""; continue; }
      let h = `<p class="contact-l">${ICO_HTML("building")}<span>${A.compact || A.lignes.join("")}</span></p>`;
      if (SANS_API && (A.pt || COMMUNE)) h += `<a class="voir-carte" href="${esc(lienCarte(r.id))}" target="_blank" rel="noopener" data-carte-id="${esc(r.id)}">Voir sur la carte<span class="sr-only"> (nouvel onglet)</span></a>`;
      else if (!SANS_API && A.pt) h += `<button type="button" class="voir-carte" aria-expanded="false">Voir sur la carte</button><div class="carte-dem" hidden><div class="carte-map" role="region" aria-label="${esc("Carte : " + A.pt.nom)}"></div><div class="carte-leg"></div>`
        + `<p class="ou-src">Fond&nbsp;: Plan IGN (Géoplateforme) · adresse publiée sur Démarche Numérique, géocodée par la Géoplateforme · <a href="${esc((window.FORM_COMMENT_URL || "trouver-sa-demarche-comment.html") + "#lieux")}">Notes</a></p></div>`;
      el.innerHTML = h;
      const bt = el.querySelector("button.voir-carte"), lien = el.querySelector("a.voir-carte");
      if (bt) bt.addEventListener("click", () => {
        const bloc = el.querySelector(".carte-dem"), ouvrir = bloc.hidden; bloc.hidden = !ouvrir;
        bt.setAttribute("aria-expanded", String(ouvrir)); bt.textContent = ouvrir ? "Masquer la carte" : "Voir sur la carte";
        if (ouvrir) { dessinerDans(bloc.querySelector(".carte-map"), [A.pt, ...(COMMUNE ? LIEUX.fs : [])], COMMUNE); bloc.scrollIntoView({ block: "nearest" }); }
      });
      if (lien) armerLienCarte(lien);
    }
    // Lien profond : la carte du bloc de « Votre démarche » si son service a un point, sinon celle de « Contacts utiles ».
    BLOCS_PRETS = true;
    const b0 = document.querySelector("#carte-demarche .contact-dem button.voir-carte");
    if (OUVRIR_CARTE && b0) { OUVRIR_CARTE = false; b0.click(); } else if (OUVRIR_CARTE) majCarte();
  }
  function majOu() { const el = $("carte-ou"); el.hidden = !!window.REPONSE_SEULE || !!window.MAIRIE_DEMANDEE || !["ou-service", "ccas-ou", "fs-aide"].some((id) => $(id) && $(id).innerHTML.trim()); }

  // ---------- Pastille de lieu, sous la question. Un lieu reconnu dans la phrase est proposé, jamais imposé comme filtre ;
  // s'il désigne une seule commune, il sert à « Où aller ». Un code postal saisi prime.
  // Champ « code postal » sous la question : seul endroit où il est demandé (guichet de la commune, carte).
  const CHAMP_CP = (texte) => `<label class="meta" for="cp-res">${texte}</label> <input id="cp-res" class="cp-res" inputmode="numeric" autocomplete="postal-code" maxlength="5" placeholder="code postal">`;
  function brancherCp() {
    const c2 = $("cp-res"); if (!c2) return;
    c2.addEventListener("input", () => { cp.value = c2.value.replace(/\D/g, "").slice(0, 5); cp.dispatchEvent(new Event("input"));
      if (cp.value.length === 5) setTimeout(() => { if (COMMUNE) relancer(); }, 1500); });
  }
  function pastille() {
    const el = $("rep-pastille"); el.className = "pastilles"; el.innerHTML = "";
    if (!reponseAffichee() || !Moteur.lieux || window.REPONSE_SEULE) return;
    const changer = ` · <button type="button" class="lien-changer" id="lieu-changer">changer</button>`;
    const brancherChanger = () => { const ch = $("lieu-changer"); if (ch) ch.addEventListener("click", () => { ouvrirFiltres(); vueAccueilFiltres(); }); };
    // Démarches locales sans territoire connu (window.DEMANDER_LIEU, donné par la page) : la question du lieu d'abord.
    if (window.DEMANDER_LIEU && !$("dep").value && (!COMMUNE || COMMUNE.devine)) {
      el.className = "";
      // Démarche préfectorale ou départementale : le département seul, puis une ligne par département qui la propose en ligne.
      const D = window.DEPS_EN_LIGNE || [];
      if (D.length) {
        const Da = D.slice().sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
        const ligne = (d) => `<li><a href="${esc(d.url)}" target="_blank" rel="noopener" title="${esc(d.titre)}">${esc(d.nom)}</a></li>`;
        const intro = (window.DEPS_TITRE ? esc(window.DEPS_TITRE) + ", en ligne" : "En ligne") + ` dans ${D.length === 1 ? "1 département" : D.length + " départements"}&nbsp;:`;
        el.innerHTML = `<div class="question-lieu"><label for="dep-res"><b>${esc(window.DEMANDER_LIEU)}</b></label><select id="dep-res">${$("dep").innerHTML}</select>`
          + `<p class="meta">${intro}</p><ul class="deps-en-ligne">${Da.slice(0, 8).map(ligne).join("")}</ul>`
          + (D.length > 8 ? `<details><summary>Les ${D.length - 8} autres départements</summary><ul class="deps-en-ligne">${Da.slice(8).map(ligne).join("")}</ul></details>` : "") + `</div>`;
        $("dep-res").value = "";
        $("dep-res").addEventListener("change", () => { $("dep").value = $("dep-res").value; if ($("dep").value) relancer(); });
        return;
      }
      if (SANS_API || sousEncart()) {
        el.innerHTML = `<div class="question-lieu"><label for="dep-res"><b>${esc(window.DEMANDER_LIEU)}</b></label><select id="dep-res">${$("dep").innerHTML}</select></div>`;
        $("dep-res").value = "";
        $("dep-res").addEventListener("change", () => { $("dep").value = $("dep-res").value; if ($("dep").value) relancer(); });
      } else {
        el.innerHTML = `<div class="question-lieu"><label for="cp-res"><b>${esc(window.DEMANDER_LIEU)}</b></label><div class="row"><input id="cp-res" class="cp-res" inputmode="numeric" autocomplete="postal-code" maxlength="5" placeholder="code postal"> <span class="meta">ou</span> <select id="dep-res" aria-label="Votre département">${$("dep").innerHTML}</select></div></div>`;
        $("dep-res").value = "";
        $("dep-res").addEventListener("change", () => { $("dep").value = $("dep-res").value; if ($("dep").value) relancer(); });
        brancherCp();
      }
      return;
    }
    if (COMMUNE && !COMMUNE.devine) {
      el.innerHTML = `<span class="meta">Résultats adaptés à</span> <span class="pastille pastille-fixe">${esc(COMMUNE.nom)} (${esc(COMMUNE.dep)})</span>${changer}`;
      brancherChanger(); return;
    }
    const A = Moteur.lieux($("q").value), L = A.lieux[0];
    // Région choisie (clic sur « Bretagne ? ») : la pastille dit que les résultats sont limités, et permet de retirer le filtre.
    if (Moteur.region) {
      el.innerHTML = `<span class="meta">Résultats limités à la région</span> <span class="pastille pastille-fixe">${esc(Moteur.region.nom)}</span> · <button type="button" class="lien-changer" id="region-retirer">retirer</button>`;
      $("region-retirer").addEventListener("click", () => { Moteur.region = null; relancer(); });
      return;
    }
    // Région reconnue dans la phrase, sans commune ni département : pastille « Bretagne ? » ; un clic filtre sur ses départements.
    if (!L && A.regions && A.regions[0] && !$("dep").value) {
      const Rg = A.regions[0];
      el.innerHTML = `<span class="meta">Région repérée dans votre question&nbsp;:</span> <button type="button" class="pastille" id="region-choisir">${esc(Rg.nom)}&nbsp;?</button>`;
      $("region-choisir").addEventListener("click", () => { Moteur.region = { nom: Rg.nom, deps: Rg.deps }; relancer(); });
      return;
    }
    // Carte d'identité, passeport en tête : la commune n'est pas demandée (la mairie se choisit ensuite, sur la carte de l'ANTS).
    const tete = (window.CARTES_TETE || [])[0];
    if (!L && tete && Moteur.titreIdentite && Moteur.titreIdentite(tete)) return;
    // « Vos démarches » dont aucune ligne n'a besoin d'un lieu (opposition bancaire, titres d'identité…) : pas de code postal demandé.
    if (!L && window.BESOINS_SANS_LIEU) return;
    if (!L) {
      // Département nommé dans la question (« Gironde ») et démarche de la préfecture ou du département : rien à demander,
      // la préfecture est dans « Contacts utiles ».
      const dq = !$("dep").value && Moteur.departementConnu ? Moteur.departementConnu($("q").value, "") : "";
      const tete = LISTE.slice(0, 3)[0], g = tete && regle(tete);
      if (dq && (!g || (g.types || []).includes("prefecture") || (tete.k === "dn" && tete.dep))) {
        el.innerHTML = `<span class="meta">Département&nbsp;:</span> <span class="pastille pastille-fixe">${esc(DEPNAME[dq] || dq)} (${esc(dq)})</span>`
          + (SANS_API || sousEncart() ? "" : ` · ${CHAMP_CP("votre commune&nbsp;:")}`);
        brancherCp(); return;
      }
      // Démarche de la préfecture ou d'un département, sans département connu : c'est le département qui est demandé (liste,
      // ou « Votre département » de l'assistant), jamais la commune.
      if (!$("dep").value && tete && ((tete.k === "dn" && tete.dep) || (g && (g.types || []).includes("prefecture")))) return;
      // Ni code postal, ni département, ni lieu reconnu : les démarches d'un département sont rétrogradées (×0,8 dans le
      // moteur) ; la page invite à préciser la commune.
      if (!$("dep").value && sousEncart()) return;   // encart d'urgence : son bouton demande la commune
      if (!$("dep").value && SANS_API) {
        el.innerHTML = `<span class="meta">Précisez votre commune pour voir où aller.</span>`;
      } else if (!$("dep").value) {
        el.innerHTML = CHAMP_CP("Précisez votre commune pour voir où aller&nbsp;:"); brancherCp();
      } else if (COMMUNE === null) {
        el.innerHTML = `<span class="meta">Département choisi&nbsp;:</span> <span class="pastille pastille-fixe">${esc($("dep").value)} ${esc(DEPNAME[$("dep").value] || "")}</span>${changer}`
          + (SANS_API || sousEncart() ? "" : ` · ${CHAMP_CP("votre commune&nbsp;:")}`);
        brancherChanger(); brancherCp();
      }
      return;
    }
    // Lieu reconnu, sans département choisi : le moteur favorise déjà les démarches de son département (×1,3) ; la pastille le dit.
    const adapte = !$("dep").value;
    const boutons = L.candidats.map((c, i) => `<button type="button" class="pastille" data-i="${i}">${esc(c.nom)} (${esc(c.dep)})${adapte && !i ? "" : "&nbsp;?"}</button>`);
    el.innerHTML = adapte
      ? `<span class="meta">Résultats adaptés à</span> ${boutons[0]}${boutons.length > 1 ? ` <span class="meta">ou</span> ${boutons.slice(1).join(" ")}` : ""}${changer}`
      : `<span class="meta">Lieu repéré dans votre question&nbsp;:</span> ${boutons.join(" ")}`;
    el.querySelectorAll("button.pastille").forEach((b) => b.addEventListener("click", async () => {
      const c = await geo(L.candidats[+b.dataset.i]); if (!c) return;
      cp.value = ""; choix.hidden = true; poser(c); relancer();
    }));
    brancherChanger();
    // Une seule commune reconnue, sans code postal ni département choisi : elle sert à « Où aller », sans filtrer les résultats.
    if (adapte && L.candidats.length === 1 && (!COMMUNE || COMMUNE.devine) && (!COMMUNE || COMMUNE.code !== L.candidats[0].code)) {
      geo(L.candidats[0]).then((c) => { if (c && !COMMUNE) { c.devine = true; poser(c, true); } });
    }
  }
  const geo = (c) => CENTRES.has(c.code)
    ? Promise.resolve({ nom: c.nom, code: c.code, dep: c.dep, epci: "", lat: CENTRES.get(c.code)[0], lon: CENTRES.get(c.code)[1] })
    : SANS_API ? Promise.resolve(null) : json(`${GEO}/${encodeURIComponent(c.code)}?fields=nom,code,codeDepartement,codeEpci,centre&format=json`)
    .then((g) => ({ nom: g.nom, code: g.code, dep: g.codeDepartement, epci: g.codeEpci || "", lon: g.centre.coordinates[0], lat: g.centre.coordinates[1] })).catch(() => null);
  // « changer » : retour au champ, bloc « Préciser le public ou le lieu » ouvert, sur le code postal.
  function vueAccueilFiltres() { $("vue-reponse").hidden = true; $("vue-accueil").hidden = false; ouvrirFiltres(); const f = SANS_API ? $("dep") : cp; f.focus(); f.scrollIntoView({ block: "center" }); }

  function decorer() {
    if (typeof IX === "undefined" || !IX || !reponseAffichee()) return;
    pastille(); carteOu();
    serviceLocal($("ou-service"), COMMUNE); ccas($("ccas-ou")); franceServices($("fs-aide")); majOu(); contactsUtiles(); remplirContactsDemarches(); remplirDetails();
    if (window.majCherche) window.majCherche();
  }
  // Lieu posé (commune choisie, département, région) et lieu nommé dans la nouvelle phrase (décision du 11 décembre 2026) :
  // un lieu nommé qui ne correspond pas au lieu posé le remplace. Le lieu posé est retiré AVANT la recherche (le département
  // filtre le classement) ; le lieu de la phrase est ensuite proposé par la pastille, comme sur une page neuve. Une phrase sans
  // lieu garde le lieu posé. Sans API Géo (artefact), le lieu posé est le département seul.
  // Un lieu « nommé » est introduit (« à Lille », « en Gironde », « dans », « sur », « près de », « j'habite ») ou termine la
  // phrase (« carte grise Lille ») : un mot courant qui est aussi une commune (« refus don d'organes » : Don, 59) ne
  // remplace pas le lieu posé ; il reste une simple suggestion de la pastille, comme avant.
  const INTRODUIT = /(?:^| )(?:a|au|aux|en|dans|sur|vers|pres de|habite|de la ville de)$/;
  function lieuNomme(q, introduit) {   // introduit : seulement après « à », « j'habite »… (« par mon père » n'est pas Péré)
    if (!Moteur.lieux) return null;
    const N = Moteur.norm, w = N(q).split(" ").filter(Boolean), A = Moteur.lieux(q);
    const nomme = (mots) => { for (let i = 0; i + mots.length <= w.length; i++) if (mots.every((x, j) => w[i + j] === x)) {
      if ((!introduit && i + mots.length === w.length) || INTRODUIT.test(w.slice(Math.max(0, i - 4), i).join(" "))) return true; } return false; };
    const L = A.lieux.find((l) => nomme(l.mots));
    if (L) return { nom: L.candidats[0].nom, codes: L.candidats.map((c) => c.code), deps: L.candidats.map((c) => c.dep) };
    // Département : nom écrit avec sa majuscule (Moteur.departementConnu sans commune reconnue dans la phrase).
    const d = !A.lieux.length && Moteur.departementConnu ? Moteur.departementConnu(q, "") : "";
    if (d) return { codes: [], deps: [d] };
    if (A.regions && A.regions[0]) return { codes: [], deps: A.regions[0].deps || [], region: A.regions[0].nom };
    return null;
  }
  function viderLieu() {
    cp.value = ""; choix.hidden = true; if ($("commune-res")) $("commune-res").hidden = true;
    $("dep").value = ""; Moteur.region = null;
    COMMUNE = null; CP = ""; window.LIEU_CONNU = ""; etat.textContent = ""; majLiensCarte();
  }
  function lieuDeLaPhrase(q) {
    const n = lieuNomme(q || ""); if (!n) return;
    const dep = $("dep").value, posee = COMMUNE && !COMMUNE.devine ? COMMUNE : null;
    if (!posee && !dep && !Moteur.region) return;
    const garde = posee ? n.codes.includes(posee.code) || (!n.codes.length && n.deps.includes(posee.dep))
      : Moteur.region ? n.region === Moteur.region.nom || (!n.region && n.deps.every((d) => Moteur.region.deps.includes(d)))
      : n.deps.includes(dep);
    if (!garde) viderLieu();
  }
  // Avant toute recherche (champ principal « f », relance « ff ») : la phase de capture passe avant le gestionnaire de la page.
  document.addEventListener("submit", (ev) => {
    const id = ev.target && ev.target.id;
    if (id === "f") lieuDeLaPhrase($("q").value); else if (id === "ff") lieuDeLaPhrase($("fq").value);
  }, true);
  // « Nouvelle recherche » (et le nom du site) : tout revient à zéro, question, lieu, public et filtres.
  ["lien-nouvelle", "lien-accueil"].forEach((id) => { const a = $(id); if (a) a.addEventListener("click", () => {
    viderLieu(); if ($("pub")) $("pub").value = ""; const f = $("filtres"); if (f) f.open = false;
    window.DEMANDER_LIEU = ""; window.DEPS_EN_LIGNE = []; window.relancerReponse = null;
    const el = $("rep-pastille"); if (el) el.innerHTML = "";
  }); });
  // ---------- Lieux d'aide d'un encart d'urgence (décision du 26 décembre 2026) : le bouton ouvre le champ, « Chercher »
  // interroge l'Annuaire. Toujours les trois mêmes types, quel que soit l'encart : la requête ne dit pas la situation.
  // Pour chaque type, le lieu compétent pour la commune le plus proche de son centre.
  const TYPES_AIDE = [["commissariat_police", "commissariat"], ["gendarmerie", "gendarmerie"], ["cidf", "centre d'information sur les droits des femmes et des familles (CIDFF)"]];
  async function lieuxAide(c) {
    const ou = `code_insee_commune="${c.code}" AND code_type_service_local IN (${TYPES_AIDE.map(([t]) => `"${t}"`).join(",")})`;
    const comp = (await json(`${AN}api-lannuaire-administration-locale-competence-geographique/records?where=${encodeURIComponent(ou)}&select=code_type_service_local,id_service_local&limit=20`, true)).results;
    const parType = TYPES_AIDE.map(([t]) => comp.filter((x) => x.code_type_service_local === t).flatMap((x) => lit(x.id_service_local)));
    const ids = [...new Set(parType.flat())]; if (!ids.length) return [];
    const sv = (await json(`${AN}api-lannuaire-administration/records?where=${encodeURIComponent(ids.map((i) => `id="${i}"`).join(" OR "))}&select=id,nom,adresse,telephone,url_service_public,site_internet&limit=100`, true)).results;
    return parType.map((l) => l.map((i) => sv.find((s) => s.id === i)).filter(Boolean).map((s) => { const p = coordonnees(s); return { s, d: p.lat ? km(c.lat, c.lon, p.lat, p.lon) : Infinity }; }).sort((a, b) => a.d - b.d)[0]).filter(Boolean);
  }
  let AIDE_N = 0;
  const dire = (t) => { const e = $("urg-lieux-etat"); if (e) e.textContent = t; };
  function ouvrirLieuxAide(b) {
    const el = $("urg-lieux"), ouvrir = el.hidden; el.hidden = !ouvrir; b.setAttribute("aria-expanded", String(ouvrir)); if (!ouvrir) return;
    if (!el.innerHTML) {
      el.innerHTML = `<label for="urg-lieu">${SANS_API ? "Votre commune" : "Votre commune ou votre code postal"}</label><div class="urg-lieux-l"><input id="urg-lieu" type="text" autocomplete="off" maxlength="60"><button type="button" class="bouton" id="urg-lieux-go">Chercher</button></div>`
        + `<p class="urg-note">${SANS_API ? "Rien n'est envoyé&nbsp;: la page affiche des liens vers l'Annuaire de l'administration." : "Rien n'est envoyé avant ce clic. Votre commune est alors transmise à des services de l'État (API Géo, Annuaire de l'administration), jamais votre question."}</p>`
        + `<p class="urg-lieux-etat" id="urg-lieux-etat" role="status"></p><div id="urg-lieux-r"></div>`;
      // Lieu déjà connu (code postal saisi, commune de la question) : proposé dans le champ, jamais envoyé sans le clic.
      const L = reponseAffichee() ? lieuNomme($("q").value, true) : null;
      $("urg-lieu").value = (!SANS_API && CP) || (COMMUNE && !COMMUNE.devine ? COMMUNE.nom : (L && L.nom) || "");
    }
    $("urg-lieu").focus();
  }
  async function chercherLieuxAide() {
    const n = ++AIDE_N, v = $("urg-lieu").value.trim(), r = $("urg-lieux-r"); r.innerHTML = ""; if (!v) { dire("Indiquez votre commune."); return; }
    let l;
    if (/^[\d\s]+$/.test(v)) {
      const code = v.replace(/\s/g, "");
      if (SANS_API) { dire("Indiquez le nom de votre commune."); return; }
      if (code.length !== 5) { dire("Un code postal a cinq chiffres."); return; }
      dire("Recherche…");
      try { l = await communesDuCp(code, true); } catch (e) { if (n === AIDE_N) dire("Le code postal ne peut pas être vérifié pour l'instant. Indiquez le nom de votre commune."); return; }
      if (n !== AIDE_N) return;
      if (!l.length) { dire("Aucune commune pour ce code postal."); return; }
    } else {
      if (!NOMS.size) { dire("Recherche…"); await COMMUNES_PRETES; if (n !== AIDE_N) return; }
      if (!NOMS.size) { dire(SANS_API ? "La liste des communes n'a pas pu être chargée." : "La liste des communes n'a pas pu être chargée. Indiquez votre code postal."); return; }
      const N = Moteur.norm(v).trim(); l = (NOMS.get(N) || NOMS.get(N.replace(/\bst\b/g, "saint").replace(/\bste\b/g, "sainte")) || []).slice().sort((a, b) => b.pop - a.pop);
      if (!l.length) { dire(SANS_API ? "Commune non trouvée. Vérifiez son nom." : "Commune non trouvée. Vérifiez son nom, ou indiquez votre code postal."); return; }
      if (!SANS_API && l.length === 1 && PLM.has(l[0].code)) { dire(`Pour ${l[0].nom}, indiquez votre code postal.`); return; }
    }
    if (l.length === 1) { montrerLieuxAide(l[0], n); return; }
    dire("Plusieurs communes : choisissez la vôtre.");
    r.innerHTML = `<div class="urg-choix">${l.map((c, i) => `<button type="button" class="pastille" data-i="${i}">${esc(c.nom)} (${esc(c.dep)})</button>`).join("")}</div>`;
    r.querySelectorAll("button.pastille").forEach((b) => b.addEventListener("click", () => montrerLieuxAide(l[+b.dataset.i], ++AIDE_N)));
  }
  async function montrerLieuxAide(c, n) {
    const r = $("urg-lieux-r"), nom = `${c.nom} (${c.dep})`; r.innerHTML = "";
    const liens = (T) => `<ul>${T.map(([, t]) => `<li><a href="${esc(lienAnnuaireUrl(c, t.replace(/.*\((\w+)\)$/, "$1")))}" target="_blank" rel="noopener">${esc(t[0].toUpperCase() + t.slice(1))}</a><span class="adr">recherche sur l'Annuaire de l'administration</span></li>`).join("")}</ul>`;
    if (SANS_API) { dire(`Pour ${nom} :`); r.innerHTML = liens(TYPES_AIDE); return; }
    dire("Recherche…");
    let l; try { l = await lieuxAide(c); } catch (e) { l = null; }
    if (n !== AIDE_N || !r.isConnected) return;
    if (!l || !l.length) { dire(l ? `Aucun lieu trouvé pour ${nom}. Cherchez sur l'Annuaire :` : "L'Annuaire de l'administration ne répond pas. Vous pouvez y chercher vous-même :"); r.innerHTML = liens(TYPES_AIDE); return; }
    dire(`Pour ${nom} :`);
    const ligne = ({ s, d }) => { const x = Moteur.contactAnnuaire(s), dist = d < Infinity ? `à ${d.toLocaleString("fr-FR", { maximumFractionDigits: 1 })}&nbsp;km` : "";
      return `<li>${x.site ? `<a href="${esc(x.site)}" target="_blank" rel="noopener">${esc(x.nom)}</a>` : esc(x.nom)}<span class="adr">${[esc(x.adresse), dist].filter(Boolean).join(", ")}</span>${/\d/.test(x.tel) ? `<a href="tel:${esc(x.tel.replace(/[^\d+]/g, ""))}">${esc(x.tel)}</a>` : ""}</li>`; };
    r.innerHTML = `<ul>${l.map(ligne).join("")}</ul>`
      + `<p class="urg-note">Distances à vol d'oiseau, depuis le centre de la commune. Source&nbsp;: Annuaire de l'administration (DILA).</p>`;
  }
  document.addEventListener("click", (ev) => {
    const b = ev.target.closest && ev.target.closest("#urg-lieux-ouvrir"); if (b) { ouvrirLieuxAide(b); return; }
    if (ev.target.closest && ev.target.closest("#urg-lieux-go")) chercherLieuxAide();
  });
  document.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && ev.target.id === "urg-lieu") { ev.preventDefault(); chercherLieuxAide(); } });
  const afficher = afficherResultats;
  afficherResultats = function (liste, q, ...suite) {
    // Une commune devinée dans une question précédente ne vaut pas pour la suivante.
    if (COMMUNE && COMMUNE.devine) { COMMUNE = null; window.LIEU_CONNU = ""; }
    LISTE = liste || []; afficher(liste, q, ...suite);
    // Cinq questions enchaînées = cinq pages neuves : une carte que la nouvelle réponse masque est vidée (elle est redessinée en
    // entier quand elle s'affiche). Sinon ses [data-id] de la réponse précédente restaient dans la page, et « Où aller »
    // (affichee, tête des régimes), les contacts et les détails les lisaient encore.
    for (const id of ["carte-demarche", "carte-aussi", "carte-comprendre", "carte-possibles"]) { const el = $(id); if (el && el.hidden) el.innerHTML = ""; }
    decorer();
  };
})();
