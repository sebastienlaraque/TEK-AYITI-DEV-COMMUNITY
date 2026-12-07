import pytest

pytestmark = [pytest.mark.django_db, pytest.mark.integration]


def test_exercise_conversation_and_unread(login_as, published_exercise) -> None:  # type: ignore[no-untyped-def]
    mentor, _, ex_id = published_exercise
    student, student_user = login_as("student", full_name="Dana Student")
    r = student.post(f"/api/v1/exercises/{ex_id}/messages/", {"content": "  Je bloque <script>  "}, format="json")
    assert r.status_code == 201 and r.json()["content"] == "Je bloque <script>"
    assert mentor.get("/api/v1/conversations/unread/").json() == {"unread": 1}
    inbox = mentor.get("/api/v1/conversations/").json()
    assert inbox[0]["student"]["full_name"] == "Dana Student" and inbox[0]["unread"] == 1
    assert mentor.get(f"/api/v1/exercises/{ex_id}/messages/").status_code == 400  # étudiant non précisé
    thread = mentor.get(f"/api/v1/exercises/{ex_id}/messages/?student_id={student_user.id}").json()
    assert len(thread["messages"]) == 1
    assert mentor.get("/api/v1/conversations/unread/").json() == {"unread": 0}
    mentor.post(f"/api/v1/exercises/{ex_id}/messages/", {"content": "Relis la consigne", "student_id": str(student_user.id)},
                format="json")
    assert student.get("/api/v1/conversations/unread/").json() == {"unread": 1}
    # un autre étudiant ou un autre professeur n'y a pas accès
    other_student, _ = login_as("student")
    assert other_student.get(f"/api/v1/exercises/{ex_id}/messages/?student_id={student_user.id}").status_code == 403
    assert other_student.get(f"/api/v1/exercises/{ex_id}/messages/").json()["messages"] == []
    other_mentor, _ = login_as("mentor")
    assert other_mentor.get(f"/api/v1/exercises/{ex_id}/messages/?student_id={student_user.id}").status_code == 403
    assert other_mentor.get("/api/v1/conversations/").json() == []


def test_forum_flow(login_as) -> None:  # type: ignore[no-untyped-def]
    student, _ = login_as("student")
    r = student.post("/api/v1/community/topics/", {"title": "Comment trier une liste ?", "body": "sorted ou sort ?",
                                                   "tags": ["Python", "listes"]}, format="json")
    assert r.status_code == 201, r.json()
    topic = r.json()
    assert topic["tags"] == ["python", "listes"]
    assert student.post("/api/v1/community/topics/", {"title": "abc", "body": "x"}, format="json").status_code == 400

    mentor, _ = login_as("mentor")
    reply = mentor.post(f"/api/v1/community/topics/{topic['id']}/replies/", {"body": "sorted() renvoie une copie."},
                        format="json").json()
    assert student.post(f"/api/v1/community/topics/{topic['id']}/solution/", {"reply_id": reply["id"]},
                        format="json").json()["solved"]
    listing = student.get("/api/v1/community/topics/?tag=python").json()
    assert listing["count"] == 1 and listing["results"][0]["reply_count"] == 1
    assert student.get("/api/v1/community/topics/?search=inexistant").json()["count"] == 0

    other, _ = login_as("student")
    assert other.put(f"/api/v1/community/topics/{topic['id']}/", {"title": "Piraté !!!", "body": "x"},
                     format="json").status_code == 403
    assert other.post(f"/api/v1/community/topics/{topic['id']}/moderate/", {"locked": True}, format="json").status_code == 403
    assert mentor.post(f"/api/v1/community/topics/{topic['id']}/moderate/", {"locked": True}, format="json").json()["locked"]
    r = other.post(f"/api/v1/community/topics/{topic['id']}/replies/", {"body": "moi aussi"}, format="json")
    assert r.status_code == 409
    assert mentor.post(f"/api/v1/community/topics/{topic['id']}/moderate/", {"hidden": True}, format="json").status_code == 200
    assert other.get(f"/api/v1/community/topics/{topic['id']}/").status_code == 403
    assert other.get("/api/v1/community/topics/").json()["count"] == 0
    assert student.get(f"/api/v1/community/topics/{topic['id']}/").status_code == 200  # l'auteur le voit encore
    assert other.delete(f"/api/v1/community/replies/{reply['id']}/").status_code == 403  # ni auteur ni admin
    assert mentor.delete(f"/api/v1/community/replies/{reply['id']}/").status_code == 204  # son auteur


def test_reply_edit_and_delete(login_as) -> None:  # type: ignore[no-untyped-def]
    student, _ = login_as("student")
    topic = student.post("/api/v1/community/topics/", {"title": "Une question ?", "body": "Corps"}, format="json").json()
    reply = student.post(f"/api/v1/community/topics/{topic['id']}/replies/", {"body": "v1"}, format="json").json()
    assert student.put(f"/api/v1/community/replies/{reply['id']}/", {"body": "v2"}, format="json").json()["body"] == "v2"
    admin, _ = login_as("admin")
    assert admin.post(f"/api/v1/community/replies/{reply['id']}/hide/", {"hidden": True}, format="json").json()["hidden"]
    assert student.delete(f"/api/v1/community/replies/{reply['id']}/").status_code == 204
    assert student.get(f"/api/v1/community/topics/{topic['id']}/").json()["reply_count"] == 0
    assert student.delete(f"/api/v1/community/topics/{topic['id']}/").status_code == 204


