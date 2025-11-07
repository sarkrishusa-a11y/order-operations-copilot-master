from dotenv import load_dotenv
import os

load_dotenv()

class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    CHAT_GPT_MODEL_NAME: str = os.getenv("CHAT_GPT_MODEL_NAME", "")
    PINECONE_API_KEY: str = os.getenv("PINECONE_API_KEY", "")
    PINECONE_INDEX: str = os.getenv("PINECONE_INDEX", "")
    MONGO_URI = os.getenv("MONGO_URI", "")
    MONGO_DB = os.getenv("MONGO_DB", "")
    MONGO_COLL = os.getenv("MONGO_COLL", "")
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", 100))
    JWT_SECRET=os.getenv("JWT_SECRET", "")
    PG_MCP_URL=os.getenv("PG_MCP_URL", "")
    ROW_LIMIT=int(os.getenv("ROW_LIMIT", 200))
    

settings = Settings()