#!/usr/bin/env python3
"""Page « Bilan 2026 » : écrit dans bilan-2026.html les chiffres de donnees/bilan-2026/bilan.json, leur seule source.

    python3 scripts/bilan_2026.py              # remplit les zones <!--b:clé-->…<!--/b--> de la page
    python3 scripts/bilan_2026.py --check      # n'écrit rien ; erreur si la page diffère de bilan.json, ou si un chiffre est écrit en dur
    python3 scripts/bilan_2026.py --extraire [--carto DIR]   # refait bilan.json depuis les sorties archivées, puis la page

Les textes de la page se modifient dans la page ; les chiffres, jamais. Chiffres figés au 1er janvier 2027 : ce script n'est pas dans la
chaîne de mise à jour hebdomadaire (maj.py). L'extraction lit le répertoire de travail, hors du dépôt (bilan_2026_extraction.py).
Sans JavaScript, toutes les vues (cinq séries, deux mesures, trois listes) sont visibles ; la carte montre son choix de départ.
"""
import json, math, re, sys
from html import escape
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAGE, DONNEES = RACINE / "bilan-2026.html", RACINE / "donnees/bilan-2026/bilan.json"
FOND = RACINE / "donnees/fiches-ministeres/methode/fiche/carte_departements.json"
MINISTERES = RACINE / "donnees/assistant/ministeres.json"
ZONE = re.compile(r"(<!--b:(\w+)-->)(.*?)(<!--/b-->)", re.S)
N = "\u00a0"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
MOIS_COURTS = "janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split()
LETTRES = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
NATURES = ["Administrations centrales", "Services déconcentrés de l'État", "Opérateurs de l'État", "Établissements d'enseignement", "Collectivités territoriales", "Associations", "Autre ou non précisé"]
MESURES = [
    {"l": "Démarches publiées", "u": ["démarche publiée", "démarches publiées"], "z": "Aucune", "n": "", "p": ["démarche n'est pas située", "démarches ne sont pas situées", " sur la carte."]},
    {"l": "Dossiers déposés", "u": ["dossier déposé", "dossiers déposés"], "z": "Aucun", "n": "Total depuis l'ouverture de chaque démarche encore publiée, pas seulement en 2026. Une seule démarche peut peser lourd. ",
     "p": ["dossier n'est pas situé", "dossiers ne sont pas situés", " sur la carte."]},
    {"l": "Organismes", "u": ["organisme (SIRET)", "organismes (SIRET)"], "z": "Aucun", "n": "Organismes ayant au moins une démarche encore publiée, comptés par numéro SIRET. Un même SIRET peut figurer sous plusieurs natures ou départements : ces nombres ne s'additionnent pas. ",
     "p": ["démarche n'a pas", "démarches n'ont pas", " de SIRET dans les données."]}]
DEPART = {"min": "*", "nat": "1", "mes": 0, "dep": "44"}

f = lambda n: f"{n:,}".replace(",", N)
fr = lambda x, d=1: f"{x:.{d}f}".replace(".", ",")
arrondi = lambda x: math.floor(x + 0.5)  # comme toFixed et Math.round du navigateur, jamais l'arrondi au pair
def hausse(a, b, d=1): v = (b / a - 1) * 100; return ("−" if b < a else "+") + N + fr(arrondi(abs(v) * 10 ** d) / 10 ** d, d) + N + "%"
def jour(s, an=True): a, m, j = s.split("-"); return ("1er" if j == "01" else str(int(j))) + " " + MOIS[int(m) - 1] + (" " + a if an else "")
barre = lambda part, classe="": f'<div class="b" aria-hidden="true"><i{f" class={chr(34)}{classe}{chr(34)}" if classe else ""} style="width:{fr(part * 100).replace(",", ".")}%"></i></div>'
ligne = lambda nom, part, n, classe="", style="": f'<div class="li"{style}><span>{nom}</span>{barre(part, classe)}<strong>{n}</strong></div>'
dessus = lambda nom, n, part, classe="": f'<div class="lt"><div><span>{nom}</span><strong>{n}</strong></div>{barre(part, classe)}</div>'
boutons = lambda noms, i=0: "".join(f'<button type="button" aria-pressed="{"true" if k == i else "false"}">{n}</button>' for k, n in enumerate(noms))
options = lambda paires, choix: "".join(f'<option value="{k}"{" selected" if k == choix else ""}>{escape(n, quote=False)}</option>' for k, n in paires)


