from typing import List, Dict, Any

class DocumentChunker:
    def __init__(self, chunk_size_words: int = 150, overlap_words: int = 30):
        self.chunk_size = chunk_size_words
        self.overlap = overlap_words

    def chunk_paper(
        self,
        paper_id: str,
        pages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        chunks = []
        chunk_idx = 0

        for page in pages:
            page_num = page["page_number"]
            section = page.get("active_section", "General")
            text = page.get("text", "")
            words = text.split()

            if not words:
                continue

            start = 0
            while start < len(words):
                end = min(start + self.chunk_size, len(words))
                chunk_words = words[start:end]
                chunk_text = " ".join(chunk_words)

                chunks.append({
                    "chunk_id": f"{paper_id}_p{page_num}_c{chunk_idx}",
                    "paper_id": paper_id,
                    "page_number": page_num,
                    "section": section,
                    "chunk_text": chunk_text,
                    "metadata": {
                        "word_count": len(chunk_words),
                        "start_word": start,
                        "end_word": end
                    }
                })
                chunk_idx += 1
                if end == len(words):
                    break
                start += (self.chunk_size - self.overlap)

        return chunks
