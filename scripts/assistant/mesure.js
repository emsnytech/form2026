#!/usr/bin/env node
// Mesure du classement sur les questions de référence : donnees/assistant/questions_reference.json (démarches les plus
// demandées) et, s'il existe, questions_reference_annuaire.json (recherches de l'Annuaire) ; un score par liste.
//
//   node scripts/assistant/mesure.js                      score du moteur actuel
//   node scripts/assistant/mesure.js --avant origin/main  score avant (moteur.js de cette révision git) et après,
//                                                         puis la liste des questions qui changent
//   node scripts/assistant/mesure.js --avant-fichier <moteur.js>   idem, avec un moteur.js sur disque
//   node scripts/assistant/mesure.js --liste              la liste, en Markdown, pour relecture (aucun calcul)
//   node scripts/assistant/mesure.js --index-avant origin/main   même moteur (l'actuel), index de cette révision git
//                                                         avant, index actuel après : l'effet d'une mise à jour des données
//   … --json                                              le résultat en JSON (scores et questions qui changent), pour
//                                                         scripts/compare_maj.py
//   node scripts/assistant/mesure.js --examen             échantillon d'examen humain (echantillon_examen de
//                                                         questions_reference.json) : réponse complète de chaque question
//   node scripts/assistant/mesure.js --historique         ajoute (ou remplace) le score du jour dans historique_mesure.json
//                                                         (date de l'export de l'index), puis affiche les 6 dernières valeurs
//
// Contrôle d'oracle (consigne du 1er décembre 2026) : une question dont aucune réponse acceptable n'existe plus dans l'index
// actuel est « à revoir » : ni juste ni manquée, hors du score (avant comme après) tant qu'elle n'est pas corrigée, et listée
// en tête. Famille (« famille » de chaque question) : « noyau » (démarches pérennes) ou « saison » (aides ponctuelles,
// événements) ; scores donnés par famille dans --json (compare_maj.py bloque sur une baisse du noyau, alerte sur la saison).
// Statut « en attente » : défaut connu dont la correction est prévue (champ « attente » : laquelle) ; mesurée et listée, hors du
// score tant que le statut reste.
//
// Juste : « Votre démarche » (Moteur.choisir) fait partie des réponses acceptables.
// Proche : pas juste, mais une réponse acceptable est dans les 3 premiers résultats (Moteur.search).
// Manqué : ni l'un ni l'autre.
"use strict";
const fs = require("fs"), path = require("path"), os = require("os"), { execFileSync } = require("child_process");
const RACINE = path.join(__dirname, "..", ".."), D = path.join(RACINE, "donnees", "assistant");
const lire = (f) => JSON.parse(fs.readFileSync(path.join(D, f), "utf8"));
const LISTES = ["questions_reference.json", "questions_reference_annuaire.json"].filter((f) => fs.existsSync(path.join(D, f)));
const R = lire("index.json"), COMMUNES = lire("communes.json");
let REF = lire(LISTES[0]);
const parId = new Map(R.map((r) => [r.id, r]));
const args = process.argv.slice(2), opt = (n) => { const i = args.indexOf(n); return i < 0 ? null : args[i + 1]; };
const libOpt = (o) => (o && (o.pub || o.dep) ? ` (${[o.pub, o.dep].filter(Boolean).join(", ")})` : "");

if (args.includes("--liste")) {
  REF = lire(opt("--liste") && opt("--liste").endsWith(".json") ? opt("--liste") : LISTES[0]);
  console.log("| # | Thème | Question | Réponses acceptables |\n|---|---|---|---|");
  REF.questions.forEach((x, i) => console.log(`| ${i + 1} | ${x.theme} | ${x.q}${libOpt(x.options)} | ${x.ok.map((id) =>
    `${id} ${(parId.get(id) || { t: "ABSENTE DE L'INDEX" }).t.replace(/\|/g, "/").slice(0, 70)}`).join(" ; ")} |`));
  process.exit(0);
}

