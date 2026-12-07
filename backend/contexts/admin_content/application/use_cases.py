"""Use cases Admin Content : modération, réglages, journal d'audit, tableau de bord, import d'exercices."""

import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from shared.application.ports import Clock, UnitOfWork
from shared.domain.actor import Actor
from shared.domain.errors import NotFound, PermissionDenied, ValidationError
from shared.domain.ids import new_id

from ..domain import generator, importer, metadata, testtools
from ..domain.model import Dashboard, Decision, Report, ReportStatus, TargetType
from ..domain.ports import (
    AuditEntry,
    AuditTrail,
    ContentGateway,
    ExerciseFactory,
    MetadataCache,
    MetadataModel,
    MetadataModelError,
    PlatformReader,
    ReportRepository,
    Settings,
)

DIFFICULTIES = {"easy", "medium", "hard"}


def _require_admin(actor: Actor) -> None:
    if not actor.is_admin:
        raise PermissionDenied()


def _require_staff(actor: Actor) -> None:
    if not actor.is_staff:
        raise PermissionDenied()


class Moderation:
    def __init__(self, reports: ReportRepository, content: ContentGateway, audit: AuditTrail, uow: UnitOfWork,
                 clock: Clock) -> None:
        self.reports, self.content, self.audit, self.uow, self.clock = reports, content, audit, uow, clock

    def report(self, actor: Actor, target_type: str, target_id: UUID, reason: str) -> Report:
        try:
            kind = TargetType(target_type)
        except ValueError as e:
            raise ValidationError("Type de contenu inconnu.", details={"target_type": ["invalid"]}) from e
        with self.uow():
            if self.content.preview(kind, target_id) is None:
                raise NotFound("Contenu introuvable.")
            r = Report(id=new_id(), target_type=kind, target_id=target_id, reporter_id=actor.id,
                       reason=Report.clean_reason(reason), created_at=self.clock.now())
            if not self.reports.open_for(kind, target_id, actor.id):  # un seul signalement ouvert par personne
                self.reports.add(r)
        return r

    def queue(self, actor: Actor, status: str | None) -> list[tuple[Report, dict[str, Any] | None]]:
        _require_staff(actor)
        try:
            wanted = ReportStatus(status) if status else None
        except ValueError:
            wanted = None
        return [(r, self.content.preview(r.target_type, r.target_id)) for r in self.reports.list(wanted)]

    def resolve(self, actor: Actor, report_id: UUID, decision: str, note: str = "") -> Report:
        try:
            choice = Decision(decision)
        except ValueError as e:
            raise ValidationError("Décision inconnue.", details={"decision": ["invalid"]}) from e
        with self.uow():
            r = self.reports.get(report_id)
            if r is None:
                raise NotFound("Signalement introuvable.")
            r.resolve(actor, choice, self.clock.now(), note)
            if choice is Decision.HIDE:
                self.content.hide(r.target_type, r.target_id)
            self.reports.save(r)
            self.reports.resolve_all_for(r)
            self.audit.record(actor.id, f"moderation.{choice.value}", target_type=r.target_type.value,
                              target_id=r.target_id, detail=r.reason[:200])
        return r


class Platform:
    def __init__(self, reader: PlatformReader, settings: Settings, audit: AuditTrail) -> None:
        self.reader, self.settings, self.audit_trail = reader, settings, audit

    def dashboard(self, actor: Actor) -> Dashboard:
        _require_admin(actor)
        return self.reader.dashboard()

    def audit(self, actor: Actor, *, action: str | None, offset: int, limit: int) -> tuple[list[AuditEntry], int]:
        _require_admin(actor)
        return self.reader.audit(action=(action or "").strip()[:60] or None, offset=max(offset, 0),
                                 limit=max(1, min(limit, 100)))

    def get_settings(self, actor: Actor) -> dict[str, bool]:
        _require_admin(actor)
        return {"require_registration_approval": self.settings.registration_requires_approval()}

    def update_settings(self, actor: Actor, require_registration_approval: bool) -> dict[str, bool]:
        _require_admin(actor)
        self.settings.set_registration_requires_approval(require_registration_approval)
        self.audit_trail.record(actor.id, "settings.update",
                                detail=f"require_registration_approval={str(require_registration_approval).lower()}")
        return {"require_registration_approval": require_registration_approval}


