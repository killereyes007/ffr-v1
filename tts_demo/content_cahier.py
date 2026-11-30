"""Domaines du cahier des charges absents de game_content.py.

Textes FRANÇAIS à dire / traduire en fon (aucune traduction fon : elle vient des
contributeurs, puis des experts). Phrases de 3 à 12 mots, vocabulaire du
quotidien ; « paragraphe » = 2 ou 3 courtes phrases. Toute la banque est à
faire relire (vocabulaire béninois, niveaux, sens des mots) avant ouverture.
"""

EXTRA_DOMAINS = [
    {"id": "salutations", "label": "Salutations", "mode": "phrases", "position": 8},
    {"id": "famille", "label": "Famille", "mode": "phrases", "position": 9},
    {"id": "nombres_argent", "label": "Nombres & argent", "mode": "phrases", "position": 10},
    {"id": "ceremonies_culture", "label": "Cérémonies & culture", "mode": "phrases", "position": 11},
    {"id": "proverbes_contes", "label": "Proverbes & contes", "mode": "phrases", "position": 12},
    {"id": "transport_ville", "label": "Transport & ville", "mode": "phrases", "position": 13},
]

EXTRA_CONTENT = {
    "salutations": {
        "mot": """
bonjour
bonsoir
bonne nuit
merci
s'il te plaît
pardon
au revoir
à demain
bienvenue
bonne journée
bonne année
félicitations
courage
excuse-moi
oui
non
d'accord
comment
la santé
la paix
le voisin
l'ami
l'invité
le visiteur
le matin
le soir
la nuit
aujourd'hui
demain
hier
""",
        "phrase": """
Bonjour, comment allez-vous ce matin ?
Bonsoir, as-tu bien dormi ?
Merci beaucoup pour ton aide.
Je suis content de te voir.
Comment va ta famille ?
Tout le monde va bien, merci.
Bienvenue chez nous, entre s'il te plaît.
Pardon, je n'ai pas bien entendu.
Je m'appelle Koffi, et toi ?
À demain, si Dieu le veut.
Bonne route, et arrive bien.
Assieds-toi, prends un peu d'eau.
Excuse-moi pour le retard.
Courage pour le travail d'aujourd'hui.
Je te souhaite une bonne année.
Que la paix soit avec toi.
Depuis quand es-tu arrivé ?
Donne-moi des nouvelles de ta mère.
Passe le bonjour à tes parents.
Félicitations pour la naissance du bébé.
""",
        "paragraphe": """
Le matin, je salue mes voisins en traversant la cour. Nous demandons des nouvelles de la famille et du travail avant de nous quitter.
Quand un visiteur arrive, on lui offre de l'eau et une chaise. On prend le temps de demander comment s'est passé son voyage.
Au village, il est poli de saluer chaque personne que l'on croise. Les enfants saluent d'abord les plus âgés, avec respect.
""",
    },
    "famille": {
        "mot": """
la famille
le père
la mère
le frère
la sœur
le fils
la fille
le grand-père
la grand-mère
l'oncle
la tante
le cousin
la cousine
le mari
la femme
les parents
les enfants
le bébé
le jumeau
la jumelle
l'aîné
le cadet
le neveu
la nièce
le beau-père
la belle-mère
le petit-fils
la maison
la cour
le foyer
""",
        "phrase": """
Ma mère prépare le repas du soir.
Mon père travaille aux champs tous les jours.
J'ai deux frères et trois sœurs.
Ma grand-mère raconte de belles histoires.
Mon oncle vient nous voir dimanche.
Les enfants jouent dans la cour.
Mon petit frère apprend à marcher.
Ma tante a un nouveau bébé.
Toute la famille mange ensemble le dimanche.
Mon grand-père connaît beaucoup de proverbes.
Ma cousine habite dans la grande ville.
Les jumeaux se ressemblent beaucoup.
Mon mari rentre tard ce soir.
Elle aide sa mère à la cuisine.
Chez nous, on respecte les aînés.
Mon fils va à l'école depuis lundi.
Ma sœur se marie au mois prochain.
Notre famille est grande et unie.
Appelle ton frère pour le repas.
Les parents veillent sur leurs enfants.
""",
        "paragraphe": """
Dans ma famille, plusieurs générations vivent dans la même cour. Les grands-parents surveillent les petits pendant que les parents travaillent.
Le dimanche, toute la famille se retrouve autour d'un grand plat. Chacun raconte sa semaine et les enfants écoutent les anciens.
Mon oncle est parti vivre à la ville, mais il revient chaque année pour la fête. Les cousins l'attendent avec impatience.
""",
    },
    "nombres_argent": {
        "mot": """
un
deux
trois
quatre
cinq
six
sept
huit
neuf
dix
vingt
cent
mille
la moitié
le double
beaucoup
peu
l'argent
la pièce
le billet
le franc
le prix
la monnaie
la dette
l'épargne
le crédit
le total
la somme
payer
acheter
""",
        "phrase": """
J'ai acheté trois mangues pour cent francs.
Combien coûtent ces deux poissons ?
Rends-moi la monnaie, s'il te plaît.
Cela fait mille cinq cents francs en tout.
Je n'ai pas assez d'argent aujourd'hui.
Elle compte les billets avec soin.
Il me doit encore deux mille francs.
Le prix du maïs a beaucoup augmenté.
Nous sommes dix dans la famille.
Peux-tu changer ce billet en pièces ?
J'économise un peu chaque semaine.
Le tissu coûte cinq mille francs le pagne.
Donne-moi la moitié de la somme.
Il y a vingt élèves dans la classe.
Combien de personnes viennent à la fête ?
Je paie avec mon téléphone ce soir.
Le double de ce prix serait trop cher.
Ma sœur tient les comptes de la boutique.
Rembourse-moi quand tu auras de l'argent.
Il a gagné peu mais il a épargné.
""",
        "paragraphe": """
Au marché, la vendeuse annonce son prix et je propose un peu moins. Après quelques mots, nous trouvons un montant qui convient aux deux.
Chaque soir, ma mère compte l'argent de la journée. Elle met une partie de côté pour les frais de l'école.
Pour acheter la moto, il a économisé pendant deux ans. Il a dû compter chaque pièce avant de signer.
""",
    },
    "ceremonies_culture": {
        "mot": """
la fête
la cérémonie
le mariage
le baptême
l'enterrement
la danse
le tambour
le chant
la musique
le masque
le pagne
la dot
l'invité
le chef du village
le roi
la tradition
le souvenir
l'ancêtre
la prière
l'offrande
le festival
le conte
le griot
le rythme
la couleur
la fête de l'igname
la récolte
la bénédiction
la communauté
l'héritage
""",
        "phrase": """
La fête commence quand le soleil se couche.
Les tambours jouent toute la nuit.
Tous les invités portent un pagne neuf.
Les mariés arrivent sous les applaudissements.
Le chef du village prend la parole.
Les enfants dansent autour du grand feu.
On prépare le repas pour toute la communauté.
Les anciens bénissent le jeune couple.
Cette danse vient de nos ancêtres.
Le griot chante l'histoire de notre famille.
Chaque couleur du pagne a un sens.
Nous respectons les traditions de nos parents.
La cérémonie du baptême aura lieu samedi.
Elle apporte une offrande pour la prière.
Le festival attire des visiteurs de loin.
Les femmes chantent pendant la préparation.
Il faut saluer les anciens en arrivant.
Ce masque est utilisé pour la fête.
Nous gardons le souvenir de ceux qui sont partis.
Toute la ville se rassemble pour la fête.
""",
        "paragraphe": """
Pour un mariage, les deux familles se rencontrent d'abord. Les anciens parlent, on échange des cadeaux, puis la fête peut commencer.
Pendant la fête, les tambours donnent le rythme et chacun danse à son tour. Les plus jeunes apprennent les pas en regardant leurs aînés.
Le soir de la cérémonie, la famille se rassemble pour la prière. On pense à ceux qui ne sont plus là et on remercie les ancêtres.
""",
    },
    "proverbes_contes": {
        "mot": """
le proverbe
le conte
la sagesse
la leçon
le conteur
l'histoire
la veillée
le lièvre
la tortue
l'araignée
l'éléphant
le lion
la ruse
le courage
la patience
la vérité
le mensonge
l'ancien
le village
la forêt
la rivière
le serpent
l'oiseau
le nid
la graine
l'arbre
le chemin
la parole
le silence
la lumière
""",
        "phrase": """
Petit à petit, l'oiseau fait son nid.
La patience est la clé de la sagesse.
Un seul doigt ne peut pas prendre un caillou.
Celui qui écoute les anciens ne se perd pas.
L'arbre se courbe mais il ne casse pas.
La parole est comme l'eau, on ne la reprend pas.
Quand on marche ensemble, on va plus loin.
La tortue arrive toujours à destination.
Le soir, le conteur rassemble les enfants.
Il était une fois un lièvre très malin.
La vérité finit toujours par sortir.
Le courage ne se vend pas au marché.
Une seule main n'entoure pas le baobab.
Qui sème la bonté récolte la paix.
L'éléphant ne sent pas le poids de ses défenses.
Le silence aussi peut être une réponse.
Apprends d'abord à écouter avant de parler.
Le chemin le plus long apprend le plus.
Chaque enfant du village est un enfant de tous.
Le conte se termine, mais la leçon reste.
""",
        "paragraphe": """
Il était une fois un lièvre qui voulait traverser la rivière. Il demanda l'aide de la tortue, et grâce à sa ruse il arriva de l'autre côté.
Le soir, les enfants s'assoient autour du conteur. Il commence par une devinette, puis il raconte une histoire pleine de leçons.
Mon grand-père disait toujours qu'un proverbe vaut mieux qu'un long discours. Il en choisissait un chaque fois qu'on lui demandait conseil.
""",
    },
    "transport_ville": {
        "mot": """
la moto
le taxi-moto
le car
le bus
la voiture
le vélo
la route
le pont
la gare
la station
le carrefour
le feu rouge
le marché central
la ville
le quartier
la rue
l'adresse
le billet
le chauffeur
le passager
le bagage
le départ
l'arrivée
le retard
la distance
le kilomètre
le port
la frontière
le trottoir
la direction
""",
        "phrase": """
Où se trouve la gare routière ?
Combien coûte le trajet jusqu'au marché ?
Arrête-toi ici, s'il te plaît.
Le car part à sept heures.
Prends la première rue à droite.
Le taxi-moto m'attend devant la maison.
Il y a beaucoup de circulation ce matin.
Je descends au prochain carrefour.
Le pont est fermé pour les travaux.
Mon bagage est resté dans le car.
Quelle est ton adresse dans le quartier ?
Le chauffeur roule trop vite aujourd'hui.
Nous arrivons à la ville dans une heure.
Respecte le feu rouge, c'est dangereux.
Mets ton casque avant de partir.
Le voyage dure trois heures environ.
Peux-tu m'indiquer la direction du port ?
Elle attend le bus au bord de la route.
Le car est en retard à cause de la pluie.
Je pars demain pour la grande ville.
""",
        "paragraphe": """
Chaque matin, je prends un taxi-moto pour aller au travail. Le chauffeur connaît tous les raccourcis et m'évite les embouteillages.
Pour aller au village, il faut d'abord prendre le car jusqu'à la gare. Ensuite, on continue à pied par un petit chemin de terre.
Le dimanche, la route est plus calme. Les familles se déplacent à pied ou à vélo pour aller à la fête.
""",
    },
}
