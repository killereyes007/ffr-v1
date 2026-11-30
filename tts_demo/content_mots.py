"""Mots et expressions en FRANÇAIS pour atteindre au moins 200 entrées « mot »
par domaine (le cahier : on démarre avec les mots et expressions).

Aucune traduction fon : elle vient des contributeurs, puis des experts. Les
doublons avec game_content / content_cahier sont ignorés au chargement ; les
joueurs peuvent aussi proposer des mots (table word_suggestions).
À faire relire (vocabulaire béninois, sens, niveau).
"""

EXTRA_WORDS = {
    "sante": """
le thermomètre
la température
le rhume
la grippe
la diarrhée
le vomissement
la nausée
le vertige
la fatigue
la faiblesse
le mal de gorge
le mal de tête
le mal de dos
le mal de ventre
la blessure
la plaie
le pansement
la bande
le bandage
la compresse
l'alcool
le désinfectant
la seringue
l'aiguille
l'ordonnance
le comprimé
le sirop
la pommade
la gélule
la dose
le traitement
le diagnostic
l'examen
l'analyse
la radiographie
l'échographie
la consultation
le rendez-vous
la salle d'attente
l'urgence
l'ambulance
le brancard
le lit d'hôpital
la maternité
l'accouchement
la naissance
la sage-femme
le nouveau-né
l'allaitement
le lait maternel
la vaccination
le carnet de santé
la pesée
la croissance
la nutrition
la malnutrition
l'anémie
le diabète
la tension
l'hypertension
l'asthme
la tuberculose
le choléra
la typhoïde
la rougeole
la varicelle
le sida
le dépistage
le test
le résultat
le virus
la bactérie
l'infection
la contagion
l'épidémie
la quarantaine
l'hygiène
le lavage des mains
l'eau potable
le puits
la latrine
les déchets
la poubelle
le masque
les gants
la blouse
le stéthoscope
le tensiomètre
la balance
le dentiste
la carie
le plombage
l'infirmier
le brancardier
le pharmacien
le guérisseur
la plante médicinale
la tisane
la décoction
le massage
la fracture
l'entorse
la brûlure
la coupure
le saignement
l'hémorragie
l'évanouissement
la fièvre jaune
la piqûre de moustique
le traitement contre le paludisme
le goutte-à-goutte
la perfusion
l'oxygène
le souffle
la respiration
le pouls
la gorge
le nez
l'oreille
la bouche
la langue
le cou
l'épaule
le bras
le coude
le poignet
le doigt
l'ongle
la poitrine
le dos
la hanche
la cuisse
le genou
la jambe
la cheville
l'orteil
la peau
l'os
le muscle
le poumon
le foie
le rein
l'estomac
l'intestin
le cerveau
la vue
l'audition
le sommeil
l'appétit
la soif
la faim
la santé
être malade
tomber malade
se soigner
guérir
soigner
avoir mal
avoir de la fièvre
tousser
éternuer
vomir
respirer
se reposer
prendre un médicament
prendre rendez-vous
aller à l'hôpital
se laver les mains
boire de l'eau
dormir sous la moustiquaire
se faire vacciner
bien manger
faire attention
appeler le médecin
rester au lit
prendre de la température
avoir de la toux
se sentir mieux
se sentir faible
avoir le vertige
être enceinte
allaiter
accoucher
soulager la douleur
désinfecter la plaie
mettre un pansement
être en bonne santé
la santé de la mère
la santé de l'enfant
""",
    "education": """
l'école
la classe
la salle de classe
le tableau
la craie
le cahier
le livre
le stylo
le crayon
la gomme
la règle
le cartable
la trousse
l'ardoise
l'uniforme
l'élève
l'étudiant
le maître
la maîtresse
l'instituteur
le professeur
le directeur
la directrice
le surveillant
le camarade
le camarade de classe
la cour de récréation
la récréation
la cantine
la bibliothèque
le laboratoire
le terrain de sport
la rentrée
les vacances
l'emploi du temps
l'horaire
la leçon
le cours
l'exercice
le devoir
la dictée
la rédaction
la lecture
l'écriture
le calcul
la multiplication
l'addition
la soustraction
la division
la géométrie
les mathématiques
le français
l'histoire
la géographie
les sciences
la physique
la chimie
la biologie
l'anglais
la musique
le dessin
le sport
l'éducation civique
la question
la réponse
la réflexion
le problème
la solution
l'examen
le concours
le contrôle
la note
la moyenne
le bulletin
le diplôme
le certificat
le certificat d'études
le baccalauréat
la réussite
l'échec
la récompense
la punition
le règlement
la discipline
le retard
l'absence
la présence
l'appel
la sonnerie
la file
le rang
la prière du matin
l'hymne national
le drapeau
l'alphabet
la lettre
la syllabe
le mot
la phrase
le paragraphe
le texte
l'histoire du jour
le conte
le poème
la chanson
la table-banc
le banc
la chaise
le bureau du directeur
l'école primaire
le collège
le lycée
l'université
la faculté
l'amphithéâtre
la formation
l'apprentissage
le stage
l'étude
la recherche
la bourse
les frais de scolarité
l'inscription
la réinscription
les fournitures scolaires
le manuel
le dictionnaire
la carte
le globe
l'ordinateur
la tablette
le projecteur
la connexion
l'internet
le cours du soir
l'alphabétisation
la langue maternelle
la langue officielle
la traduction
la grammaire
la conjugaison
le vocabulaire
la prononciation
l'orthographe
apprendre
enseigner
étudier
lire
écrire
compter
calculer
dessiner
chanter
réciter
répéter
comprendre
réviser
copier
corriger
lever la main
poser une question
répondre
réfléchir
s'asseoir
se lever
écouter
regarder
passer l'examen
réussir
redoubler
aller à l'école
rentrer à la maison
faire ses devoirs
ranger son cartable
être en retard
être attentif
être premier de la classe
""",
    "religion_traditions": """
la religion
la foi
la croyance
le dieu
Dieu
l'esprit
le vodun
la divinité
le temple
l'église
la mosquée
la chapelle
le couvent
l'autel
le sanctuaire
le bois sacré
la forêt sacrée
la pierre sacrée
la statue
l'objet sacré
le fétiche
le gris-gris
l'amulette
le pagne sacré
la calebasse
le canari
la corne
la cloche
la clochette
le chapelet
la bible
le coran
la prière
le prêtre
le pasteur
l'imam
le catéchiste
le prêtre traditionnel
le gardien du temple
l'initié
l'initiation
le novice
le couvent d'initiation
le rite
le rituel
la cérémonie religieuse
le sacrifice
l'offrande
la libation
l'encens
la bougie
le chant sacré
la procession
le pèlerinage
le jeûne
le ramadan
le carême
le noël
la pâque
l'aïd
la messe
le culte
le sermon
la bénédiction
la malédiction
la protection
la guérison spirituelle
le miracle
la prophétie
le devin
la divination
le oracle
le Fâ
le signe
le destin
la chance
la malchance
le sort
l'esprit des ancêtres
l'ancêtre
le défunt
les morts
la mort
la vie
la naissance
le nom de naissance
le nom du jour
la nomination
le baptême
la circoncision
le mariage coutumier
le mariage religieux
les funérailles
la veillée funèbre
le deuil
le cimetière
la tombe
le tombeau
le souvenir
la mémoire
la tradition orale
la coutume
l'interdit
le tabou
le respect
l'honneur
la sagesse
la patience
le pardon
la réconciliation
la paix
la justice
la vérité
la bonté
la générosité
la solidarité
l'entraide
la communauté
le village
le quartier
la famille élargie
le chef de famille
le chef de village
le roi
la reine
la cour royale
le palais
le trône
le sceptre
la chefferie
le conseil des anciens
le sage
l'ancien
la cérémonie du village
la fête traditionnelle
la danse sacrée
le tambour sacré
le masque
la mascarade
l'esprit masqué
la couleur blanche
la couleur rouge
le pagne blanc
l'eau sacrée
le feu
la terre
le ciel
le soleil
la lune
la pluie
le vent
la rivière sacrée
l'océan
la lagune
le fleuve
prier
bénir
remercier
honorer
respecter
pardonner
sacrifier
offrir
jeûner
chanter
danser
se recueillir
se réunir
consulter le devin
verser de l'eau
allumer une bougie
aller à l'église
aller à la mosquée
aller au temple
transmettre la tradition
garder le secret
respecter les anciens
""",
    "agriculture": """
le champ
la ferme
la plantation
le jardin
le potager
la parcelle
le terrain
la terre
le sol
la boue
le sable
l'argile
l'engrais
le fumier
la semence
la graine
le plant
le germe
la pousse
la feuille
la tige
la racine
la fleur
le fruit
la récolte
la moisson
le grenier
le sac
le panier
la brouette
la houe
la daba
la machette
le coupe-coupe
la pelle
la pioche
le râteau
la fourche
la faucille
la charrue
le tracteur
l'arrosoir
le puits
le forage
la pompe
l'irrigation
la sécheresse
l'inondation
la saison des pluies
la saison sèche
la pluie
la rosée
la chaleur
le soleil
l'ombre
le défrichage
le labour
le semis
le sarclage
le désherbage
la plantation
la cueillette
le battage
le séchage
le stockage
la conservation
le maïs
le manioc
l'igname
la patate douce
le haricot
le niébé
l'arachide
le riz
le mil
le sorgho
le soja
le coton
le palmier à huile
le palmier
la noix de palme
l'huile de palme
la noix de coco
le cocotier
l'ananas
la banane
la banane plantain
la mangue
l'orange
le citron
la papaye
l'avocat
la goyave
la tomate
le piment
l'oignon
l'ail
le gombo
la carotte
le chou
la laitue
l'aubergine
le concombre
le gingembre
la canne à sucre
le café
le cacao
l'anacarde
la noix de cajou
le karité
le teck
le bois
l'arbre
la forêt
la brousse
la savane
la haie
la clôture
le poulailler
la poule
le coq
le poussin
l'œuf
le canard
la pintade
la chèvre
le mouton
le porc
la vache
le bœuf
le taureau
le veau
le troupeau
le berger
l'éleveur
l'âne
le cheval
le lapin
l'abeille
le miel
la ruche
l'étang
le poisson
la pisciculture
la pêche
le filet
la pirogue
le paysan
le cultivateur
l'agriculteur
l'ouvrier agricole
la coopérative
le marché agricole
le prix du maïs
le parasite
l'insecte
le criquet
la maladie des plantes
le pesticide
la bio
semer
planter
arroser
sarcler
récolter
cueillir
labourer
défricher
fertiliser
cultiver
élever
traire
nourrir
pêcher
vendre la récolte
aller au champ
travailler la terre
attendre la pluie
protéger les cultures
stocker les graines
préparer le sol
""",
    "commerce_marche": """
le marché
le grand marché
la boutique
le magasin
la vente
l'achat
le commerce
le commerçant
la commerçante
le vendeur
la vendeuse
l'acheteur
le client
la cliente
le grossiste
le détaillant
l'étal
le comptoir
la table de vente
la balance
la mesure
le poids
le kilo
le litre
le tas
la pile
la marchandise
le produit
l'article
le stock
la réserve
la qualité
la quantité
le prix
le prix fixe
le tarif
la réduction
le rabais
la promotion
le cadeau
le marchandage
la négociation
l'affaire
la bonne affaire
le profit
le bénéfice
la perte
la dépense
la recette
le capital
le crédit
la dette
le prêt
l'emprunt
la tontine
la caisse
le tiroir-caisse
la monnaie
le reçu
la facture
le ticket
le sac plastique
le sac en papier
l'emballage
le panier
le carton
la caisse en bois
le chariot
la charrette
le camion
le porteur
la livraison
le transport
la poissonnerie
la boucherie
la boulangerie
la pharmacie
la quincaillerie
la librairie
le salon de coiffure
le restaurant
le maquis
la buvette
le kiosque
le vendeur ambulant
la vendeuse de poisson
la vendeuse de tissus
le pagne
le tissu
le wax
la chemise
la robe
le pantalon
la jupe
la chaussure
la sandale
le chapeau
le sac
la ceinture
le bijou
la bague
le collier
le bracelet
le savon
le riz
l'huile
le sel
le sucre
le piment
le poisson fumé
le poisson frais
la viande
le poulet
l'œuf
le lait
le pain
la farine
le gari
le maïs
l'igname pilée
la tomate
l'oignon
le fruit
le légume
la boisson
l'eau en sachet
le jus
le charbon
le bois de chauffe
le pétrole
le téléphone
le crédit téléphonique
la pile
l'ampoule
la bougie
le seau
la bassine
la marmite
la casserole
la cuillère
l'assiette
le verre
la natte
le matelas
la moustiquaire
le chiffre d'affaires
l'enseigne
la concurrence
le voleur
le gardien du marché
la taxe du marché
le jour de marché
l'ouverture
la fermeture
l'heure d'affluence
la foule
le bruit
acheter
vendre
payer
rendre la monnaie
marchander
peser
mesurer
emballer
livrer
offrir
rembourser
échanger
compter
choisir
goûter
essayer
demander le prix
baisser le prix
accepter le prix
réserver
fermer la boutique
ouvrir la boutique
tenir un étal
faire le marché
faire crédit
""",
    "administration": """
l'administration
la mairie
le maire
le conseiller
la préfecture
le préfet
le commissariat
le policier
le gendarme
la gendarmerie
le tribunal
le juge
l'avocat
le notaire
le greffier
l'huissier
le bureau
le guichet
l'agent
le fonctionnaire
le secrétaire
le chef de quartier
la chefferie
le chef d'arrondissement
l'arrondissement
la commune
le département
la région
le pays
la capitale
la frontière
la nationalité
le citoyen
l'étranger
l'habitant
le résident
le domicile
l'adresse
le numéro
la boîte postale
la poste
le courrier
la lettre
le colis
le timbre
le formulaire
la demande
la déclaration
le dossier
la pièce d'identité
la carte d'identité
le passeport
le visa
le permis de conduire
l'acte de naissance
l'acte de mariage
l'acte de décès
le certificat de résidence
le certificat de nationalité
le casier judiciaire
le jugement
la photo d'identité
la signature
le cachet
le tampon
l'original
la copie
la légalisation
le rendez-vous
la file d'attente
le numéro d'ordre
le délai
la date
l'heure
le lundi
le mardi
le mercredi
le jeudi
le vendredi
le samedi
le dimanche
le mois
l'année
le calendrier
le jour férié
la loi
le règlement
le décret
la constitution
le droit
le devoir
la liberté
l'égalité
la justice
la sécurité
la police
l'ordre
l'amende
la sanction
la plainte
le témoin
le procès
le vote
l'élection
le bulletin de vote
l'urne
le candidat
le parti
le gouvernement
le ministre
le président
l'assemblée
le député
l'impôt
la taxe
la douane
le budget
le service public
l'eau courante
l'électricité
la facture d'eau
la facture d'électricité
le compteur
le raccordement
l'abonnement
le réseau
la banque
le compte
le guichet automatique
le virement
le mobile money
le transfert d'argent
l'assurance
la retraite
la pension
l'allocation
l'emploi
le chômage
le contrat
le salaire
l'inscription
la carte d'électeur
la carte de santé
le recensement
le cadastre
le titre foncier
le terrain
la parcelle
le permis de construire
le loyer
le propriétaire
le locataire
le bail
déclarer
demander
remplir
signer
déposer
retirer
légaliser
enregistrer
renouveler
voter
payer l'impôt
faire la queue
prendre un numéro
attendre son tour
présenter ses papiers
fournir un document
obtenir un certificat
déposer une plainte
respecter la loi
""",
    "metiers_travail": """
le métier
le travail
l'emploi
le poste
l'entreprise
la société
l'atelier
l'usine
le chantier
le bureau
la boutique
l'artisan
l'artisanat
l'apprenti
l'apprentie
le maître artisan
l'ouvrier
l'ouvrière
le patron
la patronne
le chef
l'employé
le collègue
le salarié
le travailleur
le menuisier
le maçon
le charpentier
le plombier
l'électricien
le soudeur
le forgeron
le mécanicien
le carrossier
le peintre
le carreleur
le couvreur
le tailleur
la couturière
le brodeur
le tisserand
le teinturier
le cordonnier
le coiffeur
la coiffeuse
le barbier
la tresseuse
le boulanger
le pâtissier
le cuisinier
la cuisinière
le boucher
le poissonnier
la restauratrice
le serveur
le chauffeur
le conducteur
le taximan
le zémidjan
le livreur
le porteur
le docteur
l'infirmière
le pharmacien
l'enseignant
le médecin
l'avocat
le juge
le comptable
le banquier
l'informaticien
l'ingénieur
l'architecte
le technicien
le géomètre
l'agent de sécurité
le gardien
le policier
le pompier
le militaire
le journaliste
le photographe
le cameraman
le musicien
le chanteur
le danseur
l'acteur
le sculpteur
le peintre d'art
le potier
la potière
le vannier
le sculpteur sur bois
le bijoutier
l'orfèvre
le pêcheur
l'agriculteur
l'éleveur
le commerçant
le marchand
le vendeur
le secrétaire
le directeur
le gérant
le caissier
le marteau
le tournevis
la scie
la hache
la pince
la clé
la perceuse
le clou
la vis
le boulon
l'écrou
la colle
la peinture
le pinceau
le ciment
la brique
le sable
le gravier
la tôle
la planche
le bois
le fer
l'acier
le métal
le tissu
le fil
l'aiguille
les ciseaux
la machine à coudre
le mètre
la règle
le niveau
l'échelle
l'échafaudage
le casque
les gants
les bottes
le gilet
la brouette
le camion
la moto
la voiture
l'outil
la machine
le moteur
la pièce détachée
la batterie
le pneu
l'huile moteur
le garage
le salaire
la paie
le contrat
le congé
les heures de travail
l'horaire
la pause
la journée
la semaine
le mois
la tâche
la commande
le devis
la facture
la réparation
la qualité
la patience
la précision
l'expérience
la formation
le diplôme
le savoir-faire
la compétence
travailler
réparer
construire
fabriquer
couper
assembler
mesurer
peindre
coudre
souder
nettoyer
livrer
conduire
apprendre un métier
chercher du travail
trouver un emploi
embaucher
être payé
finir le travail
commencer le travail
travailler dur
être fier de son travail
""",
    "salutations": """
bonne matinée
bon après-midi
bonne soirée
bonne semaine
bon week-end
bon voyage
bonne route
bon retour
bon appétit
bonne chance
bon courage
bonne fête
bon anniversaire
bonne santé
bonne continuation
meilleurs vœux
joyeux noël
joyeuses fêtes
bonne arrivée
bienvenue à tous
salut
coucou
allô
enchanté
à bientôt
à tout à l'heure
à ce soir
à la semaine prochaine
à la prochaine
à très bientôt
à plus tard
au revoir à tous
adieu
merci beaucoup
merci bien
merci mille fois
merci pour tout
merci d'avance
de rien
je t'en prie
avec plaisir
volontiers
pas de problème
ce n'est rien
ça va
ça va bien
ça va mal
comme ci comme ça
très bien
pas mal
et toi
et vous
comment ça va
comment vas-tu
comment allez-vous
comment s'est passée ta journée
comment va la famille
comment va ton père
comment va ta mère
comment vont les enfants
comment va le travail
comment va la santé
as-tu bien dormi
as-tu bien voyagé
quoi de neuf
quelles nouvelles
as-tu des nouvelles
je vais bien
nous allons bien
tout va bien
tout le monde va bien
la famille va bien
excusez-moi
excuse-moi
pardonne-moi
je suis désolé
je m'excuse
désolé pour le retard
ce n'est pas grave
ne t'en fais pas
il n'y a pas de mal
s'il vous plaît
s'il te plaît
je vous en prie
après vous
passez devant
entrez
entre
assieds-toi
asseyez-vous
installe-toi
sois le bienvenu
sois la bienvenue
fais comme chez toi
sers-toi
prends de l'eau
tu veux boire
tu as faim
reste avec nous
reviens vite
viens ici
viens manger
je m'appelle
mon nom est
quel est ton nom
comment t'appelles-tu
d'où viens-tu
où habites-tu
quel âge as-tu
je suis ravi de te connaître
enchanté de faire ta connaissance
c'est un plaisir
quel plaisir de te voir
quelle joie
je suis content
je suis heureux
je suis fatigué
j'ai faim
j'ai soif
j'ai sommeil
je suis pressé
je dois partir
je reviens
je pars
je rentre
je suis arrivé
je suis en route
je suis là
je suis à la maison
je suis au travail
oui merci
non merci
peut-être
bien sûr
certainement
avec joie
d'accord
c'est entendu
c'est vrai
c'est faux
je comprends
je ne comprends pas
répète s'il te plaît
parle plus lentement
pardon ?
que dis-tu
je ne sais pas
je n'ai pas entendu
félicitations
bravo
bravo à toi
tous mes vœux
condoléances
mes sincères condoléances
courage à toi
sois fort
tenez bon
que Dieu te garde
que Dieu te bénisse
que la paix soit avec toi
que la journée soit belle
repose-toi bien
fais de beaux rêves
dors bien
réveille-toi
lève-toi
bonjour tout le monde
bonjour madame
bonjour monsieur
bonjour mademoiselle
bonjour maman
bonjour papa
bonjour grand-père
bonjour grand-mère
bonjour les enfants
bonjour l'ancien
bonjour chef
bonjour docteur
bonjour maître
bonjour voisin
bonjour la famille
""",
    "famille": """
la parenté
le parent
la parente
les proches
les ancêtres
la lignée
le clan
la grande famille
la famille proche
le chef de famille
le papa
la maman
papa
maman
le père de famille
la mère de famille
le beau-frère
la belle-sœur
le gendre
la belle-fille
le beau-fils
la belle-mère
le beau-père
la marâtre
le demi-frère
la demi-sœur
le frère aîné
la sœur aînée
le petit frère
la petite sœur
le fils aîné
la fille aînée
le dernier-né
le benjamin
l'enfant unique
l'enfant adopté
l'orphelin
l'orpheline
le tuteur
la tutrice
le parrain
la marraine
le filleul
la filleule
l'arrière-grand-père
l'arrière-grand-mère
le petit-enfant
les petits-enfants
la petite-fille
le petit-neveu
l'oncle paternel
l'oncle maternel
la tante paternelle
la tante maternelle
le cousin germain
le cousin éloigné
le fiancé
la fiancée
le marié
la mariée
l'époux
l'épouse
la co-épouse
le veuf
la veuve
le divorcé
la divorcée
le célibataire
le couple
le ménage
le foyer
la maison
la case
la chambre
le salon
la cuisine
la véranda
la cour
la concession
le toit
la porte
la fenêtre
le mur
le lit
la natte
le matelas
la table
la chaise
le tabouret
la lampe
la radio
la télévision
le téléphone
la photo
l'album
le portrait
la naissance
l'anniversaire
le baptême
le mariage
le divorce
le décès
l'héritage
l'héritier
la succession
le patrimoine
le nom de famille
le prénom
le surnom
le nom du clan
la ressemblance
la génération
l'âge
l'enfance
l'adolescence
la jeunesse
l'âge adulte
la vieillesse
le jeune
l'adulte
la personne âgée
le garçon
la fille
la petite fille
le petit garçon
l'adolescent
l'adolescente
le bébé
le nourrisson
le tout-petit
l'éducation
le respect
l'amour
l'affection
la tendresse
la confiance
la dispute
la réconciliation
la solidarité
l'entraide
le conseil de famille
la réunion de famille
le repas familial
la fête de famille
les retrouvailles
la visite
l'invité
l'hôte
le voisin
la voisine
l'ami de la famille
la bonne
la nounou
la garde d'enfants
l'école des enfants
le jeu
le jouet
la poupée
le ballon
la berceuse
le conte du soir
la lessive
la vaisselle
le ménage
le repas
le petit déjeuner
le déjeuner
le dîner
la marmite
le puits
le seau d'eau
le balai
élever un enfant
grandir
naître
se marier
divorcer
vieillir
hériter
adopter
aimer
protéger
respecter
obéir
désobéir
gronder
consoler
embrasser
garder les enfants
préparer le repas
faire le ménage
rendre visite
rester en famille
se disputer
se réconcilier
s'occuper de ses parents
""",
    "nombres_argent": """
zéro
onze
douze
treize
quatorze
quinze
seize
dix-sept
dix-huit
dix-neuf
trente
quarante
cinquante
soixante
soixante-dix
quatre-vingts
quatre-vingt-dix
deux cents
trois cents
quatre cents
cinq cents
six cents
sept cents
huit cents
neuf cents
deux mille
trois mille
cinq mille
dix mille
vingt mille
cent mille
un million
un milliard
premier
deuxième
troisième
dernier
la moitié
le tiers
le quart
le double
le triple
une dizaine
une douzaine
une vingtaine
une centaine
un millier
quelques-uns
plusieurs
beaucoup
peu
assez
trop
tout
rien
aucun
chaque
chacun
pair
impair
plus
moins
égal
le chiffre
le nombre
le numéro
le compte
le calcul
la somme
le total
la différence
le reste
le produit
le pourcentage
la fraction
la moyenne
l'addition
la soustraction
la multiplication
la division
compter
calculer
additionner
soustraire
multiplier
diviser
arrondir
la monnaie
la pièce
le billet
le billet de mille
la pièce de cent
le franc CFA
le franc
le centime
le porte-monnaie
le portefeuille
la bourse
la caisse
le coffre
la banque
le compte bancaire
le livret
l'épargne
la tontine
le crédit
la dette
le prêt
l'emprunt
l'intérêt
le remboursement
le versement
le retrait
le virement
le transfert
le mobile money
le portefeuille mobile
le code secret
le solde
le reçu
la facture
le devis
le prix
le prix de vente
le prix d'achat
le coût
la dépense
la recette
le revenu
le salaire
la paie
la prime
le bénéfice
la perte
le gain
le profit
le budget
l'économie
la richesse
la pauvreté
l'argent liquide
la caution
l'avance
l'acompte
la commission
les frais
les frais de transport
les frais d'école
le loyer
l'impôt
la taxe
l'amende
la réduction
le rabais
la gratuité
la gratuité des soins
gratuit
cher
bon marché
pas cher
trop cher
coûteux
riche
pauvre
payer
payer comptant
payer à crédit
payer en retard
acheter
vendre
dépenser
économiser
épargner
gagner
perdre
prêter
emprunter
rembourser
devoir de l'argent
changer la monnaie
rendre la monnaie
faire la monnaie
compter l'argent
garder l'argent
cacher l'argent
envoyer de l'argent
recevoir de l'argent
retirer de l'argent
déposer de l'argent
l'heure
la minute
la seconde
le quart d'heure
la demi-heure
midi
minuit
le jour
la semaine
le mois
l'année
le siècle
la date
le poids
le gramme
le kilogramme
la tonne
le litre
le mètre
le kilomètre
le centimètre
la mesure
la longueur
la largeur
la hauteur
la distance
la vitesse
""",
    "ceremonies_culture": """
la culture
la tradition
la coutume
la cérémonie
la fête
la fête nationale
la fête du village
la fête de fin d'année
la fête des récoltes
le festival
le carnaval
le défilé
la parade
la procession
le cortège
le spectacle
le concert
la soirée
la veillée
le bal
la danse traditionnelle
la danse
le danseur
la danseuse
le pas de danse
le rythme
la cadence
la mesure
le tambour
le tam-tam
le tambourin
le djembé
la sanza
le xylophone
la flûte
la trompette
la clochette
le sifflet
l'orchestre
le chanteur
la chanteuse
la chorale
le chant
la chanson
la mélodie
la voix
le refrain
le couplet
le griot
le conteur
le poète
le récit
l'épopée
la légende
le mythe
le proverbe
la devinette
le jeu
le jeu de société
le jeu de cartes
le jeu d'awalé
l'awalé
le pagne
le pagne de fête
le boubou
la tenue de cérémonie
le costume traditionnel
le chapeau
le foulard
le turban
la perle
le collier de perles
le bracelet
la boucle d'oreille
le tatouage
la scarification
la coiffure
la tresse
le masque
le costume de masque
la sculpture
la poterie
la vannerie
le tissage
la teinture
le batik
le bronze
l'art
l'artiste
l'œuvre
l'exposition
le musée
le patrimoine
l'histoire
la mémoire
l'ancêtre
le royaume
le roi
la reine
le prince
la princesse
le palais royal
la cour
le trône
le chef traditionnel
le notable
le sage
l'ancien
la notabilité
le mariage
le mariage coutumier
le mariage religieux
la dot
la demande en mariage
la fiancée
le fiancé
la mariée
le marié
les témoins
le cortège de mariage
le repas de mariage
la bénédiction des mariés
le baptême
le nom de l'enfant
la nomination
la naissance
la sortie du bébé
l'anniversaire
la fête d'anniversaire
la circoncision
l'initiation
le passage à l'âge adulte
la remise de diplôme
les funérailles
la veillée de deuil
l'enterrement
le deuil
la levée de deuil
l'hommage
le souvenir
l'invitation
le carton d'invitation
l'invité
l'hôte
l'assemblée
la foule
le public
l'ambiance
la joie
le rire
les applaudissements
le cadeau
l'offrande
le repas de fête
le plat traditionnel
le pilé d'igname
la pâte de maïs
la sauce
le poulet braisé
la boisson locale
le vin de palme
le sodabi
la bière locale
la calebasse
le gâteau
la bougie
le feu de camp
le feu d'artifice
la lanterne
la lumière
la couleur
le rouge
le jaune
le vert
le blanc
le noir
le bleu
organiser
inviter
célébrer
fêter
chanter
danser
jouer du tambour
jouer de la flûte
raconter
s'habiller
se parer
applaudir
offrir un cadeau
partager le repas
transmettre
préserver
honorer les ancêtres
bénir
féliciter
remercier les invités
""",
    "proverbes_contes": """
le conte
le conte populaire
le conte du soir
le conte de la tortue
le conte du lièvre
la fable
la légende
le mythe
l'histoire
l'histoire vraie
l'histoire inventée
le récit
l'épopée
la chanson de conte
le début du conte
la fin du conte
la morale
la leçon
le message
le sens
le sens caché
la sagesse
la sagesse des anciens
l'expérience
l'expression
la formule
la devise
la devinette
l'énigme
la comptine
la berceuse
le dicton
le proverbe
le conteur
la conteuse
le griot
l'ancien
le grand-père
la grand-mère
la veillée
le feu
la lune
la nuit
l'étoile
le ciel
le village
la case
la cour
l'arbre à palabres
le baobab
le karité
le palmier
la forêt
la brousse
la savane
la rivière
le marigot
le puits
la montagne
le chemin
le sentier
la route
le carrefour
le pont
le lièvre
la tortue
l'araignée
l'hyène
le chacal
le lion
l'éléphant
le léopard
le singe
le crocodile
le serpent
le python
le caméléon
le lézard
la grenouille
le crapaud
l'oiseau
le hibou
le coq
la poule
le pigeon
l'aigle
le vautour
le perroquet
le chien
le chat
le chevreau
la chèvre
le mouton
le bœuf
le cheval
l'âne
le buffle
la gazelle
l'antilope
l'hippopotame
le rhinocéros
la girafe
le zèbre
le poisson
la fourmi
l'abeille
le termite
le papillon
le roi
la reine
le prince
la princesse
le chasseur
le pêcheur
le paysan
le forgeron
le sorcier
le sage
le fou
le voleur
le menteur
le paresseux
le courageux
le malin
le rusé
le gourmand
le gentil
le méchant
l'orphelin
l'étranger
le voyageur
le mendiant
le riche
le pauvre
la ruse
le courage
la patience
la peur
la colère
la jalousie
l'orgueil
la modestie
la bonté
la générosité
l'amitié
l'entraide
la solidarité
la gratitude
la reconnaissance
la vérité
le mensonge
la promesse
le secret
la parole
le silence
l'écoute
la réflexion
la décision
le pardon
la justice
l'injustice
la chance
le destin
le travail
la paresse
la richesse
la pauvreté
la faim
le festin
la récompense
la punition
le piège
l'épreuve
le défi
le trésor
le chemin de la vie
la lumière
l'ombre
le commencement
la fin
il était une fois
dans un village lointain
il y a longtemps
un jour
une nuit
le lendemain
depuis ce jour
et c'est ainsi que
voilà l'histoire
l'histoire est finie
raconter
écouter
chanter
rire
pleurer
trembler
courir
se cacher
tromper
voler
partager
aider
pardonner
punir
récompenser
apprendre
comprendre
grandir
réfléchir
se souvenir
transmettre
""",
    "transport_ville": """
le transport
le déplacement
le voyage
le trajet
le parcours
l'itinéraire
la destination
le départ
l'arrivée
l'escale
le retard
l'horaire
le billet
le ticket
le tarif
le passager
le voyageur
le conducteur
le chauffeur
le taximan
le zémidjan
le moto-taxi
le motard
le receveur
le contrôleur
le piéton
le cycliste
la voiture
le taxi
le taxi-brousse
le minibus
le bus
le car
le camion
la camionnette
le tricycle
le tricycle motorisé
la moto
le scooter
le vélo
la charrette
la pirogue
le bateau
la barque
le bac
le port
le quai
la gare
la gare routière
la station
l'arrêt de bus
la station-service
l'essence
le gasoil
le carburant
le garage
le mécanicien
la panne
la crevaison
le pneu
la roue
le volant
le frein
le moteur
la batterie
le klaxon
les phares
le rétroviseur
la plaque
la carte grise
le permis
l'assurance
le casque
la ceinture
l'accident
le blessé
les secours
la circulation
l'embouteillage
la vitesse
le ralentisseur
le feu rouge
le feu vert
le panneau
le passage piéton
le trottoir
la chaussée
le bas-côté
la route
la route goudronnée
la piste
le chemin de terre
le sentier
l'autoroute
la voie
le pont
le tunnel
le carrefour
le rond-point
l'intersection
le virage
la montée
la descente
la ligne droite
la ville
le quartier
le centre-ville
la banlieue
le village
le marché central
la place
la rue
l'avenue
la ruelle
l'impasse
le boulevard
le numéro de rue
l'adresse
le plan
la carte
la direction
la droite
la gauche
tout droit
le nord
le sud
l'est
l'ouest
le haut
le bas
près
loin
devant
derrière
à côté
en face
au bout de la rue
le bâtiment
l'immeuble
la maison
l'école
l'hôpital
la mairie
la poste
la banque
le commissariat
la mosquée
l'église
le stade
le parc
le jardin public
le cinéma
l'hôtel
l'auberge
le restaurant
la pharmacie
la douane
la frontière
l'aéroport
l'avion
le vol
la piste d'atterrissage
la valise
le sac
le bagage
le colis
la marchandise
le chargement
le fret
le péage
l'amende
le contrôle
la police
la déviation
les travaux
le chantier
l'éclairage
le lampadaire
la poubelle
le caniveau
le marché de nuit
le bruit
la poussière
la pollution
la pluie
la boue
la sécurité
conduire
rouler
freiner
accélérer
ralentir
démarrer
s'arrêter
stationner
tourner
doubler
dépasser
traverser
marcher
courir
monter
descendre
attendre
voyager
partir
arriver
revenir
se perdre
demander son chemin
prendre le car
prendre un taxi
payer le trajet
attacher sa ceinture
mettre son casque
faire le plein
réparer la roue
changer de direction
""",
}


