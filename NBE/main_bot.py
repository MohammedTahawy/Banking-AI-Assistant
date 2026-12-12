import os
import sys
from dotenv import load_dotenv
import arabic_reshaper
from bidi.algorithm import get_display

# Load environment variables
load_dotenv()

def fix_text(text):
    """Reshapes Arabic text for correct terminal display."""
    if not text:
        return ""
    reshaped_text = arabic_reshaper.reshape(text)
    bidi_text = get_display(reshaped_text)
    return bidi_text
from user_profile import ProfileExtractor, UserProfile
from intent_classifier import IntentClassifier
from decision_engine import DecisionEngine

from langchain.memory import ConversationBufferWindowMemory
from langchain_community.chat_message_histories import FileChatMessageHistory

class BankChatBot:
    def __init__(self):
        print("Initializing AI Banking Assistant...")
        # Check for API Keys
        if os.environ.get("GOOGLE_API_KEY"):
            self.provider = "google"
            self.model = "gemini-3-pro-preview"
        elif os.environ.get("OPENAI_API_KEY"):
            self.provider = "openai"
            self.model = "gpt-3.5-turbo"
        else:
            self.provider = "ollama"
            self.model = "llama3"
        
        print(f"Using Provider: {self.provider.upper()}")
        
        self.profiler = ProfileExtractor(model_provider=self.provider, model_name=self.model)
        self.classifier = IntentClassifier(model_provider=self.provider, model_name=self.model)
        self.engine = DecisionEngine(model_provider=self.provider, model_name=self.model)
        
        # Session State
        self.user_profile = UserProfile()
        
        # Persistent Memory
        history = FileChatMessageHistory("chat_history.json")
        self.memory = ConversationBufferWindowMemory(
            chat_memory=history,
            k=5, 
            return_messages=True
        )

    def run(self):
        print("\n" + "="*50)
        print("🤖 Welcome to NBE AI Investment Advisor")
        print("Type 'exit' to quit.")
        print("="*50 + "\n")
        
        while True:
            user_input = input("You: ")
            if user_input.lower() in ["exit", "quit"]:
                print("Goodbye!")
                break
            
            # 1. Update Profile
            print("... Analyzing Profile ...")
            new_data = self.profiler.extract(user_input)
            self._update_profile(new_data)
            
            # 2. Classify Intent
            print("... Classifying Intent ...")
            intent = self.classifier.classify(user_input)
            print(f"   [Intent: {intent.category}]")
            
            # Get History
            history_str = str(self.memory.load_memory_variables({})['history'])

            # 3. Handle Intent
            if intent.category == "INVESTMENT" or intent.category == "LOAN":
                print("... Thinking ...")
                recommendation = self.engine.recommend(user_input, self.user_profile, chat_history=history_str)
                
                print("\n🤖 AI Advisor:")
                print(f"💡 Recommendation: {fix_text(recommendation.best_action)}")
                print(f"📝 Reasoning: {fix_text(recommendation.reasoning)}")
                if recommendation.alternatives:
                    print(f"🔄 Alternatives: {fix_text(', '.join(recommendation.alternatives))}")
                if recommendation.caveats:
                    print(f"⚠️ Note: {fix_text(', '.join(recommendation.caveats))}")
                
                # Save to Memory
                self.memory.save_context({"input": user_input}, {"output": recommendation.best_action})
                    
            elif intent.category == "GREETING":
                response = "Hello! I can help you with investments, loans, and savings. How can I assist you today?"
                print(f"\n🤖 AI Advisor: {fix_text(response)}")
                self.memory.save_context({"input": user_input}, {"output": response})
                
            elif intent.category == "RESET":
                print("... Wiping Memory ...")
                self.user_profile = UserProfile()
                self.memory.clear()
                if os.path.exists("chat_history.json"):
                    os.remove("chat_history.json")
                
                response = "I have forgotten everything about you. We can start fresh."
                print(f"\n🤖 AI Advisor: {fix_text(response)}")
                # Re-initialize memory to create empty file
                history = FileChatMessageHistory("chat_history.json")
                self.memory = ConversationBufferWindowMemory(chat_memory=history, k=5, return_messages=True)
                
            else: # GENERAL
                print("... Searching Knowledge Base ...")
                recommendation = self.engine.recommend(user_input, self.user_profile, chat_history=history_str)
                print(f"\n🤖 AI Advisor: {fix_text(recommendation.reasoning)}")
                self.memory.save_context({"input": user_input}, {"output": recommendation.reasoning})

            print("-" * 30)

    def _update_profile(self, new_data: UserProfile):
        """Updates the session profile with new non-null values."""
        updated = False
        for field, value in new_data.model_dump().items():
            if value is not None and value != []:
                current_value = getattr(self.user_profile, field)
                if current_value != value:
                    setattr(self.user_profile, field, value)
                    updated = True
        
        if updated:
            print(f"   [Profile Updated: {self.user_profile.model_dump(exclude_none=True)}]")

if __name__ == "__main__":
    bot = BankChatBot()
    bot.run()
