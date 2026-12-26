#!/usr/bin/env bash
# exit on error
set -o errexit

echo "=== 1. Mise à jour de pip ==="
pip install --upgrade pip

echo "=== 2. Installation des dépendances ==="
pip install -r requirements.txt

echo "=== 3. Installation de face-recognition (sans deps) ==="
# dlib-bin fournit déjà le module 'dlib' (wheels pré-compilés).
# On installe face-recognition sans ses deps pour éviter
# que pip ne recompile dlib (~10 min sur Render).
pip install --no-deps face-recognition==1.3.0

echo "=== 4. Collecte des fichiers statiques ==="
python manage.py collectstatic --no-input

echo "=== 5. Application des migrations ==="
python manage.py migrate --no-input

echo "=== Build terminé ✓ ==="