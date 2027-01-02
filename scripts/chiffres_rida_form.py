#!/usr/bin/env python3
"""Colonne FORM de la vue « Couverture RIDA » (explorer.html#rida) : chiffres et dates calculés depuis les fichiers du dépôt.

    python3 scripts/chiffres_rida_form.py            # clé ; valeur ; règle (lecture seule)
    python3 scripts/chiffres_rida_form.py --check    # échoue si un chiffre ou une date de la colonne ne suit plus les données
    python3 scripts/chiffres_rida_form.py --ecrire   # remplace les seuls chiffres et dates calculés, liste les écarts

--ecrire ne touche ni aux phrases ni aux statuts (form, form_effet). Dernière étape de la préparation de maj.py, donc avant les
contrôles. Elle ne bloque jamais la mise à jour : si un texte ne correspond plus à CELLULES, ou si une source a changé de forme,
rien n'est écrit, une ligne ALERTE va au rapport et --check échoue ensuite. À relancer après toute modification manuelle du
catalogue ou de l'Observatoire. Test et cas faux : scripts/test_chiffres_rida.py.

Un Cerfa cité par une démarche est un lien candidat, pas une équivalence : dn_dila_lien_direct et dn_candidates ne s'additionnent pas.
"""
import argparse, csv, json, re, sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
SEUIL_ECART = 5   # %, écart signalé à Philippe

