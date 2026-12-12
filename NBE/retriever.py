from typing import List, Dict, Any
from vector_store import VectorStoreManager
from user_profile import UserProfile

class ProductRetriever:
    def __init__(self):
        self.vector_manager = VectorStoreManager()

    def get_relevant_products(self, query: str, profile: UserProfile = None, k: int = 4) -> List[Dict[str, Any]]:
        """
        Retrieves relevant products based on query and user profile.
        """
        # 1. Enhance query with profile info if available
        enhanced_query = query
        if profile:
            if profile.income:
                enhanced_query += f" for income {profile.income} EGP"
            if profile.age:
                enhanced_query += f" for age {profile.age}"
        
        print(f"Retrieving for query: '{enhanced_query}'")
        
        # 2. Vector Search
        docs = self.vector_manager.query(enhanced_query, k=k)
        
        # 3. Format Results
        results = []
        for doc in docs:
            results.append({
                "content": doc.page_content,
                "source": doc.metadata.get("source", "Unknown"),
                "product_name": doc.metadata.get("product_name", "Unknown"),
                "url": doc.metadata.get("url", "")
            })
            
        return results

if __name__ == "__main__":
    print("Testing Retriever...")
    retriever = ProductRetriever()
    
    # Test 1: Simple Query
    print("\n--- Test 1: Simple Query ---")
    products = retriever.get_relevant_products("I want to invest 100k")
    for p in products:
        print(f"- {p['product_name']}: {p['content'][:50]}...")

    # Test 2: With Profile
    print("\n--- Test 2: With Profile (High Income) ---")
    mock_profile = UserProfile(income=50000, age=40)
    products = retriever.get_relevant_products("Best certificates", profile=mock_profile)
    for p in products:
        print(f"- {p['product_name']}")
