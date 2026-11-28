import os
import re
import uuid
import fitz
import chromadb

os.makedirs("./storage/chroma_db", exist_ok=True)
os.makedirs("./storage/uploads", exist_ok=True)

chroma_client = chromadb.PersistentClient(path="./storage/chroma_db")
collection = chroma_client.get_or_create_collection(name="student_materials")


def _detect_heading(text: str) -> str:
    for line in text.splitlines():
        cleaned = line.strip()
        if 3 <= len(cleaned) <= 80 and not cleaned.endswith("."):
            return cleaned
    return "General Section"


def extract_chunks_with_metadata(file_path: str, filename: str, doc_type: str, user_id: int) -> list[dict]:
    ext = os.path.splitext(filename)[1].lower()
    pages = []

    if ext == ".pdf":
        doc = fitz.open(file_path)
        for page_num in range(len(doc)):
            page_text = doc[page_num].get_text("text").strip()
            if page_text:
                pages.append((page_num + 1, page_text))
        doc.close()
    else:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read().strip()
        if raw:
            sections = re.split(r"\n{3,}", raw)
            for idx, section in enumerate(sections):
                cleaned = section.strip()
                if cleaned:
                    pages.append((idx + 1, cleaned))

    chunks = []
    chunk_size = 650
    step = 550

    for page_num, text in pages:
        heading = _detect_heading(text)
        for i in range(0, len(text), step):
            chunk_text = text[i : i + chunk_size].strip()
            if len(chunk_text) < 25:
                continue
            chunks.append(
                {
                    "text": chunk_text,
                    "metadata": {
                        "user_id": int(user_id),
                        "filename": filename,
                        "doc_type": doc_type,
                        "page": int(page_num),
                        "section_heading": heading,
                    },
                }
            )

    return chunks


def store_chunks_in_vector_db(chunks: list[dict]) -> int:
    if not chunks:
        return 0

    ids = [str(uuid.uuid4()) for _ in chunks]
    documents = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    collection.add(ids=ids, documents=documents, metadatas=metadatas)
    return len(chunks)


def delete_user_document_chunks(user_id: int, filename: str) -> None:
    existing = collection.get(
        where={"$and": [{"user_id": int(user_id)}, {"filename": filename}]}
    )
    if existing and existing.get("ids"):
        collection.delete(ids=existing["ids"])