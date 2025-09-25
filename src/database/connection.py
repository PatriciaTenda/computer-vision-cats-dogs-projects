# Importer les bibliothèques nécessaires
import os
import logging
import time
import psycopg2
from dotenv import load_dotenv
from psycopg2 import OperationalError

from contextlib import contextmanager


# Charger les variables d'environnement depuis le fichier .env
load_dotenv()


# Configurer le logger au niveau du module pour capturer les erreurs
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# Récupérer les informations de connexion depuis les variables d'environnement .env
POSTGRES_USER=os.getenv("POSTGRES_USER")
POSTGRES_DB=os.getenv("POSTGRES_DB")
POSTGRES_PASSWORD=os.getenv("POSTGRES_PASSWORD")
POSTGRES_PORT=int(os.getenv("POSTGRES_PORT"))
POSTGRES_HOST=os.getenv("POSTGRES_HOST")

# Établir la connexion à la base de données PostgreSQL
def get_db_connection(autocommit: bool=False, retries: int = 0, backoff_sec: float=1.0):
    """
    Retourne une connexion psycopg2. Relance une OperationalError si échec.
    Paramètres:
      - autocommit: active l'autocommit si True
      - retries: nb de tentatives supplémentaires (0 = aucune)
      - backoff_sec: attente entre tentatives
    """
    attempt = 0
    while True:
        try:
            conn = psycopg2.connect(dbname=POSTGRES_DB,
                                    user=POSTGRES_USER,
                                    password=POSTGRES_PASSWORD,
                                    host=POSTGRES_HOST,
                                    port=POSTGRES_PORT,
                                    connect_timeout=5,           # évite de bloquer trop longtemps
                                    application_name="catsdogs") # utile pour le monitoring côté PG
        
            if autocommit:
                conn.autocommit = True
            return conn
        except OperationalError as e:
            logger.error( "Échec connexion PostgreSQL (host=%s port=%s db=%s user=%s): %s",
                    POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, str(e))
            if attempt >= retries:
                raise
            attempt+=1
            time.sleep(backoff_sec)
        


# Fonction contextuelle pour tester automatiquement la fermeture de la connexion
@contextmanager
def db_conn(autocommit: bool=False):
    """Gestionnaire de contexte pour ouvrir/fermer une connexion DB proprement."""
    conn = get_db_connection(autocommit=autocommit)
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception as e: # pour gérer les erreurs de fermeture
            logger.warning("Erreur lors de la fermeture de la connexion: %s", str(e))


# Fonction pour tester la connexion
def ping_db()->bool:
    """Retourne True si la base de donnée répond, False sinon (sans lever)."""
    try:
        with db_conn(autocommit=True) as conn, conn.cursor() as cur:
            cur.execute("SELECT 1, 2;")
            print(cur.fetchone()[0:2])
            return True
    except Exception as e:
        logger.error("Test de connexion : %s", str(e))
        return False

# Test la connexion si ce script est exécuté directement
if __name__ == "__main__":
    ok = ping_db()
    print(ok)
    print("Connexion à la base de données réusssie." if ok else "Connexion à la base de donnée échouée." )