#!/usr/bin/env python3
"""Nom affiché du moteur : « DÉMAT'IA », « Où faire sa démarche ? » en sous-titre (consigne dematia_accueil, PR D2, 25 décembre 2026).

    python3 scripts/assistant/test_nom.py

Source unique : le bloc JSON « nom-repertoire » du gabarit, relu dans trouver-sa-demarche.html.
- N1 valeurs décidées par l'éditeur : nom « DÉMAT'IA », titre « Où faire sa démarche ? », nom court « DÉMAT'IA — Où faire sa démarche ? » ;
- N2 trouver-sa-demarche.html : <title>, titre de la version avec assistant et en-tête (nom, puis sous-titre) = bloc ;
- N3 trouver-sa-demarche-comment.html : <title> et en-tête = bloc ; accueil : la ressource du moteur porte le nom court ;
- N4 cas faux : l'ancien titre, un en-tête sans le nom, un en-tête sans le sous-titre, un bloc changé seul sont refusés.
"""
import html, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
DECIDE = {"nom": "DÉMAT'IA", "titre": "Où faire sa démarche ?", "nom_court": "DÉMAT'IA — Où faire sa démarche ?"}
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def bloc(page):
    m = re.search(r'<script type="application/json" id="nom-repertoire">(.*?)</script>', page, re.S)
    return json.loads(m[1]) if m else {}


def lu(motif, t):
    m = re.search(motif, t, re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", m[1])).split()) if m else None


def entete(t):
    """(nom, sous-titre) du lien de l'en-tête."""
    a = re.search(r'<header class="tete">.*?<a class="nom"[^>]*>(.*?)</a>', t, re.S)
    return tuple(lu(rf'<span class="{c}">(.*?)</span>', a[1]) if a else None for c in ("nom-m", "nom-st"))


def ecarts_moteur(t, N):
    vus = {"<title>": (lu(r"<title>(.*?)</title>", t), N.get("nom_court")), "en-tête": (entete(t), (N.get("nom"), N.get("titre"))),
           "titre avec assistant": (lu(r'document\.title = "(.*?)";', t), f"{N.get('nom_court')} · version avec assistant")}
    return [f"{k} : {a!r} au lieu de {b!r}" for k, (a, b) in vus.items() if a != b]


def ecarts_comment(t, N):
    vus = {"<title>": (lu(r"<title>(.*?)</title>", t), f"Comment ça marche — {N.get('nom')}"), "en-tête": (entete(t), (N.get("nom"), N.get("titre")))}
    return [f"{k} : {a!r} au lieu de {b!r}" for k, (a, b) in vus.items() if a != b]


moteur = (R / "trouver-sa-demarche.html").read_text(encoding="utf-8")
comment = (R / "trouver-sa-demarche-comment.html").read_text(encoding="utf-8")
N = bloc(moteur)
verifie("N1 bloc nom-repertoire : nom, titre et nom court décidés", all(N.get(k) == v for k, v in DECIDE.items()), str(N))
e = ecarts_moteur(moteur, N); verifie("N2 trouver-sa-demarche.html : titres et en-tête = bloc nom-repertoire", not e, " ; ".join(e))
e = ecarts_comment(comment, N); verifie("N3 trouver-sa-demarche-comment.html : titre et en-tête = bloc nom-repertoire", not e, " ; ".join(e))
res = [x["titre"] for x in json.loads((R / "ressources.json").read_text(encoding="utf-8"))["ressources"] if x["url"] == "trouver-sa-demarche.html"]
verifie("N3 ressources.json : la ressource du moteur porte le nom court", res == [N.get("nom_court")], str(res))

FAUX = [("ancien <title>", ecarts_moteur, moteur, f"<title>{N.get('nom_court')}</title>", "<title>Où faire sa démarche — FORM 2026</title>"),
        ("en-tête du moteur sans le nom", ecarts_moteur, moteur, '<span class="nom-m">DÉMAT\'IA</span> ', ""),
        ("en-tête du moteur sans le sous-titre", ecarts_moteur, moteur, ' <span class="nom-st">Où faire sa démarche ?</span>', ""),
        ("ancien titre de « Comment ça marche »", ecarts_comment, comment, "<title>Comment ça marche — DÉMAT'IA</title>", "<title>Comment ça marche — Où faire sa démarche — FORM 2026</title>"),
        ("en-tête de « Comment ça marche » sans le nom", ecarts_comment, comment, '<span class="nom-m">DÉMAT\'IA</span> ', "")]
for nom, f, t, avant, apres in FAUX:
    verifie(f"N4 cas faux : {nom}, refusé", t.count(avant) == 1 and bool(f(t.replace(avant, apres), N)), f"{t.count(avant)} place(s)")
verifie("N4 cas faux : bloc changé seul, refusé", bool(ecarts_moteur(moteur, {**N, "nom": "AUTRE"})) and bool(ecarts_comment(comment, {**N, "nom": "AUTRE"})))

print("Nom affiché : tous les tests passent." if not echecs else f"{len(echecs)} échec(s)")
sys.exit(1 if echecs else 0)
