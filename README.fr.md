# LabuseCorp Adventure Arcade

[English](README.md) · **Français**

> Aventures point-and-click classiques dans l'esprit SCUMM des années 90, propulsées par un moteur modulaire **C++17 + SDL2** — jouables directement dans votre navigateur via **WebAssembly**, nativement sur **macOS**, et sur **Nintendo Switch 1 (`.nro`)**.

### Jouer en ligne (GitHub Pages)
- **Portail d'aventures :** https://jlnmrtn.github.io/labusecorp-arcade/
- **Contre Signature :** https://jlnmrtn.github.io/labusecorp-arcade/?game=contre_signature
- **La Marée de Demain :** https://jlnmrtn.github.io/labusecorp-arcade/?game=green_tide

---

## Aventures incluses

### 1. Contre Signature *(Secteur 9 — Néo-Verveine)*
> *Une comédie cyberpunk-noire & bureaucratique — 9 lieux, 14 minutes volées, un colis qui ronronne.*

Incarnez le coursier **Artie Plume** à travers 9 lieux illustrés sous la pluie, 7 dialogues à embranchements, 21 objets d'inventaire et une joute verbale bureaucratique.

### 2. La Marée de Demain *(Les Caraïbes d'Aurélia)*
> *Une grande odyssée éco-pirate sur l'Archipel d'Aurélia — 4 îles, 12 scènes, sauvez les océans !*

Naviguez entre 4 îles tropicales et 12 scènes dessinées à la main avec l'éco-pirate **Jules**, entre énigmes, combinaisons d'objets, dialogues à choix multiples et duel d'insultes.

---

## Points forts du moteur
- **Édition Web (WebAssembly)** — compile le véritable moteur C++17/SDL2 avec Emscripten pour une fidélité visuelle, sonore et gameplay à 100 %, avec chargement à la demande des packs, plein écran bord à bord (`Alt+Entrée`), mode immersif paysage iPhone/mobile et support manette (Web Gamepad API).
- **Sauvegardes instantanées & compatibles multi-plateformes** — la progression est sauvegardée automatiquement dans `localStorage` et peut être exportée/importée au format `.json`, 100 % compatible avec les versions macOS et Nintendo Switch.
- **Rendu VGA 426×240 panoramique** — décors HD `.vimg`, éclairages dynamiques scintillants, reflets d'eau animés, cartes en tuiles 16×16 multi-couches et filtre CRT optionnel (`F2`, désactivé par défaut).
- **Interface SCUMM à 9 verbes** — *Donner, Ouvrir, Fermer, Prendre, Regarder, Parler à, Utiliser, Pousser, Tirer*, avec actions intelligentes au clic droit (ou tap à 2 doigts sur mobile) et combinaisons d'objets.
- **Bande-son FM & bruitages procéduraux** — synthétiseur temps réel intégré (reggae/calypso caribéen, jazz noir pluvieux, synthwave nocturne et effets sonores) sans aucun fichier audio externe.
- **100 % piloté par les données** — créez de nouvelles aventures entièrement en JSON + `.vimg` via le Game Pack Studio visuel ou le SDK agent IA sans modifier le C++.

---

## Commandes

### Navigateur Web, Mobile & macOS (Souris, Tactile & Clavier)

| Entrée | Action |
|---|---|
| **Souris / Glisser tactile** | Déplacer le curseur et inspecter les zones interactives |
| **Clic gauche / Tap** | Action principale (marcher, utiliser le verbe actif, choisir une réplique) |
| **Clic droit / Tap à 2 doigts** | Action par défaut intelligente ou annuler le verbe/l'objet sélectionné |
| **Espace / Entrée** | Démarrer / Valider un choix / Passer une réplique |
| **Haut / Bas** | Naviguer dans les choix de dialogue et de duel |
| **1 – 4** | Sélectionner directement une réponse |
| **L / T / P / U / O / G** | Raccourcis verbes : Regarder, Parler, Prendre, Utiliser, Ouvrir, Donner |
| **F5 / F9** | Sauvegarde rapide / Charger la sauvegarde |
| **H** | Afficher un indice |
| **M** | Couper / rétablir le son |
| **F2** | Activer / désactiver le filtre CRT |
| **Alt + Entrée** *(Web)* | Basculer en plein écran bord à bord |
| **Échap** | Menu pause / Quitter le plein écran |
| **iPhone (plein écran natif)** | Tourner en paysage, ou **Partager → Sur l'écran d'accueil** |
| **F12** *(macOS)* | Enregistrer une capture d'écran (`screenshot.bmp`) |

### Manette / Nintendo Switch 1 (Joy-Con, Pro Controller, Web Gamepad)

| Entrée | Action |
|---|---|
| **Stick gauche / Stick droit** | Déplacer le curseur / Déplacement de précision |
| **A / B** | Action principale / Action intelligente et annulation |
| **X / Y** | Verbes rapides : **Regarder** / **Parler à** |
| **Croix directionnelle** | Changer de verbe |
| **L / R** | Parcourir l'inventaire |
| **+** *(Start)* / **−** *(Back)* | Menu pause / Activer ou désactiver le filtre CRT |

---

## Compiler et lancer l'application Web en local

La compilation web génère `web/engine.js` + `web/engine.wasm` depuis `src/*.cpp` en utilisant `em++` (Emscripten) en local ou automatiquement via Docker (`emscripten/emsdk:latest`), puis empaquette les jeux dans `web/packs/`.

