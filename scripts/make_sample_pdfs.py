"""Creates SYNTHETIC demo PDFs so the pipeline can be tested before real reports are downloaded.
Numbers are made up. Replace with real annual reports in data/reports/ for the demo."""
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

OUT = Path(__file__).resolve().parent.parent / "data" / "reports"
S = getSampleStyleSheet()["BodyText"]
DATA = {
 "TCS_AR_FY25.pdf": ("TCS", 240000, 24.3, 610000, 13.1, "agentic AI platform"),
 "Infosys_AR_FY25.pdf": ("Infosys", 160000, 21.1, 320000, 14.1, "Infosys Topaz"),
 "HCLTech_AR_FY25.pdf": ("HCLTech", 115000, 18.3, 220000, 12.9, "AI Force"),
}
for fn, (c, rev, opm, hc, attr, ai) in DATA.items():
    pages = [
      f"{c} Annual Report 2024-25 (SYNTHETIC DEMO). Letter to shareholders. We remain focused on clients.",
      f"Financial performance. Revenue from operations for FY2024-25 was Rs. {rev:,} crore on a consolidated basis. "
      f"Operating margin for the year was {opm}%. Net profit grew during the year.",
      f"Human capital. Total employees as on March 31, 2025 were {hc:,}. "
      f"Attrition rate (last twelve months, IT services) was {attr}% for FY2024-25.",
      f"Technology and AI. During the year {c} invested in generative AI through {ai}, "
      f"training employees in AI skills and building AI solutions for clients.",
      f"Risk management. Key risks include currency fluctuation, cybersecurity, client concentration "
      f"and regulatory changes in immigration policy.",
    ]
    story = []
    for p in pages:
        story += [Paragraph(p, S), PageBreak()]
    SimpleDocTemplate(str(OUT / fn), pagesize=A4).build(story[:-1])
    print("wrote", fn)