@dataclass
class ImportRequest:
    files: list[dict[str, str]] = field(default_factory=list)
    zip_base64: str | None = None


def _plan(req: ImportRequest) -> dict[str, Any]:
    try:
        plan = importer.build_plan(importer.collect(req.files, req.zip_base64))
    except importer.ImportErrorUser as e:
        raise ValidationError(str(e)) from e
    for ex in plan["exercises"]:  # consigne absente : générée depuis le premier test (relue par le professeur)
        ex["generated"] = False
        if not ex["instructions"].strip() and ex["tests"]:
            first = next((t for t in ex["tests"] if t["visibility"] == "public"), ex["tests"][0])
            g = generator.generate(first["content"], first["path"], hidden=first["visibility"] == "hidden")
            ex["instructions"] = g.instructions
            ex["short_description"] = ex["short_description"] or g.description[:300]
            ex["generated"] = True
            ex["warnings"] = [w for w in ex["warnings"] if not w.startswith("Aucun énoncé")] + [
                "Consigne générée automatiquement depuis les tests : relisez-la avant de publier.",
                *g.review_reasons]
    return plan


def _public(ex: dict[str, Any]) -> dict[str, Any]:
    """Aperçu renvoyé au professeur : sans le contenu des tests ni la solution."""
    out = {k: v for k, v in ex.items() if k not in ("tests", "solution_code")}
    out["tests"] = [{k: t[k] for k in ("path", "name", "visibility", "weight", "format", "test_count")} for t in ex["tests"]]
    out["has_solution"] = bool(ex["solution_code"])
    return out


class ExerciseMetadata:
    """Propose titre, description, consignes, difficulté et indices pour UN exercice.

    Une seule requête au modèle par contenu d'exercice : le résultat est mis en cache par empreinte du contexte
    et n'est jamais régénéré à la consultation (force=True pour un nouvel essai explicite). Sans clé d'API,
    ou si le modèle échoue, repli sur l'analyse statique des tests (aucun coût).
    """

    def __init__(self, model: MetadataModel, cache: MetadataCache) -> None:
        self.model, self.cache = model, cache

    def generate(self, actor: Actor, files: dict[str, str], *, solution_code: str = "", force: bool = False,
                 use_ai: bool = True) -> dict[str, Any]:
        _require_staff(actor)
        ctx = metadata.build_context(files)
        if not ctx.tests:
            raise ValidationError("Aucun fichier de test : impossible de déduire les exigences de l'exercice.")
        cached = None if force else self.cache.get(ctx.fingerprint)
        if cached is not None:
            meta, source = metadata.parse(cached["metadata"]), "cache"
        else:
            meta, source = self._produce(ctx, use_ai)
        warnings = metadata.review(meta, ctx, solution_code)
        public = [t for t in ctx.tests if t not in ctx.hidden_tests]  # jamais les valeurs des tests cachés
        return {"metadata": {**meta.as_dict(), "expected_outputs": metadata.expected_outputs(public)},
                "app_difficulty": metadata.TO_APP_DIFFICULTY[meta.difficulty],
                "source": source, "warnings": warnings, "files_used": ctx.files_used, "fingerprint": ctx.fingerprint}

    def _produce(self, ctx: metadata.MetadataContext, use_ai: bool) -> tuple[metadata.Metadata, str]:
        if use_ai and self.model.available():
            try:
                answer = self.model.generate(ctx.text)
                meta = metadata.parse(answer.data)
                self.cache.put(ctx.fingerprint, {"metadata": meta.as_dict()}, source="ai", model=answer.model,
                               input_tokens=answer.input_tokens, output_tokens=answer.output_tokens)
                return meta, "ai"
            except MetadataModelError as e:  # rien n'est mis en cache : un nouvel essai reste possible
                fallback = self._rules(ctx)
                fallback.missing.append(f"Génération IA indisponible ({e}) : texte déduit des tests.")
                return fallback, "rules"
        meta = self._rules(ctx)
        self.cache.put(ctx.fingerprint, {"metadata": meta.as_dict()}, source="rules", model="", input_tokens=0,
                       output_tokens=0)
        return meta, "rules"

    @staticmethod
    def _rules(ctx: metadata.MetadataContext) -> metadata.Metadata:
        """Repli sans IA : le générateur déterministe repris de l'ancien projet."""
        g = generator.generate(ctx.tests[0], "test_exercice.py")
        steps = [re.sub(r"^\d+\.\s*", "", s) for s in g.instructions.splitlines() if s.strip()]
        return metadata.Metadata(title=g.title, description=g.description, instructions=steps, difficulty="BEGINNER",
                                 hints=[], missing=list(g.review_reasons))


