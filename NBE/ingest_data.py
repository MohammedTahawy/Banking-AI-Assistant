import os
import json
from dotenv import load_dotenv

load_dotenv()
from langchain_community.document_loaders import JSONLoader
from langchain.docstore.document import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

def load_documents_from_folder(folder_path):
    documents = []
    for filename in os.listdir(folder_path):
        if filename.endswith(".json"):
            file_path = os.path.join(folder_path, filename)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                # Handle list of items
                if isinstance(data, list):
                    for item in data:
                        doc = create_document_from_item(item, filename)
                        if doc:
                            documents.append(doc)
                elif isinstance(data, dict):
                     doc = create_document_from_item(data, filename)
                     if doc:
                         documents.append(doc)
                         
            except Exception as e:
                print(f"Error loading {filename}: {e}")
    return documents

def create_document_from_item(item, source_file):
    """Converts a JSON item into a LangChain Document."""
    product_name = item.get("product_name", "Unknown Product")
    summary = item.get("summary_raw", "")
    
    # Construct content
    content = f"Product: {product_name}\n"
    if summary:
        content += f"Summary: {summary}\n"
        
    if "details" in item and item["details"]:
        details = item["details"]
        if "full_text" in details:
             content += f"Details: {details['full_text']}\n"
        
        if "tables" in details and details["tables"]:
            content += "Tables:\n"
            for table in details["tables"]:
                # Convert list of dicts to string representation
                for row in table:
                    row_str = ", ".join([f"{k}: {v}" for k, v in row.items()])
                    content += f"- {row_str}\n"

    # Add metadata
    metadata = {
        "source": source_file,
        "product_name": product_name,
        "url": item.get("details", {}).get("url", "")
    }
    
    return Document(page_content=content, metadata=metadata)

def main():
    data_folder = "data_nbe_clean"
    persist_directory = "vector_db"
    
    print("Loading documents...")
    documents = load_documents_from_folder(data_folder)
    print(f"Loaded {len(documents)} documents.")
    
    # Prioritize Credit Cards
    documents.sort(key=lambda x: 0 if "Credit_Cards" in x.metadata.get("source", "") else 1)
    
    print("Splitting documents...")
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )
    texts = text_splitter.split_documents(documents)
    print(f"Split into {len(texts)} chunks.")
    
    import time
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    print("Initializing Gemini Embeddings...")
    if "GOOGLE_API_KEY" not in os.environ:
        print("Error: GOOGLE_API_KEY environment variable not set.")
        return
    embeddings = GoogleGenerativeAIEmbeddings(model="models/text-embedding-004")
    print("Gemini Embeddings initialized.")
    
    print("Creating vector database...")
    
    # Initialize Chroma
    if os.path.exists(persist_directory):
        vectordb = Chroma(embedding_function=embeddings, persist_directory=persist_directory)
    else:
        vectordb = Chroma(embedding_function=embeddings, persist_directory=persist_directory)

    # Batch processing to avoid hitting rate limits
    batch_size = 5  # Smaller batch size for free tier
    total_texts = len(texts)
    
    print(f"Processing {total_texts} chunks in batches of {batch_size}...")
    
    for i in range(0, total_texts, batch_size):
        batch = texts[i:i + batch_size]
        print(f"Adding batch {i//batch_size + 1}/{(total_texts + batch_size - 1)//batch_size}...")
        try:
            vectordb.add_documents(batch)
            # Sleep to respect rate limits (e.g., 15 RPM)
            # 5 docs per batch, sleep 20 seconds -> ~3 batches/min -> ~15 docs/min
            # This is very conservative but safe for free tier
            time.sleep(20) 
        except Exception as e:
            print(f"Error adding batch {i}: {e}")
            print("Sleeping for 60 seconds before retrying...")
            time.sleep(60) # Longer sleep on error
            
    print(f"Vector database created/updated at {persist_directory}")

if __name__ == "__main__":
    main()
