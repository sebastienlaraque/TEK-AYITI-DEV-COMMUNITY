from django.urls import path

from . import views as v

urlpatterns = [
    path("exercises/<uuid:exercise_id>/messages/", v.ThreadView.as_view(), name="exercise-messages"),
    path("conversations/", v.InboxView.as_view(), name="conversations"),
    path("conversations/unread/", v.UnreadView.as_view(), name="conversations-unread"),
    path("community/creation-requests/", v.CommunityCreationRequestListView.as_view(), name="community-creation-requests"),
    path("community/creation-requests/<uuid:community_id>/", v.CommunityCreationRequestDetailView.as_view(),
         name="community-creation-request"),
    path("community/creation-requests/<uuid:community_id>/decision/", v.CommunityCreationDecisionView.as_view(),
         name="community-creation-decision"),
    path("community/communities/", v.CommunityListView.as_view(), name="communities"),
    path("community/communities/<uuid:community_id>/", v.CommunityDetailView.as_view(), name="community"),
    path("community/communities/<uuid:community_id>/membership/", v.CommunityJoinView.as_view(), name="community-join"),
    path("community/communities/<uuid:community_id>/members/", v.CommunityMembersView.as_view(), name="community-members"),
    path("community/communities/<uuid:community_id>/requests/", v.CommunityRequestsView.as_view(), name="community-requests"),
    path("community/communities/<uuid:community_id>/requests/<uuid:user_id>/", v.CommunityDecisionView.as_view(),
         name="community-decision"),
    path("community/communities/<uuid:community_id>/image/", v.CommunityImageView.as_view(), name="community-image"),
    path("community/communities/<uuid:community_id>/members/<uuid:user_id>/", v.CommunityMemberDetailView.as_view(),
         name="community-member"),
    path("community/topics/", v.TopicListView.as_view(), name="topics"),
    path("community/topics/<uuid:topic_id>/", v.TopicDetailView.as_view(), name="topic"),
    path("community/topics/<uuid:topic_id>/moderate/", v.TopicModerateView.as_view(), name="topic-moderate"),
    path("community/topics/<uuid:topic_id>/solution/", v.TopicSolutionView.as_view(), name="topic-solution"),
    path("community/topics/<uuid:topic_id>/replies/", v.ReplyListView.as_view(), name="topic-replies"),
    path("community/replies/<uuid:reply_id>/", v.ReplyDetailView.as_view(), name="reply"),
    path("community/replies/<uuid:reply_id>/hide/", v.ReplyHideView.as_view(), name="reply-hide"),
]
