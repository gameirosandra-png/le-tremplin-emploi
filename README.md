# Le Tremplin

Veille emploi : Product, Ops, IA et No-Code, remote depuis la France et français accepté.

## Fonctionnement (depuis le 17/11/2026)

La veille est centralisée dans une tâche planifiée Claude (« Le Tremplin — veille emploi centralisée », jours ouvrés à 8 h 07) :

- sources : alertes e-mail (Indeed, Glassdoor, LinkedIn, Welcome to the Jungle, GetYourJob…), ATS et sites carrières (recherche web), entreprises cibles de la table Airtable Entreprises ;
- référentiel unique : base Airtable « Veille emploi » (tables Annonces et Historique de veille), anti-doublons ;
- chaque lundi : publication de l'édition hebdomadaire sur ce site (`editions/`, `data/annonces.json`) ;
- le scénario Make « Trajectoire — Veille Airtable → app » importe ensuite les offres A/B dans Trajectoire.

Le workflow GitHub Actions ci-dessous n'est plus planifié ; il reste lançable à la main.

## Publication (ancien workflow, manuel)

Vercel publie la branche main. Le workflow `.github/workflows/publier.yml` est prévu le lundi à 9 h Europe/Paris et peut être lancé manuellement, avec test_mode activé par défaut.

Ajouter le secret GitHub Actions `OPENAI_API_KEY` avant tout test. La clé du Signal ne se transmet pas automatiquement à ce dépôt. L’API est facturée séparément de ChatGPT.

Le générateur recherche sur le web, exclut les URL et titres du registre `data/annonces.json`, produit une édition datée et conserve les archives. Les résultats automatiques restent à confirmer sur les annonces. Aucune candidature ou prise de contact automatique. Ce workflow ne met pas à jour Airtable et n’envoie pas d’e-mail.

Lancer d’abord un test manuel puis contrôler l’artifact HTML. Le secret et un test réussi sont nécessaires avant de considérer l’automatisation opérationnelle.
