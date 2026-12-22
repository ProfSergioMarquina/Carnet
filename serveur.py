#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serveur local de Carnet.

Sert l'application (index.html et ses fichiers) et enregistre la base de notes
dans un vrai fichier SQLite sur le disque, avec des copies de sécurité. Il
fonctionne avec tous les navigateurs et n'utilise que la bibliothèque standard
de Python 3.7 ou plus récent.

    python3 serveur.py                                   # Documents/Carnet/carnet.sqlite
    python3 serveur.py --fichier ~/Nextcloud/carnet.sqlite
    python3 serveur.py --port 8800 --sans-navigateur

Par défaut, seul cet ordinateur peut s'y connecter (adresse 127.0.0.1).

API utilisée par index.html (même origine) :
    GET  /api/info   description du serveur et emplacement du fichier
    GET  /api/base   contenu de la base (ETag = SHA-256 du contenu ; 404 s'il n'y en a pas)
    HEAD /api/base   ETag seul, pour savoir si le fichier a changé
    PUT  /api/base   nouvelle version ; If-Match / If-None-Match obligatoires
                     pour un client : 412 si le fichier a changé entre-temps
"""

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import socket
import stat
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

VERSION = '1.0'
API = 1
DOSSIER_APP = Path(__file__).resolve().parent
# Seuls les fichiers de l'application sont servis (jamais le reste du dossier).
FICHIERS_RACINE = {'index.html', 'manifest.webmanifest', 'sw.js'}
DOSSIERS_APP = {'vendor', 'icons'}
TAILLE_MAX = 1024 * 1024 * 1024  # 1 Gio
ENTETE_SQLITE = b'SQLite format 3\x00'
TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json',
    '.webmanifest': 'application/manifest+json',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
    '.ico': 'image/x-icon',
    '.woff2': 'font/woff2',
    '.woff': 'font/woff',
    '.wasm': 'application/wasm',
    '.txt': 'text/plain; charset=utf-8',
}


def journal(message):
    print('[{}] {}'.format(datetime.now().strftime('%H:%M:%S'), message), flush=True)


def chemin_par_defaut():
    maison = Path.home()
    documents = maison / 'Documents'
    return (documents if documents.is_dir() else maison) / 'Carnet' / 'carnet.sqlite'


def empreinte(donnees):
    return '"' + hashlib.sha256(donnees).hexdigest() + '"'


def empreinte_fichier(chemin):
    h = hashlib.sha256()
    with open(str(chemin), 'rb') as f:
        for bloc in iter(lambda: f.read(1 << 20), b''):
            h.update(bloc)
    return '"' + h.hexdigest() + '"'


def probleme_sqlite(entete, taille):
    """Décrit pourquoi ces octets ne sont pas une base SQLite complète (None si tout va bien)."""
    if taille < 512 or len(entete) < 100 or not entete.startswith(ENTETE_SQLITE):
        return "ce n'est pas une base SQLite 3"
    taille_page = int.from_bytes(entete[16:18], 'big')
    if taille_page == 1:
        taille_page = 65536
    if taille_page < 512 or taille_page > 65536 or taille_page & (taille_page - 1):
        return 'taille de page SQLite invalide'
    if taille % taille_page:
        return 'base SQLite tronquée'
    pages = int.from_bytes(entete[28:32], 'big')
    # Taille indiquée dans l'en-tête, valable si « version-valid-for » = compteur de modifications.
    if pages and entete[92:96] == entete[24:28] and pages * taille_page > taille:
        return 'base SQLite tronquée'
    return None


def liste_etags(valeur):
    """En-tête If-Match / If-None-Match -> ensemble d'ETags (sans préfixe W/)."""
    if valeur is None:
        return set()
    etags = set()
    for morceau in valeur.split(','):
        morceau = morceau.strip()
        if morceau.startswith('W/'):
            morceau = morceau[2:]
        if morceau:
            etags.add(morceau)
    return etags


