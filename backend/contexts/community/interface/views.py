"""Vues minces Community."""

from typing import Any
from uuid import UUID

from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from contexts.identity.infrastructure.avatar import process as process_image
from shared.domain.actor import Actor
from shared.domain.errors import ValidationError
from shared.interface.actor import actor_of
from shared.interface.audit import audit
from shared.interface.notify import notify
from shared.interface.validation import valid

from ..application.use_cases import CommunityInput, TopicInput
from ..domain.model import Community, MembershipStatus, Message, Reply, Topic
from ..domain.ports import Author
from ..infrastructure import container
from ..infrastructure.repositories import DjangoCommunityRepository, DjangoTopicRepository, load_community_image


def _community_name(community_id: UUID) -> str:
    c = DjangoCommunityRepository().get(community_id)
    return c.name if c else "communauté"

class MessageIn(serializers.Serializer):  # type: ignore[type-arg]
    content = serializers.CharField(max_length=4000, trim_whitespace=False)
    student_id = serializers.UUIDField(required=False, allow_null=True)


class TopicIn(serializers.Serializer):  # type: ignore[type-arg]
    title = serializers.CharField(max_length=400)
    body = serializers.CharField(max_length=20_000)
    tags = serializers.ListField(child=serializers.CharField(max_length=60), required=False, default=list, max_length=10)
    exercise_id = serializers.UUIDField(required=False, allow_null=True)
    community_id = serializers.UUIDField(required=False, allow_null=True)


class CommunityIn(serializers.Serializer):  # type: ignore[type-arg]
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    visibility = serializers.ChoiceField(choices=["open", "closed"], required=False, default="open")
    archived = serializers.BooleanField(required=False, allow_null=True, default=None)
    manager_email = serializers.CharField(required=False, allow_blank=True, allow_null=True, default=None, max_length=254)
    category = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    objective = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    rules = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")


class CommunityRequestIn(serializers.Serializer):  # type: ignore[type-arg]
    """Demande de création soumise par un professeur (ou modification d'une demande en attente)."""

    name = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")
    visibility = serializers.ChoiceField(choices=["open", "closed"], required=False, default="open")
    category = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    objective = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    rules = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")


class CreationDecisionIn(serializers.Serializer):  # type: ignore[type-arg]
    approve = serializers.BooleanField()
    reason = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")


class DecisionIn(serializers.Serializer):  # type: ignore[type-arg]
    approve = serializers.BooleanField()


class ImageIn(serializers.Serializer):  # type: ignore[type-arg]
    image = serializers.CharField(max_length=3_000_000, allow_blank=True)  # data URL ; vide = retirer


class MemberIn(serializers.Serializer):  # type: ignore[type-arg]
    email = serializers.CharField(max_length=254)


class ModerateIn(serializers.Serializer):  # type: ignore[type-arg]
    pinned = serializers.BooleanField(required=False)
    locked = serializers.BooleanField(required=False)
    hidden = serializers.BooleanField(required=False)


class ReplyIn(serializers.Serializer):  # type: ignore[type-arg]
    body = serializers.CharField(max_length=20_000)


class HiddenIn(serializers.Serializer):  # type: ignore[type-arg]
    hidden = serializers.BooleanField()


class SolutionIn(serializers.Serializer):  # type: ignore[type-arg]
    reply_id = serializers.UUIDField(allow_null=True)


def _author(a: Author | None) -> dict[str, Any]:
    if a is None:
        return {"id": None, "full_name": "Compte supprimé", "role": "", "avatar_version": 0}
    return {"id": str(a.id), "full_name": a.full_name, "role": a.role, "avatar_version": a.avatar_version}


def _message(msg: Message, me: Actor, authors: dict[UUID, Author]) -> dict[str, Any]:
    return {"id": str(msg.id), "author": _author(authors.get(msg.author_id)), "mine": msg.author_id == me.id,
            "content": msg.content, "sent_at": msg.sent_at, "read_at": msg.read_at}