class Importing:
    def __init__(self, factory: ExerciseFactory, audit: AuditTrail) -> None:
        self.factory, self.audit = factory, audit

    def preview(self, actor: Actor, req: ImportRequest) -> dict[str, Any]:
        _require_staff(actor)
        plan = _plan(req)
        return {"exercises": [_public(e) for e in plan["exercises"]], "folders": plan["folders"],
                "warnings": plan["warnings"], "files_read": plan["files_read"]}

    def apply(self, actor: Actor, req: ImportRequest, overrides: dict[str, dict[str, Any]],
              parent_folder_id: UUID | None, publish: bool) -> list[dict[str, Any]]:
        """Recalcule tout côté serveur ; le navigateur n'envoie que les choix du professeur."""
        _require_staff(actor)
        plan = _plan(req)
        folders: dict[tuple[UUID | None, str], UUID] = {}
        report: list[dict[str, Any]] = []
        for ex in plan["exercises"]:
            o = overrides.get(ex["key"], {})
            if o.get("include") is False:
                continue
            title = str(o.get("title") or ex["title"]).strip()[:200]
            title = title if len(title) >= 3 else ex["title"]
            try:
                attempts = min(max(int(o.get("max_attempts") or ex["max_attempts"]), 1), 100)
            except (TypeError, ValueError):
                attempts = ex["max_attempts"]
            parent = parent_folder_id
            for part in ex["folder_path"]:
                key = (parent, part.lower())
                if key not in folders:
                    folders[key] = self.factory.ensure_folder(actor.id, part[:100], parent)
                parent = folders[key]
            tests = [t for t in ex["tests"] if not testtools.analyze(t["content"])["errors"]]
            data = {
                "title": title, "short_description": str(o.get("short_description", ex["short_description"]))[:300],
                "instructions": str(o.get("instructions") or ex["instructions"])[:20000],
                "hints": [str(h).strip()[:300] for h in (o.get("hints") or []) if str(h).strip()][:5],
                "starter_code": ex["starter_code"],
                "solution_code": ex["solution_code"], "student_filename": ex["student_filename"],
                "max_attempts": attempts,
                "difficulty": o.get("difficulty") if o.get("difficulty") in DIFFICULTIES else ex["difficulty"],
            }
            ex_id = self.factory.create(actor.id, actor.role, data, tests, parent)
            self.audit.record(actor.id, "exercise.import", target_type="exercise", target_id=ex_id, detail=title)
            row: dict[str, Any] = {"id": str(ex_id), "title": title, "tests": len(tests), "status": "draft",
                                   "verified": None, "message": ""}
            if publish and tests:
                row["status"], row["verified"] = self.factory.verify_and_publish(
                    actor.id, actor.role, ex_id, bool(ex["solution_code"].strip()))
                row["message"] = {"published": "publié", "draft": "laissé en brouillon (solution non validée)"}[row["status"]]
            report.append(row)
        if not report:
            raise ValidationError("Aucun exercice sélectionné.")
        return report

    def generate(self, actor: Actor, content: str, path: str, hidden: bool) -> dict[str, Any]:
        """Propose titre, description, consigne et code de départ à partir d'UN fichier de test."""
        _require_staff(actor)
        if len(content) > 200 * 1024:
            raise ValidationError("Fichier de test trop gros (200 Ko maximum).")
        return generator.generate(content, path or "test_exercice.py", hidden=hidden).as_dict()
