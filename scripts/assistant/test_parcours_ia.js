#!/usr/bin/env node
// Parcours entre la réponse de l'assistant et la recherche simple, sur la même question (consigne du 30 novembre).
//
//   node scripts/assistant/test_parcours_ia.js
//
// Sans assistant, ce parcours n'est jamais exercé : le test simule l'assistant (window.claude.use renvoie une fonction
// « sample » factice, qui cite une démarche), dans Chrome sans interface (protocole DevTools), sur la page du dépôt servie
// par un petit serveur local. Vérifie :
//   P1 réponse de l'assistant (origine « citee ») : « Voir la recherche simple, sans IA » est affiché ;
//   P2 un clic donne la recherche simple de la question initiale, sans repasser par l'accueil ;
//   P3 sous la recherche simple, « Demander à l'assistant » ; un clic redemande à l'assistant la même question ;
//   P4 sans assistant, aucun de ces liens ;
//   P5 aucune exception JavaScript ;
//   P6 version avec assistant (FORM_SANS_API) : « Voir sur la carte » porte son lien profond complet dans href dès le rendu,
//      sans clic (#d=<démarche>) ; P7 avec une commune (code postal 44000, API Géo), il porte aussi &c=<code commune>&cp=44000 ;
//   P8 à P11 France services (consigne du 1er décembre 2026) : version avec assistant, département seul → invitation à dire sa
//      commune dans la question ; commune dans la question (démarche locale en ligne, démarche nationale) → France services dans
//      « Où aller » et liens « Voir sur la carte » en #d=…&c=… ; page FORM sans commune → invitation, un seul champ code postal.
//   P13 à P17 forme de la réponse de l'assistant (consigne du 13 décembre 2026, volet 3), chacun avec son cas faux :
//      P13 réponse en puces → une liste (ul), pas des paragraphes ; P14 question finale après une liste : paragraphe à part, après
//      la liste ; P15 « Choix : … » après une liste : boutons des réponses proposées ; P16 une seule phrase : pas de liste à un
//      élément ; P17 consigne envoyée : règle de forme présente, et la consigne « PLUSIEURS BESOINS » (deux phrases, sans liste)
//      vient après elle et prime quand les deux s'appliquent.
//   P12 extraits Services Publics+ (consigne du 3 décembre 2026) : fiche DN-112653 (Raincy), repli fermé sous la vigilance, portée
//      « préfecture de la Seine-Saint-Denis », 44 px au moins ; un clic l'ouvre.
// Chrome : variable CHROME, sinon l'emplacement habituel (macOS) ou google-chrome / chromium dans le PATH. Node 22 ou plus
// (WebSocket intégré).
"use strict";
const { spawn, execFileSync } = require("child_process");
const fs = require("fs"), path = require("path"), http = require("http"), os = require("os");
const RACINE = path.join(__dirname, "..", "..");
const TYPES = { ".html": "text/html; charset=utf-8", ".json": "application/json", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml", ".png": "image/png" };
const att = (ms) => new Promise((r) => setTimeout(r, ms));
let echecs = 0;
const verifie = (nom, ok, detail = "") => { console.log((ok ? "OK      " : "ÉCHEC   ") + nom + (!ok && detail ? " — " + detail : "")); if (!ok) echecs++; };

function chrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const mac = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
  if (fs.existsSync(mac)) return mac;
  for (const n of ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"]) {
    try { return execFileSync("which", [n]).toString().trim(); } catch (e) { /* suivant */ }
  }
  return null;
}

// Assistant simulé : cite la démarche des troubles urbains ; compte ses appels. window.__reponse remplace son texte (P13 à P17),
// window.__consigne garde le premier message reçu (consigne de la page).
const STUB = `window.__appels = 0; window.claude = { use: async () => async (history, opts) => { window.__appels++;
  if (!window.__consigne) window.__consigne = history[0] && history[0].content;
  const t = window.__reponse || "Pour cette aide, faites la démarche [[DN-161645|Aide pour les petites entreprises]].";
  if (opts && opts.onText) opts.onText({ text: t }); return { text: t }; } };`;

