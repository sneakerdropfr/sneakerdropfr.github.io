#!/usr/bin/env bash
# enrich_cron.sh — Pipeline complet d'enrichissement automatique
# =================================================================
# Pipeline :
#   1. git pull --ff-only  (pour sitemap.xml, sorties/, fichiers locaux UNIQUEMENT)
#      ⚠️  releases.json N'EST PAS géré par git ici — il est lu/écrit via API GitHub
#   2. enrich_new_releases.py --apply  (lit releases.json via API GitHub, push via gh_put)
#   2.5. Récupération de la dernière version de main (l'étape 2 vient d'y écrire via l'API)
#   3. Régénération des pages HTML si enrichissement
#   4. git add + commit + push pour les fichiers locaux uniquement (sorties/, sitemap.xml)
#      ⚠️  releases.json EXCLU du git add/commit — géré exclusivement via API GitHub
#
# Cron recommandé (toutes les 6h) :
#   0 */6 * * * /bin/bash /var/www/sneakerdropfr/enrich_cron.sh >> /var/log/enrich_cron.log 2>&1

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_PREFIX="[enrich_cron]"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
CHANGED=0

log() {
    echo "${LOG_PREFIX} ${TIMESTAMP} $*"
}

# Échec d'envoi : journal + alerte Telegram, puis arrêt. Rien n'est forcé : le passage suivant refait le travail.
alerte() {
    if [ -n "${ENRICH_ALERTE:-}" ]; then "$ENRICH_ALERTE" "$1"; return; fi   # essais uniquement
    python3 -c 'import sys; sys.path.insert(0, "/root"); import controle_envois as c; sys.exit(0 if c.telegram(sys.argv[1]) else 1)' "$1" >/dev/null 2>&1
}
echec() {
    log "❌ ÉCHEC : $1"
    if [ -n "${BASE:-}" ]; then git reset -q --hard "$BASE" || log "  ⚠ copie locale non remise en état"; fi
    alerte "🔴 enrich_cron.sh : envoi non effectué

$1

Rien n'a été forcé. Le prochain passage refera le travail." || log "  ⚠ alerte Telegram non envoyée"
    log "=== Pipeline arrêté ==="
    exit 1
}

cd "$REPO_DIR"
log "=== Démarrage pipeline enrichissement ==="

# ── 1. git pull (fichiers locaux uniquement — releases.json géré via API GitHub) ──
log "git pull (fichiers locaux)..."
# On fait un git checkout pour s'assurer que releases.json local ne crée pas de conflit
# releases.json est géré exclusivement via API GitHub — on ignore les conflits locaux
git fetch origin 2>&1 | while IFS= read -r line; do log "  git: $line"; done
git checkout origin/main -- sitemap.xml sorties/ 2>/dev/null || true
# git pull uniquement pour les autres fichiers (pas releases.json)
# releases.json local n'est jamais une source de vérité : on jette toute modif locale (pas de stash)
git checkout -- releases.json 2>/dev/null || true
git pull --ff-only 2>&1 | while IFS= read -r line; do log "  git: $line"; done || {
    log "  ⚠ ff-only impossible, reset hard sur origin/main (hors releases.json)"
    git fetch origin
    git reset --hard origin/main
}
# Aligner releases.json local sur GitHub (jamais de stash pop : il réinjectait une copie obsolète)
git checkout origin/main -- releases.json 2>/dev/null || true

# ── 2. Enrichissement automatique via API GitHub ─────────────────────────────
log "Enrichissement releases.json via API GitHub..."
ENRICH_OUTPUT=$(python3 "${REPO_DIR}/enrich_new_releases.py" --apply 2>&1)
echo "$ENRICH_OUTPUT" | while IFS= read -r line; do log "  $line"; done

# Vérifie si des champs ont été remplis
if echo "$ENRICH_OUTPUT" | grep -q "champs remplis au total\." && \
   ! echo "$ENRICH_OUTPUT" | grep -q "0 champs remplis"; then
    CHANGED=1
    log "→ Des champs ont été enrichis"
fi

# ── 2.5. Dernière version de main, avant la régénération et le nettoyage ──────
# Avance rapide uniquement : ne perd aucun commit local et n'écrase aucun fichier modifié (sinon, arrêt).
log "Récupération de la dernière version de main..."
SORTIE=$(git fetch origin main 2>&1) || echec "GitHub injoignable après l'enrichissement : $(echo "$SORTIE" | tail -1)"
git checkout HEAD -- releases.json
SORTIE=$(git merge --ff-only origin/main 2>&1) || echec "Copie locale impossible à aligner sur main : $(echo "$SORTIE" | tail -1)"
BASE=$(git rev-parse HEAD)
log "  copie locale alignée sur main ($(git rev-parse --short HEAD))"

# ── 3. Régénération des pages HTML si enrichissement ────────────────────────
# releases.json est relu depuis le fichier local, aligné sur main à l'étape 2.5
if [ "$CHANGED" -eq 1 ]; then
    log "Régénération des pages HTML..."
    python3 -c "
