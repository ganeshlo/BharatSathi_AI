from django.urls import path
from .views import AdminDocumentChunks, AdminDocumentListCreate, AdminDocumentProcess, AdminDocumentVerify, SourceDetail
urlpatterns = [path("sources/<int:pk>/", SourceDetail.as_view()), path("admin/documents/", AdminDocumentListCreate.as_view()),
 path("admin/documents/<int:pk>/process/", AdminDocumentProcess.as_view()), path("admin/documents/<int:pk>/verify/", AdminDocumentVerify.as_view()),
 path("admin/documents/<int:pk>/chunks/", AdminDocumentChunks.as_view())]