def paires(nom, a, b, maximum):
    return (f'<div class="carte"><div class="tete"><span>{nom}</span><span>{hausse(a, b)}</span></div>'
            + ligne("2025", a / maximum, f(a), "avant") + ligne("2026", b / maximum, f(b)) + "</div>")


def series(J):
    """Les cinq séries du graphique. Le titre est recompté depuis la série : il ne peut pas contredire les chiffres."""
    def sur_douze(cle, debut, tous):
        v = J[cle]["valeurs"]; n = sum(b > a for a, b in zip(v["2025"], v["2026"]))
        return tous if n == 12 else f"{debut} {LETTRES[n]} mois sur douze"
    U, D = "Source : « Utilisation du service », data.gouv.fr. ", "Source : « Descriptif des démarches », data.gouv.fr, au 1er janvier 2027, "
    return [dict(cle=c, l=l, t=t, u=u, n=n, max=mx, pas=pas, div=div, note=note, a=J[c]["valeurs"]["2025"], b=J[c]["valeurs"]["2026"]) for c, l, t, u, n, mx, pas, div, note in (
        ("mois_deposes", "Dossiers déposés", sur_douze("mois_deposes", "Plus de dossiers déposés", "Chaque mois de 2026 dépasse celui de 2025"), "Dossiers déposés par mois, en milliers", ["dossier", "dossiers"], 600000, 200000, 1000,
         U + "Année complète, relevée le 1er janvier 2027."),
        ("mois_supprimes", "Dossiers supprimés", sur_douze("mois_supprimes", "Plus de dossiers supprimés", "Plus de dossiers supprimés chaque mois"), "Dossiers terminés supprimés par mois, en milliers", ["dossier", "dossiers"], 600000, 200000, 1000,
         U + "Dossiers terminés dont la suppression a eu lieu dans le mois, quelle que soit l'année de leur traitement : ne pas les soustraire des dossiers déposés. Même échelle que les dossiers déposés."),
        ("mois_publiees", "Démarches publiées", sur_douze("mois_publiees", "Plus de démarches publiées", "Plus de démarches publiées chaque mois"), "Démarches publiées par mois", ["démarche publiée", "démarches publiées"], 1200, 400, 1,
         D + f"selon la date de publication, tests écartés. Ce fichier ne contient pas toutes les démarches publiées : ces nombres sont des minimums. Une démarche republiée prend une nouvelle date ; l'ancienne est rétablie quand les données la donnent, soit {f(J['actives']['valeurs']['dates_corrigees'])} cas."),
        ("mois_closes", "Démarches closes", sur_douze("mois_closes", "Plus de démarches closes", "Plus de démarches closes chaque mois"), "Démarches closes par mois", ["démarche close", "démarches closes"], 1200, 400, 1,
         U + "Cette série ne vient pas du même fichier que les démarches publiées : ne pas soustraire l'une de l'autre."),
        ("mois_siret", "Organismes qui publient", sur_douze("mois_siret", "Plus d'organismes publient", "Plus d'organismes publient chaque mois"), "Organismes (SIRET) ayant publié au moins une démarche dans le mois", ["organisme (SIRET)", "organismes (SIRET)"], 450, 150, 1,
         D + "tests écartés, avec la même correction des dates. Un organisme qui publie sur plusieurs mois compte dans chacun : les mois ne s'additionnent pas. Ce fichier ne contient pas toutes les démarches publiées."))]


