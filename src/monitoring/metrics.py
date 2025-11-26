# src/monitoring/metrics.py
import time
from functools import wraps
from contextlib import closing
from typing import Optional
import logging
from pathlib import Path
import sys

# Chemin projet
ROOT_DIR = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT_DIR))

# Connexion DB (psycopg2)
from src.database.connection import db_conn  # adapte si besoin

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def _get_or_create_class_id(cur, class_name: Optional[str]) -> Optional[int]:
    """Résout class_id depuis class_name (get-or-create)."""
    if not class_name:
        return None
    cur.execute("SELECT class_id FROM class_table WHERE class_name=%s", (class_name,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur.execute("INSERT INTO class_table (class_name) VALUES (%s) RETURNING class_id", (class_name,))
    return cur.fetchone()[0]

def log_inference_time(
    *,
    image_id: int,                         # 🔴 OBLIGATOIRE (NOT NULL en DB)
    inference_time_ms: float,
    success: bool,
    class_id: Optional[int] = None,        # optionnel
    class_name: Optional[str] = None,      # optionnel (résolu -> class_id)
    confidence: Optional[float] = None     # optionnel (0..1)
) -> int:
    """
    Insère dans logs_table et retourne logs_id.
    Colonne DB attendue: (created_at DEFAULT NOW(), inference_time_ms, is_success, class_id, image_id, confidence)
    """
    if image_id is None:
        raise ValueError("image_id est obligatoire pour logs_table")
    with db_conn() as conn, closing(conn.cursor()) as cur:
        # Résoudre class_id via class_name si besoin
        if class_id is None and class_name:
            class_id = _get_or_create_class_id(cur, class_name)

        cur.execute(
            """
            INSERT INTO logs_table (
                created_at, inference_time_ms, is_success,
                class_id, image_id, confidence
            )
            VALUES (NOW(), %s, %s, %s, %s, %s)
            RETURNING logs_id
            """,
            (round(float(inference_time_ms), 2), bool(success),
             class_id, image_id, confidence)
        )
        logs_id = cur.fetchone()[0]
        conn.commit()
        return logs_id

def _to_conf_float(val) -> Optional[float]:
    """Convertit '70.41%' -> 0.7041 ou passe float tel quel, sinon None."""
    if val is None:
        return None
    if isinstance(val, str) and val.endswith("%"):
        try:
            return float(val.strip("%")) / 100.0
        except Exception:
            return None
    try:
        return float(val)
    except Exception:
        return None

def time_inference(record_to_db: bool = True):
    """
    Décorateur async : mesure la durée et, si possible, insère dans logs_table.
    Il s'attend à ce que la fonction décorée retourne un dict contenant:
      - 'image_id' (obligatoire pour écrire),
      - 'class_id' OU 'class_name' OU 'prediction' (pour résoudre la classe),
      - 'confidence' (0..1 ou '70.41%').
    Ajoute 'logs_id' et 'inference_time_ms' au dict résultat.
    """
    def _decorator(func):
        @wraps(func)
        async def _wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = await func(*args, **kwargs)
                elapsed_ms = (time.perf_counter() - start) * 1000.0

                # enrichit toujours la réponse avec le temps mesuré
                if isinstance(result, dict):
                    result.setdefault("inference_time_ms", round(elapsed_ms, 2))

                if not record_to_db or not isinstance(result, dict):
                    return result

                image_id = result.get("image_id")
                if image_id is None:
                    logger.warning("Pas d'image_id dans le résultat → pas d'insertion dans logs_table.")
                    return result

                class_id = result.get("class_id")
                class_name = result.get("class_name") or (
                    result.get("prediction").lower()
                    if isinstance(result.get("prediction"), str) else None
                )
                confidence = _to_conf_float(result.get("confidence"))

                try:
                    logs_id = log_inference_time(
                        image_id=image_id,
                        inference_time_ms=elapsed_ms,
                        success=True,
                        class_id=class_id,
                        class_name=class_name,
                        confidence=confidence
                    )
                    result.setdefault("logs_id", logs_id)
                except Exception as e:
                    logger.warning("Insertion logs_table échouée: %s", e)

                return result

            except Exception as e:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                # En cas d'échec d'inférence, on ne peut pas insérer sans image_id; on loggue juste.
                logger.warning("Inference échouée (%.2f ms): %s", elapsed_ms, e)
                raise
        return _wrapper
    return _decorator