function charger(f, recs) {
  delete require.cache[require.resolve(f)];
  const M = require(f);
  if (M.chargerSigles && fs.existsSync(path.join(D, "sigles.json"))) M.chargerSigles(lire("sigles.json"));   // avant l'index
  const ix = M.build(recs || R);
  M.chargerCommunes(COMMUNES);
  return [M, ix];
}
// Champ « attendu » (numéros et mairies, 27 décembre 2026), quand la bonne réponse n'est pas une « Votre démarche » :
// « aucune » : ni « Votre démarche » ni résultat ; « choix » : toutes les réponses dans les 3 premiers, sans « Votre démarche » ;
// « mairie » : la commune du champ « commune » (code INSEE) est reconnue, sans « Votre démarche ».
function juger(x, C, top) {
  const p = C.principal ? C.principal.id : "";
  if (x.attendu === "aucune") return !p && !top.length ? "juste" : "manqué";
  if (x.attendu === "mairie") return !p && C.mairie && C.mairie.code === x.commune ? "juste" : "manqué";
  if (x.attendu === "choix") { const l = x.ok.filter((id) => parId.has(id)); return !l.every((id) => top.includes(id)) ? "manqué" : p ? "proche" : "juste"; }
  return x.ok.includes(p) ? "juste" : top.some((id) => x.ok.includes(id)) ? "proche" : "manqué";
}
const CHARGES = new Map();
function mesurer(f, recs, cle) {
  const k = cle || f;
  if (!CHARGES.has(k)) CHARGES.set(k, charger(f, recs));
  const [M, ix] = CHARGES.get(k);
  return REF.questions.map((x) => {
    if (aRevoir(x)) return { etat: "à revoir", p: "", top: [] };
    if (enAttente(x)) { const o = x.options || {}, C = M.choisir(ix, x.q, { ...o, k: 20 }), top = M.search(ix, x.q, { ...o, k: 3 }).map((y) => y.r.id);
      const p = C.principal ? C.principal.id : ""; return { etat: "en attente", vrai: juger(x, C, top), p, top }; }
    const o = x.options || {}, C = M.choisir(ix, x.q, { ...o, k: 20 }), top = M.search(ix, x.q, { ...o, k: 3 }).map((y) => y.r.id);
    const p = C.principal ? C.principal.id : "";
    const etat = juger(x, C, top);
    return { etat, p, top };
  });
}
// Oracle : à revoir si aucune réponse acceptable n'existe dans l'index actuel.
const aRevoir = (x) => x.attendu !== "aucune" && x.attendu !== "mairie" && !x.ok.some((id) => parId.has(id));
// Question « en attente » (statut) : un défaut connu, dont la correction est prévue ; mesurée et listée, hors du score.
const enAttente = (x) => x.statut === "en attente";
const famille = (x) => x.famille || "noyau";
const compte = (res, fam) => { const l = res.filter((r, i) => r.etat !== "à revoir" && r.etat !== "en attente" && (!fam || famille(REF.questions[i]) === fam));
  return { juste: l.filter((r) => r.etat === "juste").length, proche: l.filter((r) => r.etat === "proche").length, total: l.length }; };
const parFamille = (res) => ({ noyau: compte(res, "noyau"), saison: compte(res, "saison") });
const ligneScore = (nom, c) => `| ${nom} | ${c.juste} / ${c.total} | ${c.juste + c.proche} / ${c.total} |`;
const titre = (id) => (id ? `${id} ${(parId.get(id) || { t: "" }).t.slice(0, 50)}` : "aucune");

