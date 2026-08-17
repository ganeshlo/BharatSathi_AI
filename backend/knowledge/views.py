from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from schemes.models import GovernmentSource
from schemes.serializers import SourceSerializer
from .models import AuditLog, Document
from .serializers import ChunkSerializer, DocumentSerializer
from .services import process_document

class SourceDetail(generics.RetrieveAPIView):
    queryset, serializer_class, permission_classes = GovernmentSource.objects.all(), SourceSerializer, [permissions.AllowAny]
class AdminDocumentListCreate(generics.ListCreateAPIView):
    queryset, serializer_class, permission_classes = Document.objects.select_related("scheme", "source").order_by("-created_at"), DocumentSerializer, [permissions.IsAdminUser]
    def perform_create(self, serializer):
        doc = serializer.save(uploaded_by=self.request.user)
        AuditLog.objects.create(actor=self.request.user, action="document.upload", object_type="Document", object_id=str(doc.id))
class AdminDocumentProcess(APIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = DocumentSerializer
    def post(self, request, pk):
        doc = process_document(Document.objects.get(pk=pk))
        AuditLog.objects.create(actor=request.user, action="document.process", object_type="Document", object_id=str(doc.id), details={"status": doc.status})
        return Response(DocumentSerializer(doc).data)
class AdminDocumentVerify(APIView):
    permission_classes = [permissions.IsAdminUser]
    serializer_class = DocumentSerializer
    def post(self, request, pk):
        doc = Document.objects.get(pk=pk)
        if doc.status != "PROCESSED": return Response({"detail": "Only processed documents can be verified."}, status=400)
        doc.status, doc.last_verified_date = "VERIFIED", timezone.localdate()
        doc.save(update_fields=["status", "last_verified_date", "updated_at"])
        AuditLog.objects.create(actor=request.user, action="document.verify", object_type="Document", object_id=str(doc.id))
        return Response(DocumentSerializer(doc).data)
class AdminDocumentChunks(generics.ListAPIView):
    serializer_class, permission_classes, pagination_class = ChunkSerializer, [permissions.IsAdminUser], None
    def get_queryset(self): return Document.objects.get(pk=self.kwargs["pk"]).chunks.order_by("chunk_index")
