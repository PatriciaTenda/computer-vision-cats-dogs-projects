#!/usr/bin/env python3
# computer-vision-cats-dogs-projects/data/processed/monitoring_inference.csv
import os
import csv
import logging
from contextlib import closing
from typing import Optional
from datetime import datetime

from psycopg2.extras import execute_values
from src.database.connection import db_conn

# Chemin vers le CSV (adapte si besoin)
HERE = os.path.dirname(__file__)
CSV_PATH = os.path.join(HERE, "..", "..", "data", "processed", "monitoring_inference.csv")
CSV_PATH = os.path.abspath(CSV_PATH)

# Configurer le logger
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Constante pour l'image placeholder
PLACEHOLDER_IMAGE_PATH = "__ingest_placeholder__"

def to_bool(value) -> bool:
    if value is None:
        return False
    s = str(value).strip().lower()
    return s in ("1", "true", "t", "yes", "y")

def parse_timestamp(s: str) -> Optional[str]:
    """Retourne une chaîne ISO utilisable par Postgres ou None si invalide."""
    if s is None or str(s).strip() == "":
        return None
    s = s.strip()
    # essayer datetime.fromisoformat (gère le 'T' et fractions de seconde)
    try:
        dt = datetime.fromisoformat(s)
        # retourne en format ISO lisible par Postgres (UTC / naive selon l'entrée)
        return dt.isoformat(sep=" ")
    except Exception:
        # fallback : renvoyer la string brute (Postgres tentera de parser)
        return s

def ensure_placeholder_image() -> int:
    """Retourne image_id du placeholder, en créant la ligne si nécessaire."""
    with db_conn() as conn, closing(conn.cursor()) as cur:
        # 1) chercher
        cur.execute("SELECT image_id FROM image_table WHERE image_path = %s", (PLACEHOLDER_IMAGE_PATH,))
        r = cur.fetchone()
        if r:
            return r[0]
        # 2) insérer et RETURNING
        try:
            cur.execute(
                "INSERT INTO image_table (image_path) VALUES (%s) RETURNING image_id",
                (PLACEHOLDER_IMAGE_PATH,)
            )
            image_id = cur.fetchone()[0]
            conn.commit()
            logger.info("Placeholder image created image_id=%s", image_id)
            return image_id
        except Exception:
            conn.rollback()
            # en cas de course concurrente, retenter select
            cur.execute("SELECT image_id FROM image_table WHERE image_path = %s", (PLACEHOLDER_IMAGE_PATH,))
            r2 = cur.fetchone()
            if r2:
                return r2[0]
            raise

def read_csv_rows(path: str):
    if not os.path.exists(path):
        raise FileNotFoundError(f"CSV introuvable: {path}")
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        rdr = csv.DictReader(f)
        for r in rdr:
            # skip lines all-empty
            if not any((v and str(v).strip() != "") for v in r.values()):
                continue
            rows.append(r)
    logger.info("CSV lu : %d lignes", len(rows))
    return rows

def prepare_rows_for_insert(raw_rows, placeholder_image_id: int):
    """
    Prépare la liste de tuples pour execute_values :
    (created_at, inference_time_ms, is_success, class_id, image_id, confidence, feedback_status)
    """
    prepared = []
    skipped = 0
    for i, r in enumerate(raw_rows):
        # timestamp -> created_at
        ts = r.get("timestamp") or r.get("created_at") or r.get("time") or None
        created_at = parse_timestamp(ts)

        # inference_time_ms
        try:
            inference_time_ms = float(r.get("inference_time_ms") or 0)
        except Exception:
            inference_time_ms = 0.0

        # success -> boolean
        is_success = to_bool(r.get("success") or r.get("is_success"))

        # image_id obligatoire -> placeholder
        image_id = placeholder_image_id

        # class_id on ne renseigne pas (NULL)
        class_id = None

        # confidence pas fourni -> NULL
        confidence = None

        # feedback_status default 'no_alert'
        feedback_status = "no_alert"

        # create tuple; Postgres accepte datetime string or NULL
        prepared.append((
            created_at,
            inference_time_ms,
            is_success,
            class_id,
            image_id,
            confidence,
            feedback_status
        ))

    return prepared, skipped

def insert_logs_batch(rows_to_insert):
    if not rows_to_insert:
        return 0
    insert_sql = """
        INSERT INTO logs_table (
            created_at, inference_time_ms, is_success,
            class_id, image_id, confidence, feedback_status
        ) VALUES %s
    """
    # execute_values will adapt None -> NULL and strings
    with db_conn() as conn, closing(conn.cursor()) as cur:
        execute_values(cur, insert_sql, rows_to_insert)
        conn.commit()
    return len(rows_to_insert)

def main():
    logger.info("CSV path: %s", CSV_PATH)
    raw = read_csv_rows(CSV_PATH)
    if not raw:
        logger.info("Aucun enregistrement à traiter.")
        return

    # s'assurer d'avoir un image_id non-null pour l'insertion
    placeholder_image_id = ensure_placeholder_image()

    # préparer
    rows_to_insert, skipped = prepare_rows_for_insert(raw, placeholder_image_id)
    logger.info("Prêt à insérer %d lignes (skipped=%d)", len(rows_to_insert), skipped)

    # insertion en batch
    inserted = insert_logs_batch(rows_to_insert)
    logger.info("Insert terminé : insérées=%d (skipped=%d)", inserted, skipped)

if __name__ == "__main__":
    main()
