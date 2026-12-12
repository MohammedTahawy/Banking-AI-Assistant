from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_community.chat_models import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
import os
from dotenv import load_dotenv

load_dotenv()

# 1. Define the User Profile Schema
class UserProfile(BaseModel):
    """Profile of a bank customer."""
    age: Optional[int] = Field(None, description="The age of the user")
    income: Optional[float] = Field(None, description="Monthly income of the user in EGP")
    expenses: Optional[float] = Field(None, description="Monthly expenses of the user in EGP")
    risk_tolerance: Optional[Literal["Low", "Medium", "High"]] = Field(None, description="User's risk tolerance")
    goals: Optional[List[str]] = Field(default_factory=list, description="Financial goals of the user (e.g., 'buy a car', 'save for marriage')")
    occupation: Optional[str] = Field(None, description="User's job or occupation")

# 2. Define the Extractor Class
class ProfileExtractor:
    def __init__(self, model_provider: str = "ollama", model_name: str = "llama3"):
        self.parser = PydanticOutputParser(pydantic_object=UserProfile)
        
        # Initialize LLM
        if model_provider == "google" and os.environ.get("GOOGLE_API_KEY"):
            self.llm = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0)
        elif model_provider == "openai" and os.environ.get("OPENAI_API_KEY"):
            self.llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
        else:
            # Default to Ollama (requires 'ollama run llama3' or similar)
            # We use a low temperature for extraction
            self.llm = ChatOllama(model=model_name, temperature=0)

        # Define the Extraction Prompt
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are an expert data extraction assistant. Extract the user profile details from the conversation. \n"
                       "If a value is not mentioned, leave it as null. \n"
                       "You must return ONLY the raw JSON object matching the schema. \n"
                       "Do not add any markdown formatting (like ```json), explanations, or conversational text. \n"
                       "If no information is found, return an empty JSON object {{}}. \n"
                       "{format_instructions}"),
            ("user", "{text}")
        ])

    def extract(self, text: str) -> UserProfile:
        """Extracts user profile from text."""
        try:
            chain = self.prompt | self.llm | self.parser
            return chain.invoke({
                "text": text,
                "format_instructions": self.parser.get_format_instructions()
            })
        except Exception as e:
            print(f"Extraction Error: {e}")
            return UserProfile()

if __name__ == "__main__":
    # Test the extractor
    print("Testing Profile Extractor...")
    
    # Mock text
    test_text = "I am a 25 year old software engineer earning 20000 EGP a month. I want to save for a car."
    
    try:
        extractor = ProfileExtractor(model_provider="ollama", model_name="llama3")
        profile = extractor.extract(test_text)
        print("\n--- Extracted Profile ---")
        print(profile.model_dump_json(indent=2))
    except Exception as e:
        print(f"Failed to initialize or run: {e}")
        print("Make sure Ollama is installed and running (e.g., 'ollama serve')")
