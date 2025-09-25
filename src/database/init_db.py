import os
import logging
from contextlib import closing
from connection import db_conn  

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# Dossier schemas à partir du chemin du fichier actuel
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_DIR = os.path.join(BASE_DIR, "schemas")

def has_been_applied(cur, filename: str) -> bool:
    """Vérifie si la migration a déjà été appliquée"""
    try:
        cur.execute("SELECT 1 FROM schema_migrations WHERE migration_file = %s", (filename,))
        return cur.fetchone() is not None
    except Exception as e:
        # Erreur possible si la table n'existe pas encore
        logger.warning("Table schema_migrations pas encore dispo (%s).", str(e))
        return False

def apply_migration(filename: str, sql: str):
    """Exécute une migration si non encore appliquée"""
    with db_conn(autocommit=True) as conn, closing(conn.cursor()) as cur:
        if has_been_applied(cur, filename):
            logger.info("Déjà appliqué : %s", filename)
            return
        logger.info("Exécution de %s", filename)
        cur.execute(sql)
        # Ici on enregistre seulement si schema_migrations existe (après le fichier 04)
        try:
            cur.execute("INSERT INTO schema_migrations (migration_file) VALUES (%s)", (filename,))
            logger.info("Migration appliquée : %s", filename)
        except Exception as e:
            logger.warning("Impossible d'enregistrer %s dans schema_migrations (%s)", filename, str(e))

def init_db():
    files = sorted(f for f in os.listdir(SCHEMA_DIR) if f.endswith(".sql"))
    for fname in files:
        path = os.path.join(SCHEMA_DIR, fname)
        with open(path, "r", encoding="utf-8") as f:
            sql = f.read()
        apply_migration(fname, sql)

if __name__ == "__main__":
    init_db()
    print("Toutes les migrations appliquées")