# ---------------------------------------------------------------- discussions d'exercice
class ThreadView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, exercise_id: UUID) -> Response:
        a = actor_of(request)
        try:
            sid = UUID(request.query_params["student_id"]) if request.query_params.get("student_id") else None
        except ValueError as e:  # identifiant mal formé : 400, pas d'erreur serveur
            raise ValidationError("Identifiant d'étudiant invalide.", details={"student_id": ["invalid"]}) from e
        ex, student_id, msgs = container.conversations().thread(a, exercise_id, sid)
        authors = container.people.authors({m.author_id for m in msgs} | {student_id, ex.author_id})
        return Response({"exercise": {"id": str(ex.id), "title": ex.title},
                         "student": _author(authors.get(student_id)), "teacher": _author(authors.get(ex.author_id)),
                         "messages": [_message(m, a, authors) for m in msgs]})

    @extend_schema(request=MessageIn, responses={201: dict})
    def post(self, request: Request, exercise_id: UUID) -> Response:
        a = actor_of(request)
        data = valid(MessageIn, request)
        msg = container.conversations().send(a, exercise_id, data.get("student_id"), data["content"])
        me = container.people.authors({a.id})
        ex = container.exercises.get(exercise_id)
        if ex is not None:
            # L'étudiant écrit → son professeur (auteur de l'exercice) ; un professeur/admin écrit → l'étudiant.
            to_teacher = a.id == msg.student_id
            name = me[a.id].full_name if a.id in me else "Quelqu'un"
            notify(ex.author_id if to_teacher else msg.student_id, "message.new", f"Nouveau message de {name}",
                   body=f"« {ex.title} » : {msg.content[:120]}",
                   link=f"/messages/{ex.id}?etudiant={msg.student_id}" if to_teacher else f"/messages/{ex.id}",
                   request=request)
        return Response(_message(msg, a, me), status=status.HTTP_201_CREATED)


class InboxView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        rows = container.conversations().inbox(a)
        titles = container.exercises.titles({r.exercise_id for r in rows})
        people = container.people.authors({r.student_id for r in rows} | {r.last.author_id for r in rows})
        return Response([{
            "exercise_id": str(r.exercise_id), "exercise": titles.get(r.exercise_id, "?"),
            "student": _author(people.get(r.student_id)), "unread": r.unread, "last_message": r.last.content[:160],
            "last_author": _author(people.get(r.last.author_id)), "last_mine": r.last.author_id == a.id,
            "last_at": r.last.sent_at,
        } for r in rows])


class UnreadView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"unread": container.conversations().unread_count(actor_of(request))})


# ---------------------------------------------------------------- forum
def _topic(t: Topic, me: Actor, authors: dict[UUID, Author], *, full: bool = False) -> dict[str, Any]:
    out = {"id": str(t.id), "title": t.title, "tags": t.tags, "author": _author(authors.get(t.author_id)),
           "exercise_id": str(t.exercise_id) if t.exercise_id else None,
           "community_id": str(t.community_id) if t.community_id else None, "created_at": t.created_at,
           "last_activity_at": t.last_activity_at, "reply_count": t.reply_count, "pinned": t.pinned, "locked": t.locked,
           "hidden": t.hidden, "solved": t.solution_id is not None, "can_edit": t.can_edit(me),
           "can_moderate": me.is_staff}
    if full:
        out |= {"body": t.body, "updated_at": t.updated_at, "solution_id": str(t.solution_id) if t.solution_id else None,
                "can_mark_solution": me.id == t.author_id or me.is_staff}
    else:
        out["excerpt"] = t.body[:200]
    return out


def _reply(r: Reply, me: Actor, authors: dict[UUID, Author]) -> dict[str, Any]:
    return {"id": str(r.id), "author": _author(authors.get(r.author_id)), "body": r.body, "created_at": r.created_at,
            "updated_at": r.updated_at, "hidden": r.hidden, "can_edit": r.author_id == me.id or me.is_admin}


def _page(request: Request) -> tuple[int, int]:
    try:
        return max(int(request.query_params.get("offset", 0)), 0), min(max(int(request.query_params.get("limit", 20)), 1), 50)
    except ValueError:
        return 0, 20


