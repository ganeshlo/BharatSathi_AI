from pathlib import Path
import argparse
import re
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description="Build a styled BharatSathi PDF from Markdown.")
parser.add_argument("--source", default="docs/BharatSathi_AI_Project_Notes.md")
parser.add_argument("--target", default="docs/BharatSathi_AI_Project_Notes.pdf")
parser.add_argument("--title", default="BharatSathi AI Project and Build Notes")
parser.add_argument("--footer", default="BharatSathi AI — Project & Build Notes")
args = parser.parse_args()
source = ROOT / args.source
target = ROOT / args.target
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="TitleCustom", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=25, leading=31, textColor=colors.HexColor("#176B4D"), alignment=TA_CENTER, spaceAfter=12))
styles.add(ParagraphStyle(name="H2Custom", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=15, leading=19, textColor=colors.HexColor("#174F3C"), spaceBefore=12, spaceAfter=7))
styles.add(ParagraphStyle(name="BodyCustom", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.4, leading=14, textColor=colors.HexColor("#263B33"), spaceAfter=7))
styles.add(ParagraphStyle(name="QuestionCustom", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=10.2, leading=14.5, textColor=colors.HexColor("#174F3C"), backColor=colors.HexColor("#EAF4EF"), borderColor=colors.HexColor("#C7DDD2"), borderWidth=.6, borderPadding=6, spaceBefore=8, spaceAfter=5))
styles.add(ParagraphStyle(name="AnswerCustom", parent=styles["BodyCustom"], leftIndent=7, borderColor=colors.HexColor("#DCE8E2"), borderWidth=0, borderPadding=3, spaceAfter=9))
styles.add(ParagraphStyle(name="FlowCustom", parent=styles["BodyCustom"], fontName="Courier", fontSize=8.4, leading=12.5, textColor=colors.HexColor("#24483A"), backColor=colors.HexColor("#F3F7F5"), borderPadding=7, spaceBefore=3, spaceAfter=7))

def footer(canvas, doc):
    canvas.saveState(); canvas.setStrokeColor(colors.HexColor("#D9E5DF")); canvas.line(20*mm, 15*mm, 190*mm, 15*mm)
    canvas.setFont("Helvetica", 8); canvas.setFillColor(colors.HexColor("#65736D")); canvas.drawString(20*mm, 10*mm, args.footer)
    canvas.drawRightString(190*mm, 10*mm, f"Page {doc.page}"); canvas.restoreState()

lines = source.read_text(encoding="utf-8").splitlines()
story = []
for line in lines:
    line = line.strip()
    if not line: story.append(Spacer(1, 3)); continue
    safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"`(.+?)`", r'<font name="Courier">\1</font>', safe)
    if line.startswith("# "): story.append(Spacer(1, 28*mm)); story.append(Paragraph(safe[2:], styles["TitleCustom"]))
    elif line.startswith("## "): story.append(Paragraph(safe[3:], styles["Heading1"])); story.append(Spacer(1, 5))
    elif line.startswith("### "): story.append(Paragraph(safe[4:], styles["H2Custom"]))
    elif line == "---": story.append(PageBreak())
    elif line.startswith("Q: "): story.append(Paragraph("Q: " + safe[3:], styles["QuestionCustom"]))
    elif line.startswith("A: "): story.append(Paragraph("A: " + safe[3:], styles["AnswerCustom"]))
    elif line.startswith("FLOW: "): story.append(Paragraph(safe[6:], styles["FlowCustom"]))
    elif line.startswith("- "): story.append(Paragraph("• " + safe[2:], styles["BodyCustom"]))
    else: story.append(Paragraph(safe, styles["BodyCustom"]))

doc = SimpleDocTemplate(str(target), pagesize=A4, rightMargin=20*mm, leftMargin=20*mm, topMargin=18*mm, bottomMargin=20*mm,
                        title=args.title, author="BharatSathi AI Project")
doc.build(story, onFirstPage=footer, onLaterPages=footer)
print(target)
