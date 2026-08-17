from django.db.models import Q
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import GovernmentSource, Scheme
from .serializers import SchemeSearchSerializer, SchemeSerializer, SourceSerializer

class SchemeList(generics.ListAPIView):
    serializer_class = SchemeSerializer
    permission_classes = [permissions.AllowAny]
    def get_queryset(self):
        qs = Scheme.objects.filter(status="ACTIVE").select_related("category", "source")
        q, state, category = self.request.query_params.get("q"), self.request.query_params.get("state"), self.request.query_params.get("category")
        if q: qs = qs.filter(Q(name__icontains=q) | Q(summary__icontains=q) | Q(benefits__icontains=q))
        if state: qs = qs.filter(Q(state__iexact=state) | Q(state=""))
        if category: qs = qs.filter(category__slug=category)
        return qs.order_by("name")

class SchemeDetail(generics.RetrieveAPIView):
    queryset = Scheme.objects.filter(status="ACTIVE").select_related("category", "source")
    serializer_class = SchemeSerializer
    permission_classes = [permissions.AllowAny]

class SchemeSearch(APIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = SchemeSearchSerializer
    def post(self, request):
        query = str(request.data.get("query", "")).strip()
        if not query: return Response({"detail": "query is required"}, status=400)
        terms = [x for x in query.split() if len(x) > 2][:8]
        condition = Q()
        for term in terms: condition |= Q(name__icontains=term) | Q(summary__icontains=term) | Q(benefits__icontains=term)
        return Response(SchemeSerializer(Scheme.objects.filter(condition, status="ACTIVE")[:12], many=True).data)

class SourceDetail(generics.RetrieveAPIView):
    queryset, serializer_class, permission_classes = GovernmentSource.objects.all(), SourceSerializer, [permissions.AllowAny]
