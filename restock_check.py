#!/usr/bin/env python3
"""
Vérifie une fois le stock des produits Rockstar Store et notifie via ntfy.
Prévu pour être lancé toutes les 5 minutes par GitHub Actions.
L'état précédent est gardé dans state.json (committé par le workflow)
pour n'alerter qu'au passage rupture -> disponible.
"""

import json
import os
import sys

import requests
from bs4 import BeautifulSoup

PRODUCTS = {
    "Manatees Plushie": (
        "https://store.rockstargames.com/fr/merchandise/buy-vice-city-manatees-plushie",
        "peluche vice city",
    ),
    "Manatees Football": (
        "https://store.rockstargames.com/fr/merchandise/buy-vice-city-manatees-football",
        "ballon de football",
    ),
}

OUT_OF_STOCK_TEXTS = ["en rupture de stock", "out of stock", "sold out"]
IN_STOCK_TEXTS = ["acheter maintenant", "ajouter au panier"]
STATE_FILE = "state.json"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
}


def check_stock(url, marker):
    """True = en stock, False = épuisé, None = page illisible/incertaine."""
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True).lower()
    marker = marker.lower()
    if marker not in text:
        print(f"  repère introuvable : '{marker}'")
        print(f"  début de la page : {text[:200]}")
        return None
    out = any(t in text for t in OUT_OF_STOCK_TEXTS)
    buy = any(t in text for t in IN_STOCK_TEXTS)
    print(f"  indicateurs : rupture={out} | bouton achat={buy}")
    if out:
        return False
    return True if buy else None


def notify(title, message, click_url=None):
    print(f"[NOTIF] {title} - {message}")
    if not NTFY_TOPIC:
        print("NTFY_TOPIC non défini : aucune notification envoyée.")
        return
    headers = {"Title": title, "Priority": "high"}
    if click_url:
        headers["Click"] = click_url
    requests.post(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=message.encode("utf-8"),
        headers=headers,
        timeout=10,
    )


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def main():
    if os.environ.get("TEST_NOTIFY") == "true":
        notify("Test restock", "Si tu vois ça, ntfy fonctionne !")

    state = load_state()
    readable = 0

    for name, (url, marker) in PRODUCTS.items():
        try:
            status = check_stock(url, marker)
        except requests.RequestException as e:
            print(f"{name} : erreur réseau ({e})")
            continue

        if status is None:
            print(f"{name} : page inattendue (blocage ou contenu JS ?)")
            continue

        readable += 1
        print(f"{name} : {'EN STOCK' if status else 'en rupture'}")

        if status and not state.get(name, False):
            notify("Restock !", f"{name} est de retour en stock !", url)
        state[name] = status

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    # Si aucune page n'a pu être lue, on échoue pour que GitHub te le signale
    if readable == 0:
        print("Aucune page lisible : le site bloque peut-être GitHub.")
        sys.exit(1)


if __name__ == "__main__":
    main()
