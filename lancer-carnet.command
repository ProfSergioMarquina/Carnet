#!/bin/sh
# Carnet : double-cliquez sur ce fichier dans le Finder (macOS) pour lancer le
# serveur local, puis laissez la fenêtre du Terminal ouverte (Ctrl+C pour arrêter).
exec python3 "$(dirname "$0")/serveur.py" "$@"