async function session(port, url, avecAssistant, sansApi) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "parcours-ia-"));
  const cport = 9500 + Math.floor(Math.random() * 400);
  const ch = spawn(chrome(), ["--headless=new", "--disable-gpu", "--no-sandbox", "--remote-debugging-port=" + cport, "--user-data-dir=" + dir, "about:blank"], { stdio: "ignore" });
  let cible; for (let i = 0; i < 80 && !cible; i++) { await att(250); try { cible = (await (await fetch(`http://127.0.0.1:${cport}/json`)).json()).find((t) => t.type === "page"); } catch (e) { /* attente */ } }
  const ws = new WebSocket(cible.webSocketDebuggerUrl); let id = 0; const A = new Map(), exceptions = [];
  ws.onmessage = (m) => { const d = JSON.parse(m.data);
    if (d.method === "Runtime.exceptionThrown") exceptions.push(((d.params.exceptionDetails.exception || {}).description || d.params.exceptionDetails.text || "").split("\n")[0]);
    if (d.id && A.has(d.id)) { A.get(d.id)(d.result); A.delete(d.id); } };
  await new Promise((r) => (ws.onopen = r));
  const cmd = (method, params = {}) => new Promise((r) => { const i = ++id; A.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const ev = async (e) => ((await cmd("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true })).result || {}).value;
  await cmd("Runtime.enable"); await cmd("Page.enable");
  if (avecAssistant) await cmd("Page.addScriptToEvaluateOnNewDocument", { source: STUB });
  if (sansApi) await cmd("Page.addScriptToEvaluateOnNewDocument", { source: "window.FORM_SANS_API = true;" });
  await cmd("Page.navigate", { url });
  for (let i = 0; i < 80 && !(await ev(`!!document.getElementById("chercher") && !document.getElementById("chercher").disabled`)); i++) await att(250);
  const fin = () => { ws.close(); ch.kill(); try { fs.rmSync(dir, { recursive: true, force: true }); } catch (e) { /* rien */ } };
  return { ev, exceptions, fin };
}
const ETAT = `JSON.stringify({ origine: window.ORIGINE_RESULTATS, reponse: !document.getElementById("vue-reponse").hidden,
  accueil: !document.getElementById("vue-accueil").hidden, autre: document.getElementById("autre-mode").hidden ? "" : document.getElementById("autre-mode").innerText.trim(),
  q: document.getElementById("q").value, ia: !!document.querySelector("#rep-texte .texte-ia"), appels: window.__appels || 0 })`;

(async () => {
  if (!chrome()) { console.log("Chrome introuvable (variable CHROME) : parcours non testé."); process.exit(1); }
  if (typeof WebSocket === "undefined") { console.log("Node 22 ou plus requis (WebSocket intégré)."); process.exit(1); }
  const serveur = http.createServer((req, res) => {
    const f = path.join(RACINE, decodeURIComponent(req.url.split("?")[0]));
    if (!f.startsWith(RACINE) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "Content-Type": TYPES[path.extname(f)] || "application/octet-stream" }); fs.createReadStream(f).pipe(res);
  }).listen(0, "127.0.0.1");
  await new Promise((r) => serveur.on("listening", r));
  const url = `http://127.0.0.1:${serveur.address().port}/trouver-sa-demarche.html`, Q = "aide pour les commerces après les troubles urbains";
  setTimeout(() => { console.log("DÉLAI dépassé"); process.exit(3); }, 150000);

  const S = await session(serveur.address().port, url, true);
  await S.ev(`(()=>{ const q=document.getElementById("q"); q.value=${JSON.stringify(Q)}; document.getElementById("f").requestSubmit(); })()`); await att(4000);
  let e = JSON.parse(await S.ev(ETAT));
  verifie("P1 réponse de l'assistant (origine « citee ») : « Voir la recherche simple, sans IA » affiché", e.origine === "citee" && e.ia && e.autre === "Voir la recherche simple, sans IA" && e.appels === 1, JSON.stringify(e));
  await S.ev(`document.getElementById("vers-simple").click()`); await att(3000);
  e = JSON.parse(await S.ev(ETAT));
  verifie("P2 un clic donne la recherche simple de la même question, sans repasser par l'accueil", e.origine === "simple" && e.reponse && !e.accueil && e.q === Q && !e.ia && e.appels === 1, JSON.stringify(e));
  verifie("P3a sous la recherche simple, « Demander à l'assistant »", e.autre === "Demander à l'assistant", JSON.stringify(e));
  await S.ev(`document.getElementById("vers-ia").click()`); await att(4000);
  e = JSON.parse(await S.ev(ETAT));
  verifie("P3b un clic redemande à l'assistant la même question", e.origine === "citee" && e.ia && e.appels === 2 && e.autre === "Voir la recherche simple, sans IA", JSON.stringify(e));
  const exA = S.exceptions.slice(); S.fin();

  // P13 à P17 : forme de la réponse de l'assistant. Chaque détecteur est d'abord appliqué à la bonne réponse, puis à son cas faux.
  const F = await session(serveur.address().port, url, true);
  const repondre = async (texte, q) => { await F.ev(`(()=>{ window.__reponse = ${JSON.stringify(texte)}; window.__consigne = null; const a = document.getElementById("lien-nouvelle"); if (a && !a.hidden) a.click(); })()`);
    await att(300); await F.ev(`(()=>{ const q=document.getElementById("q"); q.value=${JSON.stringify(q || Q)}; document.getElementById("f").requestSubmit(); })()`); await att(3500);
    return JSON.parse(await F.ev(`(()=>{ const t=document.querySelector("#rep-texte .texte-ia"); if (!t) return "null"; const k=[...t.children];
      return JSON.stringify({ balises: k.map((e)=>e.tagName), li: [...t.querySelectorAll("li")].map((e)=>e.textContent.trim()), p: [...t.querySelectorAll("p")].map((e)=>e.textContent.trim()),
        boutons: [...document.querySelectorAll("#rep-choix button")].map((b)=>b.textContent.trim()), texte: t.textContent }); })()`)); };
  const liste = (r, n) => !!r && r.balises.filter((b) => b === "UL").length === 1 && r.li.length === n && !r.p.some((x) => /^[-•*]\s/.test(x));
  const questionApres = (r) => !!r && r.balises.indexOf("UL") >= 0 && r.balises.lastIndexOf("P") > r.balises.indexOf("UL") && /\?$/.test(r.p[r.p.length - 1]) && !r.li.some((x) => /\?$/.test(x));
  const choixLu = (r, attendus) => !!r && JSON.stringify(r.boutons) === JSON.stringify(attendus) && !/Choix\s*:/.test(r.texte);
  const sansListe = (r) => !!r && !r.balises.includes("UL") && r.p.length >= 1;
  const R13 = "Pour cette aide, la demande se fait en ligne.\n- Faites la demande sur [[DN-161645|la démarche en ligne]]\n- Préparez vos justificatifs de pertes\n- Vérifiez les conditions dans la fiche";
  let a = await repondre(R13), b = await repondre(R13.replace(/\n- /g, " - "));
  verifie("P13 réponse en puces : une liste (ul) de 3 lignes, pas des paragraphes ; cas faux (puces sur une seule ligne) refusé", liste(a, 3) && !liste(b, 3), JSON.stringify({ a, b }).slice(0, 400));
  const R14 = "Pour cette aide, la demande se fait en ligne.\n- Faites la demande sur [[DN-161645|la démarche en ligne]]\n- Préparez vos justificatifs de pertes\nVotre entreprise a-t-elle moins de 10 salariés ?\nChoix : Oui | Non | Pas encore";
  a = await repondre(R14); b = await repondre(R14.replace("\nVotre entreprise", "\n- Votre entreprise"));
  verifie("P14 question finale après une liste : paragraphe à part, après la liste ; cas faux (question écrite en puce) refusé", questionApres(a) && liste(a, 2) && !questionApres(b), JSON.stringify({ a, b }).slice(0, 400));
  const c = await repondre(R14.replace("\nChoix :", "\n- Choix :"));
  verifie("P15 « Choix : … » après une liste : trois boutons (Oui, Non, Pas encore), ligne retirée du texte ; cas faux (« - Choix : … ») refusé",
    choixLu(a, ["Oui", "Non", "Pas encore"]) && !choixLu(c, ["Oui", "Non", "Pas encore"]), JSON.stringify({ a: a && a.boutons, c: c && c.boutons }));
  const R16 = "Vous pouvez faire votre demande en ligne sur [[DN-161645|la démarche en ligne]].";
  a = await repondre(R16); b = await repondre("- " + R16);
  verifie("P16 une seule phrase : un paragraphe, pas de liste à un seul élément ; cas faux (une seule puce) refusé", sansListe(a) && !sansListe(b), JSON.stringify({ a, b }).slice(0, 300));
  await repondre(R16, "on m'a volé mon sac : carte bancaire et carte d'identité");
  const cons = (await F.ev("window.__consigne")) || "";
  const prime = (k) => { const f = k.indexOf("phrase d'accroche qui dit l'essentiel"), pb = k.indexOf("PLUSIEURS BESOINS", f + 1);
    return f > 0 && /4 lignes au plus/.test(k) && /une ou deux phrases, sans liste/.test(k) && pb > f && /consigne « PLUSIEURS BESOINS » s'ajoute à celle-ci, c'est elle qui s'applique/.test(k)
      && /Réponds en deux phrases au plus, sans liste/.test(k.slice(pb)); };
  const sansPriorite = cons.replace(/ Si la consigne « PLUSIEURS BESOINS »[^\n]*/, ""), sansBesoins = cons.slice(0, cons.indexOf("\n\nPLUSIEURS BESOINS"));
  verifie("P17 consigne envoyée (« on m'a volé mon sac : carte bancaire et carte d'identité », deux besoins) : règle de forme, puis « PLUSIEURS BESOINS » (deux phrases au plus, sans liste), qui prime ; cas faux (phrase de priorité retirée ; consigne des besoins absente) refusés",
    prime(cons) && !prime(sansPriorite) && !prime(sansBesoins), cons.slice(-600));
  exA.push(...F.exceptions); F.fin();

  const N = await session(serveur.address().port, url, false);
  await N.ev(`(()=>{ const q=document.getElementById("q"); q.value=${JSON.stringify(Q)}; document.getElementById("f").requestSubmit(); })()`); await att(3000);
  e = JSON.parse(await N.ev(ETAT));
  verifie("P4 sans assistant : recherche simple, aucun lien vers l'assistant", e.origine === "simple" && e.reponse && e.autre === "", JSON.stringify(e));
  const exN = N.exceptions.slice(); N.fin();
  const V = await session(serveur.address().port, url, false, true), LIENS = `JSON.stringify([...document.querySelectorAll("a.voir-carte")].map((a) => a.getAttribute("href")))`;
  await V.ev(`(()=>{ const q=document.getElementById("q"); q.value="comment obtenir la prime d'activité"; document.getElementById("f").requestSubmit(); })()`); await att(3500);
  const l1 = JSON.parse(await V.ev(LIENS) || "[]");
  verifie("P6 version avec assistant, sans clic : « Voir sur la carte » porte #d=<démarche> dans href dès le rendu", l1.length >= 1 && l1.every((h) => /trouver-sa-demarche\.html#d=(DN|SP)-[A-Z]?\d+$/.test(h)), JSON.stringify(l1));
  await V.ev(`(()=>{ const c=document.getElementById("cp"); c.value="44000"; c.dispatchEvent(new Event("input")); })()`);
  let l2 = []; for (let i = 0; i < 20 && !(l2.length && l2.every((h) => /&c=/.test(h))); i++) { await att(500); l2 = JSON.parse(await V.ev(LIENS) || "[]"); }
  if (/Nantes/.test(await V.ev(`document.getElementById("cp-etat").textContent`)))
    verifie("P7 avec une commune (44000), sans clic : href porte aussi &c=44109&cp=44000 (code postal saisi)", l2.length >= 1 && l2.every((h) => /#d=(DN|SP)-[A-Z]?\d+&c=44109&cp=44000$/.test(h)), JSON.stringify(l2));
  else console.log("        P7 API Géo injoignable : commune non posée, non vérifié");
  const exV = V.exceptions.slice(); V.fin();

  // France services, version avec assistant (FORM_SANS_API) : département seul, puis commune dans la question.
  const W = await session(serveur.address().port, url, false, true);
  const poserQ = (S, q, dep) => S.ev(`(()=>{ document.getElementById("dep").value=${JSON.stringify(dep)}; const q=document.getElementById("q"); q.value=${JSON.stringify(q)}; document.getElementById("f").requestSubmit(); })()`);
  const FSA = `JSON.stringify({ texte: (document.getElementById("fs-aide")||{}).innerText||"", classe: (document.getElementById("fs-aide")||{}).className||"",
    liens: [...document.querySelectorAll("a.voir-carte")].map((a) => a.getAttribute("href")), cp: document.querySelectorAll("input.cp-res").length })`;
  await poserQ(W, "déclaration de spectacle pyrotechnique", "11"); await att(3500);
  let f = JSON.parse(await W.ev(FSA));
  verifie("P8 version avec assistant, département seul (11), démarche en ligne : invitation discrète à dire sa commune dans la question",
    /Indiquez votre commune dans votre question/.test(f.texte) && f.classe === "fs-pied", JSON.stringify(f).slice(0, 300));
  await poserQ(W, "déclaration de spectacle pyrotechnique à Narbonne", ""); await att(4000);
  f = JSON.parse(await W.ev(FSA));
  verifie("P9 commune dans la question (« … à Narbonne », démarche locale en ligne) : France services dans « Où aller », liens en #d=…&c=11262",
    /France services/.test(f.texte) && !/Indiquez votre commune/.test(f.texte) && f.liens.length >= 1 && f.liens.every((h) => /#d=(DN|SP)-[A-Z]?\d+&c=11262$/.test(h)), JSON.stringify(f).slice(0, 400));
  await poserQ(W, "prime d'activité à Narbonne", ""); await att(4000);
  f = JSON.parse(await W.ev(FSA));
  verifie("P10 commune dans la question (« prime d'activité à Narbonne », démarche nationale) : France services, liens en #d=…&c=11262",
    /France services/.test(f.texte) && f.liens.length >= 1 && f.liens.every((h) => /#d=(DN|SP)-[A-Z]?\d+&c=11262$/.test(h)), JSON.stringify(f).slice(0, 400));
  const exW = W.exceptions.slice(); W.fin();
  const X = await session(serveur.address().port, url, false, false);
  await poserQ(X, "prime d'activité", ""); await att(3500);
  f = JSON.parse(await X.ev(FSA));
  verifie("P11 page FORM sans commune : invitation à saisir son code postal (France services sur la carte et dans la liste), un seul champ code postal sur la page",
    /Indiquez votre code postal pour voir les France services les plus proches/.test(f.texte) && f.cp === 1, JSON.stringify(f).slice(0, 300));
  const exX = X.exceptions.slice(); X.fin();
  // P12 extraits Services Publics+ (consigne du 3 décembre 2026) : fiche du Raincy (DN-112653, lien profond), « ? » ouvert,
  // repli « Voir … retours récents » fermé, portée « préfecture de la Seine-Saint-Denis » ; un clic l'ouvre.
  const Y = await session(serveur.address().port, url + "#d=DN-112653", false, false);
  const RS = `(()=>{ const q=[...document.querySelectorAll(".symb-q")].find((b)=>{ const d=document.getElementById(b.getAttribute("aria-controls")); return d&&d.querySelector(".retours-spp"); });
    if (!q) return JSON.stringify({ repli: false }); if (q.getAttribute("aria-expanded")!=="true") q.click();
    const d=document.getElementById(q.getAttribute("aria-controls")).querySelector(".retours-spp"), p=d.querySelector(".retours-portee");
    return JSON.stringify({ repli: true, ouvert: d.open, libelle: d.querySelector("summary").innerText.trim(), portee: p.textContent.trim(), visible: p.checkVisibility(),
      extraits: d.querySelectorAll("blockquote").length, hauteur: Math.round(d.querySelector("summary").getBoundingClientRect().height),
      signaler: (d.querySelector("a.retours-signaler") || {}).href || "" }); })()`;
  let y = {}; for (let i = 0; i < 20 && !y.repli; i++) { await att(500); y = JSON.parse(await Y.ev(RS)); }
  verifie("P12a fiche DN-112653 (Raincy) : repli « Voir … retours récents » sous la vigilance, fermé, portée « préfecture de la Seine-Saint-Denis », 44 px au moins",
    y.repli && !y.ouvert && /^Voir (un|deux|trois) retours? récents?$/.test(y.libelle) && /préfecture de la Seine-Saint-Denis/.test(y.portee) && !y.visible && y.hauteur >= 44, JSON.stringify(y));
  await Y.ev(`document.querySelector(".symb-det:not([hidden]) .retours-spp summary").click()`); await att(300);
  y = JSON.parse(await Y.ev(RS));
  verifie("P12b un clic ouvre le repli : portée visible, trois extraits et le lien « Signaler un extrait »", y.ouvert && y.visible && y.extraits === 3 && /signaler-extrait\.yml/.test(y.signaler), JSON.stringify(y));
  const exY = Y.exceptions.slice(); Y.fin(); exV.push(...exW, ...exX, ...exY);
  verifie("P5 aucune exception JavaScript", !exA.length && !exN.length && !exV.length, [...exA, ...exN, ...exV].join(" | "));
  serveur.close();
  console.log(echecs ? `${echecs} échec(s).` : "Parcours assistant ↔ recherche simple : tous les tests passent.");
  process.exit(echecs ? 1 : 0);
})();
