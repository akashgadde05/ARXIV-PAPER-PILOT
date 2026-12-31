import io
import re
from typing import List, Dict, Any, Optional
from pypdf import PdfReader
import logging

logger = logging.getLogger("researchai.rag.pdf")

SECTION_PATTERNS = [
    r"^(?:[I|V|X\d]+\.?\s*)?(abstract)",
    r"^(?:[I|V|X\d]+\.?\s*)?(introduction)",
    r"^(?:[I|V|X\d]+\.?\s*)?(related\s+work|background)",
    r"^(?:[I|V|X\d]+\.?\s*)?(methodology|method|proposed\s+approach|architecture)",
    r"^(?:[I|V|X\d]+\.?\s*)?(experiments|experimental\s+setup|evaluation)",
    r"^(?:[I|V|X\d]+\.?\s*)?(results|discussion|findings)",
    r"^(?:[I|V|X\d]+\.?\s*)?(limitations|threats\s+to\s+validity)",
    r"^(?:[I|V|X\d]+\.?\s*)?(conclusion|concluding\s+remarks)",
    r"^(?:[I|V|X\d]+\.?\s*)?(references|bibliography)"
]

def detect_section_header(line: str) -> Optional[str]:
    cleaned = line.strip().lower()
    if len(cleaned) > 50:
        return None
    for pattern in SECTION_PATTERNS:
        match = re.match(pattern, cleaned, re.IGNORECASE)
        if match:
            matched_group = [g for g in match.groups() if g]
            if matched_group:
                return matched_group[0].title()
    return None

class PDFParser:
    @staticmethod
    def extract_from_bytes(pdf_bytes: bytes) -> List[Dict[str, Any]]:
        """
        Parses PDF bytes and returns structured pages with sections.
        Returns:
            List of dicts: {"page_number": int, "text": str, "sections": List[dict]}
        """
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages_data = []
        current_section = "General"

        for page_idx, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            lines = page_text.splitlines()
            cleaned_lines = []
            sections_on_page = []

            for line in lines:
                stripped = line.strip()
                if not stripped:
                    continue
                header = detect_section_header(stripped)
                if header:
                    current_section = header
                    sections_on_page.append({"section": current_section, "header_line": stripped})
                cleaned_lines.append(stripped)

            clean_page_text = " ".join(cleaned_lines)
            pages_data.append({
                "page_number": page_idx + 1,
                "text": clean_page_text,
                "active_section": current_section,
                "sections_found": sections_on_page
            })

        return pages_data
