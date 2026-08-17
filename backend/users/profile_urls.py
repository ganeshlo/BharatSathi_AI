from django.urls import path
from .views import DeleteMyAccount, MeView, ProfileView, UserDataExport
urlpatterns = [
    path("me/", MeView.as_view()), path("profile/", ProfileView.as_view()),
    path("export/", UserDataExport.as_view()), path("delete-account/", DeleteMyAccount.as_view()),
]
