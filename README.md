# DealPulse

Site de bons plans et réductions mis à jour automatiquement avec l'API Gemini et GitHub Actions.

## Catégories
- High-Tech & Gaming
- Électroménager
- Maison & Bricolage
- Mode & Vêtements

## Fonctionnement
- `index.html` : affichage du site et filtrage par catégorie.
- `deals.json` : liste des deals en ligne.
- `update_deals.py` : script qui récupère des offres, demande à Gemini de les trier/formater et met à jour `deals.json`.
- `.github/workflows/auto.yml` : exécution automatique planifiée sur GitHub.
