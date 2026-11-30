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
| `domains` | 13 domaines (les 7 d'origine + 6 du cahier : Salutations, Famille, Nombres & argent, Cérémonies & culture, Proverbes & contes, Transport & ville) (id, libellé, mode histoire/phrases, histoire d'introduction) |
| `items` | mots, phrases et paragraphes **en français** à dire / traduire (759 éléments ; les 6 nouveaux domaines ont chacun 30 mots, 20 phrases de 3 à 12 mots et 3 courts paragraphes, dans `content_cahier.py`, à faire relire) |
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

## Rôle B : contrôle automatique, écrit facultatif, export

Code : `tts_demo/quality_check.py` (contrôle), `tts_demo/corpus_api.py` (routes), `tts_demo/export_corpus.py` (export).

### Contrôle automatique (`POST /training-phrases`)

L'audio et le texte sont contrôlés avant tout enregistrement. En cas de refus, le serveur répond **422** avec `detail` (message clair pour le joueur) et `quality_code` ; rien n'est gardé sauf un évènement anonyme `auto_rejected` (motif seulement, sans audio).

| `quality_code` | Cause |
| --- | --- |
| `trop_court` / `trop_long` | durée hors de 0,6 s à 30 s |
| `silence` / `trop_de_silence` | rien d'audible, ou plus de 85 % de silence |
| `trop_bas` | voix trop faible |
| `sature` | plus de 1 % d'échantillons écrêtés |
| `trop_de_bruit` | rapport voix / bruit de fond inférieur à 6 dB |
| `caracteres`, `texte_vide`, `texte_long`, `sans_lettre` | texte : lettres latines et ɖ ɛ ɔ ɣ ɓ ƒ ŋ, tons combinants, ponctuation courante, 500 caractères maximum ; normalisé en NFC |

**Les seuils sont des valeurs de départ, non calibrées sur de vraies voix** : ils sont en tête de `quality_check.py`, à régler après quelques enregistrements réels. L'IA trie, elle ne valide jamais.

### Trace de chaque donnée

Nouvelles colonnes de `contributions` (ajoutées automatiquement à une base existante) : `mission_id`, `difficulty`, `consent_version`, `written_status`, `written_by`, `audio_seconds`, `quality` (mesures du contrôle, JSON).

### Écrit facultatif

Statuts d'écrit : `sans_texte`, `ecrit_auteur`, `ecrit_autre_joueur`, `valide_expert` (ce dernier est posé quand un expert valide une contribution qui a un texte).

| Route (joueur : `X-Speaker-Id` + `X-Speaker-Key`, accord à jour) | Effet |
| --- | --- |
| `GET /game/transcribe/next?exclude=` | un enregistrement d'un autre joueur, sans texte (jamais un retiré ni un rejeté) |
| `GET /game/transcribe/audio/{id}` | son de cet enregistrement |
| `POST /game/transcribe` | `contribution_id`, `fon_text` : passe le statut d'écrit à `ecrit_autre_joueur` et la contribution à `a_valider` (un expert relit) |

Côté interface : carte « Écris ce que tu entends » sur l'écran des domaines, masquée en mode « Voix seule ».

### Tableau admin et export

| Route | Effet |
| --- | --- |
| `GET /admin/api/domains` (`X-Admin-Token` ou jeton d'expert) | par domaine : phrases, contributions, validées, heures d'audio ; `behind` = moins de la moitié de la moyenne (mission bonus) |
| `GET /experts/api/export` (jeton d'expert) | corpus validé seulement, texte corrigé par l'expert ; une contribution retirée n'en fait jamais partie |
| `python export_corpus.py [dossier]` | écrit `corpus-valide/corpus.jsonl` et copie les audios validés |

Côté interface : tableau « Domaines » dans l'espace experts (`#/experts`), et un conseil du guide (« Ta voix est trop basse… ») affiché sous l'enregistrement quand le contrôle refuse.

La « zone d'attente » reste la table `contributions` et le dossier `phrase-pairs/` ; la séparation avec le corpus validé est faite à l'export (seul le statut `valide` sort), pas par un second stockage.

### Tables d'extension (`tts_demo/bank_db.py`)

| Table | Rôle |
| --- | --- |
| `images` | banque d'images : fichier, description française, auteur, licence et preuve, `license_verified`, `recognizable_face`, statut (`a_verifier`, `valide`, `retire`). Une image n'est jouable que si licence vérifiée **et** sans visage reconnaissable |
| `placement_steps` | les 5 étapes du test (Écoute, Voix, Lecture, Écrit, Tons), créées au démarrage |
| `placement_prompts` | phrases et audios du test, **vides** : à fournir par des locuteurs, inactifs tant que non validés |
| `placement_results` | résultat par joueur : étapes réussies, mode conseillé (`voix_ecrit` / `voix_seule`), date de reprise (7 jours). Effacé avec les données du joueur |
| `bonus_missions` | missions bonus ouvertes pour les domaines en retard (7 jours) |
| `contributions.image_id` | colonne prête pour la mission « Décris l'image » |

Routes : `GET /game/placement/steps`, `GET|POST /game/placement/result` (joueur ; 409 avant la date de reprise), `GET /game/images`, `GET /game/bonus-missions`, et en admin (`X-Admin-Token`) `POST /admin/api/images`, `POST /admin/api/images/{id}/review`, `POST /admin/api/bonus-missions/refresh`.
Règle du test : étapes Lecture, Écrit et Tons réussies -> « Voix + écrit », sinon « Voix seule ». Aucune image ni phrase du test n'est fournie : la structure est prête, le contenu reste à apporter.

### Mots et suggestions

- Chaque domaine démarre avec **au moins 200 mots et expressions** en français (`content_mots.py`, fusionné dans `game_content.py` sans doublon). Les phrases restent à 20 par domaine pour l'instant. Tout est à faire relire.
- Table `word_suggestions` : un joueur propose un mot ou une phrase pour un domaine ; un expert l'accepte (elle devient un élément jouable du domaine, créé avec son id stable) ou la refuse avec une raison visible par le joueur.
- Règles : français seulement (lettres latines), 6 mots et 60 caractères au plus pour un mot, 20 mots et 160 caractères pour une phrase, 20 propositions par jour et par joueur, refus si le mot existe déjà ou est déjà en attente. Les propositions d'un joueur sont effacées avec ses données.

| Route | Effet |
| --- | --- |
| `POST /game/suggestions` (joueur) | `domain_id`, `kind` (`mot` / `phrase`), `french_text` |
| `GET /game/suggestions/mine` (joueur) | ses propositions et leur statut |
| `GET /experts/api/suggestions?status=` (expert) | `a_valider` (défaut), `accepte`, `refuse` ou `all` |
| `POST /experts/api/suggestions/{id}/decision` (expert) | `accepter` ou `refuser` (+ `reason` obligatoire) |

Interface experts : vue « Suggestions de mots » avec DataTables (tri, recherche, pagination) et filtres Select2 ; les tableaux Domaines et Journal des décisions utilisent aussi DataTables. Interface joueur : carte « Propose un mot » sur l'écran des domaines.
