import html
from io import BytesIO
from pathlib import Path

from django.http import HttpResponse
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .serializers import ProfileSerializer, RegisterSerializer

class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

class MeView(APIView):
    serializer_class = ProfileSerializer
    def get(self, request):
        return Response({"id": request.user.id, "username": request.user.username, "email": request.user.email,
                         "is_staff": request.user.is_staff, "profile": ProfileSerializer(request.user.profile).data})

class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    def get_object(self): return self.request.user.profile

class UserDataExport(APIView):
    def export_payload(self, request):
        from chat.serializers import ConversationSerializer
        conversations = request.user.conversations.prefetch_related("messages__citations").order_by("created_at")
        return {
            "exported_at": timezone.now(),
            "account": {"username": request.user.username, "email": request.user.email},
            "profile": ProfileSerializer(request.user.profile).data,
            "conversations": ConversationSerializer(conversations, many=True).data,
        }

    def get(self, request):
        payload = self.export_payload(request)
        if request.query_params.get("format") == "json":
            return Response(payload)
        return self.pdf_response(payload)

    def pdf_response(self, payload):
        buffer = BytesIO()
        font_name = "Helvetica"
        for path in [
            Path("/Library/Fonts/Arial Unicode.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]:
            if path.exists():
                try:
                    pdfmetrics.registerFont(TTFont("BharatSathiUnicode", str(path)))
                    font_name = "BharatSathiUnicode"
                    break
                except Exception:
                    continue
        styles = getSampleStyleSheet()
        title = ParagraphStyle("ExportTitle", parent=styles["Title"], fontName=font_name, fontSize=22, leading=28,
                               textColor=colors.HexColor("#176B4D"), spaceAfter=14)
        heading = ParagraphStyle("ExportHeading", parent=styles["Heading2"], fontName=font_name, fontSize=14, leading=19,
                                 textColor=colors.HexColor("#174F3C"), spaceBefore=12, spaceAfter=7)
        body = ParagraphStyle("ExportBody", parent=styles["BodyText"], fontName=font_name, fontSize=9, leading=13,
                              textColor=colors.HexColor("#263B33"), spaceAfter=6)
        meta = ParagraphStyle("ExportMeta", parent=body, fontSize=8, textColor=colors.HexColor("#65736D"))
        story = [Paragraph("BharatSathi AI — My Data Export", title),
                 Paragraph(f"Exported: {html.escape(str(payload['exported_at']))}", meta),
                 Paragraph("Account", heading)]
        for label, value in payload["account"].items():
            story.append(Paragraph(f"<b>{html.escape(label.replace('_', ' ').title())}:</b> {html.escape(str(value or 'Not provided'))}", body))
        story.append(Paragraph("Profile", heading))
        for label, value in payload["profile"].items():
            if label == "updated_at":
                continue
            story.append(Paragraph(f"<b>{html.escape(label.replace('_', ' ').title())}:</b> {html.escape(str(value or 'Not provided'))}", body))
        conversations = payload["conversations"]
        story.extend([Spacer(1, 5 * mm), Paragraph(f"Conversations ({len(conversations)})", heading)])
        if not conversations:
            story.append(Paragraph("No saved conversations.", body))
        for conversation_index, conversation in enumerate(conversations):
            if conversation_index:
                story.append(PageBreak())
            story.append(Paragraph(html.escape(conversation.get("title") or "Conversation"), heading))
            story.append(Paragraph(f"Language: {html.escape(str(conversation.get('language') or ''))} · Created: {html.escape(str(conversation.get('created_at') or ''))}", meta))
            for message in conversation.get("messages", []):
                role = "You" if message.get("role") == "user" else "BharatSathi"
                content = html.escape(str(message.get("content") or "")).replace("\n", "<br/>")
                story.append(Paragraph(f"<b>{role}</b>", body))
                story.append(Paragraph(content, body))
                for citation in message.get("citations", []):
                    source = citation.get("source_url") or citation.get("document_title") or "Verified source"
                    story.append(Paragraph(f"Source: {html.escape(str(source))}", meta))
        story.extend([Spacer(1, 5 * mm), Paragraph("This export contains the account information and conversations stored by BharatSathi at the time shown above.", meta)])

        def footer(canvas, document):
            canvas.saveState()
            canvas.setFont(font_name, 8)
            canvas.setFillColor(colors.HexColor("#65736D"))
            canvas.drawString(18 * mm, 11 * mm, "BharatSathi AI — Personal Data Export")
            canvas.drawRightString(192 * mm, 11 * mm, f"Page {document.page}")
            canvas.restoreState()

        document = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                                     topMargin=18 * mm, bottomMargin=18 * mm, title="BharatSathi AI Personal Data Export")
        document.build(story, onFirstPage=footer, onLaterPages=footer)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="BharatSathi_My_Data.pdf"'
        return response

class DeleteMyAccount(APIView):
    def post(self, request):
        password = str(request.data.get("password", ""))
        if not password or not request.user.check_password(password):
            return Response({"detail": "Current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
        request.user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
