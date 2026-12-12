import requests
import json
import os
import time
from datetime import datetime

# You need to install Playwright: 
# pip install playwright
# playwright install chromium
from playwright.sync_api import sync_playwright

# --- CONFIGURATION ---
OUTPUT_DIR = "data_nbe"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 1. DIRECT PDF LINKS (Found via manual research or spidering)
# NBE stores many PDFs in an "AssetsManager" path.
PDF_TARGETS = [
    {
        "name": "NBE_Cards_Tariff.pdf",
        "url": "https://www.nbe.com.eg/AssetsManager/761e8c5f-e2a7-4b72-9ed8-2919c711fbe7.pdf"
    },
    {
        "name": "NBE_Mutual_Funds.pdf", 
        "url": "https://www.nbe.com.eg/AssetsManager/3691cfe1-9de3-41ae-b76d-d4b450ff9101.pdf"
    }
]

# 2. DYNAMIC PAGES (SPA)
# NBE uses specific IDs in the URL to load content. 
# We target the "Platinum Certificate" page as an example.
CERTIFICATE_URL = 'https://www.nbe.com.eg/NBE/E/#/EN/ProductCategory?inParams=%7B%22CategoryID%22%3A%22LocalCertificatesID%22%7D'

class NBEScraper:
    def run(self):
        print(f"[{datetime.now()}] Starting NBE Scraping Job...")
        
        # Strategy A: Download known PDFs
        # self.download_pdfs()
        
        # Strategy B: Scrape Dynamic JS Content
        self.scrape_dynamic_certificates()

    def download_pdfs(self):
        print("\n--- Phase 1: Downloading PDFs ---")
        for target in PDF_TARGETS:
            try:
                response = requests.get(target['url'], stream=True, timeout=15)
                if response.status_code == 200:
                    path = os.path.join(OUTPUT_DIR, target['name'])
                    with open(path, 'wb') as f:
                        f.write(response.content)
                    print(f"[OK] Saved {target['name']}")
                else:
                    print(f"[ERR] Failed to download {target['name']} (Status: {response.status_code})")
            except Exception as e:
                print(f"[ERR] Error downloading {target['name']}: {e}")

    def scrape_dynamic_certificates(self):
        print("\n--- Phase 2: Scraping Dynamic SPA Content (Certificates) ---")
        print("Launching Browser (Headless)...")
        
        data = []
        
        with sync_playwright() as p:
            # Launch Chromium browser
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            
            # Go to the specific NBE Certificate Category URL
            print(f"Navigating to {CERTIFICATE_URL}...")
            page.goto(CERTIFICATE_URL, wait_until="domcontentloaded", timeout=60000)
            
            # CRITICAL: Wait for the specific container that holds products to load
            # NBE pages usually have a class or ID for the product grid. 
            # We wait for a generic indicator of content if specific IDs are dynamic.
            try:
                # Wait for the product cards to appear (timeout after 15s)
                page.wait_for_selector(".product_card", timeout=15000) 
                
                # Extract data from all cards found
                product_cards = page.query_selector_all(".product_card")
                print(f"Found {len(product_cards)} product cards.")
                
                for card in product_cards:
                    # Extract text content relative to the card
                    title = card.query_selector("h3").inner_text() if card.query_selector("h3") else "Unknown Product"
                    
                    # NBE usually puts rates in a div/span with specific styling
                    # This is a generic extraction strategy:
                    text_content = card.inner_text()
                    
                    data.append({
                        "product_name": title,
                        "raw_text": text_content, # We save raw text to parse with LLM later
                        "source_url": CERTIFICATE_URL,
                        "timestamp": str(datetime.now())
                    })
                    
            except Exception as e:
                print(f"Error scraping dynamic content: {e}")
                print("Tip: The NBE website might be loading slowly or changed its CSS classes.")
            
            browser.close()
            
        # Save results
        output_path = os.path.join(OUTPUT_DIR, "nbe_certificates_raw.json")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"Dynamic data saved to {output_path}")

if __name__ == "__main__":
    scraper = NBEScraper()
    scraper.run()
    