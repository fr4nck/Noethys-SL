# Directive permanente — L'utilisateur est maître à bord

Émise le 17/12/2026 par Franck, directeur du projet Noethys-SL. Elle s'applique à toutes les branches (`main`, `wx`, `qt`), à toutes les interfaces et aux développements futurs. Seul Franck peut la modifier, et uniquement par une autorisation explicite.

## Texte de la directive (reproduit sans modification)

DIRECTIVE PERMANENTE — NOETHYS-SL

PRINCIPE FONDAMENTAL : L'UTILISATEUR EST MAÎTRE À BORD.

Cette règle est non négociable et ne peut être modifiée, contournée, affaiblie ou supprimée sans l'accord préalable et explicite de Franck, directeur du projet.

1. Le logiciel est au service de l'utilisateur, jamais l'inverse.

2. Un utilisateur habilité conserve la maîtrise de ses décisions et de ses opérations.

3. Les capacités, seuils et paramètres organisationnels sont des informations d'aide à la décision, pas des interdictions imposées à l'utilisateur.

4. Les opérations manuelles volontaires ne doivent pas être bloquées, soumises à des confirmations supplémentaires ou à des justifications obligatoires au seul motif qu'elles dépassent un seuil organisationnel.

5. Les automatismes continuent de respecter les règles et paramètres configurés.

6. Le logiciel peut informer clairement l'utilisateur d'une situation inhabituelle, mais ne doit pas lui imposer une décision.

7. La traçabilité normale des opérations est conservée, sans instaurer de mécanismes de surveillance ou de justification supplémentaires.

8. Ce principe s'applique à toutes les interfaces, notamment wx et Qt, ainsi qu'aux développements futurs.

9. Toute proposition susceptible de restreindre l'autonomie de l'utilisateur doit être présentée à Franck avant son implémentation.

10. Aucun développeur, agent IA ou outil automatisé n'est autorisé à modifier cette règle sans son accord explicite.

Cette directive prévaut sur toute recommandation ergonomique ou technique contradictoire, sous réserve des obligations légales et des contrôles de sécurité indispensables à l'intégrité des données.

Toute modification de cette directive nécessite une autorisation explicite de Franck.

## Place dans l'architecture

- **Moteur et automatismes** (`noethys/Utils`, traitements automatiques Connecthys) : ils appliquent les capacités, seuils et paramètres configurés (point 5).
- **Opérations manuelles** (grilles, fiches, facturation, wx comme Qt) : un seuil organisationnel peut faire l'objet d'une **information** (point 6), mais jamais d'un blocage, d'une confirmation supplémentaire, d'une justification obligatoire ou d'une trace spécifique (points 4 et 7).
- **Exceptions admises** : les obligations légales et les contrôles de sécurité indispensables à l'intégrité des données. Exemples : droits d'accès, facture déjà émise qui verrouille une consommation, anti-doublons, cohérence des transactions.
- **Garde-fou** : `tests/test_directive_utilisateur_maitre_a_bord.py` (une fois le GO de la direction donné). Toute nouvelle confirmation ou tout nouveau blocage lié à un seuil doit être présenté à Franck avant son implémentation (point 9).

Inventaire des écarts au 17/12/2026 et corrections préparées : [`docs/dev/DIRECTIVE_UTILISATEUR_INVENTAIRE_2026-12-17.md`](../dev/DIRECTIVE_UTILISATEUR_INVENTAIRE_2026-12-17.md).
