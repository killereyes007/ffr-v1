# Base de données du jeu

## Choix : PostgreSQL (SQLite en secours local)

- Le déploiement (`render.yaml`, offre gratuite) a un disque **éphémère** : les contributions écrites en fichiers peuvent disparaître. Une base PostgreSQL gérée règle cela.
- Le code passe par SQLAlchemy : MySQL (`mysql+pymysql://…`) fonctionne aussi, il suffit de changer `DATABASE_URL`.
- Sans `DATABASE_URL`, le serveur crée un fichier SQLite `xo_game.db` dans le dossier des données : le jeu marche sans rien installer.

```
DATABASE_URL=postgresql://utilisateur:motdepasse@localhost:5432/xo_game
```

La base `xo_game` doit exister (`CREATE DATABASE xo_game;`). Les tables et le contenu sont créés au démarrage, sans doublon si on relance.

## Tables

| Table | Rôle |
| --- | --- |
| `domains` | 7 domaines (id, libellé, mode histoire/phrases, histoire d'introduction) |
| `items` | mots, phrases et paragraphes **en français** à dire / traduire (441 éléments : 40 mots, 20 phrases, 3 paragraphes par domaine, plus les éléments d'origine) |
| `contributions` | copie des métadonnées de chaque contribution (le son reste en fichiers) ; liée à l'élément joué |

Les identifiants d'éléments sont stables (même texte = même id), donc ajouter du contenu ne casse rien.

## Contenu : `tts_demo/game_content.py`

Une ligne = un élément. Pour ajouter des mots : ajouter des lignes puis relancer le serveur. **Aucune traduction fon n'y figure** : elle vient des contributeurs puis des experts (règle du projet : ne pas inventer de fon).
Le niveau découle du type : mot = facile, phrase = moyen, paragraphe = difficile.

## Fonctionnement du jeu

- `GET /game/round?domain=&level=&size=5&exclude=ids` : tire 5 cartes au hasard sans répéter celles déjà vues. `domain` vide = tous domaines mélangés.
- La difficulté monte avec le niveau du joueur (niveau 1 : 5 mots ; niveau 5 : phrases + 1 paragraphe). Dans une manche, les cartes vont du plus court au plus long.
- `GET /game/domains` : totaux par domaine (barres de progression).
- Le joueur ne choisit plus : il lance une partie (mélangée) ou un domaine, les cartes défilent une à une, avec série, encouragements et bilan.
- Hors ligne ou serveur sans base : le jeu retombe sur les éléments embarqués dans l'application.

## À faire / limites

- **Non testé sur PostgreSQL** : essayé avec SQLite uniquement (aucun identifiant PostgreSQL à disposition). À tester par l'équipe avec la vraie `DATABASE_URL`.
- Le contenu est du français rédigé à la main pour le jeu ; à faire relire (vocabulaire du quotidien béninois, niveaux).
- Les statuts de validation par les experts ne sont pas encore reliés à la table `contributions` (colonne `review_status` prête).

## Rôle A : joueurs, consentement et experts

Code : `tts_demo/player_db.py` (tables) et `tts_demo/player_api.py` (routes). Les tables sont créées au démarrage dans la même base.

| Table | Rôle |
| --- | --- |
| `players` | un joueur : identifiant, clé secrète **hachée**, pseudonyme, profil facultatif (tranche d'âge, région, variante) |
| `consents` | un accord par ligne : version du texte, date, cases acceptées (âge, voix et textes, profil, publication), date de retrait |
| `review_decisions` | trace de chaque décision d'expert : qui, quand, décision, raison, texte fon d'origine et corrigé, statut avant et après |
| `data_deletions` | trace minimale d'un effacement demandé par un joueur (identifiant, nombre d'enregistrements, date) |

### Routes du joueur

Le joueur envoie `X-Speaker-Id` et `X-Speaker-Key`. La clé est remise au premier accord et n'est gardée que sur son appareil.

| Route | Effet |
| --- | --- |
| `POST /player/consent` | enregistre un accord (`version`, `age_confirmed`, `voice_and_text`, `profile`, `publication`). Refusé si la version n'est pas la version actuelle (409), sans l'âge ou sans l'accord voix et textes (400), ou pour un joueur connu sans sa clé (403) |
| `POST /player/profile` | enregistre le profil, seulement si l'accord « profil » est donné |
| `GET /player/contributions` | ses contributions avec leur statut : `recu`, `relecture`, `expert`, `valide`, `rejete` |
| `POST /player/withdraw` | retire l'accord : toutes ses contributions passent au statut `retire`, même validées, et le profil est effacé |
| `POST /player/delete` | efface ses fichiers, ses lignes et son profil ; garde une trace dans `data_deletions` |

`POST /training-phrases` et `POST /training-examples` refusent désormais (403) un joueur sans accord enregistré à la version actuelle, et notent `consent_version` dans `metadata.json`.

### Routes des experts

L'expert envoie `X-Expert-Token`. Les jetons sont dans la variable `EXPERT_TOKENS` (« Nom1:jeton1,Nom2:jeton2 », 12 caractères minimum par jeton) ; `ADMIN_DASHBOARD_TOKEN` est aussi accepté sous le nom « Admin ». Page : `/game#/experts`.

| Route | Effet |
| --- | --- |
| `GET /experts/api/me` | nom de l'expert et nombre de contributions à relire |
| `GET /experts/api/queue` | contributions à relire (statuts `unreviewed`, `self-reviewed`, `en_relecture`, `a_valider`) |
| `GET /experts/api/audio/{id}` | enregistrement de la contribution |
| `GET /experts/api/history/{id}` | décisions déjà prises sur la contribution |
| `POST /experts/api/decision` | `valider`, `corriger` (texte corrigé obligatoire) ou `rejeter` (raison obligatoire). Statut : `valide` ou `rejete_expert`. Le statut et la correction sont aussi reportés dans `metadata.json` |

**Pour l'export (rôle B) :** ne lire que `review_status = 'valide'`, et prendre le texte corrigé dans `review_decisions.fon_text_corrected` (ou `fon_text_corrected` dans `metadata.json`) s'il existe. Une contribution `retire` ne doit jamais sortir.
