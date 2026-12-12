import requests
import pdfplumber
import json
import os
import re
from datetime import datetime

# --- CONFIGURATION: The "Table" from our strategy ---
# This maps the specific URLs to the technical strategy required.
DATA_SOURCES = [
    {
        "category": "Interest Rates (Personal)",
        "url": "https://www.banquemisr.com/-/media/Interest-rates/Interest-rates-EN.pdf",
        "strategy": "pdf",
        "output_file": "personal_rates.json"
    },
    {
        "category": "Interest Rates (Corporate)",
        "url": "https://banquemisr.com/-/media/Corporate-interest-rates-EN.pdf",
        "strategy": "pdf",
        "output_file": "corporate_rates.json"
    },
    {
        "category": "Credit Cards",
        "url": "https://www.banquemisr.com/en/Home/SMEs/Retail-Banking/Pages/Cards/Credit-Cards-List",
        "strategy": "html_placeholder", # Requires Playwright/Selenium
        "output_file": "credit_cards.json"
    }
]

class BanqueMisrScraper:
    def __init__(self, download_dir="downloads", output_dir="data"):
        self.download_dir = download_dir
        self.output_dir = output_dir
        
        # Ensure directories exist
        os.makedirs(download_dir, exist_ok=True)
        os.makedirs(output_dir, exist_ok=True)

    def run(self):
        """Main execution loop iterating through the strategy table."""
        print(f"[{datetime.now()}] Starting Banque Misr Scraping Job...")
        
        for source in DATA_SOURCES:
            print(f"\n--- Processing: {source['category']} ---")
            
            if source['strategy'] == "pdf":
                self.process_pdf_source(source)
            elif source['strategy'] == "html_placeholder":
                print(f"Skipping HTML source '{source['category']}' (Requires Playwright implementation)")
            else:
                print(f"Unknown strategy for {source['category']}")

    def process_pdf_source(self, source):
        """Downloads and extracts tables from a PDF source."""
        # 1. Download
        local_pdf_path = self.download_file(source['url'])
        if not local_pdf_path:
            return

        # 2. Extract Data
        extracted_data = self.extract_data_from_pdf(local_pdf_path)
        
        # 3. Save to JSON
        output_path = os.path.join(self.output_dir, source['output_file'])
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(extracted_data, f, indent=2, ensure_ascii=False)
            
        print(f"Success! Data saved to {output_path}")

    def download_file(self, url):
        """Downloads a file to the local directory."""
        try:
            filename = url.split('/')[-1]
            local_path = os.path.join(self.download_dir, filename)
            
            print(f"Downloading {url}...")
            response = requests.get(url, stream=True, timeout=15)
            response.raise_for_status()
            
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            print(f"Downloaded to {local_path}")
            return local_path
        except Exception as e:
            print(f"Error downloading {url}: {e}")
            return None

    def extract_data_from_pdf(self, pdf_path):
        """
        Opens PDF and extracts tables.
        Note: PDF layouts change. This uses a generic robust method 
        that captures all table-like structures.
        """
        products = []
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                print(f"PDF has {len(pdf.pages)} pages.")
                
                for page_num, page in enumerate(pdf.pages, 1):
                    # Extract tables from the page
                    tables = page.extract_tables()
                    
                    if not tables:
                        continue
                        
                    print(f"Found {len(tables)} tables on page {page_num}")
                    
                    for table in tables:
                        # Process each table found
                        processed_table = self.normalize_table(table, page_num)
                        if processed_table:
                            products.extend(processed_table)
                            
        except Exception as e:
            print(f"Error parsing PDF {pdf_path}: {e}")
            
        return products

    def normalize_table(self, table_rows, page_num):
        """
        Cleans raw rows from pdfplumber.
        Attempts to turn list-of-lists into a dictionary if headers are found.
        """
        cleaned_data = []
        headers = []
        
        # Filter out empty rows or very short rows
        valid_rows = [row for row in table_rows if row and any(cell for cell in row if cell and cell.strip())]
        
        if not valid_rows:
            return []

        # Heuristic: Assume first valid row is header if it contains keywords
        first_row_str = " ".join([str(c).lower() for c in valid_rows[0] if c])
        
        is_header = any(x in first_row_str for x in ['period', 'duration', 'interest', 'rate', 'monthly', 'yield'])
        
        if is_header:
            headers = [str(cell).replace('\n', ' ').strip() for cell in valid_rows[0] if cell]
            data_rows = valid_rows[1:]
        else:
            # Generate generic headers if none found
            headers = [f"Column_{i+1}" for i in range(len(valid_rows[0]))]
            data_rows = valid_rows

        for row in data_rows:
            # Clean cells (remove newlines, extra spaces)
            cleaned_row = {}
            for i, cell in enumerate(row):
                if i < len(headers):
                    key = headers[i]
                    # Handle None values and cleanup text
                    value = str(cell).replace('\n', ' ').strip() if cell else ""
                    cleaned_row[key] = value
            
            # Add metadata
            cleaned_row['source_page'] = page_num
            cleaned_data.append(cleaned_row)

        return cleaned_data

if __name__ == "__main__":
    # Ensure dependencies are installed:
    # pip install requests pdfplumber
    
    scraper = BanqueMisrScraper()
    scraper.run()