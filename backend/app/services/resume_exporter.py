import io
import textwrap
from typing import Any

import docx
from docx.shared import Pt, RGBColor

SECTION_TITLES = {
    "summary": "PROFESSIONAL SUMMARY",
    "skills": "CORE COMPETENCIES & SKILLS",
    "experience": "PROFESSIONAL EXPERIENCE",
    "projects": "KEY PROJECTS",
    "education": "EDUCATION",
    "certifications": "CERTIFICATIONS",
}

TEMPLATE_COLORS = {
    "classic_ats": RGBColor(30, 41, 59),
    "modern_minimal": RGBColor(67, 56, 202),
    "executive_compact": RGBColor(6, 95, 70),
}


def _build_section_lines(tailored: dict[str, Any]) -> list[tuple[str, str]]:
    """Return ordered (kind, text) lines for ATS-friendly rendering."""
    lines: list[tuple[str, str]] = []
    name = tailored.get("full_name") or "Candidate"
    lines.append(("name", name))

    contact_parts = [
        p
        for p in [
            tailored.get("email"),
            tailored.get("phone"),
            tailored.get("location"),
            tailored.get("linkedin_url"),
            tailored.get("portfolio_url"),
        ]
        if p
    ]
    if contact_parts:
        lines.append(("contact", " | ".join(contact_parts)))

    section_order = tailored.get("section_order") or [
        "summary",
        "experience",
        "skills",
        "projects",
        "education",
        "certifications",
    ]

    for section in section_order:
        title = SECTION_TITLES.get(section, section.upper())
        if section == "summary" and tailored.get("summary"):
            lines.append(("heading", title))
            lines.append(("body", tailored["summary"]))
        elif section == "skills":
            tech = tailored.get("technical_skills") or []
            soft = tailored.get("soft_skills") or []
            if tech or soft:
                lines.append(("heading", title))
                if tech:
                    lines.append(("body", f"Technical Skills: {', '.join(tech)}"))
                if soft:
                    lines.append(("body", f"Soft Skills: {', '.join(soft)}"))
        elif section == "experience":
            jobs = tailored.get("employment_history") or []
            if jobs:
                lines.append(("heading", title))
                for emp in jobs:
                    end_label = "Present" if emp.get("is_current") else (emp.get("end_date") or "")
                    date_range = " - ".join(
                        p for p in [emp.get("start_date") or "", end_label] if p
                    )
                    header = f"{emp.get('title', '')} | {emp.get('company', '')}"
                    if date_range:
                        header = f"{header} ({date_range})"
                    lines.append(("subheading", header))
                    if emp.get("description"):
                        lines.append(("bullet", emp["description"]))
        elif section == "projects":
            projects = tailored.get("projects") or []
            if projects:
                lines.append(("heading", title))
                for proj in projects:
                    techs = ", ".join(proj.get("technologies") or [])
                    header = proj.get("name") or "Project"
                    if techs:
                        header = f"{header} [{techs}]"
                    lines.append(("subheading", header))
                    if proj.get("description"):
                        lines.append(("bullet", proj["description"]))
        elif section == "education":
            edu_list = tailored.get("education") or []
            if edu_list:
                lines.append(("heading", title))
                for edu in edu_list:
                    years = ""
                    if edu.get("start_year") or edu.get("end_year"):
                        years = f" ({edu.get('start_year') or ''} - {edu.get('end_year') or ''})"
                    field = f" in {edu['field_of_study']}" if edu.get("field_of_study") else ""
                    lines.append(
                        (
                            "body",
                            f"{edu.get('degree', '')}{field} - {edu.get('institution', '')}{years}",
                        )
                    )
        elif section == "certifications":
            certs = tailored.get("certifications") or []
            if certs:
                lines.append(("heading", title))
                for cert in certs:
                    issuer = f" - {cert['issuer']}" if cert.get("issuer") else ""
                    issued = f" ({cert['issued_date']})" if cert.get("issued_date") else ""
                    lines.append(("bullet", f"{cert.get('name', '')}{issuer}{issued}"))

    return lines


