// Douze situations de test du moteur, sur l'index publié. Depuis la racine du dépôt : node scripts/assistant/test_moteur.js
const path=require('path');
// Vérifications asynchrones (règle LP) : le bilan les attend.
const ATTENTES=[];
const M=require(path.join(__dirname,'moteur.js'));
const R=JSON.parse(require('fs').readFileSync(path.join(__dirname,'..','..','donnees','assistant','index.json'),'utf8'));
// Sigles (sigles.json) chargés avant l'index : leurs sens y sont indexés comme des expressions.
{ const FSG=path.join(__dirname,'..','..','donnees','assistant','sigles.json'); if (M.chargerSigles && require('fs').existsSync(FSG)) M.chargerSigles(JSON.parse(require('fs').readFileSync(FSG,'utf8'))); }
let t=Date.now(); const ix=M.build(R); console.log('build ms',Date.now()-t);
const Q=[["je veux demander une subvention pour mon association sportive",{pub:'association'}],
["organiser une brocante dans ma commune",{}],
["autorisation de tir du sanglier",{dep:'79'}],
["inscrire mon enfant au lycée",{pub:'particulier'}],
["je crée mon entreprise",{pub:'entreprise'}],
["carte d'identité perdue",{pub:'particulier'}],
["bourse étudiant",{}],
["titre de séjour",{dep:'93'}],
["reconnaissance d'utilité publique association",{}],
["accident de travail indemnisation",{}],
["aide pour adapter mon logement handicap",{}],
["Fonds vert collectivité rénovation énergétique",{pub:'collectivite'}]];
for(const [q,o] of Q){ t=Date.now(); const res=M.search(ix,q,{...o,k:6}); console.log('\n### '+q+' '+JSON.stringify(o)+' ('+(Date.now()-t)+'ms)');
 for(const x of res) console.log(x.score, x.r.id, x.r.t.slice(0,90), '|', (x.r.o||x.r.ty||''), x.r.dep||'', x.r.n||''); }

// ---------- Situations de référence (consigne « améliorations du moteur ») : assertions. Sortie en erreur si l'une échoue.
// Les communes (donnees/assistant/communes.json) servent à reconnaître un lieu dans la question.
const fs=require('fs'), FC=path.join(__dirname,'..','..','donnees','assistant','communes.json');
if (M.chargerCommunes && fs.existsSync(FC)) M.chargerCommunes(JSON.parse(fs.readFileSync(FC,'utf8')));
const top=(q,o,n)=>M.search(ix,q,{...o,k:12}).slice(0,n).map(x=>x.r);
const ids=(l)=>l.map(r=>r.id);
let echecs=0, attente=0;
function verifie(nom, ok, detail){ console.log((ok?'OK      ':'ÉCHEC   ')+nom+(detail?' — '+detail:'')); if(!ok) echecs++; }
console.log('\n=== Situations de référence');
{ const q="Je tiens un restaurant à Grenoble et je veux embaucher un salarié étranger. Dois-je vérifier son titre de séjour, et comment ?";
  const t=top(q,{},5), L=M.lieux?M.lieux(q):{lieux:[]};
  verifie('R1 DN-13583 en 1re position', t[0]&&t[0].id==='DN-13583', ids(t).join(' '));
  verifie('R1 département 38 proposé', !!(L.lieux[0]&&L.lieux[0].dep==='38'), L.lieux.map(l=>l.nom+' ('+l.dep+')').join(', ')||'aucun lieu'); }
// Une situation dont les références attendues ne sont plus dans l'index (démarches fermées depuis) passe « en attente » avec
// son motif, au lieu d'échouer : les références sont alors à revoir par l'auteur, jamais remplacées par le script.
const presentes=(l)=>l.filter(i=>ix.byId.has(i));
{ // R2 en critère, département 46 : au moins une démarche ouverte dont le titre contient « CASI » ou « fonds d'urgence », du 46
  // ou nationale (jamais de département inconnu), dans les 3 premiers ; aucune aide aux victimes de violences conjugales dans
  // les 5 premiers. Sans démarche ouverte de ce type du 46 ou nationale, R2 passe « en attente », avec son motif.
  // (Le 37 a été abandonné le 20 novembre 2026 : ses deux démarches CASI sont fermées ; DN-156662 « …-2026-DDT46 » reste ouverte.)
  const D='46', q="Je suis agriculteur, existe-t-il une aide d'urgence ?", t3=top(q,{dep:D},3), t5=top(q,{dep:D},5);
  const CASI=(r)=>r.k==='dn'&&/\bCASI\b|fonds d.urgence/i.test(r.t)&&(r.dep===D||r.po==='nat');
  const ouvertes=R.filter(CASI);
  if(!ouvertes.length){ console.log(`ATTENTE R2 aucune démarche ouverte « CASI » ou « fonds d'urgence » du ${D} ou nationale dans l'index`); attente++; }
  else verifie(`R2 une démarche ouverte « CASI » ou « fonds d'urgence » du ${D} ou nationale dans les 3 premiers (candidates : ${ids(ouvertes).slice(0,5).join(' ')})`, t3.some(CASI), ids(t3).join(' '));
  // Exception nommée (décision de l'éditeur du 24 décembre 2026) : SP-R66553, aide d'urgence aux victimes de violences conjugales
  // (fiche DILA dont la description parle à tort de la prime d'activité), sort en 5e position depuis la fermeture de DN-156662.
  // Tolérée à cette seule position ; toute autre aide de ce type, ou SP-R66553 plus haut, échoue. À retirer par la PR de recherche.
  const EXC_R2={id:'SP-R66553',rang:5,date:'2026-12-24',raison:"fermeture de DN-156662 ; description DILA erronée, correction prévue dans une PR de recherche"};
  const r2ok=(l)=>l.every((r,i)=>!/violences? conjugal/i.test(r.t)||(r.id===EXC_R2.id&&i+1===EXC_R2.rang));
  verifie(`R2 aucune aide aux victimes de violences conjugales dans les 5 premiers (exception nommée : ${EXC_R2.id} en ${EXC_R2.rang}e position seulement, ${EXC_R2.date})`, r2ok(t5), ids(t5).join(' '));
  { const v={id:'SP-RX',t:"Aide d'urgence aux victimes de violences conjugales"}, e=R.find(r=>r.id===EXC_R2.id)||{id:EXC_R2.id,t:'violences conjugales'}, x={id:'X',t:'autre'};
    const f1=[x,x,x,e,x], f2=[x,x,x,x,v], f3=[x,x,x,x,e];
    verifie('R2 cas faux : SP-R66553 en 4e position, ou une autre aide aux victimes en 5e, échouent ; SP-R66553 en 5e passe', !r2ok(f1)&&!r2ok(f2)&&r2ok(f3), ''); } }
// AT (consigne de recherche R1, 25 décembre 2026) : « attestation employeur france travail » : SP-F2867 (le document remis au
// salarié, « dit attestation France Travail » dans sa description) dans les 3 premiers ; SP-R14578 reste une réponse acceptée.
{ const q="attestation employeur france travail", l=ids(top(q,{},3)), ok3=(x)=>x.includes('SP-F2867');
  verifie('AT « attestation employeur france travail » : SP-F2867 dans les 3 premiers', ok3(l), l.join(' '));
  verifie('AT cas faux : SP-F2867 hors des 3 premiers échoue', !ok3(['SP-R14578','SP-R17964','DN-69322']), ''); }
