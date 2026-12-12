import os
from dotenv import load_dotenv
load_dotenv()
from typing import List
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document

class VectorStoreManager:
    def __init__(self, persist_directory: str = "vector_db"):
        self.persist_directory = persist_directory
        
        # Use Gemini Embeddings
        if os.environ.get("GOOGLE_API_KEY"):
             from langchain_google_genai import GoogleGenerativeAIEmbeddings
             self.embeddings = GoogleGenerativeAIEmbeddings(model="models/text-embedding-004")
        else:
             # Fallback or Error
             print("Warning: GOOGLE_API_KEY not found. Using FastEmbed as fallback.")
             from langchain_community.embeddings import FastEmbedEmbeddings
             self.embeddings = FastEmbedEmbeddings(model_name="BAAI/bge-small-en-v1.5")

        self.vector_store = Chroma(
            persist_directory=self.persist_directory,
            embedding_function=self.embeddings
        )

    def ingest_documents(self, documents: List[Document]):
        """Adds documents to the vector store."""
        if not documents:
            print("No documents to ingest.")
            return
            
        print(f"Ingesting {len(documents)} documents into ChromaDB...")
        # Chroma handles batching automatically, but for very large datasets we might want to chunk
        self.vector_store.add_documents(documents)
        print("Ingestion complete.")

    def query(self, query_text: str, k: int = 3):
        """Searches the vector store for relevant documents."""
        print(f"Querying for: '{query_text}'")
        results = self.vector_store.similarity_search(query_text, k=k)
        return results

if __name__ == "__main__":
    # Test run
    # 1. Load data
    from data_processor import NBEDataProcessor
    processor = NBEDataProcessor("data_nbe")
    docs = processor.load_data()
    
    # 2. Ingest
    manager = VectorStoreManager()
    manager.ingest_documents(docs)
    
    # 3. Test Query
    results = manager.query("What is the interest rate for 3 year certificates?")
    print("\n--- Query Results ---")
    for i, doc in enumerate(results):
        print(f"\nResult {i+1}:")
        print(doc.page_content[:300] + "...")