def remplacer(source, cible):
    """os.replace, réessayé : sous Windows, un antivirus ou un outil de
    synchronisation peut tenir le fichier ouvert un court instant."""
    for essai in range(6):
        try:
            os.replace(source, str(cible))
            return
        except PermissionError:
            if essai == 5:
                raise
            time.sleep(0.05 * (2 ** essai))


def synchroniser_dossier(dossier):
    """Rend le renommage durable (POSIX) : sans cela, une coupure de courant
    juste après pouvait laisser l'ancienne version."""
    if os.name != 'posix':
        return
    try:
        fd = os.open(str(dossier), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class Coffre:
    """Fichier de la base : lecture, écriture atomique, ETag, copies de sécurité."""

    def __init__(self, chemin, dossier_sauvegardes, garder, intervalle_min):
        self.chemin = chemin
        self.sauvegardes = dossier_sauvegardes if garder > 0 else None
        self.garder = garder
        self.intervalle_min = intervalle_min
        self.verrou = threading.Lock()
        self.derniere_copie = 0.0
        self._cle = None
        self._etag = None
        # Identifiant stable du fichier : la page détecte ainsi un redémarrage
        # du serveur sur un autre fichier (et n'y mélange pas ses notes).
        self.ident = hashlib.sha256(str(chemin).encode('utf-8')).hexdigest()[:16]
        self.motif_copie = re.compile(re.escape(chemin.stem) + r'-(\d{8}-\d{6})(?:-(\d+))?\.sqlite$')

    def _stat(self):
        try:
            st = os.stat(str(self.chemin))
        except FileNotFoundError:
            return None
        return st if st.st_size > 0 else None

    def etat(self, recalculer=False):
        """(etag, taille) du contenu actuel, ou (None, 0) si le fichier est absent ou vide.
        À appeler sous verrou."""
        st = self._stat()
        if st is None:
            return None, 0
        cle = (st.st_mtime_ns, st.st_size, st.st_ino, st.st_ctime_ns)
        if recalculer or cle != self._cle:
            self._etag = empreinte_fichier(self.chemin)
            self._cle = cle
        return self._etag, st.st_size

    def lire(self):
        """(octets, etag), ou (None, None) si le fichier est absent ou vide. À appeler sous verrou."""
        try:
            with open(str(self.chemin), 'rb') as f:
                donnees = f.read()
        except FileNotFoundError:
            return None, None
        if not donnees:
            return None, None
        return donnees, empreinte(donnees)

    def ecrire(self, donnees):
        """Remplace le fichier de façon atomique (fichier temporaire puis renommage).
        À appeler sous verrou."""
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        existant = self._stat()
        if existant is not None:
            self.copier_si_besoin()
        fd, temporaire = tempfile.mkstemp(prefix='.' + self.chemin.name + '.', suffix='.tmp', dir=str(self.chemin.parent))
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(donnees)
                f.flush()
                os.fsync(f.fileno())
            if existant is not None:
                try:
                    os.chmod(temporaire, stat.S_IMODE(existant.st_mode))
                except OSError:
                    pass
            remplacer(temporaire, self.chemin)
        except BaseException:
            try:
                os.unlink(temporaire)
            except OSError:
                pass
            raise
        synchroniser_dossier(self.chemin.parent)
        etag = empreinte(donnees)
        st = self._stat()
        if st is not None:
            self._cle = (st.st_mtime_ns, st.st_size, st.st_ino, st.st_ctime_ns)
            self._etag = etag
        return etag

    def copier_si_besoin(self):
        """Copie de la version actuelle avant de la remplacer : à la première
        écriture de chaque session, puis au plus une fois par intervalle."""
        if self.sauvegardes is None:
            return
        maintenant = time.time()
        # Horloge reculée entre-temps : plus aucune copie n'était faite avant que
        # l'heure de la précédente soit de nouveau atteinte.
        if self.derniere_copie and 0 <= maintenant - self.derniere_copie < self.intervalle_min * 60:
            return
        temporaire = None
        try:
            self.sauvegardes.mkdir(parents=True, exist_ok=True)
            horodatage = datetime.now().strftime('%Y%m%d-%H%M%S')
            cible = self.sauvegardes / '{}-{}.sqlite'.format(self.chemin.stem, horodatage)
            numero = 1
            while cible.exists():
                numero += 1
                cible = self.sauvegardes / '{}-{}-{}.sqlite'.format(self.chemin.stem, horodatage, numero)
            # Nom provisoire jusqu'à la fin : interrompue ou faite sur un disque plein,
            # une copie tronquée comptait parmi celles à garder et chassait les bonnes.
            temporaire = cible.with_name(cible.name + '.tmp')
            shutil.copy2(str(self.chemin), str(temporaire))
            remplacer(str(temporaire), cible)
            self.derniere_copie = maintenant
            self.elaguer()
            journal('Copie de sécurité : {}'.format(cible.name))
        except OSError as err:
            journal('Copie de sécurité impossible : {}'.format(err))
            if temporaire is not None:
                try:
                    temporaire.unlink()
                except OSError:
                    pass

    def elaguer(self):
        # Ordre chronologique : horodatage, puis numéro. Le tri des noms plaçait
        # « carnet-…-2.sqlite » avant la copie sans numéro de la même seconde,
        # dont elle est pourtant la suivante : la plus récente partait la première.
        copies = []
        for p in self.sauvegardes.glob(glob.escape(self.chemin.stem) + '-*.sqlite'):
            m = self.motif_copie.match(p.name)
            if m and p.is_file():
                copies.append(((m.group(1), int(m.group(2) or 1)), p))
        copies.sort()
        for _, ancienne in copies[:-self.garder]:
            try:
                ancienne.unlink()
            except OSError:
                pass


def fichier_statique(chemin_url):
    """Fichier de l'application correspondant à l'URL, ou None."""
    if chemin_url in ('', '/'):
        chemin_url = '/index.html'
    parties = chemin_url.split('/')[1:]
    if not parties or any(p in ('', '.', '..') or p.startswith('.') or '\\' in p or ':' in p or '\x00' in p
                          for p in parties):
        return None
    if len(parties) == 1:
        if parties[0] not in FICHIERS_RACINE:
            return None
    elif parties[0] not in DOSSIERS_APP:
        return None
    try:
        cible = DOSSIER_APP.joinpath(*parties).resolve()
    except (OSError, RuntimeError):
        return None
    if DOSSIER_APP not in cible.parents or not cible.is_file():
        return None
    return cible


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = 'Carnet/' + VERSION
    sys_version = ''
    timeout = 120

    @property
    def coffre(self):
        return self.server.coffre

    # ---- Réponses ----

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('X-Frame-Options', 'DENY')
        super().end_headers()

    def repondre_json(self, code, objet, entetes=None):
        corps = json.dumps(objet, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(corps)))
        self.send_header('Cache-Control', 'no-store')
        for nom, valeur in (entetes or {}).items():
            self.send_header(nom, valeur)
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(corps)

    def erreur(self, code, message, entetes=None):
        self.repondre_json(code, {'erreur': message}, entetes)

    def panne_disque(self, action, err, entetes):
        """Fichier verrouillé par un autre programme, disque débranché ou plein…"""
        journal('{} de {} impossible : {}'.format(action, self.coffre.chemin, err))
        self.erreur(503, '{} du fichier impossible : {}'.format(action, err.strerror or err), entetes)

    def log_message(self, format, *args):
        pass  # journal discret : seules les erreurs utiles sont affichées (log_request)

    def log_request(self, code='-', size='-'):
        try:
            code = int(code)
        except (TypeError, ValueError):
            return
        if code >= 500 or code in (400, 403, 409, 411, 413):
            journal('{} {} : erreur {}'.format(self.command, urlsplit(self.path).path, code))

    # ---- Aiguillage ----

    def do_GET(self):
        self.traiter()

    def do_HEAD(self):
        self.traiter()

    def do_PUT(self):
        self.traiter()

    def do_POST(self):
        self.traiter()

    def do_DELETE(self):
        self.traiter()

    def do_PATCH(self):
        self.traiter()

    def hote_valide(self):
        autorises = self.server.hotes_autorises
        if autorises is None:
            return True
        return (self.headers.get('Host') or '').strip().lower() in autorises

    def traiter(self):
        try:
            self.corps_a_lire = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            self.corps_a_lire = 0
        self.aiguiller()
        if self.corps_a_lire > 0:
            self.ignorer_corps()

    def ignorer_corps(self):
        """Reçoit, sans le garder, le contenu d'une requête refusée avant sa lecture.

        Fermer la connexion pendant l'envoi le coupe brutalement : un client qui
        s'arrête à cette erreur ne lit pas la réponse, et croit le serveur arrêté au
        lieu de donner le motif du refus (base trop volumineuse, autre fichier…).
        """
        limite = time.monotonic() + 30
        try:
            self.connection.settimeout(5)
            while self.corps_a_lire > 0 and time.monotonic() < limite:
                bloc = self.rfile.read1(min(self.corps_a_lire, 1 << 20))
                if not bloc:
                    break
                self.corps_a_lire -= len(bloc)
        except OSError:
            pass

    def aiguiller(self):
        # Protection contre le « DNS rebinding » : un site malveillant ne peut pas
        # se faire passer pour 127.0.0.1 afin de lire ou modifier vos notes.
        if not self.hote_valide():
            self.erreur(403, 'Adresse non autorisée : ouvrez Carnet par {}'.format(self.server.url))
            return
        chemin = unquote(urlsplit(self.path).path)
        if chemin == '/api/info':
            if self.command in ('GET', 'HEAD'):
                self.repondre_json(200, self.server.infos())
            else:
                self.erreur(405, 'Méthode non autorisée', {'Allow': 'GET, HEAD'})
        elif chemin == '/api/base':
            if self.command in ('GET', 'HEAD'):
                self.lire_base()
            elif self.command == 'PUT':
                self.ecrire_base()
            else:
                self.erreur(405, 'Méthode non autorisée', {'Allow': 'GET, HEAD, PUT'})
        elif chemin.startswith('/api/'):
            self.erreur(404, 'Adresse inconnue')
        elif self.command in ('GET', 'HEAD'):
            self.servir_fichier(chemin)
        else:
            self.erreur(405, 'Méthode non autorisée', {'Allow': 'GET, HEAD'})

    # ---- Application ----

    def servir_fichier(self, chemin):
        cible = fichier_statique(chemin)
        donnees = None
        if cible is not None:
            try:
                donnees = cible.read_bytes()
            except OSError:
                donnees = None
        if donnees is None:
            self.erreur(404, 'Introuvable')
            return
        self.send_response(200)
        self.send_header('Content-Type', TYPES.get(cible.suffix.lower(), 'application/octet-stream'))
        self.send_header('Content-Length', str(len(donnees)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(donnees)

    # ---- Base de notes ----

    def lire_base(self):
        entetes = {'X-Carnet-Id': self.coffre.ident}
        donnees = None
        try:
            with self.coffre.verrou:
                if self.command == 'HEAD':
                    etag, taille = self.coffre.etat()
                else:
                    donnees, etag = self.coffre.lire()
                    taille = len(donnees) if donnees else 0
        except OSError as err:
            # La connexion était coupée sans réponse : la page croyait le serveur arrêté.
            self.panne_disque('Lecture', err, entetes)
            return
        if etag is None:
            self.erreur(404, 'Aucune base enregistrée pour le moment', entetes)
            return
        if etag in liste_etags(self.headers.get('If-None-Match')):
            self.send_response(304)
            self.send_header('ETag', etag)
            self.send_header('X-Carnet-Id', self.coffre.ident)
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/x-sqlite3')
        self.send_header('Content-Length', str(taille))
        self.send_header('ETag', etag)
        self.send_header('X-Carnet-Id', self.coffre.ident)
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        if donnees is not None:
            self.wfile.write(donnees)

    def lire_corps(self, longueur):
        morceaux = []
        reste = longueur
        while reste > 0:
            bloc = self.rfile.read(min(reste, 1 << 20))
            if not bloc:
                break
            morceaux.append(bloc)
            reste -= len(bloc)
        self.corps_a_lire = reste
        return b''.join(morceaux)

    def ecrire_base(self):
        entetes = {'X-Carnet-Id': self.coffre.ident}
        hote = (self.headers.get('Host') or '').strip().lower()
        origine = self.headers.get('Origin')
        if origine is not None and origine.lower() != 'http://' + hote:
            self.erreur(403, 'Origine non autorisée', entetes)
            return
        ident = self.headers.get('X-Carnet-Id')
        if ident and ident != self.coffre.ident:
            self.erreur(409, 'Le serveur enregistre désormais dans un autre fichier', entetes)
            return
        try:
            longueur = int(self.headers.get('Content-Length'))
        except (TypeError, ValueError):
            self.erreur(411, 'Longueur du contenu requise', entetes)
            return
        if longueur < 0:
            self.erreur(400, 'Longueur invalide', entetes)
            return
        if longueur > TAILLE_MAX:
            self.erreur(413, 'Base trop volumineuse (1 Gio au maximum)', entetes)
            return
        donnees = self.lire_corps(longueur)
        if len(donnees) != longueur:
            self.erreur(400, 'Contenu incomplet', entetes)
            return
        probleme = probleme_sqlite(donnees[:100], len(donnees))
        if probleme:
            self.erreur(400, 'Base refusée : {}'.format(probleme), entetes)
            return
        si_correspond = self.headers.get('If-Match')
        si_aucun = self.headers.get('If-None-Match')
        refuse = False
        etag = None
        panne = None
        action = 'Lecture'
        with self.coffre.verrou:
            try:
                # Empreinte relue sur le disque : le fichier a pu être modifié par un
                # autre programme (synchronisation Nextcloud, Dropbox…).
                actuel, _ = self.coffre.etat(recalculer=True)
                if si_correspond is not None:
                    attendus = liste_etags(si_correspond)
                    refuse = actuel is None or ('*' not in attendus and actuel not in attendus)
                if not refuse and si_aucun is not None and actuel is not None:
                    exclus = liste_etags(si_aucun)
                    refuse = '*' in exclus or actuel in exclus
                if not refuse:
                    action = 'Écriture'
                    etag = self.coffre.ecrire(donnees)
            except OSError as err:
                panne = err
        if panne is not None:
            self.panne_disque(action, panne, entetes)
            return
        if refuse:
            if actuel is not None:
                entetes['ETag'] = actuel
            self.erreur(412, 'La base a été modifiée entre-temps', entetes)
            return
        entetes['ETag'] = etag
        self.repondre_json(201 if actuel is None else 200, {'etag': etag, 'taille': len(donnees)}, entetes)


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    # Sous Windows, SO_REUSEADDR permettrait d'ouvrir un port déjà occupé.
    allow_reuse_address = os.name != 'nt'

    def __init__(self, adresse, coffre):
        self.coffre = coffre
        self.hotes_autorises = None
        self.url = ''
        super().__init__(adresse, Gestionnaire)

    def handle_error(self, request, client_address):
        # Page fermée ou rechargée pendant un transfert : rien d'anormal, mais une
        # longue trace d'erreur Python s'affichait dans la fenêtre du serveur.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)

    def infos(self):
        c = self.coffre
        return {
            'app': 'carnet',
            'api': API,
            'version': VERSION,
            'id': c.ident,
            'fichier': str(c.chemin),
            'sauvegardes': str(c.sauvegardes) if c.sauvegardes else None,
            'sauvegarde_minutes': c.intervalle_min,
            'sauvegardes_gardees': c.garder,
        }


class Serveur6(Serveur):
    address_family = socket.AF_INET6


def est_locale(hote):
    return hote in ('localhost', '::1') or hote.startswith('127.')


def adresse_navigateur(hote):
    """Adresse à ouvrir pour joindre un serveur qui écoute sur « hote ».

    127.0.0.1 était toujours annoncé : injoignable si le serveur n'écoute que
    sur 127.0.0.2, sur une adresse du réseau local ou (sous Windows) sur « :: ».
    """
    if hote in ('', '0.0.0.0', 'localhost'):
        return '127.0.0.1'
    if hote in ('::', '::1'):
        return '[::1]'
    return '[{}]'.format(hote) if ':' in hote else hote


def fichier_verrou(coffre):
    return Path(tempfile.gettempdir()) / 'carnet-{}.json'.format(coffre.ident)


def deja_lance(coffre, hote):
    """Adresse d'un serveur Carnet déjà lancé pour ce fichier, sinon None.

    Il est interrogé à l'adresse qu'il a enregistrée si elle désigne cet
    ordinateur (lancé avec --hote 127.0.0.2, ::1…), sinon à celle que ce
    lancement utiliserait : auparavant toujours 127.0.0.1, qui ne le trouvait
    pas ailleurs, et un second serveur démarrait sur le même fichier.
    """
    try:
        infos = json.loads(fichier_verrou(coffre).read_text(encoding='utf-8'))
        port = int(infos['port'])
        enregistree = str(infos.get('url') or '')
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    urls = ['http://{}:{}/'.format(adresse_navigateur(hote), port)]
    try:
        if enregistree.startswith('http://') and est_locale(urlsplit(enregistree).hostname or ''):
            urls.insert(0, enregistree.rstrip('/') + '/')
    except ValueError:
        pass
    ouvreur = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for url in dict.fromkeys(urls):
        try:
            with ouvreur.open(url + 'api/info', timeout=1.5) as reponse:
                reponse_infos = json.loads(reponse.read().decode('utf-8'))
        except Exception:
            continue
        if isinstance(reponse_infos, dict) and reponse_infos.get('app') == 'carnet' \
                and reponse_infos.get('id') == coffre.ident:
            return url
    return None


def numero_de_port(texte):
    """Valeur de --port : hors limites, le lancement s'arrêtait sur une trace d'erreur."""
    try:
        port = int(texte)
    except ValueError:
        port = -1
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("« {} » n'est pas un numéro de port (de 0 à 65535)".format(texte))
    return port


def analyser_arguments(argv):
    parser = argparse.ArgumentParser(
        prog='serveur.py',
        description="Serveur local de Carnet : sert l'application et enregistre les notes dans un fichier SQLite.")
    parser.add_argument('--fichier', default=str(chemin_par_defaut()),
                        help='fichier de la base de notes, ou dossier où le créer (défaut : %(default)s)')
    parser.add_argument('--port', type=numero_de_port, default=8765,
                        help='port à utiliser (défaut : %(default)s ; le suivant libre s’il est occupé)')
    parser.add_argument('--hote', default='127.0.0.1',
                        help="adresse d'écoute (défaut : %(default)s, cet ordinateur seulement ; "
                             "0.0.0.0 ouvre l'accès au réseau local, SANS mot de passe)")
    parser.add_argument('--sauvegardes', metavar='DOSSIER',
                        help='dossier des copies de sécurité (défaut : « sauvegardes » à côté du fichier)')
    parser.add_argument('--garder', type=int, default=30,
                        help='nombre de copies de sécurité conservées, 0 pour aucune (défaut : %(default)s)')
    parser.add_argument('--intervalle', type=int, default=15,
                        help='minutes au minimum entre deux copies de sécurité (défaut : %(default)s)')
    parser.add_argument('--sans-navigateur', action='store_true',
                        help='ne pas ouvrir le navigateur au démarrage')
    return parser.parse_args(argv)


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        try:
            sys.stdout.reconfigure(errors='replace')
        except (AttributeError, ValueError):
            pass
    args = analyser_arguments(argv)

    if not (DOSSIER_APP / 'index.html').is_file():
        print('serveur.py doit rester dans le dossier de Carnet, à côté de index.html.', file=sys.stderr)
        return 2

    chemin = Path(os.path.expanduser(args.fichier))
    # « Notes/ » désigne un dossier, même à créer : la base devenait un fichier « Notes ».
    if chemin.is_dir() or (args.fichier.endswith(('/', os.sep)) and not chemin.exists()):
        chemin = chemin / 'carnet.sqlite'
    chemin = chemin.resolve()
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        print('Impossible de créer le dossier {} : {}'.format(chemin.parent, err), file=sys.stderr)
        return 2
    if args.sauvegardes:
        sauvegardes = Path(os.path.expanduser(args.sauvegardes)).resolve()
    else:
        sauvegardes = chemin.parent / 'sauvegardes'
    coffre = Coffre(chemin, sauvegardes, max(0, args.garder), max(1, args.intervalle))

    existant = deja_lance(coffre, args.hote)
    if existant:
        print('Carnet est déjà lancé pour ce fichier : {}'.format(existant))
        if not args.sans_navigateur:
            webbrowser.open(existant)
        return 0

    probleme = None
    try:
        if chemin.is_file() and chemin.stat().st_size > 0:
            with open(str(chemin), 'rb') as f:
                probleme = probleme_sqlite(f.read(100), chemin.stat().st_size)
    except OSError as err:
        probleme = err.strerror or err
    if probleme:
        print("Attention : {} n'est pas lisible par Carnet ({}). Il ne sera pas remplacé "
              "sans votre accord.".format(chemin, probleme))

    classe = Serveur6 if ':' in args.hote else Serveur
    serveur = None
    derniere_erreur = None
    ports = range(args.port, min(args.port + 11, 65536))
    for port in ports:
        try:
            serveur = classe((args.hote, port), coffre)
            break
        except OSError as err:
            derniere_erreur = err
    if serveur is None:
        print('Impossible d’ouvrir un port entre {} et {} : {}'.format(ports[0], ports[-1], derniere_erreur),
              file=sys.stderr)
        return 1

    port = serveur.server_address[1]
    locale = est_locale(args.hote)
    if locale:
        noms = {'127.0.0.1', 'localhost', '[::1]', args.hote.lower() if ':' not in args.hote else '[{}]'.format(args.hote)}
        serveur.hotes_autorises = {'{}:{}'.format(n, port) for n in noms}
        if port == 80:
            serveur.hotes_autorises |= noms
    serveur.url = 'http://{}:{}/'.format(adresse_navigateur(args.hote), port)

    verrou = fichier_verrou(coffre)
    try:
        verrou.write_text(json.dumps({'port': port, 'url': serveur.url, 'pid': os.getpid()}), encoding='utf-8')
    except OSError:
        pass

    print('Carnet est prêt : {}'.format(serveur.url))
    if args.port and port != args.port:
        print('  (port {} occupé : port {} utilisé à la place)'.format(args.port, port))
    print('  Base de notes      : {}'.format(chemin))
    if coffre.sauvegardes:
        print('  Copies de sécurité : {} ({} gardées, au plus une toutes les {} min)'.format(
            coffre.sauvegardes, coffre.garder, coffre.intervalle_min))
    else:
        print('  Copies de sécurité : désactivées')
    if not locale:
        print("  ATTENTION : accessible depuis le réseau ({}:{}), sans mot de passe : toute personne "
              "connectée à ce réseau peut lire et modifier vos notes.".format(args.hote, port))
    print('Laissez cette fenêtre ouverte pendant que vous utilisez Carnet (Ctrl+C pour arrêter).', flush=True)

    if not args.sans_navigateur:
        threading.Timer(0.6, webbrowser.open, args=(serveur.url,)).start()

    def arreter(*_):
        raise KeyboardInterrupt
    for nom in ('SIGTERM', 'SIGHUP'):
        if hasattr(signal, nom):
            try:
                signal.signal(getattr(signal, nom), arreter)
            except (OSError, ValueError):
                pass
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        serveur.server_close()
        try:
            # Laisse finir l'enregistrement en cours : coupé net, il laissait un fichier
            # temporaire à côté de la base (un second Ctrl+C l'interrompt).
            coffre.verrou.acquire(timeout=30)
        except KeyboardInterrupt:
            pass
        try:
            if json.loads(verrou.read_text(encoding='utf-8')).get('pid') == os.getpid():
                verrou.unlink()
        except (OSError, ValueError):
            pass
    print('\nCarnet arrêté.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