# Chiffres et dates de chaque cellule, dans l'ordre du texte (hors `code`) : clé calculée, ou « = » suivi d'une valeur écrite à la
# main, qui ne change que sur décision (éditions et relevés datés, notes de résultats). Cellule absente : aucun chiffre.
CELLULES = {
    ("1", "Libellé"): "dn_repertoire | dila",
    ("1", "Identifiants RIDA, JDMA et autres"): "essentielles | =juillet 2026 | rida_2022_encore_dila | rida_2022 | =2022 | dn_jdma | dn_repertoire",
    ("1", "Ministère de rattachement"): "dn_ministere | dn_repertoire | ministeres | dn_collectivite | cerfa_AttributionMinisterielle | cerfa_codes | date_registre",
    ("1", "DAC ou opérateur"): "services | operateurs_nationaux",
    ("1", "Entité référente de la démarche et coordonnées"): "date_contacts | dn_contact_tel_ou_courriel | dn_repertoire | dn_contact_adresse | dn_siret",
    ("1", "Mots-clés"): "dn_mots_cles | dn_repertoire | dila_theme | dila",
    ("2", "Nature de la démarche"): "sva_regime | =28 octobre 2026 | dn_agrement_subvention",
    ("2", "Publics cibles"): "dn_public | dn_repertoire",
    ("2", "Moments de vie"): "dn_evenement | dila_evenement | dn_hors_perimetre",
    ("2", "Périodicité / saisonnalité"): "dila_calendrier",
    ("2", "Origine de la démarche"): "juridique_classees | =1er octobre 2026",
    ("2", "Base juridique"): "dn_cadre | fiches_reference_juridique | fiches | cerfa_FondementsJuridiques | cerfa_codes | date_registre",
    ("2", "Finalité"): "=50",
    ("2", "Date d’entrée en vigueur"): "cerfa_DateEffet | cerfa_codes | cerfa_DateHomologation | date_registre",
    ("2", "Date de clôture"): "date_limites | dn_date_limite",
    ("3", "URL d’information des usagers sur la démarche"): "dn_site",
    ("3", "URL service-public.gouv.fr"): "dn_dila_lien_direct | dn_candidates | dn_candidates_12156_15059 | =12156 | =15059",
    ("3", "Guichet de proximité"): "dila_ou_s_adresser | dila_pivot | date_france_services | date_prefectures",
    ("3", "Service public de traitement / instruction"): "services | services_siret | dn_siret",
    ("3", "Assistance aux usagers (structures et canaux)"): "dn_contact_tel_ou_courriel | date_contacts | dila_qui_peut_aider | date_france_services | date_mediation",
    ("4", "Numéro Cerfa"): "cerfa_codes | date_registre | dn_cerfa_catalogue | cerfa_cites | dn_cerfa_repertoire | =12156 | =15059",
    ("4", "Numéros"): "cerfa_emetteur_pct | date_registre",
    ("4", "Dates de validité"): "date_registre",
    ("4", "Nature de document (formulaire / notice)"): "cerfa_Notice | cerfa_codes | date_registre | dn_notice",
    ("4", "Type de formulaire"): "dila_ressources | cerfa_static_dynamic | date_registre",
    ("4", "Diffusion et disponibilité en ligne"): "dila_en_ligne | dila_papier",
    ("5", "Volumétrie annuelle totale et par canal"): "=2024 | essentielles_volumetrie_totale | =juillet 2026",
    ("5", "Modalités de dépôt possibles + exclusivité numérique"): "dila_voies | dila",
    ("5", "Taux d’utilisation de la téléprocédure"): "essentielles_pct_recours_numerique | essentielles | =juillet 2026",
    ("5", "Modalités d’authentification"): "essentielles_franceconnect | essentielles | =juillet 2026",
    ("5", "Conformité RGAA"): "observatoire_rgaa | observatoire_rgaa_taux | mois_observatoire | plateforme_rgaa | =avril 2025",
    ("5", "Taux DLNUF et proactivité"): "essentielles_score_dlnuf | essentielles_dlnuf_zero | =juillet 2026",
    ("5", "Délai de traitement"): "dila_delai",
    ("5", "Niveau de dématérialisation"): "dila_etapes",
    ("5", "Charge administrative"): "dn_duree | dn_repertoire | =septembre 2026",
    ("5", "Notes JDMA (satisfaction, clarté, autonomie, aide joignable)"): "essentielles_note_satisfaction | =juillet 2026 | date_spp | spp_dila | spp_dn | spp_dn_organismes",
    ("5", "Application SVA / SVR"): "=2 806 | =28 octobre 2026 | =130 | =155",
    ("6", "Libellé"): "champs_champs | champs_demarches | =septembre 2026 | cerfa_analyses_champs | cerfa_analyses",
    ("6", "Donnée déjà connue de l’administration"): "types_donnees",
    ("6", "Donnée déjà mise à disposition techniquement par l’administration"): "types_donnees_source | types_donnees | types_pieces_source | types_pieces",
    ("6", "Donnée pré-renseignée"): "dn_prerempli",
    ("6", "Donnée conditionnée"): "dn_donnees_conditionnees | dn_donnees",
    ("7", "Libellé"): "champs_pieces | =septembre 2026 | types_pieces",
    ("7", "Date / période de référence"): "=1",
    ("7", "PJ conditionnée"): "dn_pieces_obligatoires | dn_pieces | date_formulaires_dn | dn_pieces_conditionnees | dn_pieces_obligatoires_conditionnees",
}


