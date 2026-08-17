from django.urls import path
from .views import EligibilityCheck
urlpatterns = [path("check/", EligibilityCheck.as_view())]

