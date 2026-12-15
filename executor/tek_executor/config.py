"""Configuration par variables d'environnement (aucune dépendance à Django)."""

import os
import tempfile

HOST = os.getenv("EXECUTOR_HOST", "127.0.0.1")
PORT = int(os.getenv("EXECUTOR_PORT", "9101"))
API_KEY = os.getenv("EXECUTOR_API_KEY", "")
MAX_CONCURRENT_RUNS = int(os.getenv("MAX_CONCURRENT_RUNS", "3"))
SANDBOX_UID = int(os.getenv("SANDBOX_UID", "10001"))
SANDBOX_BASE = os.getenv("SANDBOX_BASE", os.path.join(tempfile.gettempdir(), "tek-sandbox"))
STRICT_SANDBOX = os.getenv("STRICT_SANDBOX", "0").lower() in ("1", "true", "yes")

TIME_LIMIT_SECONDS = 5
MEMORY_LIMIT_MB = 256
MAX_OUTPUT_BYTES = 65536
MAX_REQUEST_BYTES = 1_000_000
WORKDIR_LIMIT_MB = int(os.getenv("WORKDIR_LIMIT_MB", "20"))  # disque d'une exécution (tmpfs, compté en mémoire)
