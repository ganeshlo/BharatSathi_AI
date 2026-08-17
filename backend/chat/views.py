from django.utils import timezone
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Citation, Conversation, Message, MessageScheme
from .serializers import ChatRequestSerializer, ConversationSerializer, MessageSerializer
from .services import build_answer

class ChatView(APIView):
    serializer_class = ChatRequestSerializer
    def post(self, request):
        question = str(request.data.get("message", "")).strip()
        if not question: return Response({"detail": "message is required"}, status=400)
        language = request.data.get("language", request.user.profile.language)
        conversation_id = request.data.get("conversation_id")
        edit_message_id = request.data.get("edit_message_id")
        user_message = None
        if edit_message_id:
            user_message = Message.objects.filter(id=edit_message_id, role="user", conversation__user=request.user).select_related("conversation").first()
            if not user_message:
                return Response({"detail": "Editable user message was not found."}, status=404)
            conversation = user_message.conversation
            conversation.messages.filter(id__gt=user_message.id).delete()
            user_message.content = question
            user_message.save(update_fields=["content"])
            if not conversation.messages.filter(role="user", id__lt=user_message.id).exists():
                conversation.title = question[:80]
                conversation.save(update_fields=["title", "updated_at"])
        else:
            conversation = (Conversation.objects.filter(id=conversation_id, user=request.user).first() if conversation_id else None)
            if not conversation:
                conversation = Conversation.objects.create(user=request.user, title=question[:80], language=language)
        prior_schemes = []
        previous_answers = conversation.messages.filter(role="assistant")
        if user_message:
            previous_answers = previous_answers.filter(id__lt=user_message.id)
        previous_answer = previous_answers.order_by("-id").first()
        if previous_answer:
            prior_schemes = [match.scheme for match in previous_answer.scheme_matches.select_related("scheme").order_by("-relevance")]
            if not prior_schemes:
                prior_schemes = list(dict.fromkeys(
                    citation.chunk.document.scheme
                    for citation in previous_answer.citations.select_related("chunk__document__scheme")
                    if citation.chunk_id and citation.chunk.document.scheme_id
                ))
        if not user_message:
            user_message = Message.objects.create(conversation=conversation, role="user", content=question)
        profile = request.user.profile
        citizen_profile = {field: getattr(profile, field) for field in ["state", "age", "occupation", "education", "annual_income", "category", "gender"]}
        answer, matches, web_sources = build_answer(question, language, prior_schemes, citizen_profile)
        assistant = Message.objects.create(conversation=conversation, role="assistant", content=answer)
        saved_schemes = set()
        for relevance, chunk in matches:
            if chunk.document.scheme_id and chunk.document.scheme_id not in saved_schemes:
                MessageScheme.objects.create(message=assistant, scheme_id=chunk.document.scheme_id, relevance=relevance)
                saved_schemes.add(chunk.document.scheme_id)
        for i, (_, chunk) in enumerate(matches):
            Citation.objects.create(message=assistant, chunk=chunk, label=f"[{i+1}] {chunk.document.title}, page {chunk.page_number}", quote=chunk.content[:280])
        for i, source in enumerate(web_sources):
            Citation.objects.create(message=assistant, label=f"[W{i+1}] {source['title']}"[:250], quote=source["content"][:280],
                                    url=source["url"], source_title=source["title"][:300], retrieved_at=timezone.now())
        conversation.save(update_fields=["updated_at"])
        return Response({"conversation_id": conversation.id, "user_message": MessageSerializer(user_message).data,
                         "message": MessageSerializer(assistant).data})

class ConversationList(generics.ListAPIView):
    serializer_class = ConversationSerializer
    def get_queryset(self): return Conversation.objects.filter(user=self.request.user).order_by("-updated_at")
class ConversationDetail(generics.RetrieveDestroyAPIView):
    serializer_class = ConversationSerializer
    def get_queryset(self): return Conversation.objects.filter(user=self.request.user)
