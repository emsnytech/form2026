"""Tuiles de fond de carte simulées pour les tests Playwright (test_regimes.py, test_carte_departements.py).

Les pages tirent leur fond de deux serveurs tiers : le Plan IGN (data.geopf.fr, WMTS) et, après trois tuiles en erreur,
OpenStreetMap (tile.openstreetmap.org). Aucun contrôle ne lit le fond : les marqueurs, la légende et les info-bulles se
placent sans lui (mesuré le 17 décembre 2026 : tuiles refusées, RG4 identique). Chaque tuile reçoit donc une image PNG
de 1 × 1 pixel, servie sans réseau. Leaflet lui-même (cdnjs) n'est pas simulé : sans lui, les contrôles de carte restent
« non vérifiés ».
"""
import base64, re

TUILES = re.compile(r"^https://(data\.geopf\.fr/wmts|tile\.openstreetmap\.org/)")
PNG_1X1 = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")


def intercepter(pg):
    """Sert une image 1 × 1 à toute requête de tuile de la page ; rend la page."""
    pg.route(TUILES, lambda route: route.fulfill(status=200, content_type="image/png", body=PNG_1X1))
    return pg