def calculer(R):
    """[(clé, valeur, règle)] depuis les fichiers du dépôt."""
    J = lambda p: json.loads((R / p).read_text(encoding='utf-8'))
    A = 'donnees/assistant/'
    L = []
    def d(cle, val, regle): L.append((cle, val, regle))

    meta, idx = J(A+'index_meta.json'), J(A+'index.json')
    dn = [x for x in idx if x['k'] == 'dn']; sp = [x for x in idx if x['k'] == 'sp']
    num = {int(x['id'][3:]) for x in dn}; F = [x for x in sp if x['id'].startswith('SP-F')]; RS = [x for x in sp if not x['id'].startswith('SP-F')]
    cata = [x for p in sorted(R.glob('app_demarches_*.json')) for x in json.loads(p.read_text(encoding='utf-8'))]
    rep = [x for x in cata if x['demarche'] in num]
    exp = (R/'explorer.html').read_text(encoding='utf-8')
    bloc = lambda i: json.loads(re.search(r'<script[^>]*id="%s"[^>]*>(.*?)</script>' % i, exp, re.S).group(1))
    reg = J(A+'cerfa_registre.json')['versions']; codes = {v['code'] for v in reg}; rac = [v for v in reg if v.get('racine') in (True, 'true')]
    a = lambda c: sum(1 for v in rac if v.get(c))

    d('date_dn', meta['date_export'], 'index_meta.json, date_export'); d('date_dila', meta['date_export_dila'], 'index_meta.json, date_export_dila')
    d('dn_repertoire', len(dn), 'index.json, k = dn'); d('dila', len(sp), 'index.json, k = sp (fiches F et ressources R)')
    d('dila_theme', sum(1 for x in sp if x.get('th')), 'champ th')
    s = (R/'cadrage-dematerialisation.html').read_text(encoding='utf-8'); rida = {r[0] for r in json.JSONDecoder().raw_decode(s[s.index('var RIDA=')+9:])[0]}
    d('rida_2022', len(rida), 'cadrage-dematerialisation.html, var RIDA'); d('rida_2022_encore_dila', len(rida & {x['id'][3:] for x in sp}), 'identifiants R présents dans index.json')
    nz = lambda s: re.sub(r'\s+', ' ', s.replace("'", '’')).strip().casefold()
    fam = {nz(l): f for f in J(A+'ministeres.json')['familles'] for l in f.get('libelles', [])}; fm = [fam.get(nz(x['ministere']), {}) for x in rep if x.get('ministere')]
    d('ministeres', sum(1 for f in J(A+'ministeres.json')['familles'] if f['groupe'] == 'ministere'), 'ministeres.json, groupe ministere')
    d('dn_ministere', sum(1 for f in fm if f.get('groupe') == 'ministere'), "catalogue restreint au répertoire, ministère du groupe « ministere »"); d('dn_collectivite', sum(1 for f in fm if f.get('libelle') == 'Collectivité territoriale'), 'idem, « Collectivité territoriale »')
    d('dn_ministere_inconnu', sum(1 for f in fm if not f), 'libellé absent de ministeres.json : doit rester à 0')
    for c in ('AttributionMinisterielle', 'DateEffet', 'DateHomologation', 'FondementsJuridiques', 'Notice', 'NumeroEmetteur'): d('cerfa_'+c, a(c), 'cerfa_registre.json, versions racine')
    d('cerfa_codes', len(rac), 'versions racine'); d('cerfa_emetteur_pct', round(100 * a('NumeroEmetteur') / len(rac)), 'part des versions racine, en %'); d('cerfa_static_dynamic', sum(1 for v in rac if v.get('type') in ('static', 'dynamic')), 'type')
    S = J(A+'services_dn.json'); d('services', len(S['services']), 'services_dn.json'); d('services_siret', sum(1 for v in S['services'] if v[5]), 'siret non vide')
    d('dn_siret', sum(1 for x in dn if x.get('sv') is not None and S['services'][x['sv']][5]), 'démarches locales (sv) rattachées à un service avec SIRET'); d('operateurs_nationaux', len(S['operateurs_nationaux']), 'services_dn.json')
    C = Counter()
    for p in sorted(R.glob(A+'contacts_dn/*.json')):
        j = json.loads(p.read_text(encoding='utf-8'))
        for k, v in j['demarches'].items():
            if int(k[3:]) in num:
                z = dict(zip(j['champs'], v)); C['tel_ou_courriel'] += bool(z['courriel'] or z['tel']); C['adresse'] += z['adresse'] not in ('', None, 'XX')
    for k, v in C.items(): d('dn_contact_'+k, v, 'contacts_dn, démarches du répertoire')
    D = Counter()
    for p in sorted(R.glob(A+'details_dn/*.json')):
        j = json.loads(p.read_text(encoding='utf-8'))
        for k, v in j['demarches'].items():
            if int(k[3:]) in num:
                for c, w in zip(j['champs'], v): D[c] += bool(w)
    for c in ('cadre', 'site', 'notice'): d('dn_'+c, D[c], 'details_dn, démarches du répertoire')
    d('dn_public', sum(1 for x in dn if x['cat'] not in ('', None, 'indetermine')), 'cat différent de indetermine')
    d('dn_evenement', sum(1 for x in dn if x['ev'] not in ('', 'hors_perimetre')), 'ev renseigné'); d('dn_hors_perimetre', sum(1 for x in dn if x['ev'] == 'hors_perimetre'), 'ev = hors_perimetre')
    d('dila_evenement', sum(1 for x in sp if x.get('ev') and x['ev'] != 'hors_perimetre'), 'ev renseigné')
    d('dn_agrement_subvention', sum(1 for x in dn if re.search('subvention|financements_publics|agrement', x['ev'] or '')), 'ev contenant agrement, subvention ou financements_publics')
    g = J(A+'gisement_dila.json')['ressources']
    d('dila_delai', sum(1 for v in g.values() if (v.get('delai') or {}).get('durees')), 'gisement_dila.json, délais qui donnent une durée')
    for c in ('calendrier', 'pivot', 'etapes'): d('dila_'+c, sum(1 for v in g.values() if c in v), 'gisement_dila.json')
    d('fiches_reference_juridique', sum(1 for x in F if J_c.get(x['id'])) if (J_c := J(A+'details_sp.json')['cadre']) else 0, 'details_sp.json, fiches F'); d('fiches', len(F), 'fiches F')
    d('juridique_classees', sum(1 for _ in csv.DictReader(open(R/'donnees/base-juridique/juridique_niveau1.csv', encoding='utf-8'))), 'juridique_niveau1.csv, lignes')
    lim = J(A+'limites_dn.json')['limites']; d('dn_date_limite', sum(1 for k, v in lim.items() if int(k[3:]) in num and v[:2] == '20' and v[:10] >= meta['date_export']), "limites_dn.json, dates antérieures à la date de l'index exclues"); d('date_limites', J(A+'limites_dn.json')['date_extraction'], 'limites_dn.json'); d('date_contacts', J(sorted(p.relative_to(R).as_posix() for p in R.glob(A+'contacts_dn/*.json'))[0])['date_extraction'], 'contacts_dn')
    slug = {x['u']: int(x['id'][3:]) for x in dn}; lien = {slug[u] for x in sp for u in x.get('dn', []) if u in slug} | {int(x['id'][3:]) for x in dn if x.get('fd')}
    nums = lambda x: {c for c in re.findall(r'\b\d{5}\b', x.get('cerfa_numeros') or '') if c in codes}
    d('dn_dila_lien_direct', len(lien), 'index.json, dn (fiche vers démarche) ou fd'); cit = {x['demarche'] for x in rep if nums(x)}; cand = [x for x in rep if nums(x) and x['demarche'] not in lien]
    d('dn_candidates', len(cand), 'Cerfa du registre cité, sans lien direct'); d('dn_candidates_12156_15059', sum(1 for x in cand if not nums(x) - {'12156', '15059'}), 'idem, ne citant que 12156 ou 15059')
    d('dn_cerfa_repertoire', len(cit), 'cerfa_numeros au registre'); d('dn_cerfa_hors_subvention', sum(1 for x in rep if nums(x) - {'12156', '15059'}), 'au moins un autre Cerfa que 12156 et 15059')
    t = [x for x in cata if nums(x)]; d('dn_cerfa_catalogue', len(t), 'catalogue entier, ouvertes et closes'); d('cerfa_cites', len({c for x in t for c in nums(x)}), 'numéros distincts')
    ct = J(A+'contacts_sp.json'); ids = {x['id'] for x in sp}; d('dila_ou_s_adresser', len(ids & set(ct['fiches'])), 'contacts_sp.json, fiches'); d('dila_qui_peut_aider', len(ids & set(ct['aide'])), 'contacts_sp.json, aide')
    d('dila_ressources', len(RS), 'ressources R'); m = Counter(x.get('m') for x in sp); d('dila_en_ligne', m['en_ligne'], 'm'); d('dila_papier', m['papier_telechargeable'], 'm'); d('dila_voies', sum(1 for x in sp if x.get('md')), 'md')
    E = bloc('data-essentielles'); n = lambda c: sum(1 for x in E if re.fullmatch(r'[\d.,]+', str(x[c])))
    d('essentielles', len(E), 'data-essentielles')
    for c in ('volumetrie_totale', 'pct_recours_numerique', 'score_dlnuf', 'note_satisfaction'): d('essentielles_'+c, n(c), 'valeur numérique')
    d('essentielles_dlnuf_zero', sum(1 for x in E if str(x['score_dlnuf']) == '0'), 'score_dlnuf = 0')
    d('essentielles_franceconnect', sum(1 for x in E if x['franceconnect'] in ('FranceConnect', 'FranceConnect +')), 'franceconnect')
    q = J(A+'qualite.json')['observatoire']; d('observatoire_rgaa', sum(1 for x in q if x['acc']), 'qualite.json, acc'); d('observatoire_rgaa_taux', sum(1 for x in q if x['taux']), 'taux')
    d('plateforme_rgaa', re.sub(r'\s*%$', '', meta['acc_plateformes']['dn']['taux']), 'index_meta.json, en %')
    d('dn_duree', sum(1 for x in rep if x.get('duree_estimee_totale_s')), 'duree_estimee_totale_s'); d('spp_dila', sum(1 for x in sp if x.get('spp')), 'spp, k = sp'); d('spp_dn', sum(1 for x in dn if x.get('spp')), "spp, k = dn : avis de l'organisme"); d('spp_dn_organismes', len({x['spp'][3] for x in dn if x.get('spp')}), 'organismes distincts')
    v = list(csv.DictReader(open(R/'donnees/obligations-sva/liens_outillage_verifies_2026-10-28.csv', encoding='utf-8'))); d('sva_regime', sum(1 for r in v if r['regime']), 'régime renseigné')
    ty = bloc('data-champs-manifest')['types']; K = Counter()
    for p in sorted(R.glob('champs_shards/*.json')):
        for k, ch in json.loads(p.read_text(encoding='utf-8')).items():
            if int(k) not in num: continue
            K['demarches'] += 1
            for f in ch:
                y = ty[f[0]]
                if y in ('HeaderSection', 'Explication'): continue
                if y == 'PieceJustificative': K['pieces'] += 1; K['pieces_obligatoires'] += f[2] == 1
                else: K['champs'] += 1
    for k in K: d('champs_'+k, K[k], 'champs_shards, hors titres et explications')
    fo = J(A+'formulaires_dn.json'); fd = [dict(zip(fo['champs'], v)) for k, v in fo['demarches'].items() if int(k[3:]) in num]
    d('date_formulaires_dn', fo['date_extraction'], 'formulaires_dn.json, descriptif du même jour'); d('dn_jdma', sum(1 for x in fd if x['jdma']), 'formulaires_dn.json, jdmaId renseigné'); d('dn_mots_cles', sum(1 for x in fd if x['mots_cles']), 'formulaires_dn.json, au moins un tag')
    for c in ('donnees_conditionnees', 'donnees', 'pieces_conditionnees', 'pieces', 'pieces_obligatoires', 'pieces_obligatoires_conditionnees'): d('dn_'+c, sum(x[c] for x in fd), 'formulaires_dn.json, champs du descriptif, hors titres et explications')
    ce = bloc('data-cerfa'); d('cerfa_analyses', len(ce), 'data-cerfa'); d('cerfa_analyses_champs', sum(x['n_champs'] for x in ce), 'n_champs')
    ap, pj = bloc('data-api-tab'), bloc('data-pj'); d('types_donnees', len(ap), 'data-api-tab'); d('types_donnees_source', sum(1 for x in ap if x['statut'] in ('oui', 'partiel', 'open_data')), 'statut'); d('types_pieces', len(pj), 'data-pj'); d('types_pieces_source', sum(1 for x in pj if x['statut'] in ('oui', 'partiel')), 'statut')
    d('dn_prerempli', sum(1 for x in dn if set(x.get('pre') or []) - {'IBAN', 'Données préremplies'}), 'pre, hors IBAN et Données préremplies seuls : ils ne récupèrent rien')
    d('date_registre', J(A+'cerfa_registre.json')['date_extraction'], 'cerfa_registre.json'); d('date_spp', meta['spp']['date'], 'index_meta.json, spp.date')
    d('date_france_services', J(A+'france_services.json')['date'], 'france_services.json'); d('date_mediation', J(A+'mediation_numerique.json')['date'], 'mediation_numerique.json')
    d('date_prefectures', J(A+'prefectures.json')['date_extraction'], 'prefectures.json')
    d('mois_observatoire', re.search(r'\((.+?)\)', J(A+'qualite.json')['sources']['observatoire']['edition'])[1], "qualite.json, mois de l'édition")
    return L


