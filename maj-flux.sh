#!/bin/bash
# Met à jour le flux « Sélection automatique » puis le publie (commit + push sur main).
# Prévu pour un cron quotidien, par exemple :
#   30 6 * * * $HOME/www/c/flux-podcasts/maj-flux.sh >> $HOME/www/c/flux-podcasts/maj-flux.log 2>&1
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export PATH="$HOME/.local/bin:$PATH"   # claude
exec 9>/tmp/flux-podcasts-maj.lock
flock -n 9 || { echo "$(date -Is) déjà en cours"; exit 0; }

echo "=== $(date -Is) ==="
git pull -q
python3 curer.py
git add selection-auto.xml etat.json
if git diff --cached --quiet; then
    echo "rien de nouveau"
else
    git commit -q -m "Sélection automatique — mise à jour du $(date +%F)"
    git push -q
    echo "publié"
fi
