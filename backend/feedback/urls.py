from django.urls import path
from .views import FeedbackCreate
urlpatterns = [path("", FeedbackCreate.as_view())]