def courbe(S, classe, L, H, x0, dx, y0, h, g1, g2, mois, bas):
    y = lambda v: y0 - v / S["max"] * h; x = lambda i: x0 + i * dx; A, B = S["a"], S["b"]
    trace = lambda l: " ".join(("L" if i else "M") + f"{x(i)} {y(v):.1f}" for i, v in enumerate(l))
    ya, yb = y(A[11]) + 5, y(B[11]) + 5
    if abs(ya - yb) < 18: m, s = (ya + yb) / 2, 9 if ya > yb else -9; ya, yb = m + s, m - s
    return (f'<svg class="{classe}" viewBox="0 0 {L} {H}" role="img" aria-label="Courbes, {S["u"][0].lower() + S["u"][1:]}, en 2025 et 2026. Le détail est dans le tableau." data-x="{x0}" data-dx="{dx}" data-y="{y0}" data-h="{h}"><g class="g">'
            + "".join(f'<line x1="{g1}" x2="{g2}" y1="{y(k * S["pas"]):.1f}" y2="{y(k * S["pas"]):.1f}"/><text x="{g1 - 6}" y="{y(k * S["pas"]) + 5:.1f}" text-anchor="end">{f(k * S["pas"] // S["div"])}</text>' for k in range(4))
            + "".join(f'<text x="{x(i)}" y="{bas}" text-anchor="middle">{m}</text>' for i, m in enumerate(mois))
            + f'</g><line class="croix" x1="{x(11)}" x2="{x(11)}" y1="{y0 - h}" y2="{y0}"/><path class="l25" d="{trace(A)}"/><path class="l26" d="{trace(B)}"/>'
            f'<circle class="p25" cx="{x(11)}" cy="{y(A[11]):.1f}" r="6"/><circle class="p26" cx="{x(11)}" cy="{y(B[11]):.1f}" r="6"/>'
            f'<text x="{x(11) + 12}" y="{ya:.1f}">2025</text><text class="a26" x="{x(11) + 12}" y="{yb:.1f}">2026</text></svg>')


def bloc_serie(S, i):
    a, b = S["a"][11], S["b"][11]; titre = "" if i == 0 else f'<div class="sans-js"><h3>{S["t"]}</h3><p class="sous">{S["u"]}</p></div>'
    return (f'<div class="vue{" on" if i == 0 else ""}" data-titre="{escape(S["t"])}" data-unite="{escape(S["u"])}">{titre}'
            f'<p class="tip" aria-live="polite"><strong>Décembre :</strong> {f(b)} {S["n"][b > 1]} en 2026, {f(a)} en 2025, soit {hausse(a, b)}</p>'
            + courbe(S, "large", 1072, 330, 56, 85, 290, 270, 48, 1000, MOIS_COURTS, 316) + courbe(S, "etroit", 340, 260, 44, 22, 228, 216, 34, 300, [m[0].upper() for m in MOIS], 250)
            + f'<p class="note">{S["note"]}</p><details><summary>Voir les chiffres mois par mois</summary><table class="t"><thead><tr><th scope="col">Mois</th><th scope="col" class="n">2025</th><th scope="col" class="n">2026</th></tr></thead><tbody>'
            + "".join(f'<tr><th scope="row">{m.capitalize()}</th><td class="n">{f(x)}</td><td class="n">{f(z)}</td></tr>' for m, x, z in zip(MOIS, S["a"], S["b"])) + "</tbody></table></details></div>")


