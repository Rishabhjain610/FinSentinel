# re: Regex library — PDF text mein "Section 12" ya "Chapter IV" jaisi headings dhundhne ke liye
import re
# fitz (PyMuPDF): PDF file ke bytes ko khol kar har page ka text padhne ke liye
import pymupdf as fitz
# RecursiveCharacterTextSplitter: text ko paragraph/sentence boundary par smart chunks mein todne ke liye (beech word se nahi todta)
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Regex pattern: "Section 12", "Section 12.1", ya "Chapter IV" jaisi headings pakadta hai (case-insensitive)
SECTION_PATTERN = re.compile(r"(Section\s+\d+[\w.-]*|Chapter\s+[IVX\d]+)", re.IGNORECASE)


def parse_pdf_into_chunks(
    pdf_bytes: bytes,
    doc_name: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> list[dict]:
    # Uploaded PDF ke bytes ko memory mein open kiya (disk par save kiye bina)
    pdf = fitz.open(stream=pdf_bytes, filetype="pdf")

    # Text splitter setup:
    # - chunk_size=800: har chunk max ~800 characters ka hoga
    # - chunk_overlap=150: pichle chunk ke last 150 chars agle chunk mein repeat honge taaki context na tute
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    chunks = []
    current_section = "General"  # Jab tak koi Section heading na mile, default "General" rakho

    # Har page par loop chalao (page_num 1 se start hoga)
    for page_num, page in enumerate(pdf, start=1):
        # fitz ke page se plain text nikal kar extra spaces/newlines trim kiye
        text = page.get_text("text").strip()
        if not text:
            continue  # Agar page khali hai toh skip karo

        # Check karo is page par koi naya Section/Chapter heading dikha kya
        match = SECTION_PATTERN.search(text)
        if match:
            current_section = match.group(1)  # Pehla matched group (e.g. "Section 12") save karo

        # Page ke text ko smart chunks mein split karke metadata ke saath list mein add karo
        for piece in splitter.split_text(text):
            chunks.append({
                "doc_name": doc_name,        # Kis PDF file se aaya (e.g. "RBI_KYC.pdf")
                "page_num": page_num,        # Kis page number par hai
                "section": current_section,  # Kis section ke andar hai (SAR citations ke liye!)
                "text": piece,               # Actual chunk text
            })

    # Poori PDF ke saare pages process hone ke baad final chunks list return karo
    return chunks
