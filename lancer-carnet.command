#!/bin/sh
# Carnet : double-cliquez sur ce fichier dans le Finder (macOS) pour lancer le
# serveur local, puis laissez la fenêtre du Terminal ouverte (Ctrl+C pour arrêter).
cd "$(dirname "$0")" || exit 1
exec python3 serveur.py "$@"
