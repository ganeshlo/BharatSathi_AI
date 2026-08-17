from rest_framework.response import Response
from rest_framework.views import APIView
from schemes.models import Scheme
from schemes.serializers import SchemeSerializer
from .serializers import EligibilityRequestSerializer
from .services import assess_scheme, enrich_recommendation

class EligibilityCheck(APIView):
    serializer_class = EligibilityRequestSerializer
    def post(self, request):
        serializer = EligibilityRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        profile = serializer.validated_data
        results = []
        for scheme in Scheme.objects.filter(status="ACTIVE").prefetch_related("eligibility_rules").select_related("source", "category"):
            result = enrich_recommendation(assess_scheme(scheme, profile), profile)
            result["scheme"] = SchemeSerializer(scheme).data
            results.append(result)
        order = {"POTENTIALLY_ELIGIBLE": 0, "MORE_INFORMATION_REQUIRED": 1, "DOES_NOT_APPEAR_ELIGIBLE": 2}
        results.sort(key=lambda x: (order[x["status"]], -x["match_score"]))
        supplied = [field for field, value in profile.items() if value not in (None, "")]
        return Response({"results": results, "profile_fields_used": supplied,
                         "disclaimer": "Match scores organize verified information; they are not eligibility probabilities or official government decisions."})
