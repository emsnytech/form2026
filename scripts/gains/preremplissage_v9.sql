-- Gains du préremplissage, version 9 (décembre 2026). Inchangé en version 10. Lancé par scripts/gains_v10.py --construire, jamais seul :
-- le script attache form.duckdb (base f, lecture seule) et le CSV v8 (vue csv), puis lit la sortie.
-- Tout est en secondes par dossier. Une information vaut 10 s, moitié moins si le champ est facultatif.

-- 1. Champs, et repérage v7 (« une API pourrait fournir cette donnée ») : sert seulement à reclasser en potentiel
--    ce que la v8 comptait à tort comme réalisé.
CREATE TEMP TABLE ch AS
SELECT
  demarche, niveau, parent, descriptif,
  type_champ,
  libelle,
  obligatoire,
  CASE WHEN type_champ='PieceJustificative' THEN
    CASE WHEN libelle ILIKE '%kbis%' OR libelle ILIKE '%k-bis%' OR libelle ILIKE '%extrait rcs%' OR libelle ILIKE '%extrait k%bis%'
           OR libelle ILIKE '%statuts%'
           -- "bilan" seul est trop générique (bilan de l'action/formation/pédagogique/qualitatif/prévisionnel
           -- ne sont PAS le bilan comptable déposé au greffe/DGFIP) : on exige un contexte comptable explicite,
           -- et on exclut les faux-amis même s'ils contiennent ce contexte par accident.
           OR (
             libelle ILIKE '%bilan%'
             AND (libelle ILIKE '%exercice%' OR libelle ILIKE '%comptable%' OR libelle ILIKE '%compte de r%sultat%'
                  OR libelle ILIKE '%commissaire aux comptes%' OR libelle ILIKE '%liasse fiscale%')
             AND NOT (libelle ILIKE '%pr%visionnel%' OR libelle ILIKE '%formation%' OR libelle ILIKE '%p%dagogique%'
                      OR libelle ILIKE '%qualitatif%' OR libelle ILIKE '%comp%tences%' OR libelle ILIKE '%carbone%'
                      OR libelle ILIKE '%hydrique%' OR libelle ILIKE '%social%' OR libelle ILIKE '%de l''action%')
           )
           OR libelle ILIKE '%liasse fiscale%' OR libelle ILIKE '%compte de r%sultat%'
           OR libelle ILIKE '%certificat fiscal%'
           OR (libelle ILIKE '%attestation fiscale%' AND libelle NOT ILIKE '%parent%')
           OR libelle ILIKE '%attestation urssaf%' OR libelle ILIKE '%attestation de vigilance%' OR libelle ILIKE '%certificat de situation sociale%'
           OR libelle ILIKE '%attestation msa%'
           OR libelle ILIKE '%attestation p%le emploi%' OR libelle ILIKE '%attestation france travail%'
           OR libelle ILIKE '%certificat d''immatriculation%' OR libelle ILIKE '%carte grise%'
           OR libelle ILIKE '%justificatif d''immatriculation%'
      THEN true ELSE false END
  ELSE NULL END AS p,
  CASE WHEN type_champ NOT IN ('PieceJustificative','HeaderSection','Explication') THEN
    CASE WHEN type_champ IN ('Siret','RNA','Commune','Departement','Region','Pays','Epci','AnnuaireEducation','RNF') THEN true
         WHEN libelle ILIKE '%siren%' OR libelle ILIKE '%d%nomination%' OR libelle ILIKE '%raison sociale%'
           OR libelle ILIKE '%forme juridique%' OR libelle ILIKE '%activit% principale%' OR libelle ILIKE '%code ape%' OR libelle ILIKE '%code naf%'
           OR libelle ILIKE '%chiffre d''affaires%' OR libelle ILIKE '%capital social%' OR libelle ILIKE '%tva intracommunautaire%'
           OR libelle ILIKE '%effectif de l''entreprise%' OR libelle ILIKE '%effectif de l''%tablissement%'
           OR libelle ILIKE '%immatriculation du v%hicule%' OR libelle ILIKE '%carte grise%'
           OR libelle ILIKE '%si%ge social%' OR libelle ILIKE '%immatriculation au rcs%'
      THEN true ELSE false END
  ELSE NULL END AS i
FROM f.champs;
CREATE TEMP TABLE t AS SELECT *, coalesce(i,false) OR coalesce(p,false) AS flag,
 CASE WHEN type_champ IN ('PieceJustificative','Carte') THEN 180 WHEN type_champ IN ('RNA','Iban','Textarea','Siret','AnnuaireEducation','QuotientFamilial','EtudiantBoursier') THEN 60 WHEN type_champ IN ('HeaderSection','Explication') THEN 0 ELSE 10 END rempl,
 CASE WHEN descriptif IS NULL OR trim(descriptif)='' THEN 0 ELSE len(regexp_split_to_array(trim(regexp_replace(descriptif,'<[^>]+>',' ','g')),'\s+')) END mots
FROM ch;

-- 2. Part « champs » du réalisé v8 (hors identité), par démarche, et son rejeu n1.
CREATE TEMP TABLE x AS SELECT csv.demarche, csv.for_individual pp, csv.nb_dossiers nd, csv.duree_estimee_totale_s_v7 tot,
 csv.duree_realise_s_v7_30 - csv.identite_duration_s_v7*(CASE WHEN csv.for_individual THEN .3 ELSE 1 END) hors, coalesce(r.n1,0) n1
