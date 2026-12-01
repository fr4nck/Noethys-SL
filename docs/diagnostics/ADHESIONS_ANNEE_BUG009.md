# BUG-009 — borne annuelle des cotisations à la facturation

Décision métier validée le 01/12/2026 : au plus l'année civile de la dernière date effectivement facturable (minimum de la fin de période et du jour de référence). Une facture de décembre préparée en janvier conserve l'année de décembre. Si des prestations antérieures sont incluses ou si la période couvre plusieurs années, le contrôle de création et la sélection des cotisations non facturées sont limités à la dernière année facturable. Les cotisations non facturées des autres années sont également écartées des reports d'impayés (y compris les reports dynamiques à la réédition), mais ni supprimées ni soldées. Les dettes déjà facturées, les autres catégories de prestations, les lignes des factures existantes et le solde comptable global restent inchangés. La facturation ancienne explicite se fait sur sa période, distinctement.

- Sélection des individus : intersection de la période demandée et de l'année retenue.
- Recherche des participations : du 1er janvier à la dernière date facturable, en SQL.
- Adhésions existantes : lire celles dont la validité intersecte cette fenêtre étendue à la fin maximale d'une nouvelle adhésion ; tenir compte des adhésions commencées avant le 1er janvier et toujours valides, ainsi que des chevauchements futurs. Durées et bornes inclusives inchangées.
- Un premier passage non couvert antérieur au mois choisi, mais dans la même année, reste signalé manuellement comme auparavant. Les passages plus anciens ne bloquent plus la préparation courante.
- Confirmation opérateur, sélection individuelle, cache de lecture par tentative, revalidation du cliché, contrôle transactionnel des doublons et verrouillages inchangés. Pas d'écriture sur la production ni migration. Recherche historique générale sans bornes inchangée.

Recettes ajoutées : facturation rétroactive en janvier, ancienne prestation sélectionnée, ancien participant seul, adhésion antérieure encore valable, dernier jour inclus, chevauchement futur, charge historique et connexion MySQL unique. La recette BUG-007 conserve 156 participations dans l'année pour la comparaison de connexions et ajoute 156 participations anciennes exclues. Les tests de création, erreurs SQL et transactions existants restent en place.

Statut : modifications à qualifier ; aucune nouvelle RC ni publication, aucun déploiement. La RC11.2 déjà construite conserve sa règle précédente.

## Extension validée : cotisations déjà enregistrées (01/12/2026)

Filtre appliqué par date de la prestation et catégorie cotisation, non par année de saisie de l'adhésion. La sélection des lignes nouvelles, leurs ventilations et les reports excluent les anciennes cotisations jamais facturées. Pour les reports dynamiques à la réédition, l'année est déterminée par les dates de fin et d'édition enregistrées ; aucune ligne déjà rattachée à une facture n'est écartée. Le solde global du compte conserve l'intégralité des écritures. Les périodes historiques explicites restent sélectionnables. Les tests utilisent une vraie base SQLite fictive, avec et sans prestations antérieures, puis réédition d'une facture existante. Aucune migration, aucune modification du moteur d'émission transactionnel. À qualifier sur les trois branches avant publication.