# Compléments pour atteindre 200 par domaine
_COMPLEMENTS = {
    "education": """
la craie blanche
le tableau noir
l'éponge
le taille-crayon
le compas
l'équerre
le rapporteur
la calculatrice
la feuille
la page
la couverture
le titre
le chapitre
la phrase du jour
le cours de français
le cours de calcul
la correction
le devoir à la maison
la copie
le brouillon
la classe de CP
la classe de CM2
le conseil de classe
la réunion des parents
le délégué de classe
le chef de classe
le tableau d'honneur
la fête de l'école
le concours de lecture
la leçon de morale
""",
    "religion_traditions": """
le prêtre du temple
la prêtresse
la grande prêtresse
la cérémonie de purification
""",
    "agriculture": """
la saison de plantation
le calendrier agricole
la jachère
le défrichement par le feu
le compost
le paillage
la rotation des cultures
la culture vivrière
la culture de rente
le rendement
la variété de maïs
le champ de coton
le champ de manioc
le sac de maïs
la botte
le fagot
le séchoir
le moulin
le pilon
le mortier
la meule
le tamis
""",
    "commerce_marche": """
le prix du jour
le jour du grand marché
la place du marché
la balance du marché
la tente
le parasol
la bâche
la natte de vente
le sac de riz
le bidon d'huile
la boîte de tomates
le pot de miel
le tas de piments
la botte d'oignons
la corbeille
la fripe
le vendeur de fripes
le réparateur de téléphones
""",
    "administration": """
la déclaration de naissance
le registre
l'état civil
l'officier d'état civil
la carte de vote
le bureau de vote
l'agent recenseur
la déclaration d'impôts
la quittance
le justificatif de domicile
le dossier complet
la pièce manquante
le service des impôts
la direction
le ministère
l'ambassade
le consulat
""",
}
for _domain, _block in _COMPLEMENTS.items():
    EXTRA_WORDS[_domain] += _block