FROM csv LEFT JOIN (SELECT demarche, sum((round(mots*60/140.0)+rempl)/(CASE WHEN obligatoire THEN 1 ELSE 2 END)) n1
 FROM t WHERE flag AND niveau=1 GROUP BY 1) r USING(demarche);

-- 3. Ce que la plateforme remplit vraiment : identité, champs Siret, RNA, RNF, annuaire de l'éducation, adresse.
CREATE TEMP TABLE f AS SELECT t.*, CASE WHEN obligatoire THEN 1 ELSE .5 END w, lower(strip_accents(trim(libelle))) l,
 (round(mots*60/140.0)+rempl)/(CASE WHEN obligatoire THEN 1 ELSE 2 END) d FROM t WHERE niveau=1;
CREATE TEMP TABLE g AS SELECT f.*, type_champ IN ('Text','Textarea','DropDownList','Departement','Region','Date','Number','IntegerNumber') ord,
 (type_champ IN ('Address','Commune') AND regexp_matches(l,'siege') AND NOT regexp_matches(l,'different|autre que|hors siege')) siege FROM f;
CREATE TEMP TABLE k AS SELECT demarche,
 coalesce(sum(w) FILTER (type_champ='Siret'),0) si, coalesce(sum(w) FILTER (type_champ='RNA'),0) rna, coalesce(sum(w) FILTER (type_champ='RNF'),0) rnf, coalesce(sum(w) FILTER (type_champ='AnnuaireEducation'),0) ae,
 coalesce(sum(w) FILTER (type_champ='Address' AND NOT siege),0) ad, coalesce(sum(w) FILTER (type_champ='Address' AND siege),0) ads,
 coalesce(sum(w) FILTER (type_champ='Commune' AND NOT siege),0) co, coalesce(sum(w) FILTER (type_champ='Commune' AND siege),0) cos,
 coalesce(sum(w) FILTER (ord AND regexp_matches(l,'^(le |votre )?code postal')),0) r_cp,
 coalesce(sum(w) FILTER (ord AND regexp_matches(l,'^(la |votre )?(commune|ville)\b')),0) r_co,
 coalesce(sum(w) FILTER (ord AND regexp_matches(l,'^(le |votre )?departement')),0) r_de, coalesce(sum(w) FILTER (ord AND regexp_matches(l,'^(la |votre )?region')),0) r_re,
 least(1,count(*) FILTER (ord AND regexp_matches(l,'raison sociale|denomination')))+least(1,count(*) FILTER (ord AND regexp_matches(l,'forme juridique|statut juridique')))
 +least(1,count(*) FILTER (ord AND regexp_matches(l,'\b(naf|ape)\b')))+least(1,count(*) FILTER (ord AND regexp_matches(l,'date de creation')))+least(1,count(*) FILTER (siege OR (ord AND regexp_matches(l,'adresse.*siege')))) r_si,
 least(1,count(*) FILTER (ord AND regexp_matches(l,'(nom|titre|denomination).*association')))+least(1,count(*) FILTER (ord AND regexp_matches(l,'objet.*association')))+least(1,count(*) FILTER (ord AND regexp_matches(l,'date de (creation|declaration|publication)'))) r_rna
 FROM g GROUP BY 1;
CREATE TEMP TABLE m AS SELECT x.*, k.* EXCLUDE(demarche),
 CASE WHEN pp THEN 0 ELSE 60 END id_pm, CASE WHEN pp THEN 30 ELSE 0 END id_pp,
 10*greatest(0,6-r_si)*si s_siret, 10*greatest(0,6-r_rna)*rna s_rna, 50*rnf s_rnf, 50*ae s_ae,
 CASE WHEN pp AND si=0 THEN ad+ads ELSE ad END A, CASE WHEN pp AND si=0 THEN co+cos ELSE co END C FROM x LEFT JOIN k USING(demarche);
CREATE TEMP TABLE n AS SELECT *, 10*(greatest(0,A-r_cp)+greatest(0,A-r_co)) a2 FROM m;
CREATE TEMP TABLE o AS SELECT g.demarche, CASE WHEN type_champ IN ('Siret','RNA','RNF','AnnuaireEducation') THEN 'reliés' WHEN type_champ IN('Address','Commune') THEN 'adresse et commune'
 WHEN type_champ IN ('Departement','Region','Pays','Epci') THEN 'listes' WHEN p THEN 'pièces' ELSE 'ordinaires' END cat, sum(d) d, count(*) nb FROM g WHERE flag GROUP BY 1,2;
CREATE TEMP TABLE zz AS SELECT n.*, CASE WHEN pp THEN 0 ELSE 10*least(6,coalesce(r_si,0)) END ded,
 coalesce(s_siret,0)+coalesce(s_rna,0)+coalesce(s_rnf,0)+coalesce(s_ae,0) rel, coalesce(a2,0) adr FROM n;

-- 4. Sortie : une ligne par démarche.
COPY (SELECT demarche, id_pm+id_pp identite, ded redemandee, rel champs, adr adresse,
 CASE WHEN n1>0 THEN hors*coalesce((SELECT sum(o.d) FROM o WHERE o.demarche=zz.demarche AND cat IN ('ordinaires','pièces')),0)/n1 ELSE 0 END potentiel_ajoute
 FROM zz ORDER BY demarche) TO '@SORTIE@' (HEADER, DELIMITER ',');