```bash
# Compiler le moteur WebAssembly et empaqueter les jeux dans web/
make -f Makefile.mac web
# (ou : python3 tools/build_web.py)

# Ré-empaqueter uniquement les jeux (sans recompiler le WASM)
make -f Makefile.mac web-packs

# Lancer un serveur local sur http://127.0.0.1:8080/
make -f Makefile.mac web-serve
# (ou : python3 tools/serve_web.py --port 8080 --open)
```

Tout push sur `main` met automatiquement à jour le site GitHub Pages via [`.github/workflows/pages.yml`](.github/workflows/pages.yml).

---

## Démarrage rapide sur macOS (natif)

### Prérequis
- Xcode Command Line Tools (`clang++`, `make`)
- SDL2 via Homebrew :
  ```bash
  brew install sdl2
  ```
- Python 3 (pour la génération d'assets, la synchronisation des packs et le build web)

### Compilation et lancement
```bash
# Compiler le binaire natif macOS
make -f Makefile.mac all

# Lancer directement un pack de jeu (sans recompiler)
./velvet_cove --game games/contre_signature
./velvet_cove --game games/green_tide

# Ou synchroniser un pack dans romfs/ et lancer
make -f Makefile.mac run GAME=contre_signature
```

---

## Compiler un `.nro` pour Nintendo Switch 1

Le build Switch embarque directement le pack actif (`romfs/`) et l'icône dans un exécutable homebrew `.nro` autonome.

### Option A : Build Docker en une commande (recommandé sur macOS)
```bash
./scripts/build_switch_docker.sh contre_signature
```

### Option B : Chaîne d'outils devkitPro locale
```bash
dkp-pacman -S switch-dev switch-sdl2
make GAME=contre_signature
```

### Déploiement sur Switch 1
- Copiez `<jeu>.nro` dans `sdmc:/switch/<jeu>/<jeu>.nro` et lancez-le via **Atmosphère + hbmenu**, ou envoyez-le en Wi-Fi via `./scripts/push_switch_docker.sh <IP_SWITCH> contre_signature`.
- Fonctionne également sur les émulateurs **Ryujinx** et **Eden**.

---

## Packs de jeu modulaires, Studio visuel & SDK Agent IA

Toutes les histoires, scènes, tuiles, objets, personnages et dialogues sont définis sous forme de packs JSON autonomes dans `games/<id>/`.

- **Game Pack Studio visuel** (éditeur de tuiles, zones interactives, dialogues et objets dans le navigateur) :
  ```bash
  make -f Makefile.mac studio
  # ou : python3 tools/game_studio.py
  ```
- **Générateur CLI & SDK Agent IA** (voir [`AGENTS.md`](AGENTS.md) et [`schemas/`](schemas/)) :
  ```bash
  python3 tools/game_agent.py describe
  python3 tools/game_agent.py build-blueprint --file examples/mystery_blueprint.json
  python3 tools/game_agent.py validate <game_id>
  python3 tools/game_agent.py qa <game_id>
  ```

---

## Structure du projet

```text
.
├── .github/workflows/pages.yml   # Déploiement automatique de web/ sur GitHub Pages
├── Makefile                      # Nintendo Switch 1 (devkitA64 + libnx + switch-sdl2)
├── Makefile.mac                  # Build natif macOS + cibles WebAssembly
├── web/                          # Application web statique (racine GitHub Pages)
│   ├── index.html / style.css / app.js / manifest.json
│   ├── engine.js / engine.wasm   # Moteur C++17 + SDL2 compilé en WebAssembly
│   └── packs/                    # Packs chargés à la demande & catalog.json
├── games/
│   ├── contre_signature/         # Contre Signature (9 scènes, noir-cyberpunk)
│   ├── green_tide/               # La Marée de Demain (12 scènes, éco-pirate)
│   ├── velvet_cove/              # Velvet Cove Acte I
│   └── starter_template/         # Modèle de démarrage Lantern Isle (tuiles 16×16)
├── src/
│   ├── main.cpp                  # Point d'entrée SDL2 (Web Emscripten, macOS & Switch)
│   ├── game_data.hpp / game_loader.cpp # Chargeur modulaire de packs JSON
│   ├── game.hpp / types.hpp      # État moteur, verbes, conditions & actions
│   ├── world.cpp                 # Collisions walkbox/tuiles, scripts, dialogues, duels & sauvegardes
│   ├── render.cpp                # Moteur de rendu VGA, tuiles, éclairages, UI & CRT
│   ├── audio.cpp / audio.hpp     # Synthétiseur FM multi-styles & bruitages
│   ├── font.cpp / font.hpp       # Police pixel bitmap UTF-8
│   ├── vimg.cpp / vimg.hpp       # Décodeur d'images pixel-art VIMG
│   └── json.cpp / json.hpp       # Parseur JSON sans dépendance
├── tools/
│   ├── build_web.py              # Compile le WASM (em++ local ou Docker) & génère web/packs/
│   ├── serve_web.py              # Serveur HTTP statique local pour web/
│   ├── game_agent.py             # SDK Agent IA (blueprints, validation, QA, captures)
│   ├── game_studio.py / studio_ui/ # Game Pack Studio visuel
│   ├── sync_game_pack.py         # Valide & synchronise un pack dans romfs/
│   └── vimg_utils.py             # Codec VIMG, conversion d'images & générateur de tuiles
└── schemas/                      # Schémas JSON pour blueprints, scènes, dialogues & assets
```
