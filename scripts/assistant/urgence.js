// Encarts d'urgence (violences) de « Où faire sa démarche ? » (consigne violences, décision de l'éditeur du 25 décembre 2026).
// Source unique : assembler_page.py le recopie dans trouver-sa-demarche.html et dans la version avec assistant, précédé des
// données de donnees/assistant/urgences.json (const URGENCES_DONNEES) ; scripts/assistant/test_urgence.py l'exécute dans
// Chromium. Rien n'est chargé à part : l'encart s'affiche même si un fichier de données manque.
//
// Reconnaissance : la question telle qu'elle est tapée (minuscules, sans accents ni ponctuation), comparée mot à mot aux
// expressions de la liste de l'éditeur, sans correction orthographique ni autre traitement. Ordre : expressions neutres
// retirées ; texte institutionnel sans marque personnelle écarté ; viol ou agression sexuelle ; personne âgée (doute) ;
// conjoint qui frappe les enfants ou parent qui frappe l'autre (famille) ; parent auteur ; conjoint auteur ; enfant
// victime ; expressions directes ; proche témoin ; doute. En cas de doute
// (un mot de violence adressé à la personne, sans relation reconnue), l'encart « doute » s'affiche.
(function (racine) {
  "use strict";
  const DONNEES = typeof URGENCES_DONNEES !== "undefined" ? URGENCES_DONNEES : null;   // eslint-disable-line no-undef

  function norm(s) {
    return " " + String(s || "").toLowerCase().replace(/œ/g, "oe").replace(/æ/g, "ae").normalize("NFD").replace(/[̀-ͯ]/g, "")
      .replace(/[^a-z0-9]+/g, " ").trim() + " ";
  }
  const cite = (t, liste) => (liste || []).some((x) => t.includes(norm(x)));

  /** Situation reconnue dans la question : "viol", "viol_mineur", "famille", "enfant", "couple", "homme", "doute", ou "" (aucune). */
  function situation(q, R) {
    R = R || (DONNEES && DONNEES.reconnaissance); if (!R) return "";
    let t = norm(q);
    if (t.trim() === "") return "";
    // Expressions neutres (« mort violente », « force majeure », « bat le record »…) : retirées avant la comparaison.
    for (const n of R.neutres || []) t = t.split(norm(n)).join(" ");
    // Texte institutionnel sans marque personnelle (« subvention association lutte contre les violences ») : aucun encart.
    if (cite(t, R.institutionnel) && !cite(t, R.personnel)) return "";
    const age = t.match(/ j ai (\d{1,2}) ans /), mineur = cite(t, R.mineur) || (age && +age[1] < 18);
    // « Toucher » ne compte que si l'auteur est une personne (il, on, mon oncle, mon patron…).
    if (cite(t, R.viol) || (cite(t, R.toucher) && cite(t, R.toucher_auteur))) return mineur ? "viol_mineur" : "viol";
    const v0 = cite(t, R.violence);
    // « violence_relation » (me suit, me contrôle, m'oblige, crie dessus…) : seulement si un conjoint, un parent ou un proche
    // est nommé ; jamais avec le seul « me » (« mon médecin me suit »).
    const v = v0 || (cite(t, R.violence_relation) && (cite(t, R.auteur_couple) || cite(t, R.auteur_couple_feminin) || cite(t, R.auteur_parent) || cite(t, R.proche)));
    // Personne âgée (Ehpad, parent âgé) : encart « doute », jamais « enfant ».
    if (cite(t, R.age_direct) || (cite(t, R.age) && (v || cite(t, R.doute_direct)))) return "doute";
    // Un conjoint qui frappe les enfants, un parent qui frappe l'autre : 119 et 3919 dans le même encart.
    if (v && (R.famille || []).some(([a, b]) => cite(t, a) && cite(t, b))) return "famille";
    if (v && cite(t, R.auteur_parent)) return "enfant";
    if (v && cite(t, R.auteur_couple_feminin)) return "homme";
    if (v && cite(t, R.auteur_couple)) return "couple";
    if (cite(t, R.enfant_direct) || (cite(t, R.enfant_victime) && cite(t, R.enfant_subit))) return "enfant";
    if (cite(t, R.homme_direct)) return "homme";
    if (cite(t, R.couple_direct)) return "couple";
    if (v && cite(t, R.proche)) return "couple";
    if (cite(t, R.doute_direct) || (v0 && cite(t, R.pronom_victime))) return "doute";
    return "";
  }

  /** Enfant perdu (consigne « deuil », 26 décembre 2026) : "enfant" ou "bebe" (« j'ai perdu mon enfant » : décès ou enfant
   *  introuvable, les deux sens), "introuvable" (« mon fils a disparu », « je ne retrouve pas mon enfant »), ou "". */
  function perdu(q, P) {
    P = P || (DONNEES && DONNEES.enfant_perdu); if (!P) return "";
    const t = norm(q), alt = (l) => "(?:" + [...l].sort((a, b) => b.length - a.length).join("|") + ")";
    if (cite(t, P.hors_sujet)) return "";   // « ma fille a disparu de ma liste », « la carte de mon fils a disparu »
    const adj = "(?:(?:petit|petite|cher|chere|jeune|premier|premiere) )?", qui = `${alt(P.possessifs)} ${adj}`, tous = alt([...P.enfants, ...P.bebes]);
    const m = new RegExp(` (?:${alt(P.verbes)} ${alt(P.possessifs_perdu)} ${adj}|perte (?:de |d )${alt(P.possessifs_perdu)} ${adj})(${tous}) `).exec(t);
    if (m) return P.bebes.includes(m[1]) ? "bebe" : "enfant";
    if (cite(t, P.directes) || new RegExp(` disparition de ${qui}${tous} `).test(t)
      || new RegExp(` ${alt(P.cherche)} ${qui}${tous} `).test(t)
      || new RegExp(`(?<! de| du| d) ${qui}${tous} (?:[a-z0-9]+ ){0,4}${alt(P.absent)} `).test(t)) return "introuvable";
    return "";
  }

  /** Numéro d'urgence ou d'écoute saisi seul (« 3919 », « 39 19 », « le 116 006 », « appeler le 17 ») : ce numéro, ou "". Avec un
   *  autre mot (« cerfa 11511 », « démarche 119 », « 17 ans »), ce n'est pas un appel. */
  function numeroSeul(q, D) {
    D = D || DONNEES; const T = D && D.numero_seul; if (!T) return "";
    const m = /^(?:(?:appeler|appelez|appel|composer|composez) )?(?:(?:le|au|du) )?(?:(?:numero|n|no|tel|telephone) )?([0-9 ]+)$/.exec(norm(q).trim());
    const n = m ? m[1].replace(/ /g, "") : ""; return Object.prototype.hasOwnProperty.call(T.numeros, n) ? n : "";
  }
  /** HTML du bloc « numéro » (contenu de <section id="urgence">) : le service, son lien d'appel (SMS pour le 114) et la fiche source. */
  function htmlNumero(n, D) {
    D = D || DONNEES; const X = D && D.numero_seul && D.numero_seul.numeros[n]; if (!X) return ""; const N = D.numeros[n];
    return `<div class="perdu-partie"><h2 id="urg-titre">${esc(typo(X.titre))}</h2><ul class="perdu-num"><li><a class="bouton urg-num" href="${esc(N.lien)}" data-n="${esc(n)}"><span class="urg-txt"><span class="urg-lib">${esc(typo(N.libelle))}</span><span class="urg-note">${esc(typo(X.note))}</span></span></a></li></ul></div>`
      + `<p class="urg-source">${typo("Source : fiche officielle « ")}<a href="https://www.service-public.gouv.fr/particuliers/vosdroits/${esc(X.fiche.slice(3))}" target="_blank" rel="noopener" data-fiche="${esc(X.fiche)}">${esc(typo(D.numero_seul.fiches[X.fiche]))}</a>${typo(" » (service-public.gouv.fr, export du " + DATE_FR(D.date_export) + ").")}</p>`;
  }

  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // Typographie : espace insécable avant « ? » et à l'intérieur des guillemets.
  const typo = (s) => String(s).replace(/ ([?!:;])/g, " $1").replace(/« /g, "« ").replace(/ »/g, " »")
    // Horaires d'un seul tenant : « 15 h à 20 h 30 », « 9h à 20h ».
    .replace(/(\d) h\b/g, "$1\u00a0h").replace(/(\d\s?h) (?=\d{2}\b)/g, "$1\u00a0").replace(/(\d\s?h(?:\s\d{2})?) à (?=\d)/g, "$1\u00a0à\u00a0");
  const DATE_FR = (iso) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || ""); if (!m) return iso || "";
    const mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
    return (+m[3] === 1 ? "1er" : +m[3]) + " " + mois[+m[2] - 1] + " " + m[1]; };

  /** HTML de l'encart (contenu de <section id="urgence">), ou "" si la situation n'a pas d'encart. */
  function html(sit, D) {
    D = D || DONNEES; const E = D && D.encarts[sit]; if (!E) return "";
    const bouton = (b) => { const N = D.numeros[b.n], ext = /^https?:/.test(N.lien);
      return `<li><a class="bouton urg-num" href="${esc(N.lien)}"${ext ? ' target="_blank" rel="noopener"' : ""} data-n="${esc(b.n)}"><span class="urg-txt"><span class="urg-lib">${esc(typo(N.libelle))}</span>`
        + (b.note ? `<span class="urg-note">${esc(typo(b.note))}</span>` : "") + `</span></a></li>`; };
    // Fiches employées : la fiche de l'encart, puis celles d'où viennent les numéros, chacune une fois.
    const fiches = [E.fiche, ...E.danger.concat(E.parler).map((b) => b.fiche)].filter((f, i, a) => a.indexOf(f) === i);
    const lien = (f) => `<a href="https://www.service-public.gouv.fr/particuliers/vosdroits/${esc(f.slice(3))}" target="_blank" rel="noopener" data-fiche="${esc(f)}">${esc(typo("« " + D.fiches[f] + " »"))}</a>`;
    const traces = `<a class="urg-traces" href="${esc(D.traces)}" target="_blank" rel="noopener">Effacer mes traces</a>`;
    return `<div class="urg-haut"><h2 id="urg-titre">${esc(typo(E.titre))}</h2>`
      + `<div class="urg-discretion"><button type="button" class="bouton secondaire" id="urg-quitter">Quitter cette page</button><span class="urg-traces-haut">${traces}</span></div></div>`
      + `<div class="urg-parties"><div><h3>En danger maintenant</h3><ul>${E.danger.map(bouton).join("")}</ul></div>`
      + `<div><h3>Pour en parler</h3><ul>${E.parler.map(bouton).join("")}</ul></div></div>`
      // Lieux d'aide : rien n'est demandé à l'Annuaire ni à l'API Géo avant le clic (lieuxAide, ou_aller.js).
      + `<div class="urg-lieux-b"><button type="button" class="bouton secondaire" id="urg-lieux-ouvrir" aria-expanded="false" aria-controls="urg-lieux">Voir les lieux d'aide près de chez vous</button><div class="urg-lieux" id="urg-lieux" hidden></div></div>`
      + `<p class="urg-traces-bas">${traces}</p>`
      + `<p class="urg-source">${typo("Numéros et horaires repris des fiches officielles " + fiches.map(lien).join(", ")
        + " (service-public.gouv.fr, export du " + DATE_FR(D.date_export) + ").")}</p>`;
  }

  /** HTML du bloc « enfant » (contenu de <section id="urgence">) : une ou deux parties, dans l'ordre de la table. */
  function htmlPerdu(sens, D) {
    D = D || DONNEES; const P = D && D.enfant_perdu, ordre = P && P.parties[sens]; if (!ordre) return "";
    const lien = (f) => `<a href="https://www.service-public.gouv.fr/particuliers/vosdroits/${esc(f.slice(3))}" target="_blank" rel="noopener" data-fiche="${esc(f)}">${esc(typo(P.titres[f]))}</a>`;
    const num = (b) => `<li><a class="bouton urg-num" href="${esc(b.lien)}"><span class="urg-txt"><span class="urg-lib">${esc(typo(b.libelle))}</span><span class="urg-note">${esc(typo(b.note))}</span></span></a></li>`;
    const partie = (cle, i) => { const X = P[cle];
      return `<div class="perdu-partie"><h2${i ? "" : ' id="urg-titre"'}>${esc(typo(X.titre))}</h2>`
        + (X.numeros ? `<ul class="perdu-num">${X.numeros.map(num).join("")}</ul>` : "") + (X.phrase ? `<p>${esc(typo(X.phrase))}</p>` : "")
        + `<ul class="perdu-fiches">${X.fiches.map((f) => `<li>${lien(f)}${P.precisions[f] ? ` (${esc(P.precisions[f])})` : ""}</li>`).join("")}</ul></div>`; };
    return ordre.map(partie).join("") + `<p class="urg-source">${typo("Numéros repris de la fiche officielle « " + P.titres[P.chercher.fiches[0]] + " » (service-public.gouv.fr, vérifiée le " + DATE_FR(P.verifie) + ").")}</p>`;
  }

  /** « Quitter cette page » : vide la question et la réponse, puis remplace la page par un site neutre (location.replace :
   *  aucune entrée dans l'historique, « Précédent » ne ramène pas ici). */
  function quitter(doc) {
    doc = doc || document;
    for (const id of ["q", "fq"]) { const e = doc.getElementById(id); if (e) e.value = ""; }
    for (const id of ["vue-reponse", "urgence-accueil"]) { const v = doc.getElementById(id); if (v) v.innerHTML = ""; }
    doc.title = "";
    const url = (DONNEES && DONNEES.quitter) || "https://meteofrance.com/";
    (racine.__urgenceQuitter || ((u) => racine.location.replace(u)))(url);   // __urgenceQuitter : point d'observation du contrôle
  }

  const Urgence = { norm, situation, html, perdu, htmlPerdu, numeroSeul, htmlNumero, quitter, typo, donnees: () => DONNEES };
  if (typeof module !== "undefined" && module.exports) module.exports = Urgence; else racine.Urgence = Urgence;
})(typeof window !== "undefined" ? window : globalThis);
