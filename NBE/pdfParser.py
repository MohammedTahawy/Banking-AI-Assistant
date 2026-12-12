import pdfplumber
import json
import os
import re

# --- CONFIGURATION ---
DATA_DIR = "data_nbe"
OUTPUT_FILE = "nbe_parsed_pdfs.json"

def parse_nbe_pdfs():
    print(f"--- Starting NBE PDF Parser ---")
    
    all_data = []
    
    # List all PDF files in the directory
    if not os.path.exists(DATA_DIR):
        print(f"Error: Directory '{DATA_DIR}' not found. Run the scraper first.")
        return

    pdf_files = [f for f in os.listdir(DATA_DIR) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"No PDF files found in {DATA_DIR}")
        return

    for filename in pdf_files:
        filepath = os.path.join(DATA_DIR, filename)
        print(f"\nProcessing: {filename}")
        
        try:
            # Choose specific parsing strategy based on filename
            if "tariff" in filename.lower():
                file_data = parse_tariff_pdf(filepath)
            elif "fund" in filename.lower():
                file_data = parse_generic_table_pdf(filepath)
            else:
                file_data = parse_generic_table_pdf(filepath)
                
            # Add metadata
            for item in file_data:
                item['source_file'] = filename
                
            all_data.extend(file_data)
            print(f"Extracted {len(file_data)} records from {filename}")
            
        except Exception as e:
            print(f"Error parsing {filename}: {e}")

    # Save to JSON
    output_path = os.path.join(DATA_DIR, OUTPUT_FILE)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(all_data, f, indent=2, ensure_ascii=False)
    
    print(f"\n--- Success! Data saved to {output_path} ---")

def parse_tariff_pdf(filepath):
    """
    Specific parser for NBE Tariffs (Fees).
    Often contains columns like: Service Type | Fee | Notes
    """
    extracted_rows = []
    
    with pdfplumber.open(filepath) as pdf:
        for page_num, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            
            for table in tables:
                # NBE Tariff tables usually don't have perfect headers on every page.
                # We normalize by assuming the structure if headers are missing.
                clean_table = normalize_table_data(table, page_num)
                extracted_rows.extend(clean_table)
                
    return extracted_rows

def parse_generic_table_pdf(filepath):
    """
    Generic parser for any structured PDF (like Mutual Funds).
    """
    extracted_rows = []
    with pdfplumber.open(filepath) as pdf:
        for page_num, page in enumerate(pdf.pages):
            tables = page.extract_tables()
            for table in tables:
                clean_table = normalize_table_data(table, page_num)
                extracted_rows.extend(clean_table)
    return extracted_rows

def normalize_table_data(table_rows, page_num):
    """
    Cleans raw table data.
    """
    cleaned_data = []
    if not table_rows:
        return []

    # Filter empty rows
    valid_rows = [row for row in table_rows if row and any(cell for cell in row if cell and cell.strip())]
    if not valid_rows:
        return []

    # Attempt to identify headers
    headers = []
    first_row = valid_rows[0]
    
    # Heuristic: If first row looks like headers (Product, Fee, Currency)
    # We simply number columns if we can't be sure, to avoid data loss.
    headers = [f"col_{i}" for i in range(len(first_row))]
    
    # If it seems like a header row, use it (optional advanced logic)
    # For now, we store row 0 as data too, to ensure we don't lose the header if it's actually data.
    
    for row in valid_rows:
        item = {"page": page_num + 1}
        for i, cell in enumerate(row):
            # Clean up newlines in PDF text (common issue)
            clean_text = cell.replace('\n', ' ').strip() if cell else ""
            if i < len(headers):
                item[headers[i]] = clean_text
        cleaned_data.append(item)

    return extracted_rows

def normalize_table_data(table_rows, page_num):
    """
    Improved Cleaning Logic
    """
    data = []
    if not table_rows: 
        return []
        
    # Get headers from first row
    headers = [str(cell).replace('\n', ' ').strip() for cell in table_rows[0] if cell]
    
    # If no headers found, make generic ones
    if not headers:
        headers = [f"Column_{i}" for i in range(len(table_rows[0]))]

    # Iterate starting from second row
    for row in table_rows[1:]:
        # Skip empty rows
        if not any(row): continue
        
        entry = {"page": page_num + 1}
        for i, cell in enumerate(row):
            if i < len(headers):
                # Clean text
                val = str(cell).replace('\n', ' ').strip() if cell else "N/A"
                entry[headers[i]] = val
        data.append(entry)
        
    return data

if __name__ == "__main__":
    parse_nbe_pdfs()