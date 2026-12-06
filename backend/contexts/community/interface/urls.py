from django.urls import path

from . import views as v

urlpatterns = [
    path("exercises/<uuid:exercise_id>/messages/", v.ThreadView.as_view(), name="exercise-messages"),
    path("conversations/", v.InboxView.as_view(), name="conversations"),
    path("conversations/unread/", v.UnreadView.as_view(), name="conversations-unread"),
    path("community/topics/", v.TopicListView.as_view(), name="topics"),
    path("community/topics/<uuid:topic_id>/", v.TopicDetailView.as_view(), name="topic"),
    path("community/topics/<uuid:topic_id>/moderate/", v.TopicModerateView.as_view(), name="topic-moderate"),
    path("community/topics/<uuid:topic_id>/solution/", v.TopicSolutionView.as_view(), name="topic-solution"),
    path("community/topics/<uuid:topic_id>/replies/", v.ReplyListView.as_view(), name="topic-replies"),
    path("community/replies/<uuid:reply_id>/", v.ReplyDetailView.as_view(), name="reply"),
    path("community/replies/<uuid:reply_id>/hide/", v.ReplyHideView.as_view(), name="reply-hide"),
]