import json, sys, os
sys.path.insert(0, '${REPO_DIR}')
os.chdir('${REPO_DIR}')

from generate_release_pages import render_page, _load_manual_retailers

with open('releases.json') as f:
    releases = json.load(f)
with open('releases_past.json') as f:
    past = json.load(f)

manual = _load_manual_retailers()
count = 0
for r in releases + past:
    try:
        render_page(r, releases + past)
        count += 1
    except Exception as e:
        print(f'  ERR {r.get(\"id\")}: {e}')

print(f'  {count} pages régénérées')
" 2>&1 | while IFS= read -r line; do log "  $line"; done
fi

# ── 3.5. Nettoyage des pages orphelines ──────────────────────────────────────
log "Nettoyage des pages orphelines..."
ORPHAN_OUTPUT=$(python3 -c "
import json, os, glob, re

repo = '${REPO_DIR}'
releases = json.load(open(f'{repo}/releases.json'))
try:
    past = json.load(open(f'{repo}/releases_past.json'))
except FileNotFoundError:
    past = []

valid_ids = {r['id'] for r in releases} | {r['id'] for r in past}

html_files = glob.glob(f'{repo}/sorties/*.html')
orphans = []
for f in html_files:
    file_id = os.path.basename(f).replace('.html', '')
    if file_id not in valid_ids:
        if 'http-equiv=\"refresh\"' in open(f, encoding='utf-8').read(2000):
            continue  # page de redirection : a conserver
        orphans.append(f)

if orphans:
    sitemap_path = f'{repo}/sitemap.xml'
    sitemap = open(sitemap_path, encoding='utf-8').read()
    for f in orphans:
        os.remove(f)
        file_id = os.path.basename(f).replace('.html', '')
        pattern = rf'<url>\s*<loc>https://sneakerdropfr\.fr/sorties/{re.escape(file_id)}\.html</loc>.*?</url>\s*'
        sitemap = re.sub(pattern, '', sitemap, flags=re.DOTALL)
    open(sitemap_path, 'w', encoding='utf-8').write(sitemap)
    print(f'{len(orphans)} pages orphelines supprimées + sitemap nettoyé')
    CHANGED_MARKER = 1
else:
    print('Aucune page orpheline')
    CHANGED_MARKER = 0
print(f'__CHANGED__{CHANGED_MARKER}')
" 2>&1)
echo "$ORPHAN_OUTPUT" | grep -v "__CHANGED__" | while IFS= read -r line; do log "  $line"; done
if echo "$ORPHAN_OUTPUT" | grep -q "__CHANGED__1"; then
    CHANGED=1
fi

# ── 4. git add + commit + push (SANS releases.json) ──────────────────────────
# releases.json est géré exclusivement via API GitHub — ne jamais le commiter ici
log "Vérification des changements locaux (sorties/, sitemap.xml, releases_past.json)..."

# S'assurer que releases.json n'est pas dans le staging
git reset HEAD releases.json 2>/dev/null || true
git checkout -- releases.json 2>/dev/null || true

if git diff --quiet sorties/ sitemap.xml releases_past.json 2>/dev/null && \
   git diff --cached --quiet sorties/ sitemap.xml releases_past.json 2>/dev/null; then
    log "✓ Aucun changement local à commiter"
else
    log "Commit + push (sorties/, sitemap.xml, releases_past.json uniquement)..."
    git add sorties/ sitemap.xml releases_past.json 2>/dev/null || true
    git reset HEAD releases.json 2>/dev/null || true  # sécurité supplémentaire
    # [skip ci] sauf si des pages statiques (sorties/) ont été régénérées → ce commit doit déclencher le déploiement
    if git diff --cached --quiet -- sorties/; then
        COMMIT_MSG="[skip ci] enrich: colorway/silhouette/year — $(date '+%Y-%m-%d %H:%M')"
    else
        COMMIT_MSG="pages: régénération pages statiques — $(date '+%Y-%m-%d %H:%M')"
    fi
    # Si GitHub a changé depuis l'étape 2.5, le contrôle avant commit ou l'envoi refuse : on s'arrête là.
    if SORTIE=$(git commit -m "$COMMIT_MSG" 2>&1); then CODE=0; else CODE=$?; fi
    echo "$SORTIE" | tail -20 | while IFS= read -r line; do log "  git: $line"; done
    [ "$CODE" -eq 0 ] || echec "Commit refusé : $(echo "$SORTIE" | tail -1)"
    if SORTIE=$(git push origin HEAD:main 2>&1); then CODE=0; else CODE=$?; fi
    echo "$SORTIE" | sed -E 's#://[^@/ ]+@#://***@#g' | while IFS= read -r line; do log "  git: $line"; done
    [ "$CODE" -eq 0 ] || echec "Envoi refusé par GitHub (main a peut-être changé entre-temps)"
    log "✅ Push effectué (releases.json exclu)"
fi

log "=== Pipeline terminé ==="