class TopicListView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        offset, limit = _page(request)
        raw = request.query_params.get("community")
        try:
            community_id = UUID(raw) if raw else None
        except ValueError:
            community_id = None
        items, total = container.forum().search(a, search=request.query_params.get("search"),
                                                tag=request.query_params.get("tag"), offset=offset, limit=limit,
                                                community_id=community_id)
        authors = container.people.authors({t.author_id for t in items})
        return Response({"count": total, "results": [_topic(t, a, authors) for t in items]})

    @extend_schema(request=TopicIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        a = actor_of(request)
        t = container.forum().create(a, TopicInput(**valid(TopicIn, request)))
        return Response(_topic(t, a, container.people.authors({a.id}), full=True), status=status.HTTP_201_CREATED)


class TopicDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, topic_id: UUID) -> Response:
        a = actor_of(request)
        t, replies = container.forum().get(a, topic_id)
        authors = container.people.authors({t.author_id} | {r.author_id for r in replies})
        return Response({**_topic(t, a, authors, full=True), "replies": [_reply(r, a, authors) for r in replies]})

    @extend_schema(request=TopicIn, responses={200: dict})
    def put(self, request: Request, topic_id: UUID) -> Response:
        a = actor_of(request)
        t = container.forum().update(a, topic_id, TopicInput(**valid(TopicIn, request)))
        return Response(_topic(t, a, container.people.authors({t.author_id}), full=True))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, topic_id: UUID) -> Response:
        container.forum().delete(actor_of(request), topic_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TopicModerateView(APIView):
    @extend_schema(request=ModerateIn, responses={200: dict})
    def post(self, request: Request, topic_id: UUID) -> Response:
        a = actor_of(request)
        changes = valid(ModerateIn, request)
        t = container.forum().moderate(a, topic_id, **changes)
        audit(request, "moderation.topic", target_type="topic", target_id=t.id, detail=str(changes))
        return Response(_topic(t, a, container.people.authors({t.author_id}), full=True))


class TopicSolutionView(APIView):
    @extend_schema(request=SolutionIn, responses={200: dict})
    def post(self, request: Request, topic_id: UUID) -> Response:
        a = actor_of(request)
        t = container.forum().mark_solution(a, topic_id, valid(SolutionIn, request)["reply_id"])
        return Response(_topic(t, a, container.people.authors({t.author_id}), full=True))


class ReplyListView(APIView):
    @extend_schema(request=ReplyIn, responses={201: dict})
    def post(self, request: Request, topic_id: UUID) -> Response:
        a = actor_of(request)
        r = container.forum().reply(a, topic_id, valid(ReplyIn, request)["body"])
        t = DjangoTopicRepository().get(topic_id)
        if t is not None:
            notify(t.author_id, "topic.reply", f"Nouvelle réponse à « {t.title} »", body=r.body[:120],
                   link=f"/communaute/{t.id}", request=request)
        return Response(_reply(r, a, container.people.authors({a.id})), status=status.HTTP_201_CREATED)


class ReplyDetailView(APIView):
    @extend_schema(request=ReplyIn, responses={200: dict})
    def put(self, request: Request, reply_id: UUID) -> Response:
        a = actor_of(request)
        r = container.forum().edit_reply(a, reply_id, valid(ReplyIn, request)["body"])
        return Response(_reply(r, a, container.people.authors({r.author_id})))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, reply_id: UUID) -> Response:
        container.forum().delete_reply(actor_of(request), reply_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReplyHideView(APIView):
    @extend_schema(request=HiddenIn, responses={200: dict})
    def post(self, request: Request, reply_id: UUID) -> Response:
        a = actor_of(request)
        r = container.forum().hide_reply(a, reply_id, valid(HiddenIn, request)["hidden"])
        return Response(_reply(r, a, container.people.authors({r.author_id})))


# ---------------------------------------------------------------- communautés
def _community(c: Community, me: Actor, status: MembershipStatus | None) -> dict[str, Any]:
    ids = {i for i in (c.manager_id, c.created_by, c.decided_by) if i}
    people = container.people.authors(ids) if ids else {}
    is_owner = me.id == c.created_by
    return {"id": str(c.id), "name": c.name, "slug": c.slug, "description": c.description,
            "visibility": c.visibility.value, "archived": c.archived, "member_count": c.member_count,
            "topic_count": c.topic_count, "created_at": c.created_at,
            "membership_status": status.value if status else None, "is_member": status is MembershipStatus.APPROVED,
            "can_manage": me.is_admin, "manager": _author(people[c.manager_id]) if c.manager_id in people else None,
            "image_version": c.image_version, "pending_count": c.pending_count if me.is_admin else 0,
            "category": c.category, "objective": c.objective, "rules": c.rules,
            "approval_status": c.approval_status.value, "is_published": c.is_published,
            "rejection_reason": c.rejection_reason if (me.is_admin or is_owner) else "",
            "requested_by": _author(people[c.created_by]) if c.created_by in people else None,
            "decided_by": _author(people[c.decided_by]) if c.decided_by in people else None,
            "decided_at": c.decided_at, "is_owner": is_owner,
            "can_edit_request": c.approval_status.value == "pending" and (me.is_admin or is_owner)}


class CommunityListView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        items, statuses = container.communities().list_all(a)
        return Response([_community(c, a, statuses.get(c.id)) for c in items])

    @extend_schema(request=CommunityIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        a = actor_of(request)
        d = valid(CommunityIn, request)
        c = container.communities().create(a, CommunityInput(d["name"], d["description"], d["visibility"],
                                                             d["manager_email"], category=d["category"],
                                                             objective=d["objective"], rules=d["rules"]))
        audit(request, "community.create", target_type="community", target_id=c.id, detail=c.name)
        return Response(_community(c, a, MembershipStatus.APPROVED), status=status.HTTP_201_CREATED)


class CommunityDetailView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, community_id: UUID) -> Response:
        a = actor_of(request)
        c, membership = container.communities().get(a, community_id)
        return Response(_community(c, a, membership))

    @extend_schema(request=CommunityIn, responses={200: dict})
    def put(self, request: Request, community_id: UUID) -> Response:
        a = actor_of(request)
        d = valid(CommunityIn, request)
        c = container.communities().update(a, community_id, CommunityInput(d["name"], d["description"], d["visibility"],
                                                                           d["manager_email"], category=d["category"],
                                                                           objective=d["objective"], rules=d["rules"]),
                                           archived=d["archived"])
        audit(request, "community.update", target_type="community", target_id=c.id, detail=c.name)
        return Response(_community(c, a, container.communities().get(a, c.id)[1]))

    @extend_schema(responses={204: None})
    def delete(self, request: Request, community_id: UUID) -> Response:
        container.communities().delete(actor_of(request), community_id)
        audit(request, "community.delete", target_type="community", target_id=community_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityJoinView(APIView):
    @extend_schema(request=None, responses={200: dict})
    def post(self, request: Request, community_id: UUID) -> Response:
        return Response({"membership_status": container.communities().join(actor_of(request), community_id).value})

    @extend_schema(responses={204: None})
    def delete(self, request: Request, community_id: UUID) -> Response:
        container.communities().leave(actor_of(request), community_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityMembersView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request: Request, community_id: UUID) -> Response:
        ids = container.communities().members(actor_of(request), community_id)
        people = container.people.authors(set(ids))
        return Response([_author(people.get(i)) for i in ids])

    @extend_schema(request=MemberIn, responses={201: dict})
    def post(self, request: Request, community_id: UUID) -> Response:
        user_id = container.communities().add_member(actor_of(request), community_id, valid(MemberIn, request)["email"])
        audit(request, "community.add_member", target_type="community", target_id=community_id, detail=str(user_id))
        notify(user_id, "community.member", f"Vous avez été ajouté à la communauté « {_community_name(community_id)} »",
               link=f"/communautes/{community_id}", request=request)
        return Response(_author(container.people.authors({user_id}).get(user_id)), status=status.HTTP_201_CREATED)


class CommunityMemberDetailView(APIView):
    @extend_schema(responses={204: None})
    def delete(self, request: Request, community_id: UUID, user_id: UUID) -> Response:
        container.communities().remove_member(actor_of(request), community_id, user_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CommunityRequestsView(APIView):
    """Demandes d'adhésion d'une communauté (administrateurs) : ?status=pending|approved|rejected."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request, community_id: UUID) -> Response:
        rows = container.communities().requests(actor_of(request), community_id,
                                                request.query_params.get("status") or "pending")
        people = container.people.authors({u for u, _ in rows})
        return Response([{"user": _author(people.get(u)), "requested_at": at} for u, at in rows])


class CommunityDecisionView(APIView):
    @extend_schema(request=DecisionIn, responses={200: dict})
    def post(self, request: Request, community_id: UUID, user_id: UUID) -> Response:
        approve = valid(DecisionIn, request)["approve"]
        result = container.communities().decide(actor_of(request), community_id, user_id, approve)
        audit(request, f"community.{'approve' if approve else 'reject'}", target_type="community",
              target_id=community_id, detail=str(user_id))
        name = _community_name(community_id)
        notify(user_id, "community.join", f"Demande d'adhésion {'acceptée' if approve else 'refusée'} : « {name} »",
               link=f"/communautes/{community_id}" if approve else "/communautes", request=request)
        return Response({"membership_status": result.value})


class CommunityCreationRequestListView(APIView):
    """Demandes de création de communautés. GET : admin → toutes les demandes, professeur → les siennes
    (filtre ?status=pending|approved|rejected|all). POST : un professeur soumet une nouvelle demande."""

    @extend_schema(responses={200: dict})
    def get(self, request: Request) -> Response:
        a = actor_of(request)
        items = container.communities().creation_requests(a, request.query_params.get("status") or "pending")
        return Response([_community(c, a, None) for c in items])

    @extend_schema(request=CommunityRequestIn, responses={201: dict})
    def post(self, request: Request) -> Response:
        a = actor_of(request)
        d = valid(CommunityRequestIn, request)
        c = container.communities().request_creation(a, CommunityInput(
            d["name"], d["description"], d["visibility"], None, d["category"], d["objective"], d["rules"]))
        audit(request, "community.request", target_type="community", target_id=c.id, detail=c.name)
        return Response(_community(c, a, MembershipStatus.APPROVED), status=status.HTTP_201_CREATED)


class CommunityCreationRequestDetailView(APIView):
    """Modifier une demande encore EN ATTENTE (auteur professeur ou administrateur)."""

    @extend_schema(request=CommunityRequestIn, responses={200: dict})
    def put(self, request: Request, community_id: UUID) -> Response:
        a = actor_of(request)
        d = valid(CommunityRequestIn, request)
        c = container.communities().update_request(a, community_id, CommunityInput(
            d["name"], d["description"], d["visibility"], None, d["category"], d["objective"], d["rules"]))
        audit(request, "community.request.update", target_type="community", target_id=c.id, detail=c.name)
        return Response(_community(c, a, container.communities().get(a, c.id)[1]))


class CommunityCreationDecisionView(APIView):
    """L'administrateur approuve ou refuse (motif obligatoire) une demande de création."""

    @extend_schema(request=CreationDecisionIn, responses={200: dict})
    def post(self, request: Request, community_id: UUID) -> Response:
        a = actor_of(request)
        d = valid(CreationDecisionIn, request)
        c = container.communities().decide_creation(a, community_id, d["approve"], d["reason"])
        audit(request, f"community.request.{'approve' if d['approve'] else 'reject'}", target_type="community",
              target_id=c.id, detail=c.rejection_reason or c.name)
        notify(c.created_by, "community.creation",
               f"Communauté « {c.name} » {'acceptée' if d['approve'] else 'refusée'}",
               body="" if d["approve"] else f"Motif : {c.rejection_reason}",
               link=f"/communautes/{c.id}" if d["approve"] else "/communautes", request=request)
        return Response(_community(c, a, container.communities().get(a, c.id)[1]))


class CommunityImageView(APIView):
    @extend_schema(request=ImageIn, responses={204: None})
    def put(self, request: Request, community_id: UUID) -> Response:
        data_url = valid(ImageIn, request)["image"]
        # décodée, recadrée et ré-encodée, seulement une fois les droits vérifiés (audit P8)
        container.communities().set_image(actor_of(request), community_id,
                                          (lambda: process_image(data_url)) if data_url else None)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(responses={200: bytes})
    def get(self, request: Request, community_id: UUID) -> HttpResponse:
        # Même règle que la page de la communauté : fermée ou non validée → image invisible (audit P10).
        container.communities().get(actor_of(request), community_id)
        image = load_community_image(community_id)
        if image is None:
            return HttpResponse(status=404)
        response = HttpResponse(image, content_type="image/webp")
        response["Cache-Control"] = "private, max-age=86400"
        response["Content-Security-Policy"] = "default-src 'none'"
        return response
