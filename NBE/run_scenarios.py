import os
import pandas as pd
from dotenv import load_dotenv
from user_profile import ProfileExtractor, UserProfile
from intent_classifier import IntentClassifier
from decision_engine import DecisionEngine
from langchain.memory import ConversationBufferWindowMemory
from langchain_community.chat_message_histories import FileChatMessageHistory

load_dotenv()

# Define Scenarios (Multi-turn supported)
SCENARIOS = [
    {
        "category": "Investment",
        "description": "High Income / Risk Averse",
        "turns": [
            {
                "input": "I have 500,000 EGP and I want a safe investment with monthly returns.",
                "expected": "Platinum Certificate (Monthly Interest)"
            }
        ]
    },
    {
        "category": "Investment",
        "description": "Low Income / Long Term",
        "turns": [
            {
                "input": "I want to save 1000 EGP every month for my son's marriage in 10 years.",
                "expected": "Al Ahly Future or Investment Certificates"
            }
        ]
    },
    {
        "category": "Investment",
        "description": "Foreign Currency",
        "turns": [
            {
                "input": "Do you have any certificates in US Dollars?",
                "expected": "Al Ahly Plus or Al Ahly Fawran"
            }
        ]
    },
    {
        "category": "Investment",
        "description": "Specific Product",
        "turns": [
            {
                "input": "Tell me about the 30% certificate.",
                "expected": "Platinum Certificate details"
            }
        ]
    },
    {
        "category": "Loans",
        "description": "Car Loan",
        "turns": [
            {
                "input": "I want to buy a car for 1 million EGP.",
                "expected": "Car Loan details"
            }
        ]
    },
    {
        "category": "Loans",
        "description": "Personal Loan",
        "turns": [
            {
                "input": "I need a cash loan for travel.",
                "expected": "Personal Cash Loan details"
            }
        ]
    },
    {
        "category": "General",
        "description": "Credit Cards",
        "turns": [
            {
                "input": "List the credit cards available in this bank.",
                "expected": "Visa Classic, Gold, Platinum"
            }
        ]
    },
    {
        "category": "General",
        "description": "Digital Banking",
        "turns": [
            {
                "input": "How can I open an account online?",
                "expected": "Al Ahly Net / Mobile steps"
            }
        ]
    },
    {
        "category": "Profile",
        "description": "Context Retention",
        "turns": [
            {
                "input": "My name is Ahmed, I am 40 years old and earn 30k.",
                "expected": "Profile Update Acknowledgment"
            },
            {
                "input": "What is the best investment for me?",
                "expected": "Recommendation considering 30k income"
            }
        ]
    }
]

class TestRunner:
    def __init__(self):
        print("Initializing Components...")
        self.provider = "google" if os.environ.get("GOOGLE_API_KEY") else "ollama"
        self.profiler = ProfileExtractor(model_provider=self.provider)
        self.classifier = IntentClassifier(model_provider=self.provider)
        self.engine = DecisionEngine(model_provider=self.provider)
        
        # Reset memory for testing
        if os.path.exists("test_chat_history.json"):
            os.remove("test_chat_history.json")
        self.history = FileChatMessageHistory("test_chat_history.json")
        self.memory = ConversationBufferWindowMemory(chat_memory=self.history, k=5, return_messages=True)
        self.user_profile = UserProfile()

    def process_message(self, user_input):
        # 1. Update Profile
        new_data = self.profiler.extract(user_input)
        self._update_profile(new_data)
        
        # 2. Classify
        intent = self.classifier.classify(user_input)
        
        # 3. Handle
        response = ""
        if intent.category in ["INVESTMENT", "LOAN", "GENERAL"]:
            history_str = str(self.memory.load_memory_variables({})['history'])
            rec = self.engine.recommend(user_input, self.user_profile, chat_history=history_str)
            response = f"Action: {rec.best_action}\nReasoning: {rec.reasoning}"
            self.memory.save_context({"input": user_input}, {"output": rec.best_action})
        elif intent.category == "GREETING":
            response = "Greeting Message"
            self.memory.save_context({"input": user_input}, {"output": response})
        elif intent.category == "RESET":
            self.user_profile = UserProfile()
            self.memory.clear()
            response = "Memory Cleared"
        else:
            response = "Unknown Intent"
            
        return response

    def _update_profile(self, new_data):
        for field, value in new_data.model_dump().items():
            if value is not None and value != []:
                setattr(self.user_profile, field, value)

    def run_tests(self):
        results = []
        
        for scenario in SCENARIOS:
            print(f"Running Scenario: {scenario['description']}...")
            # Reset context for each scenario unless we want to test long-term memory across scenarios
            # But for "Context Retention" we need memory. 
            # Let's keep memory within a scenario, but maybe clear between scenarios?
            # The user asked for "scenarios", implying independence usually.
            self.user_profile = UserProfile() 
            self.memory.clear()
            
            for turn in scenario['turns']:
                user_input = turn['input']
                expected = turn['expected']
                
                actual = self.process_message(user_input)
                
                results.append({
                    "Category": scenario['category'],
                    "Scenario": scenario['description'],
                    "User Input": user_input,
                    "Expected Behavior": expected,
                    "Actual Bot Response": actual
                })
                
        return pd.DataFrame(results)

if __name__ == "__main__":
    runner = TestRunner()
    df = runner.run_tests()
    
    # Save to Markdown
    md_table = df.to_markdown(index=False)
    with open("test_results.md", "w") as f:
        f.write("# Test Results\n\n")
        f.write(md_table)
        
    print("\nTest Results saved to test_results.md")
    print(df[["Scenario", "User Input", "Actual Bot Response"]])
