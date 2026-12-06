"""Adaptateur Claude pour les métadonnées d'exercice : une requête courte, réponse JSON imposée par schéma.

Économie de tokens : contexte minimal (construit par le domaine), effort faible, sortie bornée, résultat mis en
cache par empreinte (voir DjangoMetadataCache) ; aucun appel sans clé d'API (ANTHROPIC_API_KEY).
"""

import json
import os
from typing import Any

import anthropic
from django.conf import settings

from ..domain.metadata import OUTPUT_SCHEMA
from ..domain.ports import MetadataModelError, ModelAnswer
from .models import GeneratedMetadata

SYSTEM_PROMPT = """Tu rédiges la fiche d'un exercice de programmation Python pour des étudiants francophones.
Tu reçois uniquement les fichiers utiles : les tests (source de vérité), les signatures du code fourni et
parfois un énoncé.

Règles :
- Déduis les exigences UNIQUEMENT des tests et des fichiers fournis ; n'invente aucune exigence. Si une
  information manque pour rédiger une consigne fiable, écris-la dans "missing" au lieu de l'inventer.
- title : 3 à 8 mots, précis. description : 1 à 3 phrases sur l'objectif (pas la méthode).
- instructions : étapes claires et numérotables (fichier à créer, fonctions et paramètres attendus, type du
  résultat, cas particuliers et erreurs attendues vérifiés par les tests). Nomme exactement les fonctions et
  classes importées par les tests.
- Les valeurs des tests marqués CACHÉ ne doivent jamais apparaître dans le texte.
- difficulty : BEGINNER, INTERMEDIATE ou ADVANCED selon la complexité réelle des tests.
- hints : 2 à 4 indices progressifs, du plus général au plus précis, qui ne donnent JAMAIS le code ni le
  calcul complet de la solution.
Réponds en français."""


class ClaudeMetadataModel:
    def available(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY")) and settings.AI_METADATA_ENABLED

    def generate(self, context: str) -> ModelAnswer:
        client = anthropic.Anthropic(timeout=60.0, max_retries=2)
        try:
            response = client.beta.messages.create(
                model=settings.AI_METADATA_MODEL,
                max_tokens=settings.AI_METADATA_MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": f"Fichiers de l'exercice :\n\n{context}"}],
                output_config={"effort": settings.AI_METADATA_EFFORT,
                               "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",  # refus de sécurité : un autre modèle reprend la même requête
            )
        except anthropic.APIConnectionError as e:
            raise MetadataModelError("connexion impossible") from e
        except anthropic.RateLimitError as e:
            raise MetadataModelError("quota atteint") from e
        except anthropic.APIStatusError as e:
            raise MetadataModelError(f"erreur {e.status_code}") from e
        if response.stop_reason == "refusal":
            raise MetadataModelError("demande refusée par le modèle")
        if response.stop_reason == "max_tokens":
            raise MetadataModelError("réponse tronquée")
        text = next((b.text for b in response.content if b.type == "text"), "")
        try:
            data: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError as e:
            raise MetadataModelError("réponse illisible") from e
        return ModelAnswer(data=data, model=response.model, input_tokens=response.usage.input_tokens,
                           output_tokens=response.usage.output_tokens)


class DjangoMetadataCache:
    def get(self, fingerprint: str) -> dict[str, Any] | None:
        row = GeneratedMetadata.objects.filter(pk=fingerprint).first()
        return row.payload if row else None

    def put(self, fingerprint: str, payload: dict[str, Any], *, source: str, model: str, input_tokens: int,
            output_tokens: int) -> None:
        GeneratedMetadata.objects.update_or_create(
            fingerprint=fingerprint, defaults={"payload": payload, "source": source, "model": model,
                                               "input_tokens": input_tokens, "output_tokens": output_tokens})