def test_admin_creates_communities_and_members_post(login_as) -> None:  # type: ignore[no-untyped-def]
    admin, _ = login_as("admin")
    student, student_user = login_as("student", email="eleve@example.com")
    mentor, _ = login_as("mentor")
    assert mentor.post("/api/v1/community/communities/", {"name": "Python L1"}, format="json").status_code == 403
    r = admin.post("/api/v1/community/communities/", {"name": "Python L1", "description": "Classe de L1"}, format="json")
    assert r.status_code == 201, r.json()
    open_c = r.json()
    assert open_c["slug"] == "python-l1" and open_c["member_count"] == 1
    closed_c = admin.post("/api/v1/community/communities/", {"name": "Équipe pédagogique", "visibility": "closed"},
                          format="json").json()
    assert closed_c["slug"] == "equipe-pedagogique"

    # communauté ouverte : demande EN ATTENTE, validée par l'admin, avant de pouvoir publier
    body = {"title": "Bonjour la classe !", "body": "Présentez-vous", "community_id": open_c["id"]}
    assert student.post("/api/v1/community/topics/", body, format="json").status_code == 403
    join = f"/api/v1/community/communities/{open_c['id']}/membership/"
    assert student.post(join).json() == {"membership_status": "pending"}
    assert student.post(join).status_code == 409  # pas de doublon
    assert student.post("/api/v1/community/topics/", body, format="json").status_code == 403
    assert mentor.get(f"/api/v1/community/communities/{open_c['id']}/requests/").status_code == 403
    pending = admin.get(f"/api/v1/community/communities/{open_c['id']}/requests/").json()
    assert [p["user"]["full_name"] for p in pending] == [student_user.full_name]
    listed = {c["id"]: c for c in admin.get("/api/v1/community/communities/").json()}
    assert listed[open_c["id"]]["pending_count"] == 1
    decide = f"/api/v1/community/communities/{open_c['id']}/requests/{student_user.id}/"
    assert admin.post(decide, {"approve": True}, format="json").json() == {"membership_status": "approved"}
    assert admin.post(decide, {"approve": False}, format="json").status_code == 409  # plus en attente
    assert student.post("/api/v1/community/topics/", body, format="json").status_code == 201
    # refus définitif pour un autre étudiant
    other, other_user = login_as("student")
    other.post(join)
    admin.post(f"/api/v1/community/communities/{open_c['id']}/requests/{other_user.id}/", {"approve": False}, format="json")
    assert other.post(join).status_code == 403
    assert other.get(f"/api/v1/community/communities/{open_c['id']}/").json()["membership_status"] == "rejected"
    listing = student.get(f"/api/v1/community/topics/?community={open_c['id']}").json()
    assert listing["count"] == 1

    # communauté fermée : invisible et non rejoignable ; l'admin ajoute le membre par e-mail
    assert all(c["id"] != closed_c["id"] for c in student.get("/api/v1/community/communities/").json())
    assert student.post(f"/api/v1/community/communities/{closed_c['id']}/membership/").status_code in (403, 404)
    secret = admin.post("/api/v1/community/topics/", {"title": "Réunion vendredi", "body": "Ordre du jour",
                                                       "community_id": closed_c["id"]}, format="json").json()
    assert student.get(f"/api/v1/community/topics/{secret['id']}/").status_code == 403
    assert all(t["id"] != secret["id"] for t in student.get("/api/v1/community/topics/").json()["results"])
    assert admin.post(f"/api/v1/community/communities/{closed_c['id']}/members/", {"email": "eleve@example.com"},
                      format="json").status_code == 201
    assert student.get(f"/api/v1/community/topics/{secret['id']}/").status_code == 200
    assert len(student.get(f"/api/v1/community/communities/{closed_c['id']}/members/").json()) == 2

    # archivage : plus de nouvelles publications ; suppression refusée tant qu'il y a des sujets
    assert admin.put(f"/api/v1/community/communities/{open_c['id']}/",
                     {"name": "Python L1", "archived": True}, format="json").json()["archived"]
    assert student.post("/api/v1/community/topics/", body, format="json").status_code == 409
    assert admin.delete(f"/api/v1/community/communities/{open_c['id']}/").status_code == 409
    empty = admin.post("/api/v1/community/communities/", {"name": "Vide"}, format="json").json()
    assert admin.delete(f"/api/v1/community/communities/{empty['id']}/").status_code == 204


def test_community_manager_and_image(login_as) -> None:  # type: ignore[no-untyped-def]
    import base64
    import io

    from PIL import Image

    admin, _ = login_as("admin")
    prof, _ = login_as("mentor", email="resp@example.com")
    c = admin.post("/api/v1/community/communities/", {"name": "Robotique", "manager_email": "resp@example.com"},
                   format="json").json()
    assert c["manager"]["full_name"] and c["member_count"] == 2  # créateur + responsable
    assert admin.post("/api/v1/community/communities/", {"name": "X1", "manager_email": "inconnu@example.com"},
                      format="json").status_code == 400
    buf = io.BytesIO()
    Image.new("RGB", (300, 200), (10, 20, 200)).save(buf, format="PNG")
    url = f"/api/v1/community/communities/{c['id']}/image/"
    data = {"image": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}
    assert prof.put(url, data, format="json").status_code == 403  # seul l'admin gère la communauté
    assert admin.put(url, data, format="json").status_code == 204
    img = prof.get(url)
    assert img.status_code == 200 and img["Content-Type"] == "image/webp"
    assert admin.get(f"/api/v1/community/communities/{c['id']}/").json()["image_version"] == 1
