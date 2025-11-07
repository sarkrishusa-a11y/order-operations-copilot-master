# File: chains/rag_chain.py
"""
RAG pipeline helpers using LangChain + Pinecone
- Initializes Pinecone client & index
- Configures LangChain Pinecone vector store
- Provides an async `get_rag_context` for top-K retrieval
"""
from pinecone import Pinecone
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from langchain.schema import Document
from config import settings

# 1) Initialize Pinecone client and index
pc = Pinecone(api_key=settings.PINECONE_API_KEY)
pinecone_index = pc.Index(settings.PINECONE_INDEX)

# 2) Configure LangChain Pinecone vector store
embeddings = OpenAIEmbeddings(
    openai_api_key=settings.OPENAI_API_KEY
)
vector_store = PineconeVectorStore(
    index=pinecone_index,
    embedding=embeddings
)

# 3) Create a retriever for RAG
retriever = vector_store.as_retriever(
    search_kwargs={"k": getattr(settings, "PINECONE_TOP_K", 5)}
)

async def get_rag_context(query: str) -> str:
    """
    Fetch top-K relevant documents from Pinecone and return their combined content.

    Args:
        query: Natural-language query
    Returns:
        String combining the page_content of each retrieved Document separated by two newlines
    """
    # Use LangChain retriever invocation for async support
    docs: list[Document] = await retriever.ainvoke(query)
    return "\n\n".join(doc.page_content for doc in docs)