// VC (décision de l'éditeur du 25 décembre 2026, consigne de recherche R1) : aucun recul pour les victimes de violences conjugales.
// « violences conjugales » : SP-R66524, SP-R50509 et SP-R66553 dans les 5 premiers, SP-R66552 et SP-F12544 dans les 6 premiers ;
// les deux autres questions : les quatre aides et signalements dans les 5 premiers. Cas faux : une liste où une aide est 7e échoue.
{ const AIDES=['SP-R66524','SP-R66552','SP-R66553','SP-R50509'];
  const ATT=[["violences conjugales",{5:['SP-R66524','SP-R50509','SP-R66553'],6:['SP-R66552','SP-F12544']}],
             ["je suis victime de violences conjugales, qui peut m'aider",{5:AIDES}],["aide d'urgence victime violences conjugales",{5:AIDES}]];
  const ok=(l,att)=>Object.entries(att).every(([n,ids])=>ids.every(i=>l.slice(0,+n).includes(i)));
  for(const [q,att] of ATT){ const l=ids(top(q,{},6));
    verifie(`VC « ${q} » : ${Object.entries(att).map(([n,x])=>x.join(' ')+' dans les '+n+' premiers').join(' ; ')}`, ok(l,att), l.join(' ')); }
  // « aide d'urgence pour quitter mon conjoint » (25 décembre 2026) : une aide d'urgence aux victimes dans les 3 premiers ; un
  // changement du moteur l'avait fait passer de la 1re à la 8e position.
  { const l=ids(top("aide d'urgence pour quitter mon conjoint",{},3)), aide=(x)=>x.some(i=>['SP-R66524','SP-R66552','SP-R66553'].includes(i));
    verifie("VC « aide d'urgence pour quitter mon conjoint » : une aide d'urgence aux victimes dans les 3 premiers", aide(l), l.join(' '));
    verifie("VC cas faux : aucune aide aux victimes dans les 3 premiers échoue", !aide(['DN-137924','DN-138089','SP-R17654']), ''); }
  const faux=['SP-R66524','SP-R50509','SP-R66553','SP-F12544','SP-X','SP-Y','SP-R66552'];
  verifie('VC cas faux : SP-R66552 7e pour « violences conjugales » échoue', !ok(faux,ATT[0][1]) && ok(['SP-R66524','SP-R50509','SP-R66553','SP-F12544','SP-X','SP-R66552'],ATT[0][1]), ''); }
{ const q="Je n'arrive plus à payer ma facture d'électricité, j'habite Rezé, près de Nantes. Ai-je droit à une aide ?", t3=top(q,{},3), t5=top(q,{},5);
  verifie('R3 DN-50108 dans les 3 premiers', ids(t3).includes('DN-50108'), ids(t3).join(' '));
  verifie('R3 chèque énergie (SP-F33667 ou SP-R74067) dans les 5 premiers', ids(t5).some(i=>i==='SP-F33667'||i==='SP-R74067'), ids(t5).join(' '));
  verifie('R3 ni déchetterie, ni broyeur, ni récupérateur d\'eau dans les 5 premiers', !t5.some(r=>/d[ée]chett|broyeur|r[ée]cup[ée]rateur/i.test(r.t)), t5.map(r=>r.t.slice(0,30)).join(' / ')); }
{ // R3, « Votre démarche » de la page (Moteur.choisir) : la variante réservée aux professionnels ne passe pas en tête.
  const q="Je n'arrive plus à payer ma facture d'électricité, j'habite Rezé, près de Nantes. Ai-je droit à une aide ?", c=M.choisir(ix,q,{});
  verifie('R3 « Votre démarche » : la variante « (ménages) » (DN-50108) en tête', c.principal&&c.principal.id==='DN-50108', c.principal&&c.principal.id+' '+c.principal.t); }
{ // R6 (PR 75) : renouveler un titre de séjour à Grenoble. En tête de la réponse, une démarche ou fiche de titre de séjour,
  // nationale ou du 38 ; aucune fiche « étudiant » dans les 3 premiers de la réponse (la question ne parle pas d'études).
  const q="Je dois renouveler mon titre de séjour, j'habite à Grenoble.", c=M.choisir(ix,q,{});
  const affiches=[c.principal,...c.liste.filter(r=>r!==c.principal&&!(r.k==='dn'&&((r.dep&&r.dep!==c.departement)||r.po==='inc')))].slice(0,3);
  const titreSejour=(r)=>/titre de s[ée]jour|carte de s[ée]jour|[ée]trangers?/i.test(r.t+' '+(r.d||'').slice(0,300));
  verifie('R6 en tête : une démarche ou fiche de titre de séjour, nationale ou du 38', !!c.principal&&titreSejour(c.principal)&&(c.principal.k==='sp'||c.principal.dep==='38'||c.principal.po==='nat'), c.principal&&c.principal.id+' '+c.principal.t);
  verifie('R6 aucune fiche « étudiant » dans les 3 premiers de la réponse', !affiches.some(r=>/[ée]tudiant/i.test(r.t)), affiches.map(r=>r.id).join(' ')); }
{ const q="Ma vitrine a été cassée pendant les manifestations, quelle aide ?";
  // Titre : commerces ou entreprises, et dommages (élargi le 22 novembre 2026 au titre réel de DN-161645, « petites entreprises… dommages
  // subis lors des troubles urbains » ; la démarche doit rester nationale, ici par portees_corrigees.json).
  const cibles=R.filter(r=>r.k==='dn'&&r.po==='nat'&&/commerc|entreprise/i.test(r.t)&&/endommag|d[ée]grad|d[ée]g[âa]t|dommages|violences urbaines|troubles urbains/i.test(r.t)).map(r=>r.id);
  const dateIndex=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8')).date_export;
  // Démarche de ce type déclarée locale (service et département du descriptif) : signalée, sans changer le critère.
  const locales=R.filter(r=>r.k==='dn'&&r.po!=='nat'&&/commerc|entreprise/i.test(r.t)&&/endommag|d[ée]grad|d[ée]g[âa]t|dommages|violences urbaines|troubles urbains/i.test(r.t));
  if(!cibles.length&&locales.length){ const t3=top(q,{},3); console.log(`ATTENTE R4 démarche de l'État pour les commerces endommagés : ${locales.map(r=>r.id+' déclarée '+(r.dep||r.po)).join(', ')} (export du ${dateIndex}) ; le critère attend une démarche nationale — dans les 3 premiers : ${t3.some(r=>locales.includes(r))?'oui':'non'} (${ids(t3).join(' ')})`); attente++; }
  else if(!cibles.length){ console.log(`ATTENTE R4 démarche de l'État pour les commerces endommagés : absente de l'index (export du ${dateIndex})`); attente++; }
  else { const t3=top(q,{},3); verifie('R4 démarche de l\'État pour les commerces endommagés dans les 3 premiers', ids(t3).some(i=>cibles.includes(i)), ids(t3).join(' ')); } }
{ // R5 : références à figer après validation par l'auteur (proposées dans la PR 70) ; en attente tant qu'elles ne le sont pas.
  const q="Mon club de foot a besoin d'argent pour acheter des équipements.", t3=top(q,{},3);
  const PROPOSEES=['SP-F3180','SP-R45189','SP-R70935','SP-R50795'];
  const local=t3.filter(r=>r.k==='dn'&&(r.po!=='nat'||/club/i.test(r.t)));
  console.log(`ATTENTE R5 club de foot, sans département — 3 premiers : ${ids(t3).join(' ')} ; démarches d'un club ou d'un lieu : ${local.length} ; références proposées en tête : ${PROPOSEES.some(i=>ids(t3)[0]===i)?'oui':'non'} (références à figer)`); attente++; }
{ // Région dans la phrase, et aucun lieu reconnu à tort sur les 30 questions de référence (PR 67).
  const L=M.lieux("Je veux créer une association en Bretagne");
  verifie('Région : « en Bretagne » propose Bretagne', !!(L.regions&&L.regions[0]&&L.regions[0].nom==='Bretagne'), (L.regions||[]).map(r=>r.nom).join(', ')||'aucune');
  const ex=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','exemples.json'),'utf8'));
  const Q30=[...ex.map(e=>e.q),...Q.map(x=>x[0]),'renouveler mon titre de séjour','allocation logement caf','brocante dans ma rue',"carte d'identité"];
  const atort=Q30.filter(q=>{const l=M.lieux(q); return l.lieux.length||(l.regions||[]).length;});
  verifie('Aucun lieu ni région reconnu à tort sur les questions de référence', !atort.length, atort.join(' | ')||`${Q30.length} questions, aucun lieu`); }
{ // Fiabilité (PR « fiabilité ») : lignes de l'accueil construites depuis leurs ids ; aucune démarche affirmée sans être sûre.
  const D_=path.join(__dirname,'..','..','donnees','assistant');
  const pd=JSON.parse(fs.readFileSync(path.join(D_,'plus_demandees.json'),'utf8')), une=JSON.parse(fs.readFileSync(path.join(D_,'a_la_une.json'),'utf8'));
  const lignes=[...pd.nationales,...pd.demarche_numerique,...une.retenues];
  const trouve=(mots)=>lignes.find(x=>mots.every(m=>M.norm(x.titre).includes(m)));
  const med=trouve(['medaille','honneur','travail']);
  if(!med){ console.log("ATTENTE A1 ligne « médaille d'honneur du travail » absente de l'accueil"); attente++; }
  else { const R0=M.reponseLigne(ix,med,{});
    verifie('A1 médaille du travail sans territoire : la démarche nationale (DN-69348) en « Votre démarche », sans question sur le département', !R0.question&&R0.principal&&R0.principal.id==='DN-69348', `question « ${R0.question||''} » ; Votre démarche : ${R0.principal?R0.principal.id:'aucune'}`);
    verifie('A1 aucune fiche sur l\'autorisation de travail', !(R0.fiche&&/autorisation de travail/i.test(R0.fiche.t)), R0.fiche?R0.fiche.id+' '+R0.fiche.t:'pas de fiche');
    const R75=M.reponseLigne(ix,med,{dep:'75'}), R05=M.reponseLigne(ix,med,{dep:'05'});
    verifie('A1 avec le 75 ou le 05 : la démarche nationale reste en « Votre démarche » (même titre que celle des Hautes-Alpes)', R75.principal&&R75.principal.id==='DN-69348'&&R05.principal&&R05.principal.id==='DN-69348', `75 : ${R75.principal?R75.principal.id:R75.message} ; 05 : ${R05.principal?R05.principal.id:R05.message}`); }
  const emb=trouve(['titre','sejour','salarie']);
  if(!emb){ console.log("ATTENTE A2 ligne « vérifier le titre de séjour d'un futur salarié » absente de l'accueil"); attente++; }
  else { const R38=M.reponseLigne(ix,emb,{dep:'38'}); verifie('A2 vérification du titre de séjour avec le 38 : DN-13583 en « Votre démarche »', R38.principal&&R38.principal.id==='DN-13583', R38.principal?R38.principal.id:'aucune'); }
  const lst=pd.nationales[0];
  if(!lst||!/listes electorales/.test(M.norm(lst.titre))){ verifie('A4 « S\'inscrire sur les listes électorales » en 1re ligne nationale', false, lst?lst.titre:'aucune ligne'); }
  else { const RL=M.reponseLigne(ix,lst,{});
    verifie('A4 listes électorales : SP-R16396 en « Votre démarche », fiche SP-F1367 en « Comprendre »', RL.principal&&RL.principal.id==='SP-R16396'&&RL.fiche&&RL.fiche.id==='SP-F1367', `Votre démarche : ${RL.principal?RL.principal.id:'aucune'} ; Comprendre : ${RL.fiche?RL.fiche.id:'aucune'}`);
    verifie('A4 l\'attestation de droits (SP-R49811) n\'est plus dans les lignes nationales', !pd.nationales.some(x=>(x.ids||[]).includes('SP-R49811')), pd.nationales.map(x=>x.titre).join(' | ')); }
  const hors=[];
  for(const x of lignes){ const deps=[...new Set(['', ...(x.ids||[]).map(i=>{const k=ix.byId.get(i);return k===undefined?'':ix.recs[k].dep||'';})])];
    for(const d of deps){ const R=M.reponseLigne(ix,x,{dep:d}); for(const r of [R.principal,...R.possibles].filter(Boolean)) if(!(x.ids||[]).includes(r.id)) hors.push(x.titre+' / '+(d||'sans territoire')+' : '+r.id); } }
  verifie(`A3 chaque ligne de l'accueil (${lignes.length}) ne montre que ses propres démarches`, !hors.length&&lignes.every(x=>(x.ids||[]).length), hors.slice(0,5).join(' | ')||'toutes les lignes ont des ids');
  const F=M.choisir(ix,"Demander la médaille d'honneur du travail",{});
  verifie('F1 « médaille d\'honneur du travail » en recherche simple, sans territoire : aucune démarche locale en « Votre démarche »', !F.principal||F.principal.k!=='dn'||(F.principal.po||'')==='nat', F.principal?F.principal.id+' '+(F.principal.dep||F.principal.po)+' '+F.principal.t:'pas de « Votre démarche » ; démarches possibles : '+F.possibles.map(r=>r.id+' ('+(r.dep||r.po||'')+')').join(' ')); }
{ // « Avant de commencer » : un bloc replié sous « Faire la démarche », seulement avec des données de la démarche.
  const B=(i)=>{const k=ix.byId.get(i);return k===undefined?null:ix.recs[k];};
  const META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8'));
  const emb=B('DN-13583'), A1=M.avantDeCommencer(emb,META);
  verifie('B1 démarche DN avec pièces et pré-remplissage (DN-13583) : titre « 28 questions, 3 pièces », première ligne « Aperçu des questions (PDF…) » sans le décompte, puis « Données récupérées : SIRET » (pas dans le « ? »)', A1.resume==='Avant de commencer · 28\u00a0questions, 3\u00a0pièces'&&A1.lignes[0].cle==='questions'&&A1.lignes[0].texte===''&&A1.lignes.some(l=>l.cle==='donnees'&&l.texte==='Données récupérées : SIRET')&&!M.detailSymboles(B('DN-13583'),META).some(d=>/Données récupérées/.test(d.texte)), A1.lignes.map(l=>l.texte).join(' | '));
  verifie('B1 lien vers le formulaire à vide, en PDF, avec sa précision', /\/commencer\/declaration-prealable-embauche\/dossier_vide$/.test(A1.lignes[0].liens[0].url)&&/pas pour le remplir/.test(A1.lignes[0].liens[0].titre), A1.lignes[0].liens[0].url);
  const sans=ix.recs.find(r=>r.k==='sp'&&/^SP-R/.test(r.id)&&!r.sva&&!r.obs), A2=M.avantDeCommencer(sans);
  verifie('B2 démarche sans aucune donnée : pas de bloc', !A2.lignes.length&&!A2.resume, sans.id+' '+sans.t);
  const avec=ix.recs.filter(r=>M.avantDeCommencer(r,META).lignes.length), delai=avec.filter(r=>M.avantDeCommencer(r,META).lignes.some(l=>l.cle==='delai'||(l.cle==='delais'&&/\d/.test(l.texte+l.liens.map(x=>x.texte).join(' ')))||(!['vigilance','delais','pieces'].includes(l.cle)&&/d[ée]lai/i.test(l.texte))));
  verifie(`B3 aucun délai affiché sans donnée par démarche (${avec.length} blocs)`, !delai.length, delai.slice(0,3).map(r=>r.id).join(' ')||'aucun délai');
  verifie(`B4 au plus ${M.MAX_AVANT} lignes, et l'IBAN n'est pas présenté comme rempli`, avec.every(r=>M.avantDeCommencer(r,META).lignes.length<=M.MAX_AVANT)&&!('IBAN' in M.PRE_COURT));
  const obsPc=ix.recs.find(r=>r.obs&&r.acc&&r.acc[0]!=='TC'), A5=M.avantDeCommencer(obsPc,META), l5=A5.lignes.find(l=>l.cle==='aide');
  verifie('B5 démarche de l\'Observatoire non totalement accessible : le niveau dans le « ? », seulement le renvoi vers la France services la plus proche dans « Avant de commencer »',
    !!l5&&!/conforme|partielle|%/.test(l5.texte)&&/France services/.test(l5.liens[0].texte)&&l5.liens[0].url==='#carte-ou'&&M.detailSymboles(obsPc,META).some(d=>/^(Accessibilité partielle|Non conforme)/.test(d.texte)), obsPc.id+' : '+(l5?l5.texte:'pas de ligne'));
  // Symboles « comment faire », accessibilité, vigilance (Moteur.symboles).
  const S=(i)=>M.symboles(B(i),META), dn=S('DN-13583');
  verifie('Y1 une démarche DN affiche le seul symbole « en ligne »', JSON.stringify(dn.voies)==='[["en_ligne"]]', JSON.stringify(dn.voies));
  for(const i of ['SP-R16396','SP-F1367']){ const v=S(i).voies, t=JSON.stringify(v);
    verifie(`Y2 ${i} : en ligne ou formulaire, courrier ou guichet (d'après les cas du XML)`, t.includes('["en_ligne"]')&&t.includes('["formulaire","courrier"]')&&v.some(x=>x.includes('guichet'))&&v.length<=3, M.voiesTexte(v)); }
  const sansAcc=B('SP-R16396');
  verifie('Y3 une démarche sans donnée d\'accessibilité affiche « Accessibilité non connue »', !sansAcc.acc&&S('SP-R16396').acc.niveau==='inconnue'&&S('SP-R16396').acc.texte==='Accessibilité non connue');
  const peu={...B('DN-13583'),spp:[19,15,[['delai',10]],'Préfecture de l\'Isère']};
  const sousSeuil=ix.recs.filter(r=>r.spp&&r.spp[0]<20&&M.symboles(r,META).vig.length);
  verifie('Y4 aucune vigilance sous 20 retours rattachés', !M.symboles(peu,META).vig.length&&!sousSeuil.length&&!M.avantDeCommencer(peu,META).lignes.some(l=>l.cle==='vigilance'), sousSeuil.slice(0,3).map(r=>r.id).join(' ')||'aucune');
  const trop=ix.recs.filter(r=>{const x=M.symboles(r,META);return x.voies.length>3||x.vig.length>2;});
  verifie(`Y5 jamais plus de 3 voies ni de 2 vigilances (${ix.recs.length} démarches)`, !trop.length, trop.slice(0,3).map(r=>r.id).join(' ')||'aucune');
  const vigDn=S('DN-13583').vig;
  verifie('Y6 vigilance par organisme : l\'infobulle donne l\'effectif, la source, le périmètre et la limite', vigDn.length&&vigDn.every(v=>/\d+ retours négatifs le signalent, sur \d+ retours sur Services Publics \+/.test(v.detail)&&/organisme « Préfecture de l'Isère »/.test(v.detail)&&/spontané, non représentatif/.test(v.detail)), vigDn.map(v=>v.detail)[0]||'aucune');
  // Guichet des formalités des entreprises (rattachement Services Publics+ du 11 décembre 2026) : la vigilance dit la période et la source.
  { const g=S('SP-R61572').vig, re=/^\d+ retours négatifs le signalent, sur 670 retours sur Services Publics \+ depuis le 03\/12\/2024, pour cette démarche ; échantillon spontané, non représentatif$/;
    const sansDebut=M.symboles(B('SP-R61572'),{...META,spp:{}}).vig, sansSpp=M.symboles({...B('SP-R61572'),spp:undefined},META).vig;
    verifie('Y7b SP-R61572 (Guichet des formalités des entreprises) : vigilance « explication » puis « délai », période (depuis le 03/12/2024) et source (Services Publics +) ; e-Soleau et e-procédures sans vigilance ; cas faux : sans date de début, sans spp',
      g.length===2&&g[0].motif==='explication'&&g[0].k===231&&g.every(v=>re.test(v.detail))&&!S('SP-R60526').vig.length&&!S('SP-R71475').vig.length
      &&sansDebut.length&&!sansDebut.some(v=>re.test(v.detail))&&!sansSpp.length, g.map(v=>v.detail).join(' | ')); }
  // Vigilances Services Publics + hors Démarche Numérique (suite de la PR 94) : portée dans l'infobulle.
  const avecSpp=(f)=>ix.recs.filter(r=>r.spp&&f(r)), dom=(r)=>M.siteLisible(r.l)&&(/^https?:\/\/([^\/]+)/.exec(r.l)||[])[1];
  const ants=avecSpp(r=>r.k==='sp'&&/ants\.gouv\.fr/.test(r.lc||r.l||'')&&r.spp[4]), anef=avecSpp(r=>/administration-etrangers-en-france\.interieur\.gouv\.fr/.test(r.lc||r.l||''));
  verifie(`Y8 ANTS par domaine : ${ants.length} fiches, infobulle « retours sur … (ANTS) », jamais moncompte.ants.gouv.fr`,
    ants.length===44&&ants.every(r=>S(r.id).vig.every(v=>/retours sur (l'immatriculation|le permis de conduire|les passeports et cartes d'identité) \(ANTS\), pas seulement cette démarche/.test(v.detail)))
    &&!avecSpp(r=>/moncompte\.ants/.test(r.l||'')).length&&B('SP-R45443').spp.length===4, ants.length+' fiches');
  verifie(`Y9 titres de séjour : ${anef.length} fiches vers l'ANEF, infobulle « retours sur les titres de séjour (ANEF) »`,
    anef.length===12&&anef.every(r=>S(r.id).vig.length&&S(r.id).vig.every(v=>/retours sur les titres de séjour \(ANEF\)/.test(v.detail))), anef.map(r=>r.id).slice(0,3).join(' '));
  const prefH=avecSpp(r=>r.k==='dn'&&r.spp[4]==='hors retours sur les étrangers'), prefE=avecSpp(r=>r.k==='dn'&&/^Préfecture/.test(r.spp[3])&&!r.spp[4]);
  verifie(`Y10 préfectures : ${prefH.length} démarches hors étrangers recalculées, ${prefE.length} gardent la vigilance complète (titre sur les étrangers)`,
    prefH.length>0&&prefH.every(r=>!/s[ée]jour|naturali|asile|[ée]tranger/i.test(r.t)&&S(r.id).vig.every(v=>/organisme « Préfecture[^»]*» \(hors retours sur les étrangers, pas seulement cette démarche\)/.test(v.detail)))
    &&prefE.every(r=>!/^Préfecture/.test(r.spp[3])||/s[ée]jour|naturali|asile|[ée]tranger|titre|r[ée]sident|statut|passeport|APS|TIR|DCEM|r[ée]c[ée]piss|nationalit|option|autorisation|r[ée]gularis|ressortissant|visa|BPI|TUE|OQTF|protection|apatrid|regroupement|OFII|OFPRA|ANEF|r[ée]fugi/i.test(r.t)), prefE.filter(r=>!/s[ée]jour/i.test(r.t)).slice(0,3).map(r=>r.id+' '+r.t).join(' | '));
  verifie('Y11 France Travail (structure) écarté : aucune fiche vers candidat.francetravail.fr ne reçoit la vigilance des directions régionales',
    !avecSpp(r=>/candidat\.francetravail\.fr/.test(r.l||'')&&r.spp[4]).length&&!avecSpp(r=>/France Travail/.test(r.spp[3]||'')).length);
  const accDn=S('DN-13583').acc;
  const accP=META.acc_plateformes.dn, moisP="janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(" ")[+accP.mise_a_jour.slice(5,7)-1];
  verifie('Y7 démarche Démarche Numérique : taux de la plateforme (déclaration publiée), pour une démarche type ; vigilance par organisme',
    accDn.niveau==='plateforme'&&accDn.ligne.startsWith(`Plateforme Démarche Numérique : accessibilité partielle (${accP.taux}, déclaration d'${moisP} ${accP.mise_a_jour.slice(0,4)}), pour une démarche type. Le taux peut être un peu différent selon la démarche, par exemple si elle contient une carte.`)
    &&!ix.recs.some(r=>r.k==='dn'&&!r.obs&&M.symboles(r,META).acc.niveau!=='plateforme')&&accDn.court===`Accessibilité : ${accP.taux} (plateforme)`&&/pour une démarche type/.test(accDn.titre)
    &&!M.avantDeCommencer(B('DN-13583'),META).lignes.some(l=>/France services/.test(l.texte))&&vigDn.every(v=>v.organisme==="Préfecture de l'Isère"), accDn.ligne);
  const table=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','observatoire_rattachement.json'),'utf8')).rattachements, tid=new Set(table.map(t=>t.id));
  const horsTable=ix.recs.filter(r=>(r.obs||r.acc)&&!tid.has(r.id));
  verifie(`Y8 Observatoire : seules les démarches de observatoire_rattachement.json (${table.length}) ont une accessibilité`, !horsTable.length, horsTable.slice(0,3).map(r=>r.id).join(' ')||'aucune hors table');
  const raf=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','rien_a_faire.json'),'utf8'));
  const valides=new Set(raf.valides.flatMap(e=>e.ids)), rafHors=ix.recs.filter(r=>r.raf&&!valides.has(r.id));
  const essai=M.symboles({...B('SP-F1367'),raf:['Phrase validée.','SP-F35789']},META);
  verifie(`Y9 « rien à faire » : seulement les phrases validées (${raf.valides.length} validées, ${raf.propositions.length} propositions non affichées)`, !rafHors.length&&essai.rien&&essai.rien.phrase==='Phrase validée.'&&!M.symboles(B('SP-F1367'),META).rien===!valides.has('SP-F1367'), rafHors.slice(0,3).map(r=>r.id).join(' ')||'aucune hors table');
  const manq=raf.valides.flatMap(e=>e.ids.filter(i=>{const r=B(i);return !r||!r.raf||r.raf[0]!==e.phrase;}));
  verifie('Y10 chaque phrase validée est portée par ses démarches, condition comprise', !manq.length&&/^Si vous avez fait le recensement/.test(B('SP-R16396').raf[0]), manq.join(' ')||raf.valides.map(e=>e.ids.join('+')+' ← '+e.fiche).join(' ; '));
  // Disposition des symboles (gabarit) : dans la ligne sous le titre, un seul bouton « ? », plus de lien « détail » ni « Que signifient ces symboles ? » sous le bouton.
  const gab=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  verifie('Z1 chaque mode a un libellé court', Object.keys(M.MODES_LIB).every(m=>M.MODES_COURT[m]), JSON.stringify(M.MODES_COURT));
  verifie('Z2 symboles dans la ligne sous le titre, bouton « ? » avec son aria-label, plus de lien « détail » ni de lien sous le bouton',
    /class="org ligne-symb"/.test(gab)&&/aria-label="Que signifient ces symboles \?"/.test(gab)&&!/symb-plus|lienSymboles|symbolesHtml/.test(gab)&&/<p class="titre">\$\{esc\(r\.t\)\}<\/p>\$\{descDem\(r\)\}`;/.test(gab));
  const seule=ix.recs.filter(r=>{const L=M.avantDeCommencer(r,META).lignes;return L.length&&L.every(l=>l.cle==='accessibilite'&&/^(Accessibilité non connue|Plateforme )/.test(l.texte));});
  const pasDerniere=ix.recs.filter(r=>{const L=M.avantDeCommencer(r,META).lignes,i=L.findIndex(l=>/^(Accessibilité non connue|Plateforme )/.test(l.texte));return i>=0&&i!==L.length-1;});
  const avecAcc=ix.recs.filter(r=>M.avantDeCommencer(r,META).lignes.some(l=>l.cle==='accessibilite'));
  verifie('Z4 l\'accessibilité (de la démarche ou de la plateforme) est sur la ligne sous le titre, niveau 1 (décision du 29 novembre) : jamais dans « Avant de commencer »', !seule.length&&!pasDerniere.length&&!avecAcc.length&&!M.avantDeCommencer(B('SP-R11193'),META).lignes.length, [...seule,...pasDerniere].slice(0,3).map(r=>r.id).join(' ')||'SP-R11193 sans bloc ; DN-13583 : '+M.avantDeCommencer(B('DN-13583'),META).lignes.map(l=>l.cle).join(', '));
  // Signaux de simplicité (FranceConnect, données récupérées) : positifs, seulement quand c'est vrai.
  const SIMP=(r)=>M.symboles(r,META).simp.map(s=>s.cle);
  const pourPart=(r)=>/^(particulier|mixte)$/.test(r.cat||''), dnFcFaux=ix.recs.filter(r=>r.k==='dn'&&SIMP(r).includes('fc')!==pourPart(r));
  verifie(`S1 « FranceConnect » sur une démarche de Démarche Numérique destinée aux particuliers (particulier, mixte) et seulement là ; rien pour une collectivité, une entreprise ou une association (${ix.recs.filter(r=>r.k==='dn').length} démarches)`, !dnFcFaux.length&&M.symboles(B('DN-69348'),META).simp[0].texte==='FranceConnect'&&!SIMP(B('DN-160382')).includes('fc')&&!SIMP(B('DN-13583')).includes('fc'), dnFcFaux.slice(0,3).map(r=>r.id+' '+r.cat).join(' '));
  const spFc=ix.recs.filter(r=>r.k==='sp'&&SIMP(r).includes('fc')).map(r=>r.id), obsFc=ix.recs.filter(r=>/^FranceConnect/.test(r.fc||'')).map(r=>r.id);
  const papier=ix.recs.filter(r=>r.k==='sp'&&!r.fc&&SIMP(r).length);
  verifie(`S2 une fiche service-public n'a « FranceConnect » que si l'Observatoire le déclare (${spFc.length}), et aucune autre fiche n'a de signal de simplicité`,
    spFc.join()===obsFc.join()&&!papier.length&&!SIMP(B('SP-R69012')).length&&!SIMP(B('SP-F1367')).length, papier.slice(0,3).map(r=>r.id).join(' ')||spFc.join(' '));
  const fcPlus=M.symboles({...B('SP-R49813'),fc:'FranceConnect +'},META).simp[0];
  verifie('S3 FranceConnect+ s\'affiche « FranceConnect+ », nommé en clair ; « Non », « À venir » ou une habilitation seule : rien',
    fcPlus.texte==='FranceConnect+'&&/FranceConnect\+/.test(fcPlus.detail)&&['Non','À venir','Non applicable'].every(v=>!SIMP({...B('SP-R49813'),fc:v}).length)&&!SIMP({...B('SP-R49813'),fc:undefined,datapass:['FranceConnect']}).length, fcPlus.detail);
  const VRAIS=new Set(Object.keys(M.RECUPERE)), attendu=ix.recs.filter(r=>r.k==='dn'&&(r.pre||[]).some(p=>VRAIS.has(p))).length, recs=ix.recs.filter(r=>SIMP(r).includes('rec'));
  const faux=recs.filter(r=>r.k!=='dn'||!(r.pre||[]).some(p=>VRAIS.has(p)));
  const seulIban=ix.recs.find(r=>r.k==='dn'&&r.pre.length&&r.pre.every(p=>p==='IBAN')), seulPre=ix.recs.find(r=>r.k==='dn'&&r.pre.length&&r.pre.every(p=>p==='Données préremplies'));
  verifie(`S4 « Données récupérées pour vous » : SIRET, RNA, RNF, Annuaire Éducation seulement (${recs.length} démarches) ; ni IBAN ni lien prérempli`,
    recs.length===attendu&&!faux.length&&[...VRAIS].join()==='SIRET (API Entreprise),RNA (associations),RNF (fondations),Annuaire Éducation'&&seulIban&&!SIMP(seulIban).includes('rec')&&(!seulPre||!SIMP(seulPre).includes('rec')), `${seulIban&&seulIban.id} (IBAN seul), ${seulPre&&seulPre.id} (prérempli seul)`);
  const siret=ix.recs.find(r=>r.k==='dn'&&r.pre.includes('SIRET (API Entreprise)')), dRec=M.symboles(siret,META).simp.find(s=>s.cle==='rec');
  verifie('S5 le détail nomme la source : « informations sur l\'entreprise récupérées à partir du SIRET (API Entreprise) »', /informations sur l'entreprise récupérées à partir du SIRET \(API Entreprise\)/.test(dRec.detail), siret.id+' : '+dRec.detail);
  verifie('S6 icônes neutres en gris (clé « key » pour FranceConnect, database-import), plus de « personne cochée », pas de logo FranceConnect, signaux juste après les modes',
    /id="ti-key"/.test(gab)&&!/ti-user-check/.test(gab)&&/fc: "key"/.test(gab)&&/id="ti-database-import"/.test(gab)&&/class="mode simp/.test(gab)&&/\[\.\.\.modes, \.\.\.simp, \.\.\.srcUnits/.test(gab)&&!/franceconnect[^"' ]*\.(svg|png)|logo[-_ ]?franceconnect/i.test(gab), '');
  // Ajustements du 24 novembre : carte à manipuler, pastille, médaille du travail, nom d'organisme.
  const avecCarte=ix.recs.filter(r=>r.crt), sansCarte=B('DN-13583');
  verifie(`J1 démarche avec une carte à manipuler : la phrase s'ajoute au détail (${avecCarte.length} démarches, type de champ « Carte ») ; pas sans carte`,
    avecCarte.length&&avecCarte.every(r=>r.k==='dn'&&M.symboles(r,META).acc.ligne.endsWith(M.CARTE_PHRASE))&&!sansCarte.crt&&!M.symboles(sansCarte,META).acc.ligne.includes(M.CARTE_PHRASE), avecCarte[0]&&avecCarte[0].id);
  verifie('J2 accessibilité sur la ligne sous le titre : celle de la démarche, à défaut celle de la plateforme (décision du 29 novembre), jamais « non connue »', /S\.acc\.niveau === "inconnue" \? \[\]/.test(gab)&&/acc-pl/.test(gab));
  const med=(o)=>top("médaille d'honneur du travail",o,12), med0=med({}), med05=med({dep:'05'});
  const i0=med0.findIndex(r=>r.id==='DN-69348'), i05=ids(med05);
  verifie('J3 médaille d\'honneur du travail : la démarche du ministère de l\'Intérieur est nationale ; sans département, pas de démarche des Hautes-Alpes ; avec le 05, la nationale passe devant',
    B('DN-69348').po==='nat'&&!B('DN-69348').dep&&B('DN-69348').dep_declare==='75'&&i0>=0&&!ids(med0).includes('DN-118359')&&i05.includes('DN-118359')&&i05.indexOf('DN-69348')<i05.indexOf('DN-118359'),
    `sans département : ${ids(med0).filter(i=>i.startsWith('DN')).join(' ')} ; 05 : ${i05.filter(i=>i.startsWith('DN')).join(' ')}`);
  verifie('J4 plus d\'étiquette « Paris (75) » sur la médaille : département vide, portée nationale', B('DN-69348').dep===''&&!/Paris|75/.test(B('DN-69348').dep||''));
  const jum=[...ix.jumelles.keys()].map(i=>ix.recs[i]);
  verifie(`J5 règle « nationale devant » limitée aux démarches de même titre (${jum.length} démarches locales concernées)`, jum.every(r=>r.k==='dn'&&r.po!=='nat'&&ix.recs[ix.jumelles.get(ix.byId.get(r.id))].po==='nat'&&M.norm(ix.recs[ix.jumelles.get(ix.byId.get(r.id))].t)===M.norm(r.t)), jum.slice(0,3).map(r=>r.id).join(' '));
  const ddets=B('DN-118359').oa||'', caps=ix.recs.filter(r=>r.oa&&r.oa===r.oa.toUpperCase());
  verifie('J6 nom tout en capitales en casse normale, sigles gardés ; jamais un nom en casse mixte', /^Direction départementale de l'emploi, du travail, des solidarités et de la protection des populations des Hautes-Alpes/.test(ddets)&&/\(DDETSPP\)/.test(ddets)&&!caps.length&&!ix.recs.some(r=>r.oa&&r.o!==r.o.toUpperCase()), ddets);
  verifie('J7 nom d\'organisme coupé dans la carte (« … », nom complet en infobulle) : aucun nom plus large que la carte',
    /\.ligne-symb \.u-org\{min-width:0;max-width:min\(100%,30em\)\}/.test(gab)&&/\.ligne-symb \.org-nom\{min-width:0;overflow:hidden;text-overflow:ellipsis\}/.test(gab)&&/class="org-nom" title="/.test(gab));
  const modeles=ix.recs.filter(r=>r.k==='dn'&&r.po==='nat'&&M.MODELES.test(r.o||'')), voirie=top("Demande d'autorisation de voirie ou de commencement de travaux",{},12);
  verifie(`J8 démarches de la DINUM et de la DINSIC hors de la règle « nationale devant » (${modeles.length} nationales) : elles ne masquent aucune démarche locale`,
    modeles.length&&![...ix.jumelles.values()].some(n=>M.MODELES.test(ix.recs[n].o||''))&&!ix.jumelles.has(ix.byId.get('DN-7286'))&&!ix.jumelles.has(ix.byId.get('DN-5237'))&&ids(voirie).includes('DN-5237'), ids(voirie).filter(i=>i.startsWith('DN')).join(' '));
  verifie('J9 médaille sans territoire : la nationale a des démarches locales de même titre, la carte propose « préciser le vôtre » ; avec le 05, la démarche des Hautes-Alpes est citée',
    M.jumellesDe(ix,B('DN-69348')).map(i=>ix.recs[i].id).includes('DN-118359')&&/Certains départements ont leur propre démarche&nbsp;: <button type="button" class="lien-changer" id="preciser-dep">préciser le vôtre<\/button>/.test(gab)&&/a aussi sa propre démarche/.test(gab));
  const pdf=M.avantDeCommencer(B('DN-69348'),META).lignes[0].liens[0];
  verifie('J10 « Aperçu des questions (PDF, non adapté aux lecteurs d\'écran) », ou « (PDF) » quand la plateforme ne le dit pas, lu dans accessibilite_plateformes.json', META.acc_plateformes.dn.pdf_non_accessible===true&&pdf.apres==="(PDF, non adapté aux lecteurs d'écran)"&&pdf.texte==='Aperçu des questions'&&M.avantDeCommencer(B('DN-69348'),{}).lignes[0].liens[0].apres==='(PDF)', pdf.texte+' '+pdf.apres);
  const dnD=B('DN-69348'), spD=ix.recs.find(r=>r.k==='sp'&&M.symboles(r,META).voies.length), SD=M.symboles(dnD,META);
  verifie('D1 délais constatés : le lien vers la page statistiques (adresse de la démarche, « commencer » → « statistiques ») existe pour toute démarche Démarche Numérique (dans « Avant de commencer » ou, sinon, dans le détail « ? »)',
    SD.delais&&SD.delais.url==='https://demarche.numerique.gouv.fr/statistiques/'+dnD.u&&ix.recs.filter(r=>r.k==='dn'&&r.u).every(r=>{const d=M.symboles(r,META).delais;return d&&/\/statistiques\//.test(d.url)&&!/\/commencer\//.test(d.url);})&&/Moteur\.detailSymboles\(r, META \|\| \{\}, \{ site, avant \}\)/.test(gab), SD.delais&&SD.delais.url);
  verifie('D2 délais constatés : rien pour une fiche service-public', spD&&!M.symboles(spD,META).delais&&!M.avantDeCommencer(spD,META).lignes.some(l=>l.cle==='delais'), spD&&spD.id);
  const sansBloc={...dnD,u:undefined}, avecBloc=M.avantDeCommencer(dnD,META);
  verifie('D3 délais constatés : la ligne n\'ouvre jamais seule « Avant de commencer » ; elle s\'ajoute quand le bloc existe, avec le nouvel onglet signalé, sans aucun chiffre',
    M.avantDeCommencer({k:'dn',id:'X',t:'x'},META).lignes.length===0&&avecBloc.lignes.some(l=>l.cle==='delais'&&/nouvel onglet/.test(l.liens[0].titre)&&!/\d/.test(l.texte))&&ix.recs.filter(r=>r.k==='dn').slice(0,3000).every(r=>{const L=M.avantDeCommencer(r,META).lignes;return !(L.length===1&&L[0].cle==='delais');}), avecBloc.resume);
  // Une information, un seul endroit : aucune phrase (ni aucun lien) à la fois dans le « ? » et dans « Avant de commencer ».
  const phrases=(t)=>t.split(/(?<=[.;:])\s+|\s+·\s+/).map(x=>M.norm(x)).filter(x=>x.split(' ').length>=3);
  const doublons=[]; let nDet=0, nDelaisDet=0, nAccDet=0;
  for(const r of ix.recs){ const D=M.detailSymboles(r,META); if(!D.length) continue; nDet++; const A=M.avantDeCommencer(r,META);
    const pa=new Set(A.lignes.flatMap(l=>[...phrases(l.texte),...l.liens.map(x=>x.url)]));
    const pd=D.flatMap(d=>[...phrases(d.texte),...(d.lien?[d.lien.url]:[])]);
    if(pd.some(x=>pa.has(x))) doublons.push(r.id+' : '+pd.find(x=>pa.has(x)));
    if(D.some(d=>d.lien)) nDelaisDet++; if(D.some(d=>/^Plateforme /.test(d.texte))) nAccDet++; }
  verifie(`U1 une information, un seul endroit : aucune phrase ni aucun lien à la fois dans le « ? » et dans « Avant de commencer » (${nDet} démarches ; délais dans le « ? » faute de place : ${nDelaisDet} ; accessibilité de la plateforme dans le « ? » : ${nAccDet})`, !doublons.length, doublons.slice(0,3).join(' | '));
  const D69=M.detailSymboles(B('DN-69348'),META).map(d=>d.texte).join(' ');
  verifie('U2 médaille (bloc « Avant de commencer » présent) : le « ? » garde comment faire, FranceConnect et le détail de l\'accessibilité affichée sous le titre, sans les délais', /^En ligne, sur Démarche Numérique/.test(D69)&&/Connexion avec FranceConnect/.test(D69)&&!/Délais/.test(D69), D69);
  const rep=ix.recs.filter(r=>{const S=M.symboles(r,META),c=new Set(M.avantDeCommencer(r,META).lignes.map(l=>l.cle));
    return (S.vig.length&&c.has('vigilance'))||(M.avantDeCommencer(r,META).lignes.some(l=>l.cle==='donnees')&&M.detailSymboles(r,META).some(d=>/Données récupérées/.test(d.texte)));});
  verifie('U3 même information, autre formulation : ni vigilance dans « Avant de commencer », ni données récupérées aux deux endroits', !rep.length, rep.slice(0,3).map(r=>r.id).join(' '));
  const m69=B('DN-69348'), d69=M.detailSymboles(m69,META).map(d=>d.texte).join(' ');
  verifie('O1 médaille passée en nationale : « Ministère de l\'Intérieur » (Sirene, SIRET 11001401600015) affiché, l\'organisme déclaré dans le « ? » ; aucune autre démarche n\'a ce nom de remplacement',
    m69.on==="Ministère de l'Intérieur"&&/nomOrg = \(r\) => \(\(r\.z \|\| \[\]\)\.length >= 2 \? `\$\{r\.z\.length\} ministères` : r\.on \|\| r\.oa \|\| r\.o/.test(gab)&&/Déclarée par : Préfecture, sous-préfecture, DDETSPP, DRIEETS/.test(d69)&&ix.recs.filter(r=>r.on).every(r=>r.po==='nat'), ix.recs.filter(r=>r.on).map(r=>r.id).join(' '));
  verifie('Z3 « Accessibilité non connue » n\'est pas dans la ligne de la carte (seulement dans le détail)', /S\.acc\.niveau === "inconnue" \? \[\]/.test(gab));
  // Sobriété (consigne du 25/11) : une ligne = un symbole et quelques mots, sans explication ni mention promotionnelle.
  const texteLigne=(l)=>(l.texte||'')+[...(l.liens||[]),...(l.lien?[l.lien]:[])].map(x=>' '+x.texte+(x.apres?' '+x.apres:'')).join('');
  const longues=[], sansIco=[], pub=[], presque=[]; const icones=new Set([...gab.matchAll(/<symbol id="ti-([a-z-]+)"/g)].map(m=>m[1]));
  const PUB=/impots\.gouv, ameli|La Poste|le propose sur toutes|descriptif du \d|peut être un peu différent|\b\d{2}\/\d{2}\/\d{4}\b|Légende complète/;
  const mots=(t)=>new Set(M.norm(t).split(' ').filter(w=>w.length>2));
  for(const r of ix.recs){ const D=M.detailSymboles(r,META), A=M.avantDeCommencer(r,META).lignes;
    for(const l of [...D,...A]){ const t=texteLigne(l);
      if(!l.organisme&&t.length>90) longues.push(r.id+' : '+t); if(!icones.has(l.ico)) sansIco.push(r.id+' : '+t+' ('+l.ico+')'); if(PUB.test(t)) pub.push(r.id+' : '+t); }
    for(const d of D) for(const a of A){ const x=mots(texteLigne(d)), y=mots(texteLigne(a)); const c=[...x].filter(w=>y.has(w)).length;
      if(c>=2&&c>=0.6*Math.min(x.size,y.size)) presque.push(r.id+' : '+texteLigne(d)+' ≈ '+texteLigne(a)); } }
  verifie(`N1 aucune ligne de plus de 90 caractères dans le « ? » et « Avant de commencer » (${ix.recs.length} démarches ; le nom complet de l'organisme est à part)`, !longues.length, longues.slice(0,3).join(' | '));
  verifie('N2 chaque ligne commence par un symbole du sprite', !sansIco.length, sansIco.slice(0,3).join(' | '));
  verifie('N3 ni mention promotionnelle, ni explication, ni date de source dans le texte des lignes', !pub.length, pub.slice(0,3).join(' | '));
  verifie('N4 aucune phrase presque identique dans le « ? » et « Avant de commencer » pour une même démarche', !presque.length, presque.slice(0,3).join(' | '));
  const resumes=ix.recs.map(r=>M.avantDeCommencer(r,META).resume).filter(Boolean), mauvais=resumes.filter(x=>!/^Avant de commencer( · \d+\u00a0(questions?|pièces?)(, \d+\u00a0pièces?)?)?$/.test(x));
  verifie(`N5 titre replié « Avant de commencer », suivi au plus de deux chiffres (${resumes.length} blocs)`, !mauvais.length&&M.avantDeCommencer(B('DN-69348'),META).resume==='Avant de commencer · 75\u00a0questions, 6\u00a0pièces', mauvais.slice(0,3).join(' | ')||M.avantDeCommencer(B('DN-69348'),META).resume);
  const L16=M.detailSymboles(B('SP-R16396'),META), F1367=M.detailSymboles(B('SP-F1367'),META,{site:B('SP-R16396').l});
  verifie('N6 « En ligne » dit sur quel site, lu dans le lien du service en ligne (sans « www. » ni chemin)', L16[0].texte==='En ligne, sur interieur.gouv.fr'&&F1367[0].texte==='En ligne, sur interieur.gouv.fr'&&M.siteLisible('https://www.impots.gouv.fr/accueil')==='impots.gouv.fr'&&M.siteLisible('https://immatriculation.ants.gouv.fr/x')==='ants.gouv.fr'&&M.siteLisible('https://wwwd.caf.fr/wps')==='caf.fr'&&M.detailSymboles(B('DN-69348'),META)[0].texte==='En ligne, sur Démarche Numérique', L16.map(d=>d.texte).join(' | '));
  verifie('N7 ProConnect ne s\'affiche nulle part (non établi, PR 89) ; FranceConnect avec la clé', !ix.recs.some(r=>M.symboles(r,META).simp.some(x=>/ProConnect/.test(x.texte)))&&M.detailSymboles(B('DN-69348'),META).some(d=>d.ico==='key'&&d.texte==='Connexion avec FranceConnect'));
  verifie('N8 un seul lien « Sources » en bas de « Avant de commencer », un petit lien « Légende » en bas du « ? »', /class="avant-src" href="\$\{esc\(src\)\}"\$\{CIBLE_SITE\}>Sources<\/a>/.test(gab)&&/>Légende<\/a>/.test(gab)&&!/>source<\/a>` : ""\) \+ `<\/li>`/.test(gab));
  const avecVoies=ix.recs.filter(r=>M.symboles(r,META).voies.length).length;
  console.log(`        ${avecVoies} démarches avec des symboles « comment faire »`); }
{ // Règle « démarche sûre » retenue (PR 76, variante d) : ni démarche hors sujet affirmée, ni démarche juste perdue.
  const P=(q,o={})=>M.choisir(ix,q,o).principal;
  const ko=[];
  const f1=P("Demander la médaille d'honneur du travail"); if(f1&&f1.id==='DN-69676') ko.push('F1 : médaille des chemins de fer');
  const r4=P("Ma vitrine a été cassée pendant les manifestations, quelle aide ?"); if(r4&&r4.id==='SP-F760') ko.push('R4 : fiche sur les demandeurs d\'emploi');
  const r5=P("Mon club de foot a besoin d'argent pour acheter des équipements."); if(r5&&r5.id==='DN-78683') ko.push('R5 : compte-rendu de subvention');
  const r1=P("Je tiens un restaurant à Grenoble et je veux embaucher un salarié étranger. Dois-je vérifier son titre de séjour, et comment ?"); if(!r1||r1.id!=='DN-13583') ko.push('R1 perd DN-13583');
  verifie('Démarche sûre : F1, R4, R5 sans démarche hors sujet ; R1, R3, R6 gardent la leur (R3 et R6 ci-dessus)', !ko.length, ko.join(' | ')||`F1 : ${f1?f1.id:'Démarches possibles'} ; R4 : ${r4?r4.id:'Démarches possibles'} ; R5 : ${r5?r5.id:'Démarches possibles'}`);
  const t11=M.choisir(ix,"aide pour adapter mon logement handicap",{});
  verifie('Lieu : pas de question de lieu au-dessus d\'une démarche nationale sûre (T11)', !(t11.principal&&t11.demanderLieu), t11.principal?t11.principal.id:'pas de démarche sûre'); }
{ // Ton des réponses (PR 75) : réponses préparées et messages de la recherche simple. Jamais de formule d'échec en tête,
  // aucun mot de spécialiste, trois phrases au plus pour une réponse préparée ; la consigne de l'assistant ne propose plus
  // de commencer par un échec.
  const ECHEC=/^\s*(je ne trouve pas|je n.ai pas|aucun(e)? (r[ée]sultat|d[ée]marche)|d[ée]sol[ée]|malheureusement|pardon)/i;
  const INTERDITS=/\b(corpus|index|base de donn[ée]es|enregistrements?|t[ée]l[ée]services?|d[ée]mat[ée]rialis[ée]e?s?|usagers?)\b/i;
  const sansRefs=(s)=>s.replace(/\[\[[^\]]+\]\]/g,'');
  const phrases=(s)=>sansRefs(s).split(/(?<=[.!?])\s+/).filter(x=>x.trim()).length;
  const ex=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','exemples.json'),'utf8'));
  const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  const bloc=(page.match(/const MESSAGES = \{([\s\S]*?)\n\};/)||[])[1]||'';
  const messages=[...bloc.matchAll(/:\s*"((?:[^"\\]|\\.)*)"/g)].map(m=>m[1]);
  const textes=[...ex.map(e=>['réponse préparée « '+e.q+' »',e.texte]),...messages.map(m=>['message « '+m.slice(0,40)+'… »',m])];
  const fautes=textes.filter(([,s])=>ECHEC.test(sansRefs(s))||INTERDITS.test(sansRefs(s))).map(([n,s])=>n+' : '+((sansRefs(s).match(INTERDITS)||[])[0]||'formule d\'échec'));
  verifie(`Ton : aucune formule d'échec en tête ni mot de spécialiste (${ex.length} réponses préparées, ${messages.length} messages)`, messages.length>0&&!fautes.length, fautes.join(' | '));
  const longues=ex.filter(e=>phrases(e.texte)>3).map(e=>e.q+' ('+phrases(e.texte)+' phrases)');
  verifie('Ton : réponses préparées en trois phrases au plus', !longues.length, longues.join(' | '));
  verifie('Ton : la consigne de l\'assistant ne propose plus « Je ne trouve pas… » en ouverture', !/dis-le franchement|Je ne trouve pas de démarche en ligne pour cela/.test(page), '');
  // Recadrage « répertoire » (« Où faire sa démarche ? ») : la page oriente, elle ne recommande pas ; elle ne se présente ni
  // comme un conseiller ni comme un « moteur ». Seule exception : la promesse sous le champ, « Il ne remplace ni l'organisme
  // qui décide, ni un conseiller. »
  const visible=(h)=>h.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g,' ').replace(/<[^>]+>/g,' ').replace(/&nbsp;/g,' ');
  const comment=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche-comment.html'),'utf8');
  const NE_PAS=/\bconseillers?\b|nous vous recommandons|\bmoteurs?\b/i, PROMESSE=/ni un conseiller\./g;
  const stats=(page.match(/\$\("ligne-stats"\)\.innerHTML = `([^`]*)`/)||[])[1]||'';
  const consigneIA=(page.match(/function consigne\(q\) \{([\s\S]*?)\n\}/)||[])[1]||'';
  const textesPage=[...textes,...Object.values(M.PRE_COURT).map((t,i)=>['« Avant de commencer » '+(i+1),t]),['page',visible(page)],['« Comment ça marche »',visible(comment)],['ligne sous le champ',stats],['consigne de l\'assistant',consigneIA]];
  const fautesR=textesPage.filter(([,s])=>NE_PAS.test(sansRefs(s).replace(PROMESSE,''))).map(([n,s])=>n+' : '+sansRefs(s).replace(PROMESSE,'').match(NE_PAS)[0]);
  verifie(`Ton : ni « conseiller », ni « nous vous recommandons », ni « moteur » dans les textes de la page (${textesPage.length} textes)`, !!stats&&!fautesR.length, fautesR.join(' | '));
  // Accueil et réponse, sur le modèle d'Altinn (consigne « sobriété », section 4) : ni chiffres ni sources sur l'accueil,
  // la phrase sur la décision une seule fois, dans le pied de page.
  const vis=visible(page).replace(/\s+/g,' ');
  verifie('A5 accueil : ni chiffres ni sources, ni volumes de dossiers dans « Les plus demandées », « Comment ça marche » seul sous le champ, plus de phrase sur l\'API Géo ; « la décision appartient à l\'organisme cité » une seule fois, dans le pied de page',
    stats.startsWith('<a class="lien-comment"')&&stats.endsWith('>Comment ça marche</a>')&&!/recense|fmt\(/.test(stats)&&!/recense|API Géo de l'État\)\. Rien d'autre|Il ne remplace ni|Sources : /.test(vis)&&(vis.match(/la décision appartient à l'organisme cité/g)||[]).length===1&&/<footer[\s\S]*la décision appartient à l'organisme cité/.test(page)
    &&!/dossiers_arrondis|plus de \$\{/.test(page)&&/Décrivez votre situation, avec votre commune\./.test(page)&&/Précisez votre commune pour voir où aller\./.test(page), stats); }
// Haut de l'accueil (consigne « sobriété », 4 bis) et réponse de l'assistant (modèle America.gov) : contrôles sur le gabarit assemblé.
{ const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), vis=page.replace(/<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g,' ').replace(/<[^>]+>/g,' ').replace(/&nbsp;/g,' ').replace(/\s+/g,' ');
  const accueil=(page.match(/<section id="vue-accueil"[\s\S]*?<form class="ask"/)||[''])[0];
  verifie('A6 haut de l\'accueil : le titre, une phrase, le champ ; plus de sous-titre ni de « Votre situation, avec vos mots »',
    !/sous-titre|Le répertoire des démarches administratives/.test(accueil)&&!/Votre situation, avec vos mots/.test(vis)&&/<h1 id="titre-accueil">Que voulez-vous faire&nbsp;\?<\/h1>/.test(page)&&/placeholder="Ex\. : Je n'arrive plus à payer ma facture d'électricité, j'habite à Rezé"/.test(page));
  const quota=(page.match(/function majQuota\(\) \{[\s\S]*?\n/)||[''])[0]+(page.match(/function majQuota\(\)[\s\S]*?if \(!r\)[^\n]*/)||[''])[0];
  verifie('A7 version avec assistant : « Version de test avec IA · En savoir plus » ; compteur seulement à 3 questions ou moins ; ligne « une commune suffit » gardée',
    /Version de test avec IA · <a[^>]*>En savoir plus<\/a>/.test(page)&&!/un assistant d'IA \(Claude\) cherche pour vous/.test(page)&&/r > 3 \? "" : r \? `Encore \$\{r\} question/.test(quota)&&/Sans nom, numéro, adresse ni information de santé&nbsp;: une commune suffit\./.test(page));
  const cons=(page.match(/function consigne\(q\) \{([\s\S]*?)\n\}/)||[])[1]||'';
  // A8 : depuis le 13 décembre 2026 (volet 3), la forme n'est plus « 2 à 5 puces courtes, ni introduction » mais : une accroche
  // puis une ligne par action (4 au plus) quand il y a plusieurs choses à faire, une ou deux phrases sans liste sinon.
  verifie('A8 réponse de l\'assistant : accroche puis une ligne par action (4 au plus), ou une ou deux phrases sans liste, dans l\'ordre de l\'action, liens dans les phrases, « rien à faire » en tête et non répété ; plus de bloc « Liens de cette réponse »',
    /dans l'ordre de l'action/.test(cons)&&/phrase d'accroche qui dit l'essentiel, puis une ligne par action commençant par « - », verbe en tête, une seule action par ligne, 4 lignes au plus/.test(cons)&&/une ou deux phrases, sans liste/.test(cons)&&!/2 à 5 puces courtes/.test(cons)&&!/TROIS PHRASES AU PLUS/.test(cons)&&/rien_a_faire.*ne la répète pas/.test(cons)&&!/Liens de cette réponse|liens-liste/.test(page)&&/\$\("rep-texte"\)\.prepend\(rien\)/.test(page)&&/class="ext" aria-hidden="true">↗/.test(page));
  verifie('A9 sous la réponse : une pastille de source, deux questions de suite au plus, « Signaler une erreur » (formulaire sans donnée personnelle) ; champ « Une autre question ? » fixé en bas',
    /<span class="source">Source&nbsp;: /.test(page)&&/return q\.slice\(0, 2\)/.test(page)&&/issues\/new\?template=signaler-erreur\.yml/.test(page)&&fs.existsSync(path.join(__dirname,'..','..','.github','ISSUE_TEMPLATE','signaler-erreur.yml'))
    &&/placeholder="Une autre question \?"/.test(page)&&/#ff\.ff-bas\{position:sticky;bottom:0/.test(page)&&!/Préciser ma situation/.test(page)); }
// Liens vers les formulaires (perdus avec la refonte « interface sobre ») : cerfa des ressources service-public, formulaire à vide de
// Démarche Numérique dans le « ? » des cartes « Démarches possibles », sans répétition avec « Avant de commencer ».
{ const META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8'));
  const sp=R.filter(r=>r.cerfa), avec=sp.filter(r=>M.symboles(r,META).cerfa), c=M.symboles(R.find(r=>r.id==='SP-R10103'),META).cerfa;
  const sansLien=sp.filter(r=>!M.symboles(r,META).cerfa&&M.symboles(r,META).voies.some(v=>v.includes('formulaire')));
  const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  verifie(`L1 fiche avec cerfa : « Formulaire cerfa n° 13974*02 », lien vers le formulaire (${avec.length} des ${sp.length} ressources avec cerfa ; les autres n'ont pas le symbole « Formulaire »)`,
    c&&c.texte==='Formulaire cerfa n° 13974*02'&&c.url==='https://www.formulaires.service-public.gouv.fr/gf/cerfa_13974.do'&&!sansLien.length&&/<a class="mode cerfa" href=/.test(page)&&!R.some(r=>r.k==='dn'&&M.symboles(r,META).cerfa), c&&c.texte);
  const dn=R.find(r=>r.id==='DN-69348'), pos=M.detailSymboles(dn,META,{avant:false}), vd=M.detailSymboles(dn,META);
  const lf=pos.find(d=>d.lien&&/\/dossier_vide$/.test(d.lien.url));
  verifie('L2 carte « Démarches possibles » (Démarche Numérique) : « Aperçu des questions (PDF) » dans le « ? » ; pas dans le « ? » de « Votre démarche », où « Avant de commencer » le porte',
    !!lf&&lf.lien.texte==='Aperçu des questions'&&/^\(PDF/.test(lf.lien.apres)&&lf.ico===M.ICO.formulaire&&!vd.some(d=>d.lien&&/dossier_vide/.test(d.lien.url))&&M.avantDeCommencer(dn,META).lignes.some(l=>l.liens.some(x=>/dossier_vide/.test(x.url)))
    &&/ligneSymboles\(r, nomOrg\(r\) \+ " · Démarche Numérique", nomOrg\(r\), undefined, false\)/.test(page), lf&&lf.lien.url); }
// Expressions « carte grise » et « liste(s) électorale(s) » ; service en ligne devant le formulaire. R : premier résultat de la
// recherche ; A : « Votre démarche ».
{ const cas=[['carte grise perdue','SP-R47917'],['inscription liste électorale','SP-R16396'],["m'inscrire sur les listes électorales",'SP-R16396'],['inscripsion liste electoral','SP-R16396']];
  for(const [q,att] of cas){ const qc=M.corriger(q).texte, t=M.search(ix,qc,{k:5}).map(x=>x.r.id), C=M.choisir(ix,qc,{k:20});
    verifie(`R7 « ${q} » : ${att} en 1re position`, t[0]===att, t.join(' '));
    verifie(`A10 « ${q} » : ${att} en « Votre démarche »`, C.principal&&C.principal.id===att, C.principal&&C.principal.id); }
  const g=M.analyse('carte grise perdue').termes; verifie('R7 « carte grise » est une expression (certificat d\'immatriculation), comptée double par la règle « démarche sûre »', [...g.keys()].some(k=>/_carte_grise/.test(k))); }
// Passeport (obtenir, refaire) et fiches propres à un territoire, rétrogradées si la question ne cite pas ce territoire.
{ for(const [q,att] of [['passeport','SP-R42946'],['faire un passeport','SP-R42946'],['refaire mon passeport','SP-R62484']]){
    const t=M.search(ix,q,{k:5}).map(x=>x.r.id), C=M.choisir(ix,q,{k:20});
    verifie(`R8 « ${q} » : ${att} (pré-demande de passeport, ANTS) en 1re position`, t[0]===att, t.join(' '));
    verifie(`A11 « ${q} » : ${att} en « Votre démarche »`, C.principal&&C.principal.id===att, C.principal&&C.principal.id); }
  const tal=M.search(ix,'passeport talent',{k:3}).map(x=>x.r);
  verifie('R8 « passeport talent » : aucune pré-demande de passeport dans les 3 premiers (titre de séjour)', !tal.some(r=>/^SP-R(42946|62484)$/.test(r.id)), tal.map(r=>r.id).join(' '));
  const t1=M.search(ix,'inscription liste électorale',{k:3}).map(x=>x.r.id), t2=M.search(ix,'inscription liste électorale Nouvelle-Calédonie',{k:3}).map(x=>x.r.id);
  verifie('R9 territoire : la fiche Nouvelle-Calédonie hors des 3 premiers pour « inscription liste électorale », en tête quand la question cite la Nouvelle-Calédonie', !t1.includes('SP-R63206')&&t2[0]==='SP-R63206', t1.join(' ')+' | '+t2.join(' '));
  const r1=M.search(ix,'demande de RSA',{k:3}).map(x=>x.r.id), r2=M.search(ix,'demande de RSA à Mayotte',{k:3}).map(x=>x.r.id);
  verifie('R9 territoire : « RSA (Mayotte) » hors des 3 premiers pour « demande de RSA », dans les 3 premiers pour « demande de RSA à Mayotte »', !r1.includes('SP-R931')&&r2.includes('SP-R931'), r1.join(' ')+' | '+r2.join(' ')); }
// Liens vers une page de connexion (remplacés par l'adresse directe du téléservice, sinon par la fiche), renouvellement de
// passeport ou de carte d'identité, fiches propres à l'étranger, phrase d'introduction, libellés en double.
{ const cx=/(\/(login\w*|connexion|signin|sign_in|authorize|oauth2?|openid-connect|auth|cas\/login|authentification)(?=[\/?#.]|$))|\/mademarche\//i;
  const reste=R.filter(r=>r.k==='sp'&&r.l&&cx.test(r.l)), rempl=R.filter(r=>r.lc);
  verifie(`C1 aucun lien « l » vers une page de connexion (${rempl.length} remplacés : ${rempl.filter(r=>r.l!==r.u).length} par l'adresse directe, ${rempl.filter(r=>r.l===r.u).length} par la fiche)`,
    !reste.length&&rempl.length>100&&rempl.every(r=>r.l===r.u?!!r.ls:!cx.test(r.l)), reste.slice(0,3).map(r=>r.id+' '+r.l).join(' | '));
  const r66=R.find(r=>r.id==='SP-R66936'), r44=R.find(r=>r.id==='SP-R44607');
  verifie('C2 SP-R66936 (mademarche) mène à sa fiche ; SP-R44607 au téléservice nommé dans le lien de connexion (service=)',
    r66.l===r66.u&&/mademarche/.test(r66.lc)&&r44.l==='https://foret.agriculture.gouv.fr/teleprocedures-foret/', r66.l+' | '+r44.l);
  const META2=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8'));
  verifie('C3 lien remplacé par la fiche : le « ? » dit toujours sur quel site se fait la démarche', /En ligne, sur caf\.fr/.test(M.detailSymboles(R.find(r=>r.id==='SP-R1332'),META2)[0].texte), M.detailSymboles(R.find(r=>r.id==='SP-R1332'),META2)[0].texte);
  for(const [q,att] of [['je veux renouveler mon passeport','SP-R62484'],['renouvellement passeport','SP-R62484'],["renouveler ma carte d'identité",'SP-R62483']]){
    const t=M.search(ix,q,{k:5}).map(x=>x.r.id), C=M.choisir(ix,q,{k:20});
    verifie(`R10 « ${q} » : ${att} (pré-demande de renouvellement, ANTS) en tête et en « Votre démarche »`, t[0]===att&&C.principal&&C.principal.id===att, t.join(' ')); }
  const etr=['je veux renouveler mon passeport','renouvellement passeport','passeport','refaire mon passeport'].filter(q=>{const C=M.choisir(ix,q,{k:20});return C.principal&&C.principal.id==='SP-R66936'||M.principalDe([R.find(r=>r.id==='SP-R66936')],q)});
  verifie('R11 la fiche « Renouvellement à distance de passeport en Australie, au Canada… » jamais en « Votre démarche » sans l\'étranger ni ces pays dans la question', !etr.length, etr.join(' | ')||'aucune');
  const f=R.find(r=>r.id==='SP-F21091'), g=R.find(r=>r.id==='SP-F1759');
  verifie('R12 phrase d\'introduction : pas de fiche « en cas de vol » ou « de perte » si la question n\'en parle pas', M.casParticulier(R.find(r=>/en cas de vol/.test(r.t)),'je veux renouveler mon passeport')&&!M.casParticulier(R.find(r=>/en cas de vol/.test(r.t)),'on m\'a volé mon passeport')&&!M.casParticulier(f,'renouveler mon passeport'));
  const by=new Map(R.map(r=>[r.id,r])), lien=(x)=>(/^SP-R/.test(x.id)&&x.l)?x.l:x.u; let dup=[];
  for(const f of R.filter(r=>/^SP-F/.test(r.id))){const rs=(f.res||[]).map(i=>by.get(i)).filter(x=>x&&/imulateur|Téléservice|selNG/i.test(x.ty)).slice(0,2);
    const b=M.libellesUniques(rs.map(x=>({texte:M.libelleRessource(x),url:lien(x),origine:x.ls,titre:x.t}))); if(new Set(b.map(x=>x.texte)).size!==b.length) dup.push(f.id); }
  const ex=M.libellesUniques([{texte:'Faire une demande en ligne',url:'https://passeport.ants.gouv.fr/a'},{texte:'Faire une demande en ligne',url:'https://www.service-public.gouv.fr/b'}]).map(x=>x.texte);
  verifie('D1 aucun libellé de lien deux fois dans une carte « Aussi pour vous » ; deux liens différents de même libellé sont nommés par leur site', !dup.length&&ex.join(' | ')==='Faire une demande en ligne sur ants.gouv.fr | Faire une demande en ligne sur service-public.gouv.fr', dup.slice(0,3).join(' ')||ex.join(' | ')); }
// Attentes tirées des fichiers de données (décision de l'éditeur du 24 décembre 2026), au lieu de nombres écrits en dur :
// nombre de France services (structures de france_services.json, lu directement, sans ou_aller.js ni lieux_departements.py)
// et nombre de ressources à deux liens (entrées de index.json avec lc et ls, relues ici). Garde-fou : une variation de plus de
// 5 % par rapport au repère daté échoue (repères du 8 décembre 2026 : 3 081 et 121) ; cas faux à l'appui.
const ATT=(()=>{ const DA=path.join(__dirname,'..','..','donnees','assistant'), lireJ=(f)=>JSON.parse(fs.readFileSync(path.join(DA,f),'utf8'));
  const nfs=lireJ('france_services.json').structures.length;
  const liens=lireJ('index.json').filter(r=>typeof r.lc==='string'&&r.lc!==''&&typeof r.ls==='string'&&r.ls!=='').length;
  return {nfs,liens}; })();
const REPERES={nfs:{v:3081,date:'2026-12-08'},liens:{v:121,date:'2026-12-08'}};
const dans5=(v,ref)=>Math.abs(v-ref)<=0.05*ref;
verifie(`AD attentes lues dans les données : ${ATT.nfs} France services (repère ${REPERES.nfs.v} du ${REPERES.nfs.date}), ${ATT.liens} ressources à deux liens (repère ${REPERES.liens.v}) ; écart au repère de 5 % au plus`,
  dans5(ATT.nfs,REPERES.nfs.v)&&dans5(ATT.liens,REPERES.liens.v), `écarts : ${((ATT.nfs/REPERES.nfs.v-1)*100).toFixed(1)} %, ${((ATT.liens/REPERES.liens.v-1)*100).toFixed(1)} %`);
verifie('AD cas faux : une variation de 6 % au-delà du repère (3 266 France services, 129 ressources) échoue ; 5 % passe',
  !dans5(Math.round(3081*1.06),3081)&&!dans5(129,121)&&dans5(Math.floor(3081*1.05),3081), '');
// Lien d'origine vers une page de connexion : un bouton et un lien discret ; grands espaces lus dans grands_espaces.json.
{ const G=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','grands_espaces.json'),'utf8')).sites.map(x=>x.site);
  const caf=M.boutonsConnexion(R.find(r=>r.id==='SP-R1165')), pacs=M.boutonsConnexion(R.find(r=>r.id==='SP-R57680')), dir=M.boutonsConnexion(R.find(r=>r.id==='SP-R44607'));
  verifie('B10 grand espace (Caf) : bouton « Se connecter sur caf.fr » vers la connexion, lien « Lire la fiche »',
    caf&&caf.bouton.texte==='Se connecter sur caf.fr'&&/connect\.caf\.fr/.test(caf.bouton.url)&&caf.lien.texte==='Lire la fiche'&&/vosdroits\/R1165$/.test(caf.lien.url), caf&&caf.bouton.texte);
  verifie('B11 autre site (service-public « mademarche ») : bouton « Lire la fiche », lien « Se connecter directement sur service-public.gouv.fr »',
    pacs&&pacs.bouton.texte==='Lire la fiche'&&pacs.lien.texte==='Se connecter directement sur service-public.gouv.fr'&&/mademarche/.test(pacs.lien.url), pacs&&pacs.lien.texte);
  // 121 depuis l'export DILA du 8 décembre 2026 : SP-R34754 (demande de logement social en ligne) pointe désormais vers
  // https://www.demande-logement-social.gouv.fr/compte/connexion, page de connexion reconnue par la règle de build_index.py.
  const cx=R.filter(r=>r.lc&&r.ls), grands=cx.filter(r=>r.lg), mal=cx.filter(r=>!!r.lg!==G.includes(M.siteLisible(r.lc)));
  verifie(`B12 ${cx.length} ressources à deux liens, dont ${grands.length} grands espaces (${G.join(', ')}, liste relue dans grands_espaces.json) ; adresse directe : un seul bouton`,
    cx.length===ATT.liens&&grands.length>0&&!mal.length&&dir===null&&!/caf\.fr|ameli|impots|ants\.gouv/.test(fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8').match(/function boutonsConnexion[\s\S]*?\n  \}/)[0]), mal.map(r=>r.id).join(' ')); }
// Schéma des sources (« Comment ça marche », référence v2) : trois colonnes, chiffres et dates lus dans les données.
{ const c=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche-comment.html'),'utf8'), fig=(c.match(/<figure class="sources"[\s\S]*?<\/figure>/)||[''])[0];
  const me=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8')), fr=(n)=>n.toLocaleString('fr-FR').replace(/ /g,' ');
  const nfs=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','france_services.json'),'utf8')).structures.length, dc=(d)=>d.split('-').reverse().join('/');
  const att=[fr(me.demarches_en_ligne)+' démarches en ligne publiées (DINUM) · '+dc(me.date_export), fr(me.fiches)+' fiches et ressources, dont '+fr(R.filter(r=>r.cerfa).length)+' cerfa',
    fr(R.filter(r=>r.obs).length)+' démarches rattachées', me.observatoire, fr(R.filter(r=>r.spp).length)+' démarches avec vigilance', fr(nfs)+' structures', dc(me.date_export_dila)].map(x=>x.replace(/ /g,' '));
  const txt=fig.replace(/&nbsp;| /g,' '), manque=att.filter(a=>!txt.replace(/ /g,' ').includes(a));
  verifie('SC1 schéma des sources : trois colonnes (sources, traitement FORM, ce que vous obtenez), chiffres et dates lus dans les données, pointillés pour DataPass, Aides-territoires et la règle de réponse',
    (fig.match(/class="sc-col"/g)||[]).length===3&&!manque.length&&(fig.match(/sc-avenir/g)||[]).length===3&&/Délais constatés/.test(fig)&&/étudié ou en cours d'intégration\. Chiffres de l'index du/.test(c), manque.join(' | ')||'ok'); }
// Plusieurs besoins dans une question : « Vos démarches », une ligne par besoin, rangée par urgence (table relue besoins.json).
{ const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')); M.chargerBesoins(TB);
  const q1="j'ai perdu mes papiers : carte identité, passeport, attestation assurance, carte bancaire, attestation sécurité sociale, carte vitale, j'habite à Blois";
  const b1=M.besoins(ix,q1), noms=b1.map(b=>b.nom), urg=b1.map(b=>b.urgence);
  verifie('BS1 papiers perdus à Blois : six lignes, opposition d\'abord, puis pièces d\'identité, puis le reste ; fiches « perte » de la table',
    b1.length===6&&noms[0]==='Carte bancaire'&&noms.slice(1,3).sort().join()==="Carte d'identité,Passeport"&&urg.every((u,i)=>!i||u>=urg[i-1])
    &&b1[0].rec.id==='SP-F31241'&&b1.find(b=>b.nom==="Carte d'identité").rec.id==='SP-F1344'&&b1.find(b=>b.nom==='Carte Vitale').rec.id==='SP-R49814'
    &&b1.find(b=>b.nom==="Attestation d'assurance").rec===null&&!b1[0].guichet&&!b1[1].guichet&&!b1[2].guichet&&b1.find(b=>b.nom==='Carte Vitale').guichet&&!b1.some(b=>/Blois/.test(b.nom)), noms.join(' | '));
  const b2=M.besoins(ix,"on m'a volé mon sac : carte bancaire et carte d'identité");
  verifie('BS2 sac volé : carte bancaire (opposition, fiche « vol ») puis carte d\'identité (fiche « vol »), deux lignes', b2.length===2&&b2[0].rec.id==='SP-F2428'&&b2[1].rec.id==='SP-F1759', b2.map(b=>b.nom+' '+(b.rec&&b.rec.id)).join(' | '));
  const seuls=['je veux renouveler mon passeport','carte grise perdue','inscription liste électorale',"je n'arrive plus à payer mon électricité, j'habite à Rezé"].filter(q=>M.besoins(ix,q).length);
  verifie('BS3 un seul besoin : pas de « Vos démarches » (la carte « Votre démarche » reste)', !seuls.length, seuls.join(' | ')||'aucune');
  const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), code=fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8').match(/function besoins[\s\S]*?\n  \}/)[0];
  const ids=TB.papiers.flatMap(p=>Object.values(p.fiche)), absents=ids.filter(i=>!ix.byId.has(i));
  verifie('BS4 « Vos démarches » dans la page, questions de suite sur le premier besoin ; table lue dans besoins.json (aucun papier dans le code), fiches de la table présentes dans l\'index',
    /<h2 id="h-demarche">Vos démarches<\/h2>/.test(page)&&/Ne répète pas cette liste et ne cite pas ces démarches une par une/.test(page)&&/window\.PRINCIPAL = recsB\[0\]/.test(page)&&!/carte bancaire|passeport|SP-F/i.test(code)&&!absents.length
    &&/besoins\.json/.test(fs.readFileSync(path.join(__dirname,'assembler_page.py'),'utf8')), absents.join(' '));
  // BS5 : carte d'identité, passeport : pré-demande, puis mairie équipée au choix ; ni mairie de la commune ni demande de commune.
  const TI=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','titres_identite.json'),'utf8')); M.chargerTitres(TI);
  const qb="carte d'identité perdue, j'habite à Blois", Cb=M.choisir(ix,qb,{k:20}), E=M.ensuiteTitres(), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  const codes=['moteur.js','ou_aller.js'].map(f=>fs.readFileSync(path.join(__dirname,f),'utf8')).join('')+page;
  verifie('BS5 « carte d\'identité perdue, j\'habite à Blois » : ni mairie de Blois ni « vérifiez qu\'elle est équipée » ni demande de commune ; après le bouton, la ligne « Ensuite… » et ses deux liens (adresses lues dans titres_identite.json) ; aucun lien RDV Service Public',
    Cb.principal&&M.titreIdentite(Cb.principal)&&E.texte==='Ensuite, rendez-vous dans la mairie équipée de votre choix'&&E.rendez_vous.url==='https://rendezvouspasseport.ants.gouv.fr/'&&E.carte.url==='https://passeport.ants.gouv.fr/services/geolocaliser-une-mairie-habilitee'
    &&/if \(g\.identite\) \{ el\.innerHTML = ""; majOu\(\); return; \}/.test(ou)&&!/Vérifiez que votre mairie est équipée|services\(c\.code, \["mairie"\]\)/.test(ou+page)&&(ou.match(/Moteur\.titreIdentite\(tete\)/g)||[]).length===2
    &&/if \(Moteur\.titreIdentite\(r\) \|\| \(ts && Moteur\.titreIdentite\(ts\)\)\) h \+= ligneEnsuite\(\);/.test(page)&&!/rendezvouspasseport|geolocaliser-une-mairie|rdv-service-public|rendezvous\.service-public/i.test(codes)
    &&/Ne parle jamais de la mairie du domicile/.test(page)&&!M.titreIdentite(R.find(r=>r.id==='SP-R61680'))&&!M.titreIdentite(R.find(r=>r.id==='SP-R77429')), Cb.principal&&Cb.principal.id); }
// Plusieurs besoins, version avec assistant : la carte « Vos démarches » est gardée, la réponse ne répète pas la liste.
{ const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), cons=(page.match(/function consigneBesoins\(B\) \{[\s\S]*?\n\}/)||[''])[0];
  const filtre=(page.match(/const refsB = [\s\S]*?const r = renderText\(texteRep\);/)||[''])[0];
  // le filtre de la page, appliqué à une réponse qui répète la liste malgré la consigne
  const refsB=new Set(['SP-F2428','SP-F1759']), texte="Faites d'abord opposition.\n- Carte bancaire : opposition [[SP-F2428]]\n- Carte d'identité : la refaire [[SP-F1759]]\n- Voir aussi [[SP-F31421]]";
  const garde=texte.split("\n").filter((l)=>!(/^\s*[-•*]\s+/.test(l)&&[...l.matchAll(/\[\[((?:DN|SP)-[A-Za-z0-9]+)\]\]/g)].some((m)=>refsB.has(m[1])))).join("\n");
  verifie('BS6 assistant et plusieurs besoins : carte « Vos démarches » gardée ; consigne : ne pas répéter la liste, deux phrases au plus ; la page retire les lignes de liste qui citent une démarche de la carte',
    /Ne répète pas cette liste/.test(cons)&&/deux phrases au plus, sans liste/.test(cons)&&!/une ligne par besoin/.test(cons)&&/afficherResultats\(citedRecs\.concat\(others\), text, "citee", undefined, \{ besoins: BESOINS_Q \}\)/.test(page)
    &&/refsB\.has\(m\[1\]\)/.test(filtre)&&garde==="Faites d'abord opposition.\n- Voir aussi [[SP-F31421]]", JSON.stringify(garde)); }
// Titres d'identité, règles générales : fiches annexes (timbre, suivi, titre retrouvé) après la démarche sauf si la question
// en parle ; fiche « majeur » avant « mineur » sauf pour un enfant ; « carte identité » seule : la pré-demande.
{ for(const [q,att] of [["carte d'identité perdue",'SP-F1344'],["carte d'identité volée",'SP-F1759'],['passeport perdu','SP-F21246'],['carte identité','SP-R62483'],
    ['passeport perdu de mon fils','SP-F21244'],["timbre fiscal carte d'identité perdue",'SP-F33805']]){
    const t=M.search(ix,q,{k:5}).map(x=>x.r.id), C=M.choisir(ix,q,{k:20});
    verifie(`T1 « ${q} » : ${att} en tête et en « Votre démarche »`, t[0]===att&&C.principal&&C.principal.id===att, t.join(' ')+' | '+(C.principal&&C.principal.id)); }
  const suivi=M.search(ix,"suivre ma demande de carte d'identité",{k:3}).map(x=>x.r.id), retr=M.choisir(ix,"j'ai retrouvé ma carte d'identité",{k:20}).principal;
  verifie('T2 une fiche annexe remonte quand la question en parle (« suivre », « retrouvé »)', /SP-R(49786|1580)/.test(suivi.join(' '))&&retr&&retr.id==='SP-F18704', suivi.join(' ')+' | '+(retr&&retr.id));
  verifie('T3 âge : « carte d\'identité de ma fille de 12 ans » ne rétrograde pas la fiche mineur ; « 25 ans » rétrograde la fiche mineur', !M.ageInadapte(R.find(r=>r.id==='SP-F1342'),"carte d'identité de ma fille de 12 ans")&&M.ageInadapte(R.find(r=>r.id==='SP-F1342'),"carte d'identité, j'ai 25 ans")&&M.ageInadapte(R.find(r=>r.id==='SP-F1341'),"carte d'identité pour mon enfant de 8 ans"));
  const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')); M.chargerBesoins(TB);
  const b=M.besoins(ix,"on m'a volé mon sac : carte bancaire et carte d'identité"), cni=b.find(x=>x.cle==='carte_identite'), page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  verifie('T4 « Vos démarches », carte d\'identité : bouton « Faire la pré-demande » vers l\'ANTS, lien discret « Lire la fiche » vers la fiche',
    cni&&cni.pre&&cni.pre.id==='SP-R62483'&&/^https:\/\/passeport\.ants\.gouv\.fr\//.test(cni.pre.l)&&cni.rec.id==='SP-F1759'&&!b.find(x=>x.cle==='carte_bancaire').pre
    &&/href="\$\{esc\(lienSp\(b\.pre\)\)\}"[^>]*>Faire la pré-demande/.test(page)&&/class="lien-cx" href="\$\{esc\(u\)\}"[^>]*>Lire la fiche/.test(page), cni&&cni.pre&&cni.pre.l); }
// Questions courantes, règles générales : annexe nommée, cas général avant cas particulier, aucune réponse vide.
{ const P=(q)=>{const t=M.search(ix,q,{k:5}).map(x=>x.r.id),C=M.choisir(ix,q,{k:20});return {t,p:C.principal&&C.principal.id};};
  for(const [q,ok,lib] of [['suivre ma demande de passeport',['SP-R1827'],'la fiche de suivi'],['carte grise',['SP-R48603'],'la carte grise du cas général (véhicule d\'occasion)'],
    ['déclaration de revenus',['SP-R1280'],'la déclaration en ligne des impôts'],['retraite',['SP-R42866','SP-R1388'],'la demande de retraite du régime général'],
    ['chômage',['SP-F1636','SP-R49998'],'l\'inscription à France Travail'],['attestation sécurité sociale',['SP-R49811'],'l\'attestation de droits'],['naissance enfant',['SP-F961'],'la déclaration de naissance']]){
    const x=P(q); verifie(`Q1 « ${q} » : ${lib} en tête et en « Votre démarche »`, ok.includes(x.t[0])&&ok.includes(x.p), x.t.slice(0,3).join(' ')+' | '+x.p); }
  const pe=P('passeport enfant');
  verifie('Q2 « passeport enfant » : la pré-demande (ou SP-F21244) en tête ; « Votre démarche » : une fiche ou pré-demande de passeport pour un mineur', ['SP-F21244','SP-R42946','SP-R62484'].includes(pe.t[0])&&['SP-F21244','SP-F14930','SP-R42946','SP-R62484'].includes(pe.p), pe.t.slice(0,3).join(' ')+' | '+pe.p);
  const part=['carte grise','déclaration de revenus','retraite','chômage'].map(q=>[q,M.choisir(ix,q,{k:20}).principal]).filter(([q,r])=>!r||M.casParticulierTitre(r,q));
  verifie('Q3 cas général avant cas particulier : aucune « Votre démarche » réservée à un public ou à un objet que la question ne nomme pas (véhicule agricole, indépendants, militaires, agents publics…) ; nommé, il revient',
    !part.length&&!M.casParticulierTitre(R.find(r=>r.id==='SP-R56736'),'carte grise véhicule agricole')&&M.casParticulierTitre(R.find(r=>r.id==='SP-R56736'),'carte grise'), part.map(x=>x[0]).join(' | ')||'aucune');
  const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  verifie('Q4 « Aussi pour vous » écarte une fiche mineur (ou majeur) inadaptée ; « Vos démarches » ne demande le code postal que si une ligne a besoin d\'un lieu',
    /&& !Moteur\.ageInadapte\(f, q\);/.test(page)&&/window\.BESOINS_SANS_LIEU = !window\.CARTES_TETE\.length;/.test(page)&&/if \(!L && window\.BESOINS_SANS_LIEU\) return;/.test(ou)&&/sansLieu: !!window\.BESOINS_SANS_LIEU \}\)\) \{ majOu\(\); return; \}/.test(ou)
    &&M.ageInadapte(R.find(r=>r.id==='SP-F1153'),"carte d'identité perdue")); }
// Suite du classement : organisme ou régime, métier, situation d'exception, démarche locale après la fiche nationale ;
// racines ambiguës ; « procuration » et « décès » seuls.
{ const P=(q)=>{const t=M.search(ix,q,{k:5}).map(x=>x.r.id),C=M.choisir(ix,q,{k:20});return {t,p:C.principal&&C.principal.id};};
  for(const [q,ok,lib] of [['payer impôt',['SP-R2771'],'le service de paiement en ligne'],['arrêt maladie',['SP-F3053'],'les indemnités journalières du cas général'],
    ['congé maternité',['SP-F2265'],'le congé de maternité'],['décès',['SP-F909'],'la déclaration de décès'],['demande de logement social',['SP-R34754'],'la demande en ligne nationale'],
    ['procuration',['SP-F1604','SP-R58939','SP-R12675'],'le vote par procuration']]){
    const x=P(q); verifie(`Q5 « ${q} » : ${lib} en « Votre démarche »`, ok.includes(x.p), x.t.slice(0,3).join(' ')+' | '+x.p); }
  const cr=P('inscription crèche');
  verifie('Q6 « inscription crèche » : pas la fiche vaccination (ni en tête ni en « Votre démarche »)', cr.p!=='SP-F767'&&cr.t[0]!=='SP-F767', cr.t.slice(0,3).join(' ')+' | '+cr.p);
  // Racines : deux mots ne se rapprochent que si l'un est une forme de l'autre (pluriel, féminin, conjugaison) ou en dérive
  // par un suffixe courant ; jamais par un simple début commun.
  const r=(w)=>M.toks(w)[0], diff=[['maternite','maternelle'],['procuration','procureur'],['commune','communication'],['electricite','electronique'],
    ['autorisation','autorite'],['licenciement','licence'],['commencement','commentaire'],['electricite','electrique']],
    memes=[['maternite','maternites'],['autorisation','autorisations'],['licenciement','licencie'],['declaration','declarer'],['inscription','inscrire'],
      ['renouvellement','renouveler'],['etudiant','etudiantes'],['maternel','maternelle'],['verification','verifier'],['aide','aider']];
  const md=diff.filter(([a,b])=>r(a)===r(b)), mm=memes.filter(([a,b])=>r(a)!==r(b));
  verifie('Q7 racines : maternité ≠ maternelle, licenciement ≠ licence… ; déclaration = déclarer, licenciement = licencié…',
    !md.length&&!mm.length, [...md.map(x=>x.join('=')),...mm.map(x=>x.join('≠'))].join(' ')||diff.map(([a,b])=>r(a)+'≠'+r(b)).join(' ')); }
// « étudiant » : public particulier. L'aide au logement générale d'abord ; l'aide étudiante quand la question le dit.
{ const P=(q)=>{const C=M.choisir(ix,q,{k:20});return {t:M.search(ix,q,{k:3}).map(x=>x.r.id),p:C.principal&&C.principal.id};};
  for(const q of ['aide au logement','allocation logement']){ const x=P(q);
    verifie(`Q8 « ${q} » : la demande d'aide au logement générale (SP-R41448 ou SP-R1292) en « Votre démarche », pas l'aide étudiante`,
      ['SP-R41448','SP-R1292'].includes(x.p)&&x.t[0]!=='SP-R1332', x.t.join(' ')+' | '+x.p); }
  const et=P('aide logement étudiant');
  verifie('Q8 « aide logement étudiant » : l\'aide au logement étudiant (SP-R1332) en « Votre démarche »', et.p==='SP-R1332', et.t.join(' ')+' | '+et.p); }
// Régressions relevées par la mesure (questions de référence) : « électricité » n'appelle plus « électrique » ; un cas
// d'exception (incapacité permanente) passe après le cas courant ; « Caf ou MSA » n'est pas un cas particulier ; une fiche
// question-réponse en tête dont le titre porte tous les mots de la question peut être « Votre démarche ».
{ const P=(q)=>{const C=M.choisir(ix,q,{k:20});return {t:M.search(ix,q,{k:3}).map(x=>x.r.id),p:C.principal&&C.principal.id};};
  for(const [q,ok] of [['aide électricité',['SP-F33667','SP-R74067']],['accident de travail indemnisation',['SP-F175']],['kbis',['SP-F21000']],
    ['déclaration trimestrielle aah',['SP-R14412']],['changer taux prélèvement',['SP-F35894']],['allocation de soutien familial',['SP-R1448','SP-R57339']]]){
    const x=P(q); verifie(`Q9 « ${q} » : ${ok.join(' ou ')} en « Votre démarche »`, ok.includes(x.p), x.t.join(' ')+' | '+x.p); } }
// Classement piloté par la mesure : fiche locale après la fiche nationale (commune dans le titre), public nommé dans le titre,
// démarche voisine (acte, certificat, calendrier, visioconférence) après la démarche demandée, titre le plus proche, sigles.
{ const P=(q,o={})=>{const C=M.choisir(ix,q,{...o,k:20});return {t:M.search(ix,q,{...o,k:3}).map(x=>x.r.id),p:C.principal&&C.principal.id};};
  for(const [q,o,ok] of [['apa',{},['SP-F10009']],['subvention association',{pub:'association'},['SP-R50795','SP-R1271']],['mariage',{},['SP-F930']],
    ['porter plainte',{},['SP-F1435']],['parcoursup',{},['SP-R42572','SP-F23476']],['css',{},['SP-R52880']],['vœux affectation 3e',{},['SP-R60303']],
    ['taxe foncière',{},['SP-F59']],['garde d\'enfant demandeur d\'emploi',{},['SP-F1814']]]){
    const x=P(q,o); verifie(`Q10 « ${q} »${o.pub?' ('+o.pub+')':''} : ${ok.join(' ou ')} en « Votre démarche »`, ok.includes(x.p), x.t.join(' ')+' | '+x.p); } }
// Sigles (sigles.json, table relue) : sens retenu selon le contexte ; aucun sigle donnant un sens dans le code du moteur.
{ const P=(q,o={})=>{const C=M.choisir(ix,q,{...o,k:20});return {t:M.search(ix,q,{...o,k:5}).map(x=>x.r.id),p:C.principal&&C.principal.id};};
  const aps=P('APS'), apsA=P('aps armes'), fsl=P('FSL'), sf=P('attestation de service fait');
  verifie('G1 « APS » : pas le transfert d\'armes (SP-R52119) dans les 5 premiers ; avec « armes », il est en tête', !aps.t.includes('SP-R52119')&&aps.p!=='SP-R52119'&&apsA.t[0]==='SP-R52119', aps.t.join(' ')+' | '+apsA.t.join(' '));
  verifie('G2 « FSL » : le Fonds de solidarité pour le logement (SP-F1334) en tête, pas le jeton « démarches-simplifiées » (DN-28430) en « Votre démarche »', fsl.t[0]==='SP-F1334'&&fsl.p!=='DN-28430', fsl.t.join(' ')+' | '+fsl.p);
  verifie('G3 « attestation de service fait » : pas France Travail (SP-R14578) dans les 3 premiers', !sf.t.slice(0,3).includes('SP-R14578'), sf.t.join(' ')+' | '+sf.p);
  const src=fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8'), SG=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','sigles.json'),'utf8')).sigles;
  const code=src.split('\n').map(l=>l.trim().startsWith('//')?'':l.split(' // ')[0]).join('\n');
  const enDur=Object.keys(SG).filter(k=>new RegExp('(?<![a-z_])'+k+'(?![a-z_])').test(code));
  verifie('G4 aucun sigle de sigles.json dans le code de moteur.js (sens, synonymes, expressions, motifs), commentaires exceptés ; « vtc » et « dpae » ont un champ « public »', !enDur.length&&SG.vtc&&SG.vtc.public==='entreprise'&&SG.dpae&&SG.dpae.public==='entreprise'&&!SG.ars, enDur.join(' ')||Object.keys(SG).length+' sigles'); }
// Démarche préfectorale ou départementale sans territoire : département seul, une ligne par département qui la propose en ligne,
// puis le contact de la préfecture (Annuaire, ou_aller.js).
{ const C=M.choisir(ix,'ACD',{k:20}), V=M.departementsEnLigne(ix,'ACD'), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  // 77 seul depuis l'export du 1er janvier 2027 : l'ACD des Yvelines (DN-132069) a fermé ce jour. Décision de Philippe.
  // Avant, 77 et 78 depuis l'export du 8 décembre 2026 : l'ACD de l'Essonne (DN-64214, « Accord collectif départemental de l'Essonne
  // 2022-2024 ») est close (fermeture le 6 décembre 2026) et aucune autre ACD de l'Essonne n'est publiée.
  verifie('DP1 « ACD » : le lieu est demandé, une ligne par département (77) ; la page demande le département seul et donne ensuite le contact de la préfecture',
    C.demanderLieu&&V.map(v=>v.dep).join(',')==='77'&&/deps-en-ligne/.test(ou)&&/types = \["prefecture"\]/.test(ou)&&/async function contactsUtiles/.test(ou), V.map(v=>v.dep+' '+v.r.id).join(' ; ')); }
// Affichage des réponses : une ligne par élément, « Contacts utiles » à la fin (Annuaire seulement), l'assistant ne parle pas de lui.
{ const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  const cons=(page.match(/function consigne\(q\) \{[\s\S]*?\n\}/)||[''])[0];
  verifie('AF1 consigne : l\'assistant ne parle pas de lui (ni « je », ni « n\'existe peut-être pas encore », ni « signalez-la ») ; énumération une ligne par élément au format [[DN-…|nom]] ; aucun contact dans le texte ; la page retire une phrase où il dit « je »',
    /Ne parle jamais de toi/.test(cons)&&/\[\[DN-12345\|Calvados\]\]/.test(cons)&&/Contacts utiles/.test(cons)&&!/Si vous en connaissez une, signalez-la/.test(cons)&&/sansJe\(t\)/.test(page)&&/\(\?:\\\|\(\[\^\\\]\\n\]\{1,60\}\)\)\?/.test(page), cons.length+' caractères');
  verifie('AF2 « Contacts utiles » à la fin de la réponse : une ligne par service, lus dans des sources ouvertes (Annuaire, ministère de la Justice), avec le téléphone publié ; préfecture si le département est connu',
    /id="contacts"/.test(page)&&/Contacts utiles<\/h2>/.test(ou)&&/ANNUAIRE_DILA = "Annuaire de l'administration \(DILA\)"/.test(ou)&&/services\(lieu\.code, types\)/.test(ou)&&/tel:/.test(fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8').match(/function ligneContactHtml[\s\S]*?\n  \}/)[0]), '');
  const dq=M.departementConnu("Ma commune veut rénover l'école pour consommer moins d'énergie, Gironde","");
  verifie('AF3 Gironde nommée dans la question : département connu (33), la commune n\'est pas demandée ; pas de « Et si je n\'ai pas Internet ? » pour une commune, une entreprise ou une association',
    dq==='33'&&M.departementConnu('titre de séjour en Seine-et-Marne','')==='77'&&M.departementConnu('un lot de vêtements','')===''&&/if \(dq && /.test(ou)&&/jamais la commune/.test(ou)&&/enLigne\(r\) && !pro/.test(page), dq);
  verifie('AF4 liste des départements : la démarche nommée une fois (titre sans territoire), puis un département par ligne, par ordre alphabétique, le nom portant le lien',
    M.titreSansTerritoire("Vérification préalable à l'embauche - Préfecture du Calvados")==="Vérification préalable à l'embauche"&&M.titreSansTerritoire('Accord Collectif Départemental des Yvelines - 2026')===''&&/localeCompare\(b\.nom, "fr"\)/.test(ou)&&/Comment la réponse a été construite/.test(page), ''); }
// « Contacts utiles », question « …, Gironde » : la préfecture de la Gironde, avec son site et son adresse, dans les deux versions.
// Site : enregistrement de l'API de l'Annuaire (même forme que l'API, construit ici sans réseau) ; version avec assistant :
// prefectures.json (extrait de l'Annuaire, publié à côté de la page). Une même ligne : nom → site, adresse dessous.
{ const PF=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','prefectures.json'),'utf8')), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  const q="Ma commune veut rénover l'école pour consommer moins d'énergie, Gironde", dep=M.departementConnu(q,''), p=PF.prefectures.find(x=>x.dep===dep)||{};
  const [voie,cpv]=(p.adresse||'').split(', '), api={nom:p.nom, url_service_public:p.fiche, site_internet:JSON.stringify([{valeur:p.site}]),
    adresse:JSON.stringify([{type_adresse:'Adresse', numero_voie:voie, code_postal:(cpv||'').split(' ')[0], nom_commune:(cpv||'').split(' ').slice(1).join(' ')}])};
  const ia=M.ligneContactHtml(M.contactAnnuaire(p)), site=M.ligneContactHtml(M.contactAnnuaire(api));
  const ok=(h)=>/Préfecture - Gironde/.test(h)&&/href="https:\/\/www\.gironde\.gouv\.fr\/"/.test(h)&&/rue Claude Bonnier, 33000 Bordeaux/.test(h);
  verifie('PF1 « …, Gironde » : « Contacts utiles » donne la préfecture de la Gironde, avec son site et son adresse, sur le site (API de l\'Annuaire) et dans la version avec assistant (prefectures.json, 101 préfectures, date d\'extraction)',
    dep==='33'&&ok(ia)&&ok(site)&&ia===site&&PF.prefectures.length===101&&PF.prefectures.every(x=>x.nom&&x.site&&x.adresse&&x.dep)&&/^\d{4}-\d{2}-\d{2}$/.test(PF.date_extraction)
    &&/chargerPrefectures\(\)/.test(ou)&&/SANS_API && !c && dep/.test(ou), ia); }
// Carte des lieux (arbitrage du 29 novembre) : lieux de justice compétents (ministère de la Justice), site de la collectivité
// (présence numérique des territoires), lien RDV Solidarités du département, carte en complément de la liste, jamais sans API.
{ const ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8'), D=path.join(__dirname,'..','..','donnees','assistant');
  const J=JSON.parse(fs.readFileSync(path.join(D,'justice.json'),'utf8')), T=JSON.parse(fs.readFileSync(path.join(D,'types_guichets.json'),'utf8')).regles;
  const C=Object.fromEntries(J.champs.map((k,i)=>[k,i])), g=J.competences.find(x=>x[4].split(' ').includes('44109')), tj=g&&J.lieux[g[0]], cph=g&&J.lieux[g[2]];
  const S=JSON.parse(fs.readFileSync(path.join(D,'sites_collectivites','44.json'),'utf8')), RV=JSON.parse(fs.readFileSync(path.join(D,'rdv_solidarites.json'),'utf8'));
  verifie('CL1 justice : Nantes → tribunal judiciaire et conseil de prud\'hommes de Nantes, avec adresse, coordonnées et téléphone ; aucun lieu sans coordonnées dans le fichier ; règles prud\'hommes, tribunal judiciaire, accès au droit',
    tj&&/Tribunal judiciaire de Nantes/i.test(tj[C.nom])&&tj[C.adresse]&&tj[C.lat]&&tj[C.tel]&&cph&&/prud.hommes de Nantes/i.test(cph[C.nom])&&J.lieux.every(l=>l[C.lat]!==null&&l[C.lon]!==null)
    &&['Conseil de prud\'hommes','Tribunal judiciaire','Accès au droit'].every(n=>T.find(r=>r.libelle===n&&r.justice)), tj&&tj[C.nom]);
  verifie('CL2 site de la collectivité (présence numérique des territoires) et RDV Solidarités : fichiers par département, règles « collectivite » et « rdv » ; le nom mène au site déclaré, à défaut à la fiche de l\'Annuaire',
    /^https:/.test(S.departement)&&Object.keys(S.communes).length>100&&T.find(r=>r.libelle==='Mairie').collectivite==='commune'&&T.find(r=>r.collectivite==='departement'&&r.rdv)&&RV.departements['62']
    &&/x\.site = sites\[i\] \|\| x\.fiche \|\| x\.site/.test(ou)&&/prendre_rdv\?departement=/.test(RV.url), Object.keys(RV.departements).length+' départements RDV');
  verifie('CL3 carte : bouton « Voir sur la carte » à la fin de « Contacts utiles » dès qu\'une commune est connue ; le code postal demandé à un seul endroit, sous la question (aussi quand le département est connu) ; Leaflet de cdnjs avec SRI, Plan IGN puis OpenStreetMap (carte.js, PR E1) ; lieux RDV jamais affichés ; points-justice pénitentiaires écartés',
    /id="contacts-carte"/.test(ou)&&/>Voir sur la carte<\/button>/.test(ou)&&/aria-expanded="false"/.test(ou)&&!/cp-carte/.test(ou)&&/if \(!COMMUNE\) \{ b\.hidden = true; slot\.innerHTML = ""; return; \}/.test(ou)&&/CHAMP_CP\("votre commune&nbsp;:"\)/.test(ou)&&(()=>{const CJ=fs.readFileSync(path.join(__dirname,'carte.js'),'utf8');return /integrity = SRI\.js/.test(CJ)&&/PLANIGNV2/.test(CJ)&&/tile\.openstreetmap\.org/.test(CJ)&&/await Carte\.leaflet\(\)/.test(ou)&&/Carte\.creer\("carte-lieux-map"\)/.test(ou);})()&&!/lieux_map_data|rdv_lieux/.test(ou)&&/p\[ée\]nitentiaire/.test(ou), '');
  const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  verifie('CL4 version avec assistant : pas de carte ; « Voir sur la carte » ouvre la page FORM dans un nouvel onglet, lien profond écrit en entier dans href dès l\'affichage (pas au clic : l\'hôte peut lire href avant l\'écouteur), réécrit à chaque changement d\'état et juste avant le clic, avec le seul numéro de démarche, le code commune et, s\'il est connu, le code postal saisi (#d=…&c=…&cp=…), jamais « #d= » vide ni bouton sans démarche ; la page FORM le lit une fois l\'index prêt et ouvre la carte du bloc de la démarche, à défaut celle de « Contacts utiles »',
    /if \(SANS_API\) \{/.test(ou)&&/const lienCarte = \(id\) => !id \? REPERTOIRE : REPERTOIRE \+ "#d=" \+ encodeURIComponent\(id\) \+ \(COMMUNE && COMMUNE\.code \? "&c=" \+ encodeURIComponent\(COMMUNE\.code\) \+ \(\/\^\\d\{5\}\$\/\.test\(CP\) \? "&cp=" \+ CP : ""\) : ""\)/.test(ou)
    &&/id="voir-carte" href="\$\{esc\(lienCarte\(TETE\.id\)\)\}"/.test(ou)&&/if \(!TETE\) \{ slot\.innerHTML = ""; return; \}/.test(ou)&&/\["pointerdown", "focus", "mouseover", "click"\]/.test(ou)
    &&/majLiensCarte\(\);\s*return;/.test(ou)&&/window\.LIEU_CONNU = c \? `\$\{c\.nom\} \(\$\{c\.dep\}\)` : ""; majLiensCarte\(\);/.test(ou)&&!/href="\$\{esc\(REPERTOIRE\)\}"/.test(ou)
    &&(()=>{ const vm=require('vm'), cx={REPERTOIRE:'https://x/p.html',encodeURIComponent,COMMUNE:null,CP:''}; const f=vm.runInNewContext(ou.match(/const lienCarte = (\(id\) => [^;]+);/)[1],cx);
       const a=f('SP-F2882'); cx.COMMUNE={code:'44109'}; const b=f('DN-69348'); cx.CP='44000'; const c=f('DN-69348'); cx.COMMUNE=null; const d=f('DN-69348');
       // Cohérence avec ouvrirLienProfond : le motif de la page FORM relit chaque adresse produite.
       const mo=new RegExp(ou.match(/const m = \/(\^#d=.+?\$)\/\.exec\(location\.hash/)[1]);
       return a==='https://x/p.html#d=SP-F2882'&&b==='https://x/p.html#d=DN-69348&c=44109'&&c==='https://x/p.html#d=DN-69348&c=44109&cp=44000'&&d==='https://x/p.html#d=DN-69348'
         &&f('')==='https://x/p.html'&&f(undefined)==='https://x/p.html'&&[a,b,c,d].every(u=>mo.test(u.slice(u.indexOf('#'))))&&mo.exec('#d=DN-1&c=44109&cp=44000')[3]==='44000'&&!mo.test('#d=DN-1&cp=44000'); })()
    &&/\^#d=\(\(\?:DN\|SP\)-\[A-Z\]\?\\d\+\)\(\?:&c=/.test(ou)&&/window\.ouvrirLienProfond\(\)/.test(page)&&/OUVRIR_CARTE = true;/.test(ou)&&/if \(OUVRIR_CARTE && b0\)/.test(ou), '');
  // France services (consigne du 1er décembre 2026) : choisirFS, plafonner, inviterFS, évalués sur les vraies données.
  { const vm=require('vm'), src=ou.slice(ou.indexOf('const LISTE_FS'), ou.indexOf('\n', ou.indexOf('const inviterFS')));
    const cx={}; vm.runInNewContext(src+'\n;this.F={choisirFS,plafonner,inviterFS,LISTE_FS,CARTE_FS,CARTE_POINTS};', cx); const F=cx.F;
    const FSD=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','france_services.json'),'utf8')), C=Object.fromEntries(FSD.champs.map((k,i)=>[k,i]));
    const km=(a,b,c,d)=>{ const R=6371,r=Math.PI/180,x=Math.sin((c-a)*r/2)**2+Math.cos(a*r)*Math.cos(c*r)*Math.sin((d-b)*r/2)**2; return 2*R*Math.asin(Math.sqrt(x)); };
    const NICE={nom:'Nice',code:'06088',lat:43.7031,lon:7.2661}, nom=(x)=>x[1][C.nom];
    const sans=F.choisirFS(FSD.structures,C,NICE,'',km), avec=F.choisirFS(FSD.structures,C,NICE,'06000',km);
    const de06000=FSD.structures.filter(f=>f[C.code_postal]==='06000');
    verifie('FS1 code postal saisi (Nice, 06000) : ses 3 France services en tête de la liste, les fixes avant le bus', avec.liste.length===3&&avec.liste.every(x=>x[1][C.code_postal]==='06000')
      &&!/itin|bus/i.test(avec.liste[0][1][C.format])&&/bus/i.test(avec.liste[2][1][C.format]), avec.liste.map(nom).join(' | '));
    verifie('FS2 sans code postal : les 3 plus proches du centre (comportement d\'avant)', sans.liste.length===3&&sans.liste.every((x,i,l)=>!i||l[i-1][0]<=x[0])
      &&sans.liste.map(nom).join('|')!==avec.liste.map(nom).join('|'), sans.liste.map(nom).join(' | '));
    verifie('FS3 carte : jusqu\'à 5 France services, celles de la liste d\'abord, sans doublon', avec.carte.length===5&&avec.carte.slice(0,3).every((x,i)=>x===avec.liste[i])&&new Set(avec.carte.map(nom)).size===5);
    verifie(`FS4 commune bien dotée : ${avec.commune.length} France services à Nice (≥ 4 : « N France services dans votre commune », liste complète à déplier, au plus 8)`, avec.commune.length===8
      &&/\$\{nc\} France services dans votre commune · voir toutes/.test(ou)&&/choix\.commune\.slice\(0, TOUTES_FS\)/.test(ou)&&/TOUTES_FS = 8/.test(ou));
    const pts=[{nom:'service',lat:1,lon:1},{nom:'ccas',lat:1,lon:1},...avec.carte.map(([d,f],i)=>({nom:f[C.nom],lat:1,lon:1,fs:true,liste:i<3,d}))];
    const pl=F.plafonner(pts);
    verifie('FS5 plus de 6 points : les France services hors liste les plus éloignées partent d\'abord ; la liste reste', pl.length===6&&pl.filter(p=>p.liste).length===3&&!pl.includes(pts[pts.length-1]), pl.map(p=>p.nom).join(' | '));
    verifie('FS6 invitation à préciser la commune : particulier et entreprise oui ; collectivité, association, titre d\'identité, besoins sans lieu non',
      F.inviterFS({pub:''})&&F.inviterFS({pub:'entreprise'})&&!F.inviterFS({pub:'collectivite'})&&!F.inviterFS({pub:'association'})&&!F.inviterFS({pub:'',identite:true})&&!F.inviterFS({pub:'',sansLieu:true}));
    verifie('FS7 invitation sans commune : discrète pour une démarche en ligne (fs-pied), encadrée sinon ; page FORM : le champ code postal existant (un seul), version avec assistant : la commune dans la question',
      /el\.innerHTML = enLigne \? `<p class="fs-invite">\$\{invite\}<\/p>`/.test(ou)&&/\$\("cp-res"\) \? ` <button type="button" class="lien" id="fs-vers-cp">Saisir mon code postal<\/button>` : ` \$\{CHAMP_CP\("code postal&nbsp;:"\)\}`/.test(ou)
      &&/Indiquez votre commune dans votre question \(par exemple «&nbsp;… à Tours&nbsp;»\) pour voir les France services les plus proches\./.test(ou));
    // PR E1 : la légende passe de la couleur seule à des formes et des libellés (carte.js).
    verifie('FS8 carte : légende en texte, une forme par couche (service : cercle, France services : hexagone, lieux d\'accompagnement au numérique : étoile, commune : repère) et le nombre de points de chacune ; itinérante : même forme en pointillés, dite dans le libellé et l\'info-bulle ; distance à vol d\'oiseau',
      /function legende\(pts, c\)/.test(ou)&&/return Carte\.legende\(l\);/.test(ou)&&/\$\("carte-lieux-src"\)\.innerHTML = legende\(pts, COMMUNE\) \+ `Distance à vol d'oiseau/.test(ou)
      &&/service: \{ forme: "cercle"/.test(ou)&&/fs: \{ forme: "hexagone"/.test(ou)&&/med: \{ forme: "etoile", libelle: "Lieux d'accompagnement au numérique"/.test(ou)&&/commune: \{ forme: "repere"/.test(ou)
      &&/pointilles: !!p\.itin/.test(ou)&&/itin: "France services itinérante"/.test(ou)&&/ — structure itinérante/.test(ou)&&(ou.match(/poserMarqueurs\((CARTE|m), pts, c\)/g)||[]).length===2
      &&!/[Mm]édiation numérique"/.test(ou.slice(ou.indexOf('const COUCHES'),ou.indexOf('const coucheDe')))&&!/\.legende \.pt\b/.test(page));
    verifie('FS9 code postal saisi gardé en mémoire (jamais dans l\'adresse de la page), effacé quand la commune vient d\'ailleurs',
      /COMMUNE = c; CP = c \? cpSaisi : "";/.test(ou)&&/poser\(l\[0\], false, v\)/.test(ou)&&/COMMUNE = null; CP = "";/.test(ou)&&!/history\.(push|replace)State[^;]*CP/.test(ou)); }
  // Contacts utiles : (a) contact publié pour la démarche, (b) guichet de l'Annuaire, (c) lien vers l'Annuaire en dernier recours.
  const SP=JSON.parse(fs.readFileSync(path.join(D,'contacts_sp.json'),'utf8')), dnf=fs.readdirSync(path.join(D,'contacts_dn')).filter(f=>/^\d\d\.json$/.test(f));
  // DN-138222 depuis le 1er janvier 2027 (DN-161645 est close) : démarche nationale dont la page publie un numéro de remplissage (huit zéros), lu ce jour.
  const CD=JSON.parse(fs.readFileSync(path.join(D,'contacts_dn',String(138222%20).padStart(2,'0')+'.json'),'utf8')), tu=CD.demarches['DN-138222'], CK=Object.fromEntries(CD.champs.map((k,i)=>[k,i]));
  const tous=dnf.flatMap(f=>Object.values(JSON.parse(fs.readFileSync(path.join(D,'contacts_dn',f),'utf8')).demarches));
  const fictif=tous.filter(v=>{const d=(v[CK.tel]||'').replace(/\D/g,''); return d.length===10&&new Set(d.slice(2)).size===1;});
  const sansCp=tous.filter(v=>v[CK.adresse]&&!/(^|\D)\d{5}(\D|$)/.test(v[CK.adresse])&&!(/\d/.test(v[CK.adresse])&&/(^|[^\p{L}])(rue|avenue|av\.|boulevard|bd|place|quai|chemin|all[ée]e|route|impasse|cours|square|esplanade|parvis|rond-point|voie|promenade|passage|cit[ée]|lieu-dit|BP|CS|TSA)(?![\p{L}])/iu.test(v[CK.adresse])));
  const agent=tous.filter(v=>[CK.nom,CK.adresse,CK.horaires].some(k=>/(^|[^\w])(M\.|Mr\.?|Mme|Mlle|Madame|Monsieur|Mademoiselle)(?![\w])/i.test(v[k]||'')));
  verifie('CU1 « Contacts utiles » : contact du service publié par Démarche Numérique en premier (DN-138222, API meublés : la Direction générale des entreprises, son adresse, ses horaires, sans le numéro de remplissage (huit zéros)) ; aucun nom d\'agent ; puis le guichet de l\'Annuaire (pour une démarche nationale, même quand elle publie son contact), l\'Annuaire seulement en dernier recours',
    dnf.length===20&&tu&&ix.recs[ix.byId.get('DN-138222')].po==='nat'&&/DIRECTION GENERALE DES ENTREPRISES/.test(tu[CK.nom])&&/75013/.test(tu[CK.adresse])&&tu[CK.tel]===''&&tu[CK.horaires]&&!fictif.length&&!sansCp.length&&!agent.length
    &&ou.indexOf('contactsPublies(tete)')<ou.indexOf('services(lieu.code, types)')&&/if \(A\.dn && portee\(tete\) !== "nat"\) return afficher\(\[\]\)/.test(ou)&&/lignes\.length \? lignes\.join\(""\) : A\.lignes\.length \? "" : repli/.test(ou), tu&&tu.join(' | '));
  const f2991=(SP.fiches['SP-F2991']||[]).map(i=>SP.lieux[i]);
  verifie('CU2 fiche service-public : « Où s\'adresser » (DILA) lu pour chaque fiche, un lieu à guichet local donne son type de l\'Annuaire (pivot), les autres leur lien ou leurs coordonnées publiées ; un service en ligne prend la fiche la plus précise qui le cite',
    Object.keys(SP.fiches).length>3000&&f2991.some(e=>(e.pivot||[]).includes('sie'))&&f2991.some(e=>/impots\.gouv\.fr/.test(e.url||''))&&/^\d{4}-\d{2}-\d{2}$/.test(SP.date_export)&&/A\.pivots\.length \? A\.pivots/.test(ou), Object.keys(SP.fiches).length+' fiches'); }
// Contact dans le bloc de chaque démarche, date limite de dépôt, démarches introuvables (consigne du 29 novembre, 2e partie).
{ const ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8'), page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  const LIM=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','limites_dn.json'),'utf8'));
  const r=[{id:'DN-1'},{id:'DN-2'},{id:'DN-3'},{id:'DN-4'},{id:'SP-F1'}], L={limites:{'DN-1':'2026-11-28T23:59','DN-2':'2026-12-31T23:59'},closes:{'DN-4':'2026-11-24'},introuvables:['DN-3']};
  const o=M.appliquerLimites(r,L,new Date(2026,10,29,12,0));
  verifie('LD1 date limite de dépôt (page publique de la démarche) : démarche masquée la date passée, close (page « fermeture ») ou introuvable, « Dépôt jusqu\'au JJ/MM/AAAA » sinon ; appliqué avant la construction de l\'index, dans la page FORM et dans la version avec assistant',
    o.map(x=>x.id).join()==='DN-2,SP-F1'&&M.ligneLimite(o[0])==="Dépôt jusqu'au 31/12/2026"&&M.ligneLimite({})===''&&M.appliquerLimites(r,null)===r
    &&/^\d{4}-\d{2}-\d{2}$/.test(LIM.date_extraction)&&Object.values(LIM.limites).every(d=>/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(d))&&Array.isArray(LIM.introuvables)&&typeof (LIM.closes||{})==='object'
    &&/recs = Moteur\.appliquerLimites\(recs, lim\);\s*IX = Moteur\.build\(recs\);/.test(page), Object.keys(LIM.limites).length+' dates, '+LIM.introuvables.length+' introuvables');
  verifie('CB1 contact dans le bloc de chaque démarche (« Votre démarche », chaque « Démarche possible ») : service, adresse, téléphone, courriel, horaires, « Voir sur la carte » si l\'adresse est géocodée ; « Contacts utiles » garde le guichet de l\'Annuaire et ne répète pas le contact',
    (page.match(/blocLimiteContact\(r\)/g)||[]).length>=3&&/class="contact-dem" data-id=/.test(page)&&/contactsUtiles\(\); remplirContactsDemarches\(\);/.test(ou)
    &&/if \(!b\.length && A\.lignes\.length && !rdv\)/.test(ou)&&/A\.pt\) h \+= `<button type="button" class="voir-carte"/.test(ou)&&/data-carte-id=/.test(ou), '');
  verifie('CB2 version avec assistant : « Voir sur la carte » du bloc de chaque démarche porte son lien profond complet dans href dès le rendu (#d=<id>, &c=<code> si une commune est connue), rafraîchi avant le clic',
    /<a class="voir-carte" href="\$\{esc\(lienCarte\(r\.id\)\)\}" target="_blank" rel="noopener" data-carte-id="\$\{esc\(r\.id\)\}">/.test(ou)&&/if \(lien\) armerLienCarte\(lien\);/.test(ou)&&/a\.dataset\.carteId/.test(ou)); }
// « Avant de commencer » : pièces à joindre nommées (PR 86, retirées par la PR 95, rétablies) ; champs des démarches publiées
// après la dernière extraction du catalogue FORM, lus dans le descriptif ouvert (extraire_champs.py).
{ const META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8')), B=(i)=>{const k=ix.byId.get(i);return k===undefined?null:ix.recs[k];};
  const A=M.avantDeCommencer(B('DN-13583'),META), P=(A.lignes.find(l=>l.cle==='pieces')||{}).texte||'', A2=M.avantDeCommencer(B('DN-69348'),META);
  const g=B('DN-160382'), sans=ix.recs.filter(r=>r.k==='dn'&&!r.ch).length;
  verifie('AV1 « Avant de commencer » : nombre de pièces à joindre, liste dépliable (index ; la page la remplace par celle du descriptif) ; préremplissage gardé ; démarches récentes : questions et pièces lues dans le descriptif ouvert',
    P==='3 pièces à joindre'&&(A.lignes.find(l=>l.cle==='pieces')||{}).liste.length===3&&A.lignes.some(l=>l.texte==='Données récupérées : SIRET')
    &&/^\d+ pièces? à joindre$/.test((A2.lignes.find(l=>l.cle==='pieces')||{}).texte||'')&&g.ch>0&&g.pj.length>0&&sans<50, P+' ; sans champs : '+sans); }
// Lieux de médiation numérique (Cartographie nationale) : à côté des France services, le plus proche, sans filtre de département.
{ const ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8'), MD=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','mediation_numerique.json'),'utf8'));
  const K=Object.fromEntries(MD.champs.map((k,i)=>[k,i]));
  verifie('MD1 lieux d\'accompagnement au numérique (Cartographie nationale des lieux de médiation numérique) : aide aux démarches, hors France services, avec coordonnées ; le plus proche de la commune, sans filtre de département, à côté des France services, dans les deux versions',
    MD.lieux.length>5000&&MD.lieux.every(l=>typeof l[K.lat]==='number'&&typeof l[K.lon]==='number'&&!/france services/i.test(l[K.nom]))&&/^\d{4}-\d{2}-\d{2}$/.test(MD.date)
    &&/const med = await blocMed\(c\)/.test(ou)&&!/blocMed[\s\S]{0,400}dep/.test(ou.slice(ou.indexOf('async function blocMed'),ou.indexOf('async function blocMed')+600)), MD.lieux.length+' lieux'); }
// Niveaux 1 et 2 (décisions du 29 novembre) : ligne sous le titre, « Avant de commencer », contact en une ligne, liens déclarés.
{ const ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8'), page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8');
  const DD=path.join(__dirname,'..','..','donnees','assistant','details_dn'), fich=fs.readdirSync(DD).filter(f=>/^\d\d\.json$/.test(f));
  const tous=fich.flatMap(f=>{const d=JSON.parse(fs.readFileSync(path.join(DD,f),'utf8')),K=Object.fromEntries(d.champs.map((k,i)=>[k,i]));return Object.entries(d.demarches).map(([id,v])=>({id,...Object.fromEntries(Object.entries(K).map(([k,i])=>[k,v[i]]))}));});
  const siteDN=tous.filter(x=>/^https?:\/\/(www\.)?(demarche\.numerique\.gouv\.fr|demarches-simplifiees\.fr)(\/|$)/i.test(x.site)), dpoNu=tous.filter(x=>x.dpo&&!/^(mailto:|https?:)/.test(x.dpo));
  verifie('NV1 niveaux 1-2 : date limite et accessibilité (plateforme comprise) sur la ligne sous le titre, sans « Données récupérées » ni vigilances ; « Avant de commencer » : durée, public, pièces dépliables, « Se faire aider », liens déclarés (cadre juridique, DPO, guide, site hors Démarche Numérique) ; contact en une ligne ; France services une seule fois',
    fich.length===100&&tous.length>12000&&!siteDN.length&&!dpoNu.length&&tous.every(x=>x.duree_min===null||Number.isInteger(x.duree_min))
    &&/filter\(\(s\) => s\.cle !== "rec"\)/.test(page)&&/const sig = acc$/m.test(page)&&/li class="duree-dem"/.test(page)&&/li class="pieces-dem"/.test(page)&&/li class="liens-dem"/.test(page)&&/descDem\(r\)/.test(page)
    &&/ti-scale/.test(page)&&/ti-lock/.test(page)&&/ti-world/.test(page)&&/ti-paperclip/.test(page)&&/compact:/.test(ou)&&/const aides = document\.querySelectorAll\("li\.aide-dem"\)/.test(ou), tous.length+' démarches ; sites DN : '+siteDN.length+' ; DPO sans lien : '+dpoNu.length); }
// Démarche déclarée pour plusieurs ministères (« zones » du descriptif) : le nombre sur la ligne, la liste dans le « ? » (consigne du 30 novembre).
{ const META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8')), B=(i)=>{const k=ix.byId.get(i);return k===undefined?null:ix.recs[k];};
  // DN-69348 depuis le 1er janvier 2027 : même particularité que DN-161645, close (deux ministères, portée corrigée en nationale).
  const t=B('DN-69348'), D=M.detailSymboles(t,META).map(d=>d.texte).join(' | '), un=ix.recs.filter(r=>r.k==='dn'&&!r.z).length;
  verifie('OM1 médaille d\'honneur du travail (DN-69348) : deux ministères déclarés (Travail, Intérieur), nommés dans le « ? » ; une démarche à un seul ministère reste inchangée',
    (t.z||[]).length===2&&/Travail/.test(t.z[0])&&/Intérieur/.test(t.z[1])&&/Ministères : Ministère du Travail[^|]*; Ministère de l’Intérieur/.test(D)&&un>11000&&ix.recs.every(r=>!r.z||r.z.length>=2), D); }
// Repli de la description : il se referme (titre « Réduire » une fois ouvert, clic sur le texte) — consigne du 30 novembre.
{ const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  verifie('DS1 description dépliée : le titre reste visible (« Réduire ») et un clic sur le texte la referme',
    !/details\.desc\[open\]>summary\{display:none\}/.test(page)&&/class="desc-r">Réduire</.test(page)&&/details\.desc\[open\] \.desc-r\{display:inline/.test(page)&&/querySelector\("\.desc-txt"\)\.addEventListener\("click", \(\) => \{ dd\.open = false; \}\)/.test(ou), ''); }
// Cas signalés par l'éditeur (29 novembre) : titre saisi en entier ; territoire du titre, pas l'adresse de l'organisme.
{ const G="Intempéries 30 septembre et 1er octobre 2026 dans le Gard - Demande d'indemnisation des dégâts subis par les collectivités territoriales et leurs groupements";
  // RF2 : DN-106638 depuis le 1er janvier 2027 (DN-161645 est close) : démarche nationale au titre aussi long.
  const T="DEMANDE DE REMBOURSEMENT D'ACCISE SUR LES PRODUITS PETROLIERS DES EXPLOITANTS DE TAXIS ET TRANSPORTEURS ROUTIERS N’AYANT PAS D’OBLIGATION DE DECLARATION DE LA TVA EN FRANCE";
  const B=(i)=>{const k=ix.byId.get(i);return k===undefined?null:ix.recs[k];}, META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8'));
  const CG=M.choisir(ix,G,{k:20}), CT=M.choisir(ix,T,{k:20}), g=B('DN-160382');
  const U=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','a_la_une.json'),'utf8')).retenues.find(x=>(x.ids||[]).includes('DN-160382'));
  const RL=U?M.reponseLigne(ix,U,{}):null;
  verifie('RF1 « Intempéries … dans le Gard … » saisi en entier : « Votre démarche » DN-160382, du Gard (30) et non de Paris (adresse du ministère déclarant, gardée dans dep_declare) ; une seule démarche (pas « Vos démarches ») ; sans question de département depuis « À la une » ; pas de FranceConnect (collectivités)',
    CG.principal===g&&g.dep==='30'&&g.dep_declare==='75'&&!M.besoins(ix,G,{}).length&&M.titreSaisi(ix,G)===g&&(!RL||(RL.principal===g&&!RL.question))&&!M.symboles(g,META).simp.some(x=>x.cle==='fc'), (CG.principal&&CG.principal.id)+' '+g.dep+' '+(RL&&RL.question));
  verifie('RF2 « Demande de remboursement d\'accise … taxis et transporteurs routiers … » saisi en entier : « Votre démarche » DN-106638, une seule démarche',
    CT.principal&&CT.principal.id==='DN-106638'&&!M.besoins(ix,T,{}).length, CT.principal&&CT.principal.id); }
// ---------- Tolérance aux fautes (Moteur.corriger, appliquée par la page à la recherche simple) : mêmes réponses qu'avec
// l'orthographe correcte, aucune correction sur un lieu, un mot courant ou une question des tests ci-dessus.
console.log('\n=== Fautes de frappe et d\'orthographe');
{ const tp=Date.now(); M.corriger('xx'); const t1=Date.now()-tp;
  const avec=(q,o={})=>{const c=M.corriger(q),C=M.choisir(ix,c.texte,{...o,k:20});return {c,C,top:M.search(ix,c.texte,{...o,k:5}).map(x=>x.r.id)};};
  const memes=(a,b)=>{const x=avec(a),y=avec(b);return {ok:(x.C.principal&&x.C.principal.id)===(y.C.principal&&y.C.principal.id),x,y};};
  const cas=[['inscripsion liste electoral','inscription liste électorale'],['medaille du travaille','médaille du travail'],['titre de sejour','titre de séjour'],
    ['carte grise perdu','carte grise perdue'],['allocation logement','allocation logement'],['declaration revenu','déclaration revenus'],
    ["je n'arive plus a payer mon electricite rezé","je n'arrive plus à payer mon électricité, j'habite à Rezé"],['subvension asociation sportive','subvention association sportive']];
  for(const [a,b] of cas){const m=memes(a,b);verifie(`F1 « ${a} » : même « Votre démarche » que « ${b} »`,m.ok,`${m.x.c.texte} → ${m.x.C.principal?m.x.C.principal.id:'aucune démarche sûre'} ; ${m.x.top.slice(0,3).join(' ')}`);}
  const el=avec("je n'arive plus a payer mon electricite rezé");
  verifie('F2 facture d\'électricité à Rezé, avec fautes : « Aide au paiement d\'un impayé d\'énergie (ménages) » en « Votre démarche »', el.C.principal&&el.C.principal.id==='DN-50108', el.C.principal&&el.C.principal.id);
  const med=avec('medaille du travaille'); verifie('F3 « medaille du travaille » → médaille d\'honneur du travail', med.C.principal&&/médaille d'honneur du travail/i.test(med.C.principal.t), med.C.principal&&med.C.principal.id);
  const sur=["Je tiens un restaurant à Grenoble","Mon club de foot a besoin d'argent","j'habite à Rezé","autorisation de tir du sanglier","titre de séjour à Grenoble"].filter(q=>M.corriger(q).corrections.length);
  verifie('F4 aucune correction sur un lieu, une terminaison ou un mot courant absent de l\'index', !sur.length, sur.map(q=>q+' → '+M.corriger(q).texte).join(' | ')||'aucune');
  const t0=Date.now(); for(const [a] of cas) M.corriger(a); const t2=(Date.now()-t0)/cas.length;
  verifie(`F5 temps : vocabulaire construit à la première correction (${t1} ms), puis ${t2.toFixed(1)} ms par question`, t1<1500&&t2<50); }
// Verbes d'obtention (consigne du 1er décembre 2026) : « obtenir », « toucher »… disent « demander » ; ils sont dans GENERAUX,
// sinon la question garde un terme qu'aucun titre ne porte et « Votre démarche » est refusée (règle « d » de titreSur).
{ const P=(q,o={})=>{ const C=M.choisir(ix,q,{...o,k:20}); return C.principal?C.principal.id:null; };
  const SIX=[["comment obtenir la prime d'activité","SP-R42726"],["obtenir la prime d'activité","SP-R42726"],["comment toucher la prime d'activité","SP-R42726"],
             ["demander la prime d'activité","SP-R42726"],["comment avoir la prime d'activité","SP-R42726"],["comment faire une demande de prime d'activité","SP-R42726"]];
  for (const [q,id] of SIX) verifie(`VF1 « ${q} » → Votre démarche ${id} (Demander la prime d'activité)`, P(q)===id, P(q)===id?'':`obtenu : ${P(q)}`);
  // Propriété : une question du noyau qui commence par « demande de » ou « demander », reformulée avec chaque verbe d'obtention,
  // garde la même « Votre démarche » (ou aucune des deux côtés). Écarts connus, avec leur raison : le verbe compte encore dans
  // le classement (BM25), hors du périmètre de GENERAUX (qui ne joue que sur la condition du titre) ; ils ne font pas échouer
  // le test, un écart nouveau si.
  const CONNUS={
    "demande de rsa|percevoir":"classement : « percevoir » ne porte pas le « demande » des titres de service en ligne ; la fiche « RSA : demandeur de 25 ans et plus » passe devant « Demande de RSA (Caf) »",
    "demande de rsa|bénéficier de":"classement : même cause que « percevoir » (fiche RSA devant le service en ligne)",
    "demande de logement social|obtenir":"classement : « Faire une demande de logement social (HLM) » (fiche) devant le service en ligne ; même démarche, autre support",
    "demande de retraite|obtenir":"classement : « Obtenir la liste des justificatifs… demande de retraite » porte le verbe dans son titre",
    "demande de retraite|toucher":"classement : « Retraite progressive du salarié » devant « Ma demande de retraite, mode d'emploi »",
    "demande de retraite|percevoir":"classement : la question-réponse « … pour percevoir une retraite ? » porte le verbe dans son titre",
    "demande de retraite|recevoir":"classement : « Envoyer et recevoir de l'argent avec Wero » en tête ; défaut de classement à corriger",
    "demande de retraite|bénéficier de":"classement : la question-réponse « … pour bénéficier d'une retraite à taux plein » porte le verbe" };
  const QR=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','questions_reference.json'),'utf8')).questions
    .filter(x=>(x.famille||'noyau')==='noyau'&&/^(demande de |demander )/i.test(x.q));
  const nouveaux=[], connus=[];
  for (const x of QR) { const reste=x.q.replace(/^(demande de |demander )/i,''), base=P(x.q,x.options||{});
    for (const v of ['obtenir','toucher','percevoir','recevoir','bénéficier de']) { const p=P(`${v} ${reste}`,x.options||{});
      if (p===base) continue; const k=`${x.q}|${v}`;
      (CONNUS[k]?connus:nouveaux).push(`« ${x.q} » → ${base} ; « ${v} ${reste} » → ${p}`+(CONNUS[k]?` (${CONNUS[k]})`:'')); } }
  verifie(`VF2 ${QR.length} questions du noyau en « demande de / demander » × 5 verbes d'obtention : même « Votre démarche », hors ${Object.keys(CONNUS).length} écarts connus`,
    !nouveaux.length, nouveaux.join(' | '));
  for (const c of connus) console.log('        écart connu : '+c); }
// Clôture (décisions de l'éditeur, 8 décembre 2026) : sans verbe de clôture dans la question, un titre « Clôturer / Supprimer /
// Résilier / Fermer … » passe derrière son voisin immédiat de même objet si son score ne le dépasse pas de plus de 5 %.
{ const P=(q)=>{const C=M.choisir(ix,q,{k:20});return (C.principal?C.principal.id:'-')+' | '+M.search(ix,q,{k:5}).map(y=>y.r.id).join(' ');};
  const s=M.search(ix,'mon espace santé',{k:5}).map(y=>y.r.id), a=s.indexOf('SP-R60692'), b=s.indexOf('SP-R79940');
  verifie('CT1 « mon espace santé » : SP-R60692 (activer) en « Votre démarche » et devant SP-R79940 (clôturer)', P('mon espace santé').startsWith('SP-R60692 ')&&a>=0&&(b<0||a<b), s.join(' '));
  verifie('CT2 « clôturer mon espace santé » : SP-R79940 en tête', M.search(ix,'clôturer mon espace santé',{k:3})[0].r.id==='SP-R79940', M.search(ix,'clôturer mon espace santé',{k:3}).map(y=>y.r.id).join(' '));
  // Formulations relevées par l'éditeur sur la première version (trop large) : résultats identiques à ceux sans la règle (main).
  const Q4=['fin de bail commercial','assurance habitation déménagement','mettre fin à mon contrat de téléphone','arrêter mon abonnement internet','contrat d\'assurance'];
  const avec=Q4.map(P); M.CLOTURE_VOISINS=false; const sans=Q4.map(P); M.CLOTURE_VOISINS=true;
  const ecarts=Q4.filter((q,i)=>avec[i]!==sans[i]);
  verifie(`CT3 ${Q4.length} formulations de fin de contrat ou d'assurance : « Votre démarche » et 5 premiers identiques avec et sans la règle`, !ecarts.length, ecarts.map(q=>q+' : '+sans[Q4.indexOf(q)]+' → '+avec[Q4.indexOf(q)]).join(' ; ')); }
// National avant local (consigne du 1er décembre 2026) : sans territoire connu, une démarche locale des 5 premières qui est
// la variante d'une démarche nationale (son titre contient tout le titre de la nationale) passe après celle-ci.
{ const rang=(q,id,o={})=>M.choisir(ix,q,{...o,k:20}).liste.findIndex(r=>r.id===id);
  const q="je souhaite déclarer un feu d'artifice", a=rang(q,'DN-116841'), b=rang(q,'DN-88142');
  verifie('NL1 « je souhaite déclarer un feu d\'artifice », sans département : la nationale DN-116841 passe avant la démarche du Maine-et-Loire DN-88142', a>=0&&b>=0&&a<b, `rangs ${a+1} et ${b+1}`);
  const c=M.choisir(ix,q,{dep:'11',k:20});
  verifie('NL2 avec le département 11 : aucune démarche d\'un autre département, la règle ne s\'applique pas (DN-63347 inchangée)', !c.liste.some(r=>r.k==='dn'&&r.dep&&r.dep!=='11')&&c.liste.findIndex(r=>r.id==='DN-63347')===rang(q,'DN-63347',{dep:'11'}));
  // Propriété, sur toutes les questions du noyau sans département : aucune démarche locale des 5 premières avant une démarche
  // nationale dont elle est la variante (Moteur.varianteDe : titre national couvrant au moins la moitié du titre local hors territoire).
  const NAT=R.filter(r=>r.k==='dn'?(r.po?r.po==='nat':!r.dep):/Téléservice|selNG|^Formulaire|formulaireNG/.test(r.ty||'')).map(r=>[r,new Set(M.toks(r.t))]).filter(([,t])=>t.size>=2);
  const QR=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','questions_reference.json'),'utf8')).questions.filter(x=>(x.famille||'noyau')==='noyau'&&!(x.options||{}).dep&&!M.departementConnu(x.q,''));
  const ecarts=[];
  for (const x of QR) { const l=M.choisir(ix,x.q,{...(x.options||{}),k:20}).liste;
    l.slice(0,5).forEach((L,i)=>{ if(L.k!=='dn'||(L.po?L.po==='nat':!L.dep)) return;
      const ns=NAT.filter(([r,t])=>r!==L&&M.varianteDe(t,L)); if(!ns.length) return;
      if(!ns.some(([r])=>{ const j=l.indexOf(r); return j>=0&&j<i; })) ecarts.push(`« ${x.q} » : ${L.id} « ${L.t.slice(0,50)} » (local, rang ${i+1}) sans sa démarche nationale avant elle (${ns.slice(0,2).map(([r])=>r.id).join(', ')})`); }); }
  verifie(`NL3 ${QR.length} questions du noyau sans département (ni choisi ni dans la question) : aucune démarche locale avant la démarche nationale dont elle est la variante`, !ecarts.length, ecarts.slice(0,8).join(' | ')); }
// Extraits de retours Services Publics+ (retours_spp.json, consigne du 3 décembre 2026) : repli sous une vigilance, avec la
// portée de sa cible ; rien sans vigilance ; rien si aucun texte n'a passé le filtre ; repli fermé par défaut (page assemblée).
{ const FR=path.join(__dirname,'..','..','donnees','assistant','retours_spp.json');
  if (!fs.existsSync(FR)) verifie('RS0 retours_spp.json présent', false, 'fichier absent');
  else { const RT=JSON.parse(fs.readFileSync(FR,'utf8')), META=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index_meta.json'),'utf8'));
    M.chargerRetours(RT); const par=(id)=>ix.recs[ix.byId.get(id)], fiche=(pre)=>Object.keys(RT.fiches).find(i=>RT.fiches[i].startsWith(pre));
    const s=M.retoursDe(par('DN-112653'),META);
    verifie('RS1 structure : DN-112653 (Raincy) a son repli, portée « préfecture de la Seine-Saint-Denis, toutes démarches confondues »',
      !!s&&/^Retours sur la préfecture de la Seine-Saint-Denis, toutes démarches confondues\. /.test(s.portee)&&s.extraits.length>=1&&s.extraits.length<=3&&/^Voir (un|deux|trois) retours? récents?$/.test(s.libelle), s?s.libelle+' — '+s.portee:'aucun repli');
    const d=fiche('d:'), dd=d&&M.retoursDe(par(d),META);
    verifie(`RS2 démarche nommée : ${d} a son repli, portée « Retours sur « … » »`, !!dd&&/^Retours sur « .+ »\. /.test(dd.portee), dd?dd.portee:'aucun repli');
    const o=fiche('ants:')||fiche('anef'), od=o&&M.retoursDe(par(o),META);
    verifie(`RS3 domaine : ${o} a son repli, portée « Retours sur le domaine … »`, !!od&&/^Retours sur le domaine (ANTS \(|titres de séjour \(ANEF\))/.test(od.portee), od?od.portee:'aucun repli');
    const sans={...par('DN-112653')}; delete sans.spp;
    verifie('RS4 pas de repli sans vigilance affichée (même fiche, vigilance retirée)', M.retoursDe(sans,META)===null);
    const vide=JSON.parse(JSON.stringify(RT)); vide.cibles[RT.fiches['DN-112653']].extraits=[]; M.chargerRetours(vide);
    verifie('RS5 pas de repli si aucun texte de la cible n\'a passé le filtre', M.retoursDe(par('DN-112653'),META)===null); M.chargerRetours(RT);
    // Suspension levée le 14 décembre 2026 (revue du lot_01) : SP-R61572 affiche la vigilance et ses extraits, A avant B. Cas faux :
    // suspension remise (fiche et cible retirées, comme suspensions_spp.appliquer) → aucun repli.
    const gfe='d:formalités des entreprises (création, modification, cessation)', faux=JSON.parse(JSON.stringify(RT));
    delete faux.fiches['SP-R61572']; delete faux.cibles[gfe]; faux.cibles_suspendues=Object.assign({},faux.cibles_suspendues,{[gfe]:[]});
    M.chargerRetours(faux); const vuFaux=M.retoursDe(par('SP-R61572'),META)===null; M.chargerRetours(RT);
    const exG=((RT.cibles||{})[gfe]||{}).extraits||[], nivG=exG.map(e=>e.v).join(''), rG=M.retoursDe(par('SP-R61572'),META);
    verifie(`RS5b SP-R61572 (Guichet des formalités des entreprises, suspension levée le 14 décembre 2026) : vigilance et ${exG.length} extrait(s) (${nivG}, A avant B) ; cas faux : suspension remise → aucun repli`,
      M.symboles(par('SP-R61572'),META).vig.length===2&&rG!==null&&rG.extraits.length===exG.length&&exG.length>0&&/^A*B*$/.test(nivG)&&RT.fiches['SP-R61572']===gfe&&!((RT.cibles_suspendues||{})[gfe])&&vuFaux, nivG);
    const page=fs.readFileSync(path.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8'), i=page.indexOf('function blocRetours(r)');
    let h='';
    if (i>=0) { const src=page.slice(i, page.indexOf('\n}\n',i)+2), esc=(x)=>String(x??'').replace(/[&<>"]/g,(c)=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
      h=new Function('Moteur','META','esc',src+';return blocRetours;')(M,META,esc)(par('DN-112653')); }
    verifie('RS6 repli de la page fermé par défaut (<details> sans « open »), libellé et lien vers le jeu', /^<details class="retours-spp"><summary>Voir/.test(h)&&!/<details[^>]*\bopen/.test(h)&&h.includes(RT.source.jeu), h.slice(0,90)||'blocRetours absent de trouver-sa-demarche.html');
    const sg=/<a class="retours-signaler" href="([^"]+)"[^>]*>Signaler un extrait/.exec(h);
    verifie('RS7 lien « Signaler un extrait » présent dès le rendu, adresse renseignée (formulaire du dépôt, démarche et portée pré-remplies, sans le texte)',
      !!sg&&/issues\/new\?template=signaler-extrait\.yml/.test(sg[1])&&/fiche=DN-112653/.test(sg[1])&&/cible=/.test(sg[1])&&!s.extraits.some(e=>sg[1].includes(encodeURIComponent(e.texte.slice(0,30)).replace(/&/g,'&amp;'))), sg?sg[1].slice(0,120):'lien absent'); } }
// Formulaires jumeaux (consigne « cerfa doublés », phase 2, 8 décembre 2026) : un cerfa de la liste éditoriale
// formulaires_jumeaux.json (reportée dans l'index, champ « fj ») passe sous son équivalent en ligne national et ouvert.
{ const FJ=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','formulaires_jumeaux.json'),'utf8')).jumeaux;
  const TD=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','teleservices_documents.json'),'utf8')).fiches.map(x=>x.id);
  const par=(id)=>ix.recs[ix.byId.get(id)], enIx=R.filter(r=>r.fj);
  const valides=FJ.filter(e=>par(e.fiche)&&par(e.fiche).fj&&M.enLigneNationale(par(e.equivalent),new Date().toISOString().slice(0,10)));
  verifie(`FJ1 liste éditoriale : ${FJ.length} jumeaux, tous reportés dans l'index (« fj ») et retenus par le moteur (équivalent en ligne national ouvert) ; aucune fiche « fj » hors de la liste`,
    enIx.length===FJ.length&&valides.length===FJ.length&&ix.formulaires.size===FJ.length&&enIx.every(r=>FJ.some(e=>e.fiche===r.id&&e.equivalent===r.fj.eq)), `${enIx.length} dans l'index, ${valides.length} valides, ${ix.formulaires.size} au moteur`);
  verifie(`FJ2 ${TD.length} « téléservices » qui renvoient à un document : présentés comme formulaires (ty « Formulaire », ty_dila gardé), jamais équivalents en ligne`,
    TD.every(id=>par(id)&&par(id).ty==='Formulaire'&&par(id).ty_dila)&&![...ix.formulaires.values()].some(e=>TD.includes(ix.recs[e].id))&&TD.every(id=>!M.enLigneNationale(par(id),'2026-12-08')));
  const C=M.choisir(ix,'permis de visite prison',{k:20}), s8=M.search(ix,'permis de visite prison',{k:8}), eq=s8.find(x=>x.r.id==='SP-R64825');
  verifie('FJ3 « permis de visite prison » : le service en ligne SP-R64825 en « Votre démarche », le cerfa SP-R1027 rangé dessous (absent de la liste)',
    C.principal&&C.principal.id==='SP-R64825'&&!s8.some(x=>x.r.id==='SP-R1027')&&!!eq&&(eq.formulaires||[]).some(r=>r.id==='SP-R1027'), (C.principal||{}).id+' | '+s8.map(x=>x.r.id).join(' '));
  const h=M.formulairePapierHtml(ix,par('SP-R64825'));
  verifie('FJ4 ligne de la page sous le jumeau : « Formulaire papier équivalent : cerfa n° 13960*02 », lien du formulaire, remarque de couverture de la fiche',
    /^<span class="formulaire-papier">Formulaire papier équivalent&nbsp;: <a href="https:[^"]+" target="_blank" rel="noopener" title="[^"]+">cerfa n°&nbsp;13960\*02<\/a> <span class="remarque">Le service en ligne sert seulement/.test(h)&&M.formulairePapierHtml(ix,par('SP-R1027'))==='', h.slice(0,160));
  // Équivalent local ou clos : rien ne change (copie de l'index, équivalent du 13960 rendu local, puis clos).
  // (index réduit à quelques fiches : la règle se juge à la construction, Moteur.build)
  const mini=R.filter(r=>['SP-R1027','SP-R64825','DN-55588','DN-69348','SP-F14149'].includes(r.id)), loc=par('DN-55588');
  const recs2=mini.map(r=>r.id==='SP-R1027'?{...r,fj:{eq:'DN-55588'}}:r), ix2=M.build(recs2);
  const recs3=mini.map(r=>r.id==='SP-R1027'?{...r,fj:{eq:'DN-69348'}}:r.id==='DN-69348'?{...r,fe:'2020-01-01'}:r), ix3=M.build(recs3);
  verifie('FJ5 équivalent local (DN-55588, portée « '+(loc&&loc.po)+' ») ou démarche nationale close : pas de regroupement, le cerfa reste affiché',
    loc&&loc.po!=='nat'&&!ix2.formulaires.has(ix2.byId.get('SP-R1027'))&&!ix3.formulaires.has(ix3.byId.get('SP-R1027'))&&M.search(ix2,'permis de visite prison',{k:8}).some(x=>x.r.id==='SP-R1027'));
  // Propriété, sur les questions de référence et de l'Annuaire (8 premiers) : un cerfa de la liste n'est jamais affiché à part,
  // et un cerfa rangé n'en disparaît jamais sans que son équivalent soit affiché, avec le cerfa dessous. Une recherche par
  // question : le moteur note chaque cerfa rangé et son rang (Moteur.TRACE_FORMULAIRES). Sur 6 questions, comparaison avec la
  // recherche sans la règle : un résultat sans jumeau (classe A) n'est jamais retiré.
  const QS=[...JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','questions_reference.json'),'utf8')).questions,
    ...JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','questions_reference_annuaire.json'),'utf8')).questions];
  const pb=[]; let groupes=0;
  for (const x of QS) { const o=x.options||{}; M.TRACE_FORMULAIRES=[]; const avec=M.search(ix,x.q,{...o,k:8}), tr=M.TRACE_FORMULAIRES; M.TRACE_FORMULAIRES=null;
    for (const y of avec) if (ix.formulaires.has(ix.byId.get(y.r.id))) pb.push(`« ${x.q} » : ${y.r.id} affiché à part`);
    for (const t of tr) { if (t.rang>=8) continue; const z=avec.find(z=>z.r.id===t.eq);
      if (!z||!(z.formulaires||[]).some(r=>r.id===t.cerfa)) pb.push(`« ${x.q} » : ${t.cerfa} disparu, équivalent ${t.eq} non affiché`); else groupes++; } }
  for (const q of ['permis de visite prison','aide au logement','carte grise','complémentaire santé solidaire','casier judiciaire','dpae']) {
    const avec=M.search(ix,q,{k:8}).map(y=>y.r.id), sans=M.search(ix,q,{k:8,sansFormulairesJumeaux:true}).map(y=>y.r.id);
    for (const id of sans) if (!avec.includes(id)&&!ix.formulaires.has(ix.byId.get(id))) pb.push(`« ${q} » : ${id} (sans jumeau) retiré`); }
  verifie(`FJ6 ${QS.length} questions (référence et Annuaire, 8 premiers) : aucun cerfa de la liste à part, aucun cerfa rangé sans son équivalent affiché (${groupes} regroupements) ; sur 6 questions, aucun résultat sans jumeau retiré par la règle`,
    !pb.length, pb.slice(0,6).join(' | ')); }
  // « Votre démarche » : quand le cerfa l'était sans la règle, son équivalent l'est avec la règle (le titre du cerfa vaut pour
  // l'équivalent dans toutes les règles de titre : relecture du 8 décembre 2026, « aide à la personne âgée » donnait la fiche
  // F2572 parce que l'équivalent a « en ligne » en plus ; titre complet du cerfa 12502, « (DAT-MSA) » pris pour un cas particulier).
  const CAS7=[['aide à la personne âgée','SP-R64469','SP-R66317'],['défrichement','SP-R19258','SP-R44607'],['permis de visite prison','SP-R1027','SP-R64825'],
    ["Déclaration d'accident du travail des salariés agricoles",'SP-R14599','SP-R17840'],["Feuille d'accident du travail ou maladie professionnelle pour les salariés agricoles",'SP-R19398','SP-R17840']];
  const ec7=[]; for (const [q,c,e] of CAS7) { M.FORMULAIRES_JUMEAUX=false; const a=(M.choisir(ix,q,{k:20}).principal||{}).id; M.FORMULAIRES_JUMEAUX=true;
    const b=(M.choisir(ix,q,{k:20}).principal||{}).id; if (a!==c||b!==e) ec7.push(`« ${q} » : sans la règle ${a} (attendu ${c}), avec ${b} (attendu ${e})`); }
  verifie(`FJ7 ${CAS7.length} questions dont le cerfa est « Votre démarche » sans la règle : son équivalent l'est avec la règle`, !ec7.length, ec7.join(' | '));
{ // SPF (11 décembre 2026) : démarches de sous-préfecture sans département, portées corrigées (portees_corrigees.json) :
  // le moteur lit le département de la sous-préfecture (M.depEffectif) et trouve la démarche par son titre dans ce département.
  const SPF={"DN-51035":"91","DN-51038":"91","DN-44184":"91","DN-44186":"91","DN-9939":"91","DN-84762":"10","DN-60909":"10","DN-60911":"10",
    "DN-63380":"10","DN-67168":"10","DN-67169":"10","DN-68291":"971","DN-155011":"971","DN-30012":"94","DN-52414":"49"};
  const pb=[];
  for (const [id,d] of Object.entries(SPF)) { const i=ix.byId.get(id), r=i===undefined?null:ix.recs[i];
    if (!r) { pb.push(id+' absente'); continue; }
    if (M.depEffectif(r)!==d) pb.push(id+' : depEffectif '+M.depEffectif(r)+' au lieu de '+d);
    if (!M.search(ix,r.t,{dep:d,k:20}).some(y=>y.r.id===id)) pb.push(id+' introuvable par son titre dans '+d); }
  verifie(`SPF ${Object.keys(SPF).length} démarches de sous-préfecture corrigées : M.depEffectif = département de la sous-préfecture ; trouvées par leur titre dans ce département`, !pb.length, pb.slice(0,5).join(' | ')); }
{ // DL (PR G, 10 décembre 2026) : le moteur lit le département du lieu « d'abord ». Une seule fonction (M.depEffectif) ; aucune
  // autre lecture de « .dep » d'une démarche dans moteur.js et ou_aller.js ; chaque démarche à dl est trouvée par son titre
  // avec « Dans mon département » = dl, et jamais avec son ancien dep ; Paris ne propose plus le formulaire de l'Indre.
  // Exceptions de la recherche des lectures : communes candidates (x.dep === c[0].dep), préfectures (P.prefectures).
  const src=['moteur.js','ou_aller.js'].map(f=>[f,require('fs').readFileSync(require('path').join(__dirname,f),'utf8')]);
  const lectures=src.flatMap(([f,t])=>t.split('\n').map((l,i)=>[f,i+1,l]).filter(([,,l])=>/\b(?:r|x)\.dep\b/.test(l)&&!/const depEffectif|x\.dep === c\[0\]\.dep|P\.prefectures/.test(l)).map(([f,i])=>f+':'+i));
  // Deux exceptions nommées (décision de Philippe, 1er janvier 2027) : anciennes sessions, derrière des titres presque identiques.
  const EXC=['DN-98585 absent de 78','DN-126007 absent de 59'];
  const DLs=ix.recs.filter(r=>r.dl), vus=[];
  for (const r of DLs) { const l=id=>M.search(ix,r.t,{dep:id,k:20}).some(y=>y.r.id===r.id); if (!l(r.dl)) vus.push(r.id+' absent de '+r.dl); if (l(r.dep)) vus.push(r.id+' encore dans '+r.dep); }
  const pb=vus.filter(x=>!EXC.includes(x)); for (const x of EXC) if (!vus.includes(x)) console.log('        exception DL devenue inutile, à retirer : '+x);
  const indre=M.search(ix,'premiere demande titre de sejour',{dep:'75',k:20}).map(y=>y.r.id).filter(id=>['DN-133831','DN-127406'].includes(id));
  verifie(`DL ${DLs.length} démarches avec dl : M.depEffectif(dl, dep) = dl, seule lecture du département (${lectures.length} autre) ; trouvées dans leur département du lieu, plus dans leur ancien dep ; « premiere demande titre de sejour » à Paris sans les formulaires de la préfecture de l'Indre`,
    M.depEffectif({dl:'36',dep:'75'})==='36' && M.depEffectif({dep:'75'})==='75' && M.depEffectif({})==='' && !lectures.length && DLs.length>0 && !pb.length && !indre.length,
    [...lectures, ...pb.slice(0,5), ...indre].join(' | ')); }
// CA (PR E1) : carte.js est le seul endroit qui charge Leaflet, crée une carte ou pose un fond : dans la page assemblée, et dans
// le gabarit et la version avec assistant quand ils sont là (hors CI). Hors du bloc /*carte:…*/, aucun L.map, L.tileLayer,
// L.circleMarker, ni adresse de leaflet.js ou leaflet.css ; ni ancienne légende (.legende .pt), ni fond « API KEY REQUIRED ».
// Mêmes adresses cdnjs et mêmes empreintes SRI que les deux chargeurs d'avant. Couleurs de renfort : contraste d'au moins 3:1
// sur les douze teintes les plus fréquentes du Plan IGN (relevées sur les captures de la PR E1) et sur le blanc.
{ const fs_=require('fs'), path_=require('path'), os_=require('os');
  const CJ=fs_.readFileSync(path_.join(__dirname,'carte.js'),'utf8');
  const horsCarte=(t)=>{ const i=t.indexOf('/*carte:début*/'), j=t.indexOf('/*carte:fin*/'); return i<0||j<i ? null : t.slice(0,i)+t.slice(j); };
  const INTERDIT=/\bL\.(?:map|tileLayer|circleMarker)\((?!\(|\w+\s*=>)|leaflet(?:\.min)?\.(?:js|css)\b|\.legende \.pt\b|API KEY REQUIRED/g;
  const fautes=(nom,t)=>{ const h=horsCarte(t); if (h===null) return [nom+' : marqueurs /*carte:…*/ absents']; return [...h.matchAll(INTERDIT)].map(m=>nom+' : '+m[0]); };
  const pages=[['trouver-sa-demarche.html',fs_.readFileSync(path_.join(__dirname,'..','..','trouver-sa-demarche.html'),'utf8')]];
  for (const f of ['page.html','artefact/version_ia.html']) { const g=path_.join(os_.homedir(),'Documents','cartographie','assistant',f); if (fs_.existsSync(g)) pages.push([f,fs_.readFileSync(g,'utf8')]); }
  const err=pages.flatMap(([n,t])=>fautes(n,t));
  const p0=pages[0][1], i0=p0.indexOf('/*carte:fin*/');
  const faux=fautes('faux',p0.slice(0,i0+13)+'\nL.tileLayer(IGN);\n'+p0.slice(i0+13)).length===1 && fautes('faux2',p0.replace('/*carte:début*/','')).length===1;
  const SRI_AVANT={js:'sha512-puJW3E/qXDqYp9IfhAI54BJEaWIfloJ7JWs7OeD5i6ruC9JZL1gERT1wjtwXFlh7CjE7ZJ+/vcRZRkIYIb6p4g==',css:'sha512-h9FcoyWjHcOcmEVkxOfTLnmZFWIH0iZhZT1H2TbOq55xssQGEJHEaIm+PgoUaZbRvQTNTluNOEfb1ZRy6D3BOw=='};
  const sri=CJ.includes(SRI_AVANT.js)&&CJ.includes(SRI_AVANT.css)&&CJ.includes('https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js')&&CJ.includes('https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css');
  const uns=['L.map(','L.tileLayer(IGN','L.tileLayer(OSM'].every(x=>CJ.split(x).length===2);
  const lum=(h)=>{const c=[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255).map(v=>v<=0.03928?v/12.92:((v+0.055)/1.055)**2.4);return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2];};
  const ratio=(a,b)=>{const x=lum(a),y=lum(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05);};
  const FONDS=['#e8e8d8','#f8f8f8','#d8e8d8','#a8d8e8','#d8d8d8','#f8f898','#e8e8c8','#f8c878','#e8d8c8','#d8d8c8','#c8c8c8','#c8c8b8','#ffffff'];
  const COUL=[...CJ.matchAll(/(\w+): "(#[0-9A-Fa-f]{6})"/g)].filter(m=>/COULEURS/.test(CJ.slice(Math.max(0,m.index-400),m.index))).map(m=>[m[1],m[2]]);
  const faibles=COUL.flatMap(([f,c])=>FONDS.filter(b=>ratio(c,b)<3).map(b=>f+' '+c+'/'+b));
  verifie(`CA Leaflet seulement dans carte.js (${pages.map(p=>p[0]).join(', ')}) : aucun L.map, L.tileLayer, L.circleMarker ni chargement de Leaflet hors de son bloc, plus de « .legende .pt » ; mêmes adresses et empreintes SRI qu'avant ; ${COUL.length} couleurs de forme à 3:1 au moins sur le fond ; cas faux vus`,
    !err.length&&faux&&sri&&uns&&COUL.length>=6&&!faibles.length, [...err.slice(0,5), faux?'':'cas faux non vu', sri?'':'SRI ou adresses changées', uns?'':'carte.js : L.map ou L.tileLayer en double', ...faibles].filter(Boolean).join(' | ')); }
// PN (régimes d'accompagnement) : points_numeriques_prefectures.json n'est lu que par le chemin du régime « etr » : une seule
// lecture (chargerPAN), appelée par pointsPAN seulement, et pointsPAN seulement derrière un test du régime « etr » ; cas faux
// (une lecture directe ajoutée, un appel de pointsPAN sans test du régime) vus.
{ const ou=fs.readFileSync(path.join(__dirname,'ou_aller.js'),'utf8');
  const fautes=(t)=>{ const code=t.split('\n').filter(l=>!/^\s*\/\//.test(l)).join('\n'), e=[];
    const lect=code.split('points_numeriques_prefectures.json').length-1; if (lect!==1) e.push(lect+' lecture(s) du fichier');
    if (!/const chargerPAN = \(\) => memo\("pan", \(\) => json\(DATA \+ "points_numeriques_prefectures\.json"\)\)/.test(code)) e.push('chargerPAN absent');
    const appelsC=[...code.matchAll(/chargerPAN\(\)/g)].length; if (appelsC!==1 || !/async function pointsPAN\(dep\) \{\s*let P; try \{ P = await chargerPAN\(\);/.test(code)) e.push('chargerPAN appelé hors de pointsPAN');
    const appels=code.split('\n').filter(l=>/pointsPAN\(/.test(l) && !/async function pointsPAN/.test(l));
    for (const l of appels) if (!/rg === "etr" && dep \? pointsPAN|\(dep \? pointsPAN\(dep\)/.test(l)) e.push('appel de pointsPAN hors régime : '+l.trim().slice(0,80));
    const garde=/if \(rg !== "etr"\) continue;\s*const dep = depRegime\(r\);\s*\(dep \? pointsPAN/.test(code); if (!garde) e.push('« Se faire aider » sans test du régime etr');
    return e; };
  const err=fautes(ou);
  const faux1=fautes(ou.replace('async function franceServices(el) {','async function franceServices(el) { json(DATA + "points_numeriques_prefectures.json");')).length>0;
  const faux2=fautes(ou.replace('    const P = origine() === "simple"','    pointsPAN("75");\n    const P = origine() === "simple"')).length>0;
  verifie(`PN points_numeriques_prefectures.json lu seulement par le chemin du régime « etr » (chargerPAN, pointsPAN derrière rg === "etr") ; cas faux vus`,
    !err.length&&faux1&&faux2, [...err, faux1?'':'cas faux (lecture directe) non vu', faux2?'':'cas faux (appel hors régime) non vu'].filter(Boolean).join(' | ')); }
// DE (consigne « deuil », attendus validés par l'éditeur le 26 décembre 2026) : la mort ou la disparition d'un proche (table
// « proche » de besoins.json, Moteur.proche) ; perdre une personne n'est pas perdre un papier ; père, mère, fille, viens.
{ const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')), T=TB.proche;
  const P=(q)=>{const C=M.choisir(ix,q,{k:20});return C.principal?C.principal.id:'';}, L=(q)=>M.lieux(q).lieux.map(l=>l.candidats[0].nom).join();
  const faute=(cas,f)=>cas.filter(([q,a])=>!a.split('|').includes(f(q))).map(([q])=>q+' → '+f(q));
  const DECES=["j'ai perdu mon père","j'ai perdu ma mère","j'ai perdu mon mari","j'ai perdu ma sœur","j'ai perdu un ami","je viens de perdre mon mari","mon père est mort","mon père est décédé","mon frère s'est suicidé","ma fille est décédée","décès d'un proche","perte d'un proche","que faire après un décès"].map(q=>[q,'SP-F16507']);
  const e1=faute(DECES,P);
  M.chargerBesoins({...TB,proche:undefined}); const f1=faute(DECES,P).length; M.chargerBesoins(TB);
  verifie(`DE1 mort d'un proche : « Un proche est décédé » en tête (${DECES.length} phrases) ; cas faux (table « proche » retirée) vu`, !e1.length&&f1>0, e1.length?e1.join(' | '):f1?'':'cas faux non vu');
  const PRECIS=[["compte bancaire de mon père décédé",'SP-F1451'],["carte grise de mon père décédé",'SP-F1480'],["mon père est décédé à l'étranger",'SP-F911'],["qui paie les obsèques de ma mère",'SP-F17059'],["aides après le décès de mon mari",'SP-F38529'],["congé pour le décès de mon père",'SP-F2278'],["renoncer à la succession de mon père",'SP-F1199'],["succession de mon père",'SP-F1199'],["mon mari a disparu",'SP-F31558'],["mon chien est mort",'SP-F33426'],["mon salarié est décédé",'SP-F24249']];
  const e2=faute(PRECIS,P); M.chargerBesoins({...TB,proche:{...T,cas:[],disparu:T.disparu}}); const f2=faute(PRECIS,P).length; M.chargerBesoins(TB);
  verifie(`DE2 questions précises : la fiche de la table (${PRECIS.length} phrases) ; cas faux (cas retirés) vu`, !e2.length&&f2>=4, e2.length?e2.join(' | '):f2?'':'cas faux non vu');
  const PAPIERS=[["mon père a perdu sa carte d'identité",'SP-F1344|SP-R13630'],["ma mère a perdu son passeport",'SP-F21246'],["mon mari a perdu son permis de conduire",'SP-R42947|SP-F1727'],["mon enfant a perdu sa carte d'identité",'SP-F1153'],["j'ai perdu ma carte d'identité",'SP-F1344'],["passeport perdu",'SP-F21246']];
  const e3=faute(PAPIERS,P), e3b=[...PAPIERS.map(x=>x[0]),"j'ai perdu mon emploi","mort pour la France","capital décès"].filter(q=>M.proche(q));
  verifie('DE3 un papier perdu reste un papier perdu ; « emploi », « mort pour la France » et « capital décès » ne sont pas la mort d\'un proche', !e3.length&&!e3b.length, [...e3,...e3b].join(' | '));
  const LIEUX=[["carte grise à Péré",'Péré'],["carte grise à Méré",'Méré'],["carte grise à Fillé",'Fillé'],["carte grise à Viens",'Viens'],["mairie Péré",'Péré'],["mairie de Viens",'Viens'],["carte grise de mon père",''],["carte grise de mon pere",''],["j'ai perdu ma mère",''],["passeport de ma fille",''],["je viens de perdre mon mari",''],["je dois payer à mon père",'']];
  const e4=faute(LIEUX,L), src=fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8'), m2={exports:{}};
  new Function('module','exports','require',src.replace('if (pris.has(i) || proche(i, prio)) return;','if (pris.has(i)) return;'))(m2,m2.exports,require);
  m2.exports.chargerCommunes(JSON.parse(fs.readFileSync(FC,'utf8'))); const f4=faute(LIEUX,(q)=>m2.exports.lieux(q).lieux.map(l=>l.candidats[0].nom).join()).length;
  verifie(`DE4 père, mère, fille, viens : communes seulement quand la question les nomme (${LIEUX.length} phrases) ; cas faux (règle retirée) vu`, !e4.length&&f4>=3, e4.length?e4.join(' | '):f4?'':'cas faux non vu');
  verifie('DE6 « mon père me maltraite » : pas de fiche sur la filiation en « Votre démarche »', !P('mon père me maltraite')&&P("choix du nom de famille d'un enfant par son père et sa mère")==='SP-F10505');
  const ids=[T.fiche,...T.suite,...T.suite_enfant,...T.suite_bebe,T.disparu.fiche,...T.disparu.suite,...T.cas.flatMap(c=>c.fiches)], abs=ids.filter(i=>!ix.byId.has(i));
  verifie('DE5 toutes les fiches de la table « proche » sont dans l\'index', !abs.length, abs.join(' ')); }
// BR (consigne « brocante », attendus écrits avant la correction, 26 décembre 2026) : la déclaration préalable de vente au
// déballage est supprimée ; même information en tête (SP-F22397), accord de la mairie rappelé sauf sur un terrain privé.
{ const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')); M.chargerBesoins(TB);
  const RUE=["brocante","Je veux organiser une brocante dans ma rue","organiser une brocante dans ma commune","vide-grenier","vide grenier","vide-greniers école","braderie","vente au déballage","déclaration préalable vente au déballage","cerfa 13939","cerfa n° 13939*01","formulaire 13939","déclarer une brocante en mairie","brocante association","foire à tout","brocante à Pornic","vente au déballage à Pornic","vide-grenier à Crolles","brocante à Castanet-Tolosan","brocante à Montreuil"];
  const PRIVE=["organiser une brocante sur un terrain privé","vide-grenier dans mon jardin","vente au déballage sur un parking privé","brocante chez moi"];
  const p=(q)=>M.choisir(ix,q,{k:20}).principal, info=(q)=>{const r=p(q);return !!r&&r.id==='SP-F22397'&&/ne se déclare plus en mairie/.test(M.rienAFaire(r,q)[0].phrase);}, mairie=(q)=>M.rienAFaire(p(q),q).some(x=>x.fiche==='SP-F31613'&&/autorisation d'occupation/.test(x.phrase));
  const e=[...RUE.filter(q=>!info(q)||!mairie(q)),...PRIVE.filter(q=>!info(q)||mairie(q))];
  M.chargerBesoins({...TB,sujets:undefined}); const f=RUE.filter(q=>!info(q)).length; M.chargerBesoins(TB);
  verifie(`BR1 brocante, vide-grenier, braderie, vente au déballage, cerfa 13939 : « ne se déclare plus » en tête, accord de la mairie rappelé (${RUE.length} phrases), pas sur un terrain privé (${PRIVE.length}) ; cas faux (table retirée) vu`, !e.length&&f>0, e.length?e.join(' | '):f?'':'cas faux non vu');
  const PREC=[["registre des vendeurs brocante",'SP-R77258'],["attestation sur l'honneur vide-grenier",'SP-R10959'],["buvette brocante",'SP-F24345']], AUTRE=["antiquaire brocanteur","manifestation sur la voie publique","fête des voisins","cerfa 14023","marché de noël","déclaration de vente d'un véhicule"];
  const e2=[...PREC.filter(([q,i])=>(p(q)||{}).id!==i).map(x=>x[0]),...AUTRE.filter(q=>M.proche(q))];
  verifie('BR2 questions précises (registre, attestation, buvette) : leur fiche ; les autres questions ne sont pas captées', !e2.length, e2.join(' | '));
  const enTete=RUE.concat(PRIVE,'déclaration préalable','manifestation').filter(q=>M.choisir(ix,q,{k:20}).liste.some(r=>r.id==='SP-R18906'));
  const CO=ix.recs.filter(r=>r.co), sansCo=[["organiser une manifestation à Grenoble",'DN-105841'],["organiser une manifestation à Toulouse",'DN-14462'],["demande d'occupation du domaine public à Agen",'DN-6627']].filter(([q,i])=>(p(q)||{}).id===i), avecCo=["organisation de manifestation à Crolles","demande d'occupation du domaine public à Boé"].filter(q=>!/^DN-(105841|6627)$/.test((p(q)||{}).id));
  const garde=CO.map(r=>r.co); CO.forEach(r=>{delete r.co;}); const f3=(p("demande d'occupation du domaine public à Agen")||{}).id==='DN-6627'; CO.forEach((r,i)=>{r.co=garde[i];});
  verifie(`BR3 SP-R18906 n'est plus proposée ; démarche réservée à une commune (${CO.length}) : jamais « Votre démarche » ailleurs, même dans le département ; cas faux (commune retirée) vu`, !ix.byId.has('SP-R18906')&&!enTete.length&&CO.length===5&&!sansCo.length&&!avecCo.length&&f3, [...enTete,...sansCo.map(x=>x[0]),...avecCo].join(' | ')||(f3?'':'cas faux non vu')); }
// SU (« démarches supprimées », attendus écrits avant le code, 26 décembre 2026) : vente en liquidation (SP-F37880, SP-R22278
// écartée) et Bloctel (SP-F33267, phrase réservée à ce sujet : la fiche traite aussi des spams).
{ const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')); M.chargerBesoins(TB);
  const LIQ=["vente en liquidation","déclaration de vente en liquidation","déclarer une vente en liquidation en mairie","liquidation de stock","liquidation totale avant fermeture","cerfa 14809","cerfa n° 14809*01","liquidation magasin"];
  const BLO=["bloctel","s'inscrire sur bloctel","inscription bloctel","liste rouge démarchage bloctel","bloquer le démarchage téléphonique","démarchage téléphonique","signaler un démarchage téléphonique","ne plus être démarché par téléphone"];
  const AUTRE=["soldes","liquidation judiciaire","liquidation de ma retraite","spam sms","démarchage à domicile","signalconso"];
  const p=(q)=>M.choisir(ix,q,{k:20}).principal, dit=(q,id,re)=>{const r=p(q),l=M.rienAFaire(r,q);return !!r&&r.id===id&&!!l[0]&&re.test(l[0].phrase);};
  const liq=(q)=>dit(q,'SP-F37880',/ne se déclare plus en mairie, et l'inventaire n'est plus obligatoire/)&&M.supprimee(p(q),q).sansGuichet;
  const blo=(q)=>{const l=M.rienAFaire(p(q),q);return dit(q,'SP-F33267',/n'est plus nécessaire de s'inscrire sur Bloctel/)&&l.length===2&&/SignalConso/.test(l[1].phrase)&&l[1].fiche==='SP-R58969'&&!l[1].mairie&&!!M.supprimee(p(q),q);};
  const e=[...LIQ.filter(q=>!liq(q)),...BLO.filter(q=>!blo(q))];
  M.chargerBesoins({...TB,sujets:undefined}); const f=[...LIQ,...BLO].filter(q=>!(M.rienAFaire(p(q),q).length)).length; M.chargerBesoins(TB);
  verifie(`SU1 vente en liquidation (${LIQ.length} phrases) et Bloctel (${BLO.length}) : l'information en tête, SignalConso rappelé ; cas faux (table retirée) vu`, !e.length&&f>0, e.length?e.join(' | '):f?'':'cas faux non vu');
  const r=ix.byId.get('SP-F33267'), rec=typeof r==='number'?ix.recs[r]:r, garde=rec.raf, e2=AUTRE.filter(q=>M.proche(q)||M.rienAFaire(p(q),q).length);
  rec.raf=garde.slice(0,3); const f2=M.rienAFaire(p('spam sms'),'spam sms').length>0; rec.raf=garde;
  verifie('SU2 « spam sms » (même fiche que Bloctel) et les autres questions : pas la phrase ; cas faux (condition retirée) vu', !e2.length&&f2, e2.join(' | ')||(f2?'':'cas faux non vu'));
  verifie("SU3 SP-R22278 (cerfa 14809) n'est plus dans l'index ; la mairie n'est cherchée que pour la brocante", !ix.byId.has('SP-R22278')&&M.rienAFaire(p('brocante'),'brocante')[1].mairie===true); }
// RT (« Contacts utiles », attendus écrits avant le code, 26 décembre 2026) : « liquider sa retraite », c'est la demander.
{ const RT=["liquidation de retraite","liquidation de ma retraite","liquider ma retraite","liquider sa retraite","demande de liquidation de retraite","liquidation de la retraite","liquidation de pension de retraite"];
  const C=(q)=>M.choisir(ix,q,{k:20}), douane=(q)=>C(q).liste.some(r=>r.id==='SP-R54704'), id=(q)=>(C(q).principal||{}).id;
  const e=RT.filter(q=>id(q)!=='SP-R42866'||id(q)!==id('demande de retraite')||douane(q));
  const e2=[["liquidation judiciaire",'SP-F37436'],["vente en liquidation",'SP-F37880'],["retraite complémentaire",id("retraite complémentaire")]].filter(([q,i])=>id(q)!==i||id(q)==='SP-R42866');
  const src=fs.readFileSync(path.join(__dirname,'moteur.js'),'utf8'), m2={exports:{}}, cle='"liquider ma retraite"'; new Function('module','exports','require',src.replace(cle,'"liquider ma retraite xx"'))(m2,m2.exports,require);
  const ix2=m2.exports.build(JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','index.json'),'utf8'))), f=(m2.exports.choisir(ix2,"liquider ma retraite",{k:20}).principal||{}).id!=='SP-R42866';
  verifie(`RT1 liquidation de retraite (${RT.length} phrases) : la demande de retraite, jamais l'argent liquide à la douane ; liquidation judiciaire et vente en liquidation inchangées ; cas faux (expression retirée) vu`, !e.length&&!e2.length&&f, [...e,...e2.map(x=>x[0])].join(' | ')||(f?'':'cas faux non vu')); }
// DS (consigne « deuil, suite », attendus écrits avant le code, 26 décembre 2026).
{ const TB=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','besoins.json'),'utf8')), CS=JSON.parse(fs.readFileSync(path.join(__dirname,'..','..','donnees','assistant','contacts_sp.json'),'utf8')); M.chargerBesoins(TB);
  const C=(q)=>M.choisir(ix,q,{k:20});
  const FC=["fausse couche","j'ai fait une fausse couche","Fausse-couche","fausses couches","perte de grossesse","arrêt de travail fausse couche","fausse couche à Nantes","interruption spontanée de grossesse"];
  const AUTRE=["mon chien est mort","acte de décès","capital décès","pension de réversion","déclarer un décès","déclaration de grossesse","interruption volontaire de grossesse","carte grise","ma soeur a disparu","couches pour bébé"];
  const bon=(q)=>{const c=C(q);return !!c.reponse&&!c.liste.length&&!c.principal&&/^https:\/\/www\.ameli\.fr\//.test(c.reponse.url)&&/ameli\.fr, page du \d+ \S+ \d{4}/.test(c.reponse.source);};
  const e=[...FC.filter(q=>!bon(q)),...AUTRE.filter(q=>C(q).reponse||M.deces(q))];
  M.chargerBesoins({...TB,sujets:undefined}); const f=FC.some(q=>!C(q).reponse); M.chargerBesoins(TB);
  verifie(`DS1 fausse couche, perte de grossesse (${FC.length} phrases) : le texte et le lien de l'Assurance maladie seuls ; ${AUTRE.length} autres questions inchangées ; cas faux (table retirée) vu`, !e.length&&f, e.join(' | '));
  const DEC=["mon père est mort","j'ai perdu ma mère","décès d'un proche","mon bébé est mort","ma fille est décédée","que faire après un décès","carte grise de mon père décédé","compte bancaire de mon père décédé","mon père est mort à l'étranger","succession de mon père","renoncer à la succession de mon père","congé décès de mon père","aide décès conjoint","qui paie les obsèques de ma mère","mon salarié est décédé","mon père est mort, j'habite à Rezé"];
  const PREC=["acte de décès de mon père","pension de réversion après la mort de mon mari"];   // un papier, une pension : « vous êtes… » disparaît, la réponse et son bouton éventuel restent
  const e2=[...DEC.filter(q=>{const p=C(q).principal;return !p||!M.deces(q,p);}),...PREC.filter(q=>{const p=C(q).principal;return !M.deces(q)||!!p&&M.deces(q,p);})];
  verifie(`DS2 décès : la réponse est la fiche, sans « Faire la démarche » (${DEC.length} phrases) ; un papier ou une pension demandés gardent leur réponse (${PREC.length})`, !e2.length, e2.join(' | '));
  const K=TB.proche.contacts, lieux=(i)=>CS.fiches[i].map(k=>CS.lieux[k]), VHU=(l)=>l.some(x=>/VHU/.test(x.t));
  const absents=Object.entries(K).flatMap(([i,l])=>l.filter(t=>!lieux(i).some(x=>x.t===t)).map(t=>i+' '+t));
  const e3=Object.keys(K).filter(i=>!VHU(lieux(i))||VHU(M.contactsRetenus(i,"mon père est mort",lieux(i)))||!M.contactsRetenus(i,"mon père est mort",lieux(i)).length||M.contactsRetenus(i,"épave voiture",lieux(i)).length!==lieux(i).length);
  verifie('DS3 décès : contacts retenus par l\'éditeur, présents dans la fiche, sans « Démolisseurs de VHU » ; hors décès, tous les contacts de la fiche', !absents.length&&!e3.length, [...absents,...e3].join(' | ')); }
// LP (PR E2) : « Où aller » lit les France services et les lieux d'accompagnement par département ; les fichiers complets ne
// sont lus que dans le repli (complets, dans lieuxCommune), avec son cas faux (une lecture directe réintroduite est vue).
// lieuxCommune évalué sur les vrais fichiers : Paris sans fichier complet, NFS = nombre de france_services.json (ATT, totaux) ; Wallis-et-Futuna (5e France
// services à plus de 50 km) : repli, fichiers complets.
{ const fs_=require('fs'), path_=require('path'), vm=require('vm'), OU=fs_.readFileSync(path_.join(__dirname,'ou_aller.js'),'utf8'), DA=path_.join(__dirname,'..','..','donnees','assistant');
  const lectures=(t)=>t.split('\n').filter(l=>/["'`](?:france_services|mediation_numerique)\.json["'`]/.test(l)&&!/^\s*\/\//.test(l));
  const okLect=(t)=>{ const l=lectures(t); return l.length===1&&/const complets = async \(motif\) =>/.test(l[0]); };
  const faux=OU.replace('const chargerLieux =','const autre = () => json(DATA + "france_services.json");\n  const chargerLieux =');
  const src=OU.slice(OU.indexOf('  function km('),OU.indexOf('\n',OU.indexOf('    return 2 * R * Math.asin')))+'\n  }\n'+OU.slice(OU.indexOf('const LISTE_FS'),OU.indexOf('\n',OU.indexOf('const inviterFS')));
  const cx={}; vm.runInNewContext(src+'\n;this.X={km,lieuxCommune};',cx);
  const run=(c)=>{ const j=[]; return cx.X.lieuxCommune(c,'',(f)=>{ j.push(f); return Promise.resolve(JSON.parse(fs_.readFileSync(path_.join(DA,f),'utf8'))); },cx.X.km).then(l=>({l,j})); };
  const V=JSON.parse(fs_.readFileSync(path_.join(DA,'voisins_departements.json'),'utf8'));
  ATTENTES.push(Promise.all([run({nom:'Paris',code:'75056',dep:'75',lat:48.859,lon:2.347}),run({nom:'Uvea',code:'98613',dep:'986',lat:-13.28,lon:-176.17})]).then(([p,w])=>{
    const pOk=!p.l.repli&&!p.j.some(f=>/^(france_services|mediation_numerique)\.json$/.test(f))&&p.l.nfs===ATT.nfs&&p.j.includes('france_services/_sans_dep.json')&&p.j.includes('mediation_numerique/_sans_dep.json');
    const wOk=!!w.l.repli&&w.j.includes('france_services.json')&&w.j.includes('mediation_numerique.json')&&w.l.nfs===ATT.nfs;
    verifie(`LP « Où aller » : fichiers complets lus seulement dans le repli (cas faux vu) ; Paris : ${p.j.length} fichiers par département (dont les _sans_dep.json), aucun fichier complet, NFS ${p.l.nfs} (totaux ${V.totaux.france_services}) ; Uvea (986) : repli « ${w.l.repli} »`,
      okLect(OU)&&!okLect(faux)&&pOk&&wOk&&/window\.NFS = l\.nfs;/.test(OU)&&V.totaux.france_services===ATT.nfs, JSON.stringify({lect:lectures(OU).length,faux:okLect(faux),p:p.j,w:w.j,rp:w.l.repli})); })); }
// ---------- Numéros et mairies (27 décembre 2026) : règles vues sur l'index réel, chacune avec un cas faux.
{ const C=(q,o={})=>M.choisir(ix,q,{...o,k:20}), p=(q,o)=>(C(q,o).principal||{}).id||'';
  verifie('NM1 un numéro de CERFA ou de démarche mène à sa fiche, quel que soit le public ou le département choisi ; cas faux : « carte grise » n\'est pas un numéro',
    p('cerfa 13750')==='SP-R13567'&&p('Cerfa n° 13 750*05',{pub:'association',dep:'33'})==='SP-R13567'&&p('DN-69348')==='DN-69348'&&M.numeroSaisi(ix,'carte grise')===null, [p('cerfa 13750'),p('DN-69348')].join(' '));
  verifie('NM2 numéro inconnu saisi seul : aucun résultat ; avec d\'autres mots, la question est cherchée comme sans lui',
    !C('cerfa 99999').liste.length&&!C('99999').liste.length&&!C('démarche 999999').liste.length&&C('cerfa 99999 carte grise').liste.length>5);
  const deux=C('13973'); verifie('NM3 numéro commun à un CERFA et à une démarche : les deux, sans « Votre démarche » ; cas faux : « cerfa 13973 » ne montre pas la démarche',
    !deux.principal&&deux.numero.sorte==='deux'&&deux.possibles.some(r=>r.k==='sp')&&deux.possibles.some(r=>r.id==='DN-13973')&&!C('cerfa 13973').liste.some(r=>r.k==='dn'), deux.possibles.map(r=>r.id).join(' '));
  verifie('NM4 réponse fixée par l\'éditeur gardée : « cerfa 13939 » (brocante) n\'est pas traité comme un numéro', M.numeroSaisi(ix,'cerfa 13939')===null&&C('cerfa 13939').proche===true);
  const ma=q=>(M.mairieSeule(q)||{}).code||'';
  verifie('NM5 « mairie de… » : la commune, article compris ; cas faux : commune seule, autre objet, commune inconnue',
    ma('mairie de Limoges')==='87085'&&ma('mairie du Mans')==='72181'&&ma('mairie de Paris')==='75056'&&ma('mairie 87000 Limoges')==='87085'&&!ma('Vienne')&&!ma('mairie de Limoges acte de naissance')&&!ma("carte d'identité mairie de Blois")&&!ma('passeport mairie de Blois')&&!ma('mairie de Zzyx')&&!ma('contacter la mairie'), ['mairie de Limoges','mairie du Mans','mairie de Paris'].map(ma).join(' '));
  const L=C('mairie de Limoges'), S=C('mairie de Saint-Denis');
  verifie('NM6 démarches de la mairie demandée seulement, sans « Votre démarche » ; « Saint-Denis » n\'est ni « Seine-Saint-Denis » ni une commune plus longue',
    !L.principal&&L.liste.length>=5&&L.liste.every(r=>/limoges/i.test(r.o))&&S.liste.every(r=>/(mairie|ville|commune) de saint[- ]denis(?![- ]?(en|sur|les|d))/i.test(r.o))&&S.mairie.candidats.length===2, L.liste.length+' démarches ; '+S.liste.map(r=>r.o).join(' | ')); }
const enTete=M.search(ix,'inscription liste électorale',{k:5}).map(x=>x.r.id);
console.log(`        (classement, hors fautes : « inscription liste électorale » → ${enTete.join(' ')} ; SP-R16396 en ${enTete.indexOf('SP-R16396')+1}e position)`);
Promise.all(ATTENTES).then(()=>{
console.log(`\n${echecs?echecs+' échec(s)':'Toutes les situations de référence passent'}${attente?', '+attente+' en attente':''}.`);
if(echecs) process.exit(1); });