JETON = re.compile(r"\d{1,2}(?:er)? (?:%s) \d{4}|(?:%s) \d{4}|\d{1,3}(?:[ \u00a0]\d{3})+(?!\d)|\d+(?:,\d+)?" % ("|".join(MOIS), "|".join(MOIS)))
INTRO = re.compile(r"(Données au )([^.]*?)(, sauf mention contraire\.)")


def jour(iso):
    a, m, j = map(int, iso.split("-"))
    return f"{'1er' if j == 1 else j} {MOIS[m - 1]} {a}"


def afficher(cle, v):
    if cle.startswith("date_"): return jour(v)
    return re.sub(r"(?<=\d)(?=(?:\d{3})+$)", "\u00a0", str(v)) if isinstance(v, int) else str(v)


def nombre(t):
    t = re.sub(r"[ \u00a0]", "", t).replace(",", ".")
    return float(t) if re.fullmatch(r"\d+(?:\.\d+)?", t) else None


def recalculer(page, valeurs):
    """(page corrigée, écarts, erreurs). Écart : (attribut, clé, ancien, nouveau, % ou None)."""
    ecarts, erreurs = [], []
    m = re.search(r'(<script[^>]*id="data-rida"[^>]*>)(.*?)(</script>)', page, re.S)
    if not m: return page, [], ["bloc data-rida introuvable"]
    lignes = json.loads(m[2])
    if json.dumps(lignes, ensure_ascii=False, separators=(",", ":")) != m[2]: erreurs.append("bloc data-rida : forme JSON inattendue")
    vues = Counter((r["categorie"][0], r["attribut"].replace("\u00a0", " ")) for r in lignes)
    erreurs += [f"attribut absent ou en double : {c} {a}" for c, a in CELLULES if vues[(c, a)] != 1]
    for r in lignes:
        att = r["attribut"].replace("\u00a0", " "); cles = CELLULES.get((r["categorie"][0], att), "").split("|")
        cles = [c.strip() for c in cles if c.strip()]; parts = r["form_apport"].split("`")
        n = sum(len(JETON.findall(p)) for p in parts[::2])
        if n != len(cles): erreurs.append(f"{att} : {n} chiffres ou dates dans le texte, {len(cles)} attendus"); continue
        suite = iter(cles)

        def rempl(g):
            c, ancien = next(suite), g[0]
            if c[0] == "=":
                if c[1:] != ancien.replace("\u00a0", " "): erreurs.append(f"{att} : « {c[1:]} » attendu, « {ancien} » lu")
                return ancien
            if c not in valeurs: erreurs.append(f"{att} : clé {c} non calculée"); return ancien
            neuf = afficher(c, valeurs[c])
            if neuf != ancien:
                x, y = nombre(ancien), nombre(neuf)
                ecarts.append((att, c, ancien, neuf, None if x is None or y is None else 100 * (y - x) / x if x else 100.0))
            return neuf
        r["form_apport"] = "`".join(JETON.sub(rempl, p) if k % 2 == 0 else p for k, p in enumerate(parts))
    neuve = page[:m.start(2)] + json.dumps(lignes, ensure_ascii=False, separators=(",", ":")) + page[m.end(2):]
    dn, dila = valeurs["date_dn"], valeurs["date_dila"]
    date = jour(dn) if dn == dila else f"{jour(dn)} (Démarche Numérique) et au {jour(dila)} (DILA)"
    vu = INTRO.findall(neuve)
    if len(vu) != 1: erreurs.append(f"introduction : {len(vu)} phrase(s) « Données au … », une attendue")
    elif vu[0][1] != date:
        ecarts.append(("Introduction", "date_dn", vu[0][1], date, None)); neuve = INTRO.sub(lambda g: g[1] + date + g[3], neuve)
    return (page if erreurs else neuve), ecarts, erreurs


