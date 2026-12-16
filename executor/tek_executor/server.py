"""Serveur HTTP minimal : GET /health, POST /execute (Authorization: Bearer <EXECUTOR_API_KEY>).

Lancer : python -m tek_executor.server   (écoute 127.0.0.1:9101 par défaut, jamais exposé publiquement)
"""

import hmac
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from . import config, sandbox

log = logging.getLogger("tek.executor")


class Handler(BaseHTTPRequestHandler):
    server_version = "tek-executor"

    def _send(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt: str, *args: Any) -> None:  # pas de code étudiant dans les journaux
        log.info("%s %s", self.command, self.path)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send(200, {"ok": True, **sandbox.sandbox_info()})
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if self.path != "/execute":
            self._send(404, {"error": "not_found"})
            return
        sent = self.headers.get("Authorization", "")
        if not config.API_KEY or not hmac.compare_digest(sent, f"Bearer {config.API_KEY}"):
            self._send(401, {"error": "unauthorized"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > config.MAX_REQUEST_BYTES:
            self._send(413, {"error": "payload_too_large"})
            return
        try:
            payload = json.loads(self.rfile.read(length))
            self._send(200, sandbox.execute_local(payload))
        except sandbox.ExecutorBusy:
            self._send(503, {"error": "busy"})
        except (ValueError, KeyError, TypeError) as exc:
            self._send(422, {"error": "invalid_payload", "detail": str(exc)[:200]})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if not config.API_KEY:
        raise SystemExit("EXECUTOR_API_KEY manquante : refus de démarrer sans authentification.")
    if config.HOST not in ("127.0.0.1", "localhost", "::1"):
        log.warning("L'exécuteur écoute sur %s : il ne doit être accessible que depuis le backend.", config.HOST)
    protected = sandbox.protect_own_memory()  # avant l'auto-test : il vérifie que notre environnement est illisible
    state = sandbox.detect_sandbox()
    log.warning("Bac à sable : niveau %s (bwrap=%s, réseau coupé=%s, seccomp=%s, landlock=%s, mémoire protégée=%s, "
                "job Windows=%s, limites noyau=%s)", state["level"], state["bwrap"],
                state["bwrap"] or state["netns"] or state["seccomp"], state["seccomp"], state["landlock"], protected,
                state["winjob"], state["rlimits"] or state["winjob"])
    if config.STRICT_SANDBOX and state["level"] == "weak":
        raise SystemExit("STRICT_SANDBOX=1 : isolation insuffisante, démarrage refusé.")
    server = ThreadingHTTPServer((config.HOST, config.PORT), Handler)
    log.info("Exécuteur prêt sur http://%s:%s", config.HOST, config.PORT)
    server.serve_forever()


if __name__ == "__main__":
    main()
