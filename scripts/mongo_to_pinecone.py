import re
import json
from pymongo import MongoClient
from chains.rag_chain import vector_store
from config import settings
from langchain.schema import Document

def sanitize_text(text: str, max_len: int = 1000) -> str:
    # collapse whitespace/newlines, clip to max_len
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:max_len]


# ── Setup clients ──────────────────────────────────────────────────────────────
# MongoDB
mongo = MongoClient(settings.MONGO_URI)
collection = mongo[settings.MONGO_DB][settings.MONGO_COLL]


# ── Migration ──────────────────────────────────────────────────────────────────
def migrate():
    batch = []
    for rec in collection.find({}):
        question = rec.get("question", "").strip()
        answer = rec.get("answer", "").strip()
        query = rec.get("query", "").strip()
        if not question or not answer or not query:
            continue

        # Combine Q/A into one document
        content = f"Q: {question}\nA: {answer}"
        content = sanitize_text(content)

        metadata = {
            "mongo_id": str(rec.get("_id")),
            "query": rec.get("query", ""),
            "followup": json.dumps(rec.get("followup", [])),
        }

        batch.append(Document(page_content=content, metadata=metadata))

        # Flush in batches
        if len(batch) >= settings.BATCH_SIZE:
            vector_store.add_documents(batch)
            print(f"Upserted batch of {len(batch)} docs")
            batch.clear()

    # Final batch
    if batch:
        vector_store.add_documents(batch)
        print(f"Upserted final batch of {len(batch)} docs")
