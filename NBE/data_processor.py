import json
import os
from typing import List, Dict, Any
from langchain_core.documents import Document

class NBEDataProcessor:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir

    def load_data(self) -> List[Document]:
        """Loads all JSON files from the data directory and converts them to Documents."""
        documents = []
        for filename in os.listdir(self.data_dir):
            if filename.endswith(".json"):
                file_path = os.path.join(self.data_dir, filename)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        
                    # Handle both list of items and single item (though scraper usually outputs list)
                    if isinstance(data, list):
                        for item in data:
                            documents.extend(self._process_item(item, source_file=filename))
                    elif isinstance(data, dict):
                        documents.extend(self._process_item(data, source_file=filename))
                        
                except Exception as e:
                    print(f"Error processing file {filename}: {e}")
        
        return documents

    def _process_item(self, item: Dict[str, Any], source_file: str, parent_context: str = "") -> List[Document]:
        """Recursively processes an item and its children."""
        docs = []
        
        product_name = item.get("product_name", "Unknown Product")
        summary = item.get("summary_raw", "")
        
        # Build the context string
        # If there's a parent context, prepend it to give the model hierarchy info
        current_context = f"{parent_context} > {product_name}" if parent_context else product_name
        
        # 1. Create a document for the current item if it has meaningful content
        content_parts = [f"Product: {current_context}"]
        
        if summary:
            content_parts.append(f"Summary: {summary}")
            
        # Add details if present
        details = item.get("details", {})
        if details:
            full_text = details.get("full_text", "")
            if full_text:
                content_parts.append(f"Details: {full_text}")
            
            # Format tables
            tables = details.get("tables", [])
            if tables:
                content_parts.append("Tables:")
                for table in tables:
                    # Table is a list of dicts
                    if isinstance(table, list):
                        for row in table:
                            row_str = " | ".join([f"{k}: {v}" for k, v in row.items()])
                            content_parts.append(f"- {row_str}")

        # Combine content
        page_content = "\n\n".join(content_parts)
        
        # Create Document
        metadata = {
            "source": source_file,
            "product_name": product_name,
            "category": source_file.replace(".json", "").replace("_", " "),
            "url": details.get("url", "") if details else ""
        }
        
        docs.append(Document(page_content=page_content, metadata=metadata))
        
        # 2. Process Children Recursively
        children = item.get("children", [])
        for child in children:
            docs.extend(self._process_item(child, source_file, parent_context=current_context))
            
        return docs

if __name__ == "__main__":
    # Test run
    processor = NBEDataProcessor("data_nbe")
    docs = processor.load_data()
    print(f"Processed {len(docs)} documents.")
    if len(docs) > 0:
        print("\n--- Sample Document ---")
        print(docs[0].page_content[:500])
        print("\n--- Metadata ---")
        print(docs[0].metadata)
