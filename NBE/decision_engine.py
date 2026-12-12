from typing import List, Optional
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_community.chat_models import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
import os
from dotenv import load_dotenv

load_dotenv()

from user_profile import UserProfile
from retriever import ProductRetriever

# 1. Define Recommendation Schema
class Recommendation(BaseModel):
    """Financial recommendation for the user."""
    best_action: str = Field(..., description="The primary recommended action (e.g., 'Buy Platinum Certificate')")
    reasoning: str = Field(..., description="Why this is the best option based on the user's profile and data")
    alternatives: List[str] = Field(..., description="Other viable options")
    caveats: List[str] = Field(..., description="Warnings or conditions (e.g., 'Penalty applies if broken early')")

# 2. Define Decision Engine
class DecisionEngine:
    def __init__(self, model_provider: str = "ollama", model_name: str = "llama3"):
        self.retriever = ProductRetriever()
        self.parser = PydanticOutputParser(pydantic_object=Recommendation)
        
        if model_provider == "google" and os.environ.get("GOOGLE_API_KEY"):
            self.llm = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0.2)
        elif model_provider == "openai" and os.environ.get("OPENAI_API_KEY"):
            self.llm = ChatOpenAI(model="gpt-4", temperature=0.2) # Use GPT-4 for reasoning if available
        else:
            self.llm = ChatOllama(model=model_name, temperature=0.2)

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a senior financial advisor at the National Bank of Egypt (NBE). \n"
                       "Your goal is to provide the BEST financial advice based on the user's profile and the available bank products. \n"
                       "Be neutral, data-driven, and transparent. \n"
                       "Use the provided context to answer. If the context doesn't have the answer, say so. \n"
                       "{format_instructions}"),
            ("user", "User Profile: {profile} \n\n"
                     "Previous Conversation:\n{chat_history}\n\n"
                     "User Query: {query} \n\n"
                     "Available Bank Products (Context): \n{context}")
        ])

    def recommend(self, query: str, profile: UserProfile, chat_history: str = "") -> Recommendation:
        # 1. Retrieve Data
        products = self.retriever.get_relevant_products(query, profile)
        context_str = "\n\n".join([f"Product: {p['product_name']}\nDetails: {p['content']}" for p in products])
        
        if not context_str:
            context_str = "No specific product data found."

        # 2. Generate Recommendation
        try:
            chain = self.prompt | self.llm | self.parser
            return chain.invoke({
                "profile": profile.model_dump_json(),
                "chat_history": chat_history,
                "query": query,
                "context": context_str,
                "format_instructions": self.parser.get_format_instructions()
            })
        except Exception as e:
            print(f"Recommendation Error: {e}")
            return Recommendation(
                best_action="Error generating advice",
                reasoning=str(e),
                alternatives=[],
                caveats=[]
            )

if __name__ == "__main__":
    print("Testing Decision Engine...")
    engine = DecisionEngine()
    
    # Mock Profile
    profile = UserProfile(
        age=30,
        income=15000,
        risk_tolerance="Low",
        goals=["Save for marriage"]
    )
    
    query = "I have 50,000 EGP and I want to save it for 1 year."
    
    print(f"\nQuery: {query}")
    print(f"Profile: Income={profile.income}, Risk={profile.risk_tolerance}")
    
    rec = engine.recommend(query, profile)
    
    print("\n--- Recommendation ---")
    print(f"Action: {rec.best_action}")
    print(f"Reasoning: {rec.reasoning}")
    print(f"Alternatives: {rec.alternatives}")
    print(f"Caveats: {rec.caveats}")