def ligne(e):
    att, cle, a, b, p = e
    return "\t".join(("  " + att, cle, f"{a} → {b}", "" if p is None else f"{p:+.1f} %".replace(".", ",") + (" (plus de 5 %)" if abs(p) > SEUIL_ECART else "")))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(); g.add_argument("--ecrire", action="store_true"); g.add_argument("--check", action="store_true")
    a = ap.parse_args(); f = RACINE / "explorer.html"
    if not (a.ecrire or a.check):
        w = csv.writer(sys.stdout, delimiter=";", lineterminator="\n"); w.writerow(("cle", "valeur", "regle")); w.writerows(calculer(RACINE)); return 0
    page = f.read_text(encoding="utf-8")
    try:
        valeurs = {c: v for c, v, _ in calculer(RACINE)}
        neuve, ecarts, erreurs = recalculer(page, valeurs)
    except Exception as e:   # source absente ou d'une autre forme : jamais d'arrêt de la mise à jour, --check échouera
        valeurs, neuve, ecarts, erreurs = {}, page, [], [f"calcul impossible ({type(e).__name__} : {e})"]
    if a.check:
        for x in erreurs: print("ÉCHEC", x)
        for e in ecarts: print("ÉCHEC" + ligne(e))
        if erreurs or ecarts: print("Lancer : python3 scripts/chiffres_rida_form.py --ecrire"); return 1
        print("Colonne FORM (RIDA) : chiffres et dates égaux aux données."); return 0
    if erreurs:
        print("ALERTE : colonne FORM (RIDA) non mise à jour, rien n'est écrit ; à corriger avant la PR")
        for x in erreurs: print("  " + x)
        return 0
    if valeurs.get("dn_ministere_inconnu"): print(f"ALERTE : colonne FORM (RIDA), {valeurs['dn_ministere_inconnu']} démarches au ministère absent de ministeres.json")
    if not ecarts: print("Colonne FORM (RIDA) : rien à changer."); return 0
    f.write_text(neuve, encoding="utf-8")
    forts = sum(1 for e in ecarts if e[4] is not None and abs(e[4]) > SEUIL_ECART)
    print(f"ALERTE : colonne FORM (RIDA), {len(ecarts)} chiffres ou dates mis à jour, dont {forts} de plus de {SEUIL_ECART} % ; les reporter dans chiffres_valides.md avec leur date")
    for e in ecarts: print(ligne(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