def generate_resume_docx(tailored: dict[str, Any], template_id: str = "classic_ats") -> bytes:
    """Generate an ATS-optimized DOCX resume in memory."""
    doc = docx.Document()
    accent_color = TEMPLATE_COLORS.get(template_id, TEMPLATE_COLORS["classic_ats"])
    lines = _build_section_lines(tailored)

    for kind, text in lines:
        if kind == "name":
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(18)
            run.font.color.rgb = accent_color
        elif kind == "contact":
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.font.size = Pt(9.5)
        elif kind == "heading":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(11.5)
            run.font.color.rgb = accent_color
        elif kind == "subheading":
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(1)
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(10.5)
        elif kind == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            run = p.add_run(text)
            run.font.size = Pt(10)
        else:
            p = doc.add_paragraph()
            run = p.add_run(text)
            run.font.size = Pt(10)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def generate_resume_pdf(tailored: dict[str, Any], template_id: str = "classic_ats") -> bytes:
    """Generate a valid, ATS-extractable PDF 1.4 document in pure Python."""
    lines = _build_section_lines(tailored)

    # Build wrapped page commands (Letter: 612 x 792)
    pages_ops: list[list[str]] = [[]]
    y = 748
    left_margin = 50

    def ensure_space(needed: int) -> None:
        nonlocal y
        if y - needed < 54:
            pages_ops.append([])
            y = 748

    for kind, text in lines:
        if kind == "name":
            ensure_space(26)
            pages_ops[-1].append(
                f"BT /F2 17 Tf {left_margin} {y} Td ({_pdf_escape(text)}) Tj ET"
            )
            y -= 22
        elif kind == "contact":
            for wrapped in textwrap.wrap(text, width=88) or [text]:
                ensure_space(14)
                pages_ops[-1].append(
                    f"BT /F1 9.5 Tf {left_margin} {y} Td ({_pdf_escape(wrapped)}) Tj ET"
                )
                y -= 13
            y -= 4
        elif kind == "heading":
            y -= 6
            ensure_space(22)
            pages_ops[-1].append(
                f"BT /F2 11 Tf {left_margin} {y} Td ({_pdf_escape(text)}) Tj ET"
            )
            y -= 5
            pages_ops[-1].append(
                f"0.7 w {left_margin} {y} m 562 {y} l S"
            )
            y -= 13
        elif kind == "subheading":
            ensure_space(16)
            for wrapped in textwrap.wrap(text, width=82) or [text]:
                ensure_space(14)
                pages_ops[-1].append(
                    f"BT /F2 10 Tf {left_margin} {y} Td ({_pdf_escape(wrapped)}) Tj ET"
                )
                y -= 13
        elif kind == "bullet":
            wrapped_lines = textwrap.wrap(text, width=82) or [text]
            for idx, wrapped in enumerate(wrapped_lines):
                ensure_space(14)
                prefix = "- " if idx == 0 else "  "
                pages_ops[-1].append(
                    f"BT /F1 10 Tf {left_margin + 8} {y} Td ({_pdf_escape(prefix + wrapped)}) Tj ET"
                )
                y -= 13
        else:
            for wrapped in textwrap.wrap(text, width=86) or [text]:
                ensure_space(14)
                pages_ops[-1].append(
                    f"BT /F1 10 Tf {left_margin} {y} Td ({_pdf_escape(wrapped)}) Tj ET"
                )
                y -= 13

    # Assemble PDF objects
    # 1: Catalog, 2: Pages, 3: Font F1 (Helvetica), 4: Font F2 (Helvetica-Bold)
    # 5+: Page & Content stream pairs
    objects: list[bytes] = []
    num_pages = len(pages_ops)
    page_obj_ids = [5 + i * 2 for i in range(num_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    for i, ops in enumerate(pages_ops):
        page_id = 5 + i * 2
        content_id = page_id + 1
        stream_bytes = "\n".join(ops).encode("latin-1", errors="replace")
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        content_obj = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_obj)

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for idx, obj_bytes in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj_bytes)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))

    out.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out)
