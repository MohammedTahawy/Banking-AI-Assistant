from typing import Literal
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from langchain_community.chat_models import ChatOllama
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
import os
from dotenv import load_dotenv

load_dotenv()

# 1. Define Intent Schema
class Intent(BaseModel):
    """Classification of the user's intent."""
    category: Literal["INVESTMENT", "LOAN", "GENERAL", "GREETING", "RESET"] = Field(
        ..., 
        description="The category of the user's request. \n"
                    "- INVESTMENT: Saving money, certificates, deposits, mutual funds. \n"
                    "- LOAN: Borrowing money, car loans, personal loans, mortgages. \n"
                    "- GENERAL: Fees, hotline, branch locations, general info. \n"
                    "- GREETING: Hello, hi, how are you. \n"
                    "- RESET: Forget me, clear memory, start over, delete my data."
    )
    reasoning: str = Field(..., description="Brief reason for this classification")

# 2. Define Classifier Class
class IntentClassifier:
    def __init__(self, model_provider: str = "ollama", model_name: str = "llama3"):
        self.parser = PydanticOutputParser(pydantic_object=Intent)
        
        if model_provider == "google" and os.environ.get("GOOGLE_API_KEY"):
            self.llm = ChatGoogleGenerativeAI(model="gemini-3-pro-preview", temperature=0)
        elif model_provider == "openai" and os.environ.get("OPENAI_API_KEY"):
            self.llm = ChatOpenAI(model="gpt-3.5-turbo", temperature=0)
        else:
            self.llm = ChatOllama(model=model_name, temperature=0)

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a banking intent classifier. Classify the user's message into one of the defined categories. \n"
                       "{format_instructions}"),
            ("user", "{text}")
        ])

    def classify(self, text: str) -> Intent:
        try:
            chain = self.prompt | self.llm | self.parser
            return chain.invoke({
                "text": text,
                "format_instructions": self.parser.get_format_instructions()
            })
        except Exception as e:
            print(f"Classification Error: {e}")
            return Intent(category="GENERAL", reasoning="Error in classification")

if __name__ == "__main__":
    print("Testing Intent Classifier...")
    classifier = IntentClassifier()
    
    test_queries = [
        "I want to save my money for 3 years",
        "Can I get a loan for a new car?",
        "What is the hotline number?",
        "Hello there"
    ]
    
    for q in test_queries:
        result = classifier.classify(q)
        print(f"\nQuery: '{q}'\nIntent: {result.category}\nReason: {result.reasoning}")
