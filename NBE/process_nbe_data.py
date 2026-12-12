import json
import os
import re

def clean_string(text):
    """Cleans whitespace and excessive newlines."""
    if not text:
        return ""
    # Replace multiple newlines/spaces with single space
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def parse_table(table_data):
    """Converts a list of lists (table) into a list of dictionaries."""
    if not table_data or len(table_data) < 2:
        return table_data # Return as is if not enough data for headers + rows

    headers = [clean_string(h) for h in table_data[0]]
    rows = []
    
    for row in table_data[1:]:
        # Ensure row length matches headers, pad with None if needed
        # or truncate if too long. Best effort: zip
        row_dict = {}
        for i, val in enumerate(row):
            if i < len(headers):
                header = headers[i]
                if header: # Only use non-empty headers
                    row_dict[header] = clean_string(val)
        
        if row_dict:
            rows.append(row_dict)
            
    return rows

def process_item(item):
    """Recursively cleans and flattens an item."""
    
    # 1. Clean basic fields
    item["product_name"] = clean_string(item.get("product_name", ""))
    item["summary_raw"] = clean_string(item.get("summary_raw", ""))
    
    # 2. Process Details & Tables
    if "details" in item and item["details"]:
        item["details"]["full_text"] = clean_string(item["details"].get("full_text", ""))
        
        if "tables" in item["details"]:
            cleaned_tables = []
            for tbl in item["details"]["tables"]:
                cleaned_tables.append(parse_table(tbl))
            item["details"]["tables"] = cleaned_tables

    # 3. Flatten/Merge Children
    if "children" in item and item["children"]:
        cleaned_children = []
        for child in item["children"]:
            cleaned_child = process_item(child)
            
            # Heuristic: If child name is same as parent, merge details if parent lacks them
            if cleaned_child["product_name"] == item["product_name"]:
                if not item.get("details") and cleaned_child.get("details"):
                    item["details"] = cleaned_child["details"]
                # If both have details, maybe keep child's as it might be more specific? 
                # Or just keep child as a separate item if it has distinct content?
                # For now, let's keep it unless it's purely redundant.
            
            cleaned_children.append(cleaned_child)
        
        item["children"] = cleaned_children

    return item

def is_valid_item(item):
    """Filters out navigation items or empty junk."""
    name = item.get("product_name", "").lower()
    summary = item.get("summary_raw", "")
    
    # Filter out "Find More", "Read More", "Apply Now" if they appear as product names
    if name in ["find more", "read more", "more", "apply now", "compare"]:
        return False
        
    # Filter out items that are just navigation links without details or children
    # (unless they are leaf nodes that might be just text)
    # But we want to keep "Offers" that might just be text.
    
    return True

def process_file(input_path, output_path):
    try:
        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        cleaned_data = []
        seen_names = set()
        
        for item in data:
            cleaned_item = process_item(item)
            
            if is_valid_item(cleaned_item):
                # Deduplication (Simple name check for top level)
                if cleaned_item["product_name"] not in seen_names:
                    cleaned_data.append(cleaned_item)
                    seen_names.add(cleaned_item["product_name"])
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(cleaned_data, f, indent=2, ensure_ascii=False)
            
        print(f"Processed {input_path} -> {output_path}")
        
    except Exception as e:
        print(f"Error processing {input_path}: {e}")

def main():
    input_dir = "data_nbe"
    output_dir = "data_nbe_clean"
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    for filename in os.listdir(input_dir):
        if filename.endswith(".json"):
            input_path = os.path.join(input_dir, filename)
            output_path = os.path.join(output_dir, filename)
            process_file(input_path, output_path)

if __name__ == "__main__":
    main()
