# Bilingual Banking AI Assistant (NBE & Banque Misr)

[![Live Demo](https://img.shields.io/badge/Live_Demo-Interactive_Copilot-10B981.svg?style=for-the-badge)](https://mohammedtahawy.github.io/Banking-AI-Assistant/)
![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![RAG](https://img.shields.io/badge/Architecture-Enterprise_RAG-purple.svg)
![ChromaDB](https://img.shields.io/badge/Vector_DB-ChromaDB-orange.svg)
![Gemini](https://img.shields.io/badge/LLM-Gemini_API-4285F4.svg)
![Arabic NLP](https://img.shields.io/badge/Language-Arabic_%26_English-teal.svg)

A **bilingual (Arabic & English) Banking AI Copilot** engineered to scrape, structure, and serve retail, corporate, and SME financial product catalogs from the **National Bank of Egypt (NBE)** and **Banque Misr (BM)** using intent classification, semantic vector retrieval, and stateful conversational memory.

---

## Architecture

```mermaid
flowchart TD
    A[NBE & Banque Misr Web/PDF Catalogs] --> B[Scrapers & PDF Parsers]
    B --> C[Structured JSON Product Normalization]
    C --> D[(ChromaDB Vector Store)]
    E[Customer Query - Arabic/English] --> F[Intent Classifier & User Profile Extractor]
    F --> G[Decision Engine & Semantic Retriever]
    D --> G
    G --> H[Multi-Provider LLM - Gemini / OpenAI / Ollama]
    H --> I[Stateful JSON Session Memory]
    I --> H
```

## Key Components
- **Automated Banking Data Pipelines (`NBE/comprehensive_scraper.py`, `BM/main.py`, `NBE/pdfParser.py`):** Scrapes retail, corporate, and SME banking pages and parses interest-rate PDFs (`pdfplumber`) into clean JSON records.
- **Intent Classification & Profile Extraction (`NBE/intent_classifier.py`, `NBE/user_profile.py`):** Classifies customer intents (credit cards, loans, certificates, digital banking, SME services) and extracts customer attributes across turns.
- **Decision Engine & Semantic Retrieval (`NBE/decision_engine.py`, `NBE/retriever.py`, `NBE/vector_store.py`):** Matches user queries against indexed banking product specifications in `ChromaDB`.
- **Stateful Multi-Turn Memory (`NBE/main_bot.py`):** Maintains user-resettable JSON session history via LangChain `ConversationBufferWindowMemory` & `FileChatMessageHistory`, with automatic provider fallback (`Gemini` -> `OpenAI` -> local `Ollama`).
- **Automated Test Scenarios (`NBE/run_scenarios.py`):** Validates banking advisory responses across retail, credit card, and corporate banking edge cases.

## Tech Stack
- **Core:** Python, LangChain, Arabic BiDi/Reshaper
- **LLMs:** Google Gemini API, OpenAI API, Ollama (local fallback)
- **Retrieval & Storage:** ChromaDB, JSON FileChatMessageHistory
- **Data Extraction:** `pdfplumber`, `requests`, HTML scraping pipelines

## Quick Start

```bash
git clone https://github.com/MohammedTahawy/Banking-AI-Assistant.git
cd Banking-AI-Assistant
cp .env.example .env
# Add GOOGLE_API_KEY (or run locally with Ollama)

# Ingest processed banking data and start the assistant
cd NBE
python ingest_data.py
python main_bot.py
```

---
*Built by [Mohamed Abdulhamid Tahawy](https://mohammedtahawy.github.io) during AI Engineering at Abs.ai.*