def bloc_listes(V):
    T = {"2026": ("Publiées en 2026", "Publiées pour la première fois en 2026", "Les démarches déjà publiées avant 2026 et republiées cette année sont écartées quand les données permettent de le savoir."),
         "actives": ("Actives", "Actives au 1er janvier 2027, dossiers reçus depuis leur ouverture", f"Ensemble, elles réunissent {fr(V['actives']['part'])}{N}% des dossiers des démarches actives."),
         "debuts": ("Depuis les débuts", "Actives ou non, depuis les débuts de la plateforme", "Une version remplacée par une autre compte à part.")}
    def etat(d): return {"publiee": "Active", "close": "Close", "depubliee": "Dépubliée"}[d["etat"]] + (f" le {jour(d['etat_le'])}" if d["etat_le"] else "")
    def quand(d, cle):
        if cle == "2026": return "le " + jour(d["publiee"])
        ap, ac = d["publiee"][:4], d["creee"][:4]; return f"en {ap}" + (f", créée en {ac}" if int(ap) - int(ac) >= 2 else "")
    def li(i, d, cle, mx):
        return (f'<li><div class="tete"><span>{i}. {escape(d["titre"], quote=False)}</span><span>{f(d["dossiers"])}</span></div><p class="s">{escape(d["organisme"], quote=False)}. Publiée {quand(d, cle)}. <b>{etat(d)}</b>. Démarche n° {d["numero"]}.</p>'
                + barre(d["dossiers"] / mx, "" if d["etat"] == "publiee" else "avant") + "</li>")
    html = "".join(f'<div class="vue{" on" if c == "actives" else ""}"><h3>{T[c][1]}</h3><ol class="dix">' + "".join(li(i, d, c, V[c]["demarches"][0]["dossiers"]) for i, d in enumerate(V[c]["demarches"], 1))
                   + f'</ol><p class="note">{T[c][2]} Au 1er janvier 2027, tests écartés, intitulés parfois abrégés. Un grand nombre de dossiers ne dit rien de la qualité d\'une démarche.</p></div>' for c in T)
    return boutons([T[c][0] for c in T], 1), html


def bloc_ages(V):
    A = V["par_annee"]; total = sum(a["dossiers"] for a in A.values())
    vue = lambda cle, on, t, x, n: (f'<div class="vue{on}"><h3>{t}</h3><p class="gris">{x}</p>' + "".join(ligne(a, v[cle] / max(w[cle] for w in A.values()), f(v[cle]), "", ' style="--v:84px"') for a, v in A.items())
        + f'<p class="note">{n}Une démarche republiée prend une nouvelle date dans les données. L\'ancienne date est rétablie quand l\'extraction de novembre 2025 la donne ; les autres paraissent plus récentes qu\'elles ne le sont.</p></div>')
    vieux = arrondi(100 * sum(v["dossiers"] for a, v in A.items() if a <= "2021") / total)
    return (vue("demarches", " on", "Une démarche active sur trois date de 2026", f"{f(V['demarches'])} démarches actives au 1er janvier 2027, selon l'année de leur première publication connue. Une sur cinq date de 2021 ou avant.", "")
            + vue("dossiers", "", f"Les démarches de 2021 ou avant réunissent {vieux}{N}% des dossiers", f"{fr(total / 1e6)} millions de dossiers déposés sur les démarches encore actives, depuis leur publication, selon l'année de première publication connue. Celles de 2021 ou avant ne sont qu'une sur cinq.",
                  "Les démarches anciennes ont eu plus de temps pour recevoir des dossiers. Quelques-unes pèsent lourd : la médaille du travail représente un tiers des dossiers de l'année 2023, la consultation du Domaine un quart de ceux de 2020. "))


def fond():
    """Fond de carte des fiches ministères : départements, petite couronne agrandie (75_z…), collectivités en carrés."""
    c = json.loads(FOND.read_text(encoding="utf-8")); noms = {k: v["n"] for k, v in c["deps"].items() if not k.endswith("_z")}; noms.update({x["c"]: x["n"] for x in c["com"]})
    traces = [(k.replace("_z", ""), v["d"]) for k, v in c["deps"].items()] + [(x["c"], f'M{x["x"]},{x["y"]}h{x["s"]}v{x["s"]}h-{x["s"]}Z') for x in c["com"]]
    return c, sorted(noms.items()), traces


def ministeres(): return [(x["code"], x["libelle"], x["groupe"]) for x in json.loads(MINISTERES.read_text(encoding="utf-8"))["familles"]]


def rond(v):
    if v < 10: return max(1, arrondi(v))
    p = 10 ** math.floor(math.log10(v)); return arrondi(min([1, 1.5, 2, 3, 4, 5, 6, 8, 10], key=lambda b: abs(b * p - v)) * p)


