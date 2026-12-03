# flux-podcasts

Flux RSS curés pour Podcast Addict — épisodes sélectionnés depuis des podcasts existants.

## Flux disponibles

| Flux | Sélection | URL à ajouter dans Podcast Addict |
|---|---|---|
| Sélection IA (français) | manuelle | `https://raw.githubusercontent.com/senseicoder/flux-podcasts/main/podcast-ia-cedric.xml` |
| Sélection automatique | triée par l'IA selon `interets.md` | `https://raw.githubusercontent.com/senseicoder/flux-podcasts/main/selection-auto.xml` |

## Principe

Chaque `<item>` pointe vers le MP3 hébergé par l'éditeur d'origine (enclosure d'origine, pas de rehébergement). La curation ne fait que sélectionner et contextualiser.

Flux manuel : éditer le XML, committer, pousser — Podcast Addict voit les nouveaux épisodes au rafraîchissement du flux.

## Sélection automatique

`curer.py` (Python 3.6+, bibliothèque standard seulement) :

1. lit les podcasts de `sources.txt` (une ligne `nom | url du flux RSS`) ;
2. garde les épisodes des 30 derniers jours (`--jours`) ;
3. fait noter les épisodes jamais vus de 0 à 10 par un LLM au regard de `interets.md`
   (par défaut `claude -p --model haiku`, par lots de 15 ; autre commande : `--llm-cmd` ou `FLUX_LLM_CMD`,
   elle lit le prompt sur stdin et répond sur stdout) ;
4. retient les épisodes notés au moins 7 (`--seuil`), 12 au plus (`--max`), et écrit `selection-auto.xml`
   avec la note et la raison dans la description.

Les notes sont gardées dans `etat.json` : un épisode n'est noté qu'une fois (pas de nouvel appel au LLM pour lui).
Après une modification de `interets.md`, supprimer `etat.json` pour tout renoter.

```bash
python3 curer.py --a-blanc            # affiche les notes, n'écrit rien
python3 curer.py                      # écrit etat.json et selection-auto.xml
python3 curer.py --scoreur motscles   # secours sans IA : section « Mots-clés » d'interets.md
./maj-flux.sh                         # met à jour puis publie (commit + push) — prévu pour un cron
```

Une source en panne n'empêche pas les autres (code de sortie 2 seulement si toutes échouent).

Tests : `python3 -m unittest discover -s tests -v`
