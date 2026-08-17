from django.urls import path
from .views import SchemeDetail, SchemeList, SchemeSearch
urlpatterns = [path("", SchemeList.as_view()), path("search/", SchemeSearch.as_view()), path("<int:pk>/", SchemeDetail.as_view())]