def etat(X, e, deps, noms_min):
    """État du bloc « Qui publie, et où » pour un choix. Même règle que etat() de la page (test_bilan_2026_page.py les compare)."""
    T = X["totaux"].get(e["min"], {}); dep = X["departements"].get(e["min"], {}).get(e["nat"], {}); k = e["mes"]; t = T.get(e["nat"], [0] * 6); Q = MESURES[k]
    val = lambda d: dep.get(d, [0, 0, 0])[k]
    V = sorted(v for v in (val(d) for d, _ in deps) if v > 0); S = [1] if V else []
    for q in (0.25, 0.55, 0.78, 0.92):
        s = rond(V[math.floor(q * len(V))]) if V else 0
        if V and S[-1] < s <= V[-1]: S.append(s)
    C = [[], [3], [2, 4], [1, 3, 5], [1, 2, 4, 5], [1, 2, 3, 4, 5]][len(S)]
    niv = lambda n: 0 if n < 1 else [C[i] for i, s in enumerate(S) if n >= s][-1]
    plage = lambda i, s: (f(s) if s == V[-1] else f(s) + " et plus") if i == len(S) - 1 else f(s) if S[i + 1] - 1 == s else f(s) + " à " + f(S[i + 1] - 1)
    TY = [T.get(str(i), [0, 0, 0])[k] for i in range(7)]; M = max(1, *TY); quoi = Q["l"] + ("" if e["min"] == "*" else ", " + noms_min[e["min"]])
    nat = "toutes natures" if e["nat"] == "*" else NATURES[int(e["nat"])].lower().replace("l'état", "l'État"); ns = t[3 + k]
    fort = lambda i, n: f"<strong>{n}</strong>" if e["nat"] == str(i) else f"<span>{n}</span>"
    pc = lambda v: f"{arrondi(v / M * 1000) / 10:.1f}"
    return {"titre_nat": quoi + " : par nature d'organisme", "titre_carte": f"{quoi} : {nat}, par département",
            "types": "".join(f'<div class="lt"><div>{fort(i, n)}<strong>{f(v)}</strong></div><div class="b" aria-hidden="true"><i{"" if e["nat"] in ("*", str(i)) else " class=" + chr(34) + "clair" + chr(34)} style="width:{pc(v)}%"></i></div></div>' for i, (n, v) in enumerate(zip(NATURES, TY))),
            "legende": "".join(f'<div><i class="n{c}" aria-hidden="true"></i>{l}</div>' for c, l in [(0, Q["z"])] + [(C[i], plage(i, s)) for i, s in enumerate(S)]),
            "niveaux": {d: niv(val(d)) for d, _ in deps},
            "lignes": "".join(f'<tr><th scope="row">{n} ({d})</th>' + "".join(f'<td class="n">{f(v)}</td>' for v in dep.get(d, [0, 0, 0])) + "</tr>" for d, n in deps),
            "note": Q["n"] + (f"{f(ns)} {Q['p'][ns > 1]}{Q['p'][2]}" if ns else "") + ("" if e["min"] == "*" else " Le ministère est celui que déclare l'administrateur ; une démarche qui en déclare plusieurs compte pour chacun.")
                    + ("" if e["nat"] == "1" else " Paris réunit de nombreux sièges nationaux."),
            "lieu": f'<strong>{dict(deps)[e["dep"]]}</strong><br><b>{f(val(e["dep"]))}</b> {Q["u"][val(e["dep"]) > 1]}'}


