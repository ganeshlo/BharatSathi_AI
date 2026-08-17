from django.urls import path
from .views import ChatView, ConversationDetail, ConversationList
urlpatterns = [path("chat/", ChatView.as_view()), path("conversations/", ConversationList.as_view()), path("conversations/<int:pk>/", ConversationDetail.as_view())]