if (args.includes("--examen")) {
  REF = lire(LISTES[0]);
  const ech = REF.echantillon_examen || [], res = mesurer(path.join(__dirname, "moteur.js"));
  console.log(`### Échantillon d'examen (${ech.length} questions du noyau, liste fixe)\n\n| Question | État | Votre démarche | 3 premiers |\n|---|---|---|---|`);
  for (const q of ech) {
    const i = REF.questions.findIndex((x) => x.q === q), r = i < 0 ? null : res[i];
    console.log(r ? `| ${q} | ${r.etat} | ${titre(r.p)} | ${r.top.map(titre).join(" ; ")} |` : `| ${q} | absente de la liste | | |`);
  }
  process.exit(0);
}
if (args.includes("--historique")) {
  const fh = path.join(D, "historique_mesure.json"), H = fs.existsSync(fh) ? JSON.parse(fs.readFileSync(fh, "utf8")) : { objet: "", mesures: [] };
  H.objet = "Historique des scores des questions de référence (scripts/assistant/mesure.js --historique, lancé à chaque mise à jour par maj.py) : une ligne par liste et par date de l'export de l'index ; juste, juste ou proche, total mesuré (hors questions à revoir), à revoir. Pour voir une dérive lente.";
  const date = lire("index_meta.json").date_export;
  for (const f of LISTES) {
    REF = lire(f); const res = mesurer(path.join(__dirname, "moteur.js")), c = compte(res);
    H.mesures = H.mesures.filter((m) => !(m.date === date && m.liste === f));
    H.mesures.push({ date, liste: f, juste: c.juste, juste_ou_proche: c.juste + c.proche, total: c.total, a_revoir: res.filter((r) => r.etat === "à revoir").length });
  }
  H.mesures.sort((a, b) => (a.date + a.liste).localeCompare(b.date + b.liste));
  fs.writeFileSync(fh, JSON.stringify(H, null, 1) + "\n");
  console.log(`historique_mesure.json : mesure du ${date} enregistrée.`);
  for (const f of LISTES) {
    console.log(`\n${f}\n\n| Date | Juste | Juste ou proche | Total | À revoir |\n|---|---|---|---|---|`);
    for (const m of H.mesures.filter((m) => m.liste === f).slice(-6)) console.log(`| ${m.date} | ${m.juste} | ${m.juste_ou_proche} | ${m.total} | ${m.a_revoir} |`);
  }
  process.exit(0);
}
let fAvant = opt("--avant-fichier"), tmp = null;
const rev = opt("--avant"), revIndex = opt("--index-avant"), JSON_SORTIE = args.includes("--json"), sortie = [];
const R_AVANT = revIndex ? JSON.parse(execFileSync("git", ["show", `${revIndex}:donnees/assistant/index.json`], { cwd: RACINE, maxBuffer: 1 << 30 }).toString("utf8")) : null;
const log = (...x) => { if (!JSON_SORTIE) console.log(...x); };
if (rev) {
  tmp = fs.mkdtempSync(path.join(os.tmpdir(), "mesure-"));
  fAvant = path.join(tmp, "moteur.js");
  fs.writeFileSync(fAvant, execFileSync("git", ["show", `${rev}:scripts/assistant/moteur.js`], { cwd: RACINE }));
}
for (const f of LISTES) {
REF = lire(f);
if (LISTES.length > 1) log(`\n### ${f}\n`);
if (REF.statut !== "validée") log(`> Liste de référence : statut « ${REF.statut} ».\n`);
const apres = mesurer(path.join(__dirname, "moteur.js"));
const revoir = REF.questions.filter(aRevoir);
if (revoir.length) {
  log(`**${revoir.length} question(s) à revoir** (aucune réponse acceptable dans l'index actuel ; hors du score) :\n`);
  for (const x of revoir) log(`- « ${x.q} » : ${x.ok.join(", ")} absente(s) de l'index`);
  log("");
}
const attente = REF.questions.map((x, i) => [x, apres[i]]).filter(([x]) => enAttente(x));
if (attente.length) {
  log(`**${attente.length} question(s) en attente** (défaut connu, correction prévue ; hors du score) :\n`);
  for (const [x, r] of attente) log(`- « ${x.q} » : ${r.vrai} · ${titre(r.p)} · 3 premiers ${r.top.join(" ")}${x.attente ? " — " + x.attente : ""}`);
  log("");
}
log("| Moteur | Juste (« Votre démarche ») | Juste ou proche (3 premiers) |\n|---|---|---|");
const comparer = !!(fAvant || R_AVANT);
if (!comparer) {
  log(ligneScore("actuel", compte(apres)));
  const m = REF.questions.map((x, i) => [x, apres[i]]).filter(([, r]) => r.etat !== "juste");
  log(`\n${m.length} questions pas justes :\n\n| Question | État | Votre démarche | 3 premiers |\n|---|---|---|---|`);
  for (const [x, r] of m) log(`| ${x.q}${libOpt(x.options)} | ${r.etat} | ${titre(r.p)} | ${r.top.join(" ")} |`);
  sortie.push({ liste: f, apres: compte(apres), total: compte(apres).total, familles: { apres: parFamille(apres) }, a_revoir: revoir.map((x) => ({ q: x.q, ok: x.ok })) });
} else {
  const avant = R_AVANT ? mesurer(path.join(__dirname, "moteur.js"), R_AVANT, "index-avant") : mesurer(fAvant);
  const nom = R_AVANT ? `avant (index de ${revIndex})` : `avant${rev ? ` (${rev})` : ""}`;
  log(ligneScore(nom, compte(avant)));
  log(ligneScore("après", compte(apres)));
  const ch = REF.questions.map((x, i) => [x, avant[i], apres[i]]).filter(([x, a, b]) => !aRevoir(x) && !enAttente(x) && (a.etat !== b.etat || a.p !== b.p));
  log(`\n${ch.length} questions changent :\n\n| Question | Avant | Après |\n|---|---|---|`);
  for (const [x, a, b] of ch) log(`| ${x.q}${libOpt(x.options)} | ${a.etat} · ${titre(a.p)} | ${b.etat} · ${titre(b.p)} |`);
  sortie.push({ liste: f, total: compte(apres).total, avant: compte(avant), apres: compte(apres),
    familles: { avant: parFamille(avant), apres: parFamille(apres) }, a_revoir: revoir.map((x) => ({ q: x.q, ok: x.ok })),
    changent: ch.map(([x, a, b]) => ({ q: x.q, famille: famille(x), avant: a.etat, apres: b.etat, p_avant: a.p, p_apres: b.p })) });
}
}
if (JSON_SORTIE) console.log(JSON.stringify(sortie));
if (tmp) fs.rmSync(tmp, { recursive: true, force: true });