def zones(B):
    J = B["jeux"]; v = lambda c: J[c]["valeurs"]; S = series(J); dep, inst = v("annee_deposes"), v("instructeurs"); C, R, W = v("champs"), v("champs_relies"), v("retours"); P = v("politiques")
    fc, pc, rdv, I, sup, si = v("franceconnect"), v("proconnect"), v("rdv"), v("instances"), v("annee_supprimes"), v("annee_siret")
    c, deps, traces = fond(); MIN = ministeres(); noms_min = {k: n for k, n, _ in MIN}; X = v("croisement"); E = etat(X, DEPART, deps, noms_min)
    groupe = lambda nom, L: f'<optgroup label="{nom}">{options(L, None)}</optgroup>'
    relies = [("SIRET", "entreprises et services"), ("Annuaire Éducation", "établissements"), ("RNA", "associations"), ("RNF", "fondations")]
    lb, lh = bloc_listes(v("listes")); autres = I[1:]; Z = {}
    Z.update({f"p_{k}": f(x["dossiers"]) for k, x in P.items()})
    evol = lambda nom, a, b, mx, cl="": dessus(nom, hausse(a, b, 0), (b / a - 1) / mx, cl)
    hf = [fc["2026"][k] / fc["2023"][k] - 1 for k in ("connexions", "total")]; hp = [pc["2026"][k] / pc["2025"][k] - 1 for k in ("connexions", "total")]
    Z.update({
        "h_deposes": hausse(dep["2025"], dep["2026"]), "deposes_25": f(dep["2025"]), "deposes_26": f(dep["2026"]), "traites": f(v("annee_traites")["2026"]),
        "instr_25": f(inst["novembre"]["2025"]), "instr_26": f(inst["novembre"]["2026"]), "h_instr": hausse(*inst["novembre"].values()), "h_instr_moy": hausse(*inst["moyenne"].values(), 0)[2:],
        "serie_titre": S[0]["t"], "serie_unite": S[0]["u"], "serie_boutons": boutons([s["l"] for s in S]), "mois_options": options([(str(i), m.capitalize()) for i, m in enumerate(MOIS)], "11"),
        "series": "\n".join(bloc_serie(s, i) for i, s in enumerate(S)),
        "mouvements": "".join(paires(n, *v(k).values(), v("annee_creees")["2026"]) for n, k in (("Démarches créées", "annee_creees"), ("Démarches closes", "annee_closes"))),
        "age_boutons": boutons(["Démarches actives", "Dossiers déposés"]), "ages": bloc_ages(v("actives")),
        "sirets": paires("SIRET ayant publié dans l'année", *si["publiant"].values(), si["publiant"]["2026"]) + paires("SIRET nouveaux sur la plateforme", *si["nouveaux"].values(), si["publiant"]["2026"]),
        "siret_nouv_26": f(si["nouveaux"]["2026"]), "siret_pub_26": f(si["publiant"]["2026"]),
        "min_options": options([("*", "Tous")], "*") + groupe("Ministères", [(k, n) for k, n, g in MIN if g == "ministere"]) + groupe("Autres déclarations", [(k, n) for k, n, g in MIN if g != "ministere"]),
        "nat_options": options([("*", "Toutes")] + [(str(i), n) for i, n in enumerate(NATURES)], "1"), "mes_boutons": boutons([m["l"] for m in MESURES]),
        "dep_options": options([(k, f"{n} ({k})") for k, n in deps], "44"), "titre_nat": E["titre_nat"], "titre_carte": E["titre_carte"], "types": E["types"], "legende": E["legende"], "lignes": E["lignes"], "note_carte": E["note"], "lieu": E["lieu"],
        "carte": '<svg viewBox="0 0 640 560" role="img" aria-label="Carte de France par département, selon le ministère, la nature d\'organisme et la mesure choisis. Le détail est dans le tableau.">'
                 + "".join(f'<rect class="cadre-om" x="{r["x"]}" y="{r["y"]}" width="{r["w"]}" height="{r["h"]}" rx="4"/><text x="{r["x"] + 4}" y="{r["y"] + 11}">{r["l"]}</text>' for r in c["frames"] if r["h"])
                 + '<g id="deps">' + "".join(f'<path class="n{E["niveaux"][k]}" data-d="{k}" d="{d}"/>' for k, d in traces) + f'</g><path id="choisi" d="{"".join(d for k, d in traces if k == DEPART["dep"])}"/><text x="8" y="456">Autres outre-mer</text></svg>',
        "liste_boutons": lb, "listes": lh,
        "p_casi_jour": jour(P["casi"]["premiere"]).split()[0], "p_casi_n": P["casi"]["demarches"], "p_casi_dep": P["casi"]["departements"], "p_climat_n": LETTRES[P["climat"]["demarches"]].capitalize(),
        "p_sejour_n": P["sejour"]["demarches"], "p_sejour_dep": P["sejour"]["departements"], "p_appels_n": P["appels"]["demarches"], "p_locales_dep": P["education_routiere_locales"]["departements"],
        **{f"{z}_{a[2:]}": C[a][k] for a in C for z, k in (("a_tous", "a_tous"), ("total", "total"), ("pieces", "pieces"))},
        **{f"adapt_{a[2:]}": fr(C[a]["adaptent"]) + N + "%" for a in C}, **{f"adapt0_{a[2:]}": f"{arrondi(C[a]['adaptent'])}{N}%" for a in C},
        "longs": f"{arrondi(100 * v('formulaires_longs')['affichent_tout'] / v('formulaires_longs')['demarches'])}{N}%",
        "relies": f(R["demarches"]), "actives": f(R["actives"]), "relies_part": fr(R["part"]) + N + "%",
        "sources_reliees": "".join(dessus(f"<strong>{k}</strong>, {q}", f(R["sources"][k]), R["sources"][k] / max(R["sources"].values())) for k, q in relies),
        "spp_25": W["2025"]["total"], "spp_26": W["2026"]["total"], "spp_reponses": W["2026"]["avec_reponse"],
        "ressenti": "".join(f'<div class="haut"><strong>{k}</strong>' + "".join(ligne(a, W[a]["ressenti"][k] / W[a]["total"], f"{W[a]['ressenti'][k]} ({arrondi(100 * W[a]['ressenti'][k] / W[a]['total'])}{N}%)", "avant" if a == "2025" else "", ' style="--v:92px"') for a in W) + "</div>" for k in ("Négatif", "Positif", "Neutre")),
        "sujets": "".join(dessus(n, W["2026"]["negatifs"][k], W["2026"]["negatifs"][k] / max(W["2026"]["negatifs"].values())) for k, n in (("Réactivité", "Réactivité"), ("Information/Explication", "Information, explication"), ("Simplicité/Complexité", "Simplicité"), ("Accessibilité", "Accessibilité"), ("Relation", "Relation"))),
        "fc_rang": f"{fc['2026']['rang']}e", "fc_rang_avant": f"{fc['2023']['rang']}e", "fc_26": f(fc["2026"]["connexions"]), "pc_rang": f"{pc['2026']['rang']}e", "pc_rang_avant": f"{pc['2025']['rang']}e", "pc_26": f(pc["2026"]["connexions"]),
        "fc_barres": evol("Démarche Numérique", fc["2023"]["connexions"], fc["2026"]["connexions"], max(hf)) + evol("Les 50 premiers services", fc["2023"]["total"], fc["2026"]["total"], max(hf), "avant"),
        "pc_barres": evol("Démarche Numérique", pc["2025"]["connexions"], pc["2026"]["connexions"], max(hp)) + evol("Ensemble des services", pc["2025"]["total"], pc["2026"]["total"], max(hp), "avant"),
        "pc_communs": pc["services_communs"], "pc_h_communs": hausse(pc["2025"]["communs"], pc["2026"]["communs"], 0)[2:],
        "supprimes_m": fr(sup["2026"] / 1e6), "supprimes_barres": "".join(dessus(a, f(n), n / max(sup.values()), "" if a == "2026" else "avant") for a, n in sup.items()),
        "rdv_25": fr(rdv["planifies_millions"]["2025"]), "rdv_26": fr(rdv["planifies_millions"]["2026"]), "rdv_sp_25": fr(rdv["service_public_seul_millions"]["2025"], 2), "rdv_sp_26": fr(rdv["service_public_seul_millions"]["2026"], 2),
        "rdv_pc_25": f(pc["2025"]["rdv"]), "rdv_pc_26": f(pc["2026"]["rdv"]), "rdv_pc_x": f"×{N}{fr(pc['2026']['rdv'] / pc['2025']['rdv'])}", "rdv_lieux": f(v("rdv_lieux")["lieux"]),
        "inst_total": f(sum(i["dossiers"] for i in I)), "inst_nat": f(I[0]["dossiers"]), "inst_nat_d": f(I[0]["demarches"]), "inst_autres": f(sum(i["dossiers"] for i in autres)), "inst_autres_d": f(sum(i["demarches"] for i in autres)),
        "instances": "".join(dessus(f'{i["nom"]} <span class="gris">{f(i["demarches"])} démarches</span>', f(i["dossiers"]), i["dossiers"] / autres[0]["dossiers"]) for i in autres),
        "rappel": fr(v("rappel_2025")["deposes_millions"]),
        "json": '<script type="application/json" id="donnees">' + json.dumps({"series": [{k: s[k] for k in ("n", "max", "a", "b")} for s in S], "totaux": X["totaux"], "departements": X["departements"], "deps": deps,
                "ministeres": noms_min, "natures": NATURES, "mesures": MESURES}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"})
    return {k: str(x) for k, x in Z.items()}


def remplir(page, B):
    Z = zones(B); vues = {m[1] for m in ZONE.findall(page)}
    inconnues = vues - set(Z)
    if inconnues: raise SystemExit(f"Zone(s) de la page sans valeur : {sorted(inconnues)}")
    return partage(ZONE.sub(lambda m: m[1] + Z[m[2]] + m[4], page), Z)


# Balises de partage : mêmes valeurs que les trois chiffres du haut de la page, jamais saisies dans le <head>.
def partage(page, Z):
    titre = f"Bilan 2026 de Démarche Numérique : {Z['deposes_26']} dossiers déposés"
    texte = (f"{Z['h_deposes']} en un an. {Z['a_tous_26']} champs demandés à tous en médiane, sans baisse ; {Z['adapt0_26']} des démarches publiées en 2026 "
             f"s'adaptent à la situation de chacun, contre {Z['adapt0_25']} de celles de 2025. Données ouvertes.")
    for p, x in (("title", titre), ("description", texte)):
        page, k = re.subn(rf'(<meta property="og:{p}" content=")[^"]*(">)', lambda m: m[1] + escape(x) + m[2], page)
        if k != 1: raise SystemExit(f"Balise og:{p} absente ou en double dans la page")
    return page


# Seuls nombres admis hors des zones : dates, années, numéros de partie, et ces définitions.
ADMIS = ["de 31 à 50 champs et pièces", "pour 100 dossiers déposés", "au moins 2 500 connexions par mois", "près de 25 millions de dossiers"]
def en_dur(page):
    t = re.sub(r"<head>.*?</head>|<script.*?</script>|<style.*?</style>", " ", ZONE.sub(" ", page), flags=re.S); t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<h2[^>]*>\d+\. ", "", t); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t).replace(N, " "))
    for a in ADMIS: t = t.replace(a, "")
    t = re.sub(rf"\b(1er|[12]?\d|3[01]) ({'|'.join(MOIS)})\b", "", t); t = re.sub(r"\b20(2[3-7])\b", "", t)
    return [t[max(0, m.start() - 30):m.end() + 20].strip() for m in re.finditer(r"\d+", t)]


def main():
    args = sys.argv[1:]
    if "--extraire" in args:
        from bilan_2026_extraction import extraire
        carto = Path(args[args.index("--carto") + 1]) if "--carto" in args else Path.home() / "Documents/cartographie"
        B = extraire(carto); corps = ",\n".join(f"  {json.dumps(k)}: {json.dumps(x, ensure_ascii=False)}" for k, x in B["jeux"].items())
        DONNEES.write_text("{\n" + "".join(f" {json.dumps(k)}: {json.dumps(B[k], ensure_ascii=False)},\n" for k in ("objet", "arrete_au")) + ' "jeux": {\n' + corps + "\n }\n}\n", encoding="utf-8")
    page = PAGE.read_text(encoding="utf-8"); neuve = remplir(page, json.loads(DONNEES.read_text(encoding="utf-8"))); dur = en_dur(neuve)
    for d in dur: print("chiffre écrit en dur hors des zones :", d)
    if "--check" in args:
        if neuve != page: print("bilan-2026.html diffère de bilan.json : relancer python3 scripts/bilan_2026.py")
        else: print(f"Bilan 2026 : page identique à bilan.json, {len(ZONE.findall(page))} zones.")
        return int(neuve != page or bool(dur))
    if neuve != page: PAGE.write_text(neuve, encoding="utf-8")
    print("bilan-2026.html :", "écrite" if neuve != page else "déjà à jour"); return int(bool(dur))


if __name__ == "__main__":
    sys.exit(main())
