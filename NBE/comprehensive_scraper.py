import json
import os
import time
import re
from urllib.parse import urlparse, parse_qs, unquote
from datetime import datetime
from playwright.sync_api import sync_playwright

def get_filename_from_url(url):
    """Generates a filename from the URL parameters or path."""
    parsed = urlparse(url)
    params = parse_qs(parsed.query)
    
    # If query is empty, check the fragment (common in SPAs)
    if not params and parsed.fragment:
        # Fragment might look like "/path?param=value"
        if '?' in parsed.fragment:
            fragment_query = parsed.fragment.split('?', 1)[1]
            params = parse_qs(fragment_query)
    
    # Try to find a meaningful ID in the params
    if 'inParams' in params:
        try:
            # inParams is often a JSON string like {"CategoryID":"LocalCertificatesID"}
            in_params_str = params['inParams'][0]
            # It might be URL encoded
            import urllib.parse
            # simple check if it looks like json
            if "{" in in_params_str:
                # We can try to parse it, or just regex out the value
                match = re.search(r'"CategoryID"\s*:\s*"([^"]+)"', in_params_str)
                if match:
                    return f"{match.group(1)}.json"
        except:
            pass
            
    # Fallback: use the last part of the path or query
    slug = "nbe_scrape_result"
    return f"{slug}_{int(time.time())}.json"

import argparse
import signal

def handle_sigterm(*args):
    raise KeyboardInterrupt()

signal.signal(signal.SIGTERM, handle_sigterm)

def scrape_nbe_comprehensive(url=None, output_file=None):
    print(f"scrape_nbe_comprehensive called with url={url}", flush=True)
    if not url:
        url = input("Enter the NBE Product Category URL to scrape: ").strip()
    
    if not url:
        print("URL cannot be empty.")
        return

    output_filename = output_file if output_file else get_filename_from_url(url)
    output_dir = "data_nbe"
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, output_filename)
    
    print(f"Target URL: {url}")
    print(f"Output File: {output_path}")
    
    data = []
    visited_hashes = set()

    try:
        with sync_playwright() as p:
            print("Launching browser...", flush=True)
            try:
                browser = p.chromium.launch(headless=False)
                print("Browser launched.", flush=True)
                context = browser.new_context(
                    viewport={"width": 1920, "height": 1080}
                )
                print("Context created.", flush=True)
                page = context.new_page()
                print("Page created.", flush=True)
            except Exception as e:
                print(f"Error launching browser: {e}", flush=True)
                return
            
            print("Navigating to page...", flush=True)
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # Use 'domcontentloaded' as it proved stable in test
                    print(f"Navigating to {url}...", flush=True)
                    page.goto(url, wait_until="domcontentloaded", timeout=90000)
                    print("Page loaded. Waiting for content...", flush=True)
                    try:
                        # Wait for standard items OR the buttons (Find More / Read More / More)
                        page.wait_for_selector(".product_card, .sub_catagory_item, .product-card-item, button:has-text('Find More'), button:has-text('Read More'), button:has-text('More')", timeout=60000)
                        print("Content found!")
                        break # Success
                    except:
                        print(f"Attempt {attempt+1}/{max_retries}: Timed out waiting for content.")
                        if attempt == max_retries - 1:
                            print("Failed to load content after retries.")
                            browser.close()
                            return
                except Exception as e:
                    print(f"Attempt {attempt+1}/{max_retries}: Error loading page: {e}")
                    if attempt == max_retries - 1:
                        browser.close()
                        return
                    time.sleep(5) # Wait before retry
    
            # Get filename from Page Title (Tab Name)
            # Wait for title to update (SPA behavior)
            print("Waiting for page title to update...")
            for _ in range(50): # Wait up to 5 seconds
                page_title = page.title()
                if "-" in page_title:
                    break
                time.sleep(0.1)
                
            print(f"Raw Page Title: '{page_title}'")
            
            # Extract text after the last separator (hyphen, en-dash, em-dash, or pipe)
            # We use regex to split by any of these characters
            parts = re.split(r'[-–—|]', page_title)
            
            if len(parts) > 1:
                # Take the last part
                filename_text = parts[-1].strip()
            else:
                filename_text = page_title.strip()
                
            print(f"Extracted Filename Text: '{filename_text}'")
                
            # Sanitize title for filename
            safe_title = "".join([c for c in filename_text if c.isalnum() or c in (' ', '_')]).strip()
            safe_title = safe_title.replace(" ", "_")
            if not safe_title:
                safe_title = "nbe_scrape_result"
            
            output_path = os.path.join(output_dir, f"{safe_title}.json")
            print(f"Output File: {output_path}")

            def extract_item_url(locator):
                """Try to extract a valid URL from an item locator."""
                try:
                    # 1. Check itemactionid (NBE specific)
                    item_action_id = locator.get_attribute("itemactionid")
                    if item_action_id and "_OpenURL_" in item_action_id:
                        url_part = item_action_id.split("_OpenURL_")[1]
                        if url_part.startswith("/"):
                            return "https://www.nbe.com.eg/NBE/E/#/EN" + url_part
                        return url_part
                    
                    # 2. Check href if it's an anchor
                    if locator.evaluate("element => element.tagName") == "A":
                        href = locator.get_attribute("href")
                        if href and not href.startswith("#") and "javascript" not in href:
                            if href.startswith("/"):
                                return "https://www.nbe.com.eg/NBE/E/#/EN" + href
                            return href
                    
                    # 3. Check child anchor
                    if locator.locator("a").count() > 0:
                        href = locator.locator("a").first.get_attribute("href")
                        if href and not href.startswith("#") and "javascript" not in href:
                             if href.startswith("/"):
                                return "https://www.nbe.com.eg/NBE/E/#/EN" + href
                             return href
                except:
                    pass
                return None

            def is_in_header_footer(element):
                """Checks if the element is located within a header or footer."""
                try:
                    return element.evaluate("""element => {
                        let current = element;
                        while (current) {
                            if (current.tagName === 'HEADER' || current.tagName === 'FOOTER') return true;
                            
                            // Check ID
                            if (current.id) {
                                let id = current.id.toLowerCase();
                                if (id.includes('header') || id.includes('footer') || id.includes('nav') || id.includes('menu') || id.includes('sidenav')) return true;
                            }

                            // Check Classes
                            if (current.classList && current.classList.length > 0) {
                                for (let i = 0; i < current.classList.length; i++) {
                                    let cls = current.classList[i].toLowerCase();
                                    if (cls.includes('header') || cls.includes('footer') || cls.includes('nav') || cls.includes('menu') || cls.includes('breadcrumb')) return true;
                                }
                            }
                            
                            current = current.parentElement;
                        }
                        return false;
                    }""")
                except:
                    return False

            MAX_DEPTH = 2 # Define MAX_DEPTH for the scrape_current_view function

            def scrape_current_view(page, depth=0, parent_titles=None, scope_element=None):
                if depth > MAX_DEPTH:
                    return []
                
                if parent_titles is None:
                    parent_titles = set()
            
                # Use scope_element for finding items if provided, otherwise use page
                context_scope = scope_element if scope_element else page
                
                # Removed large HTML debug print
                    
                print(f"{'  ' * depth}Scanning page headers...", flush=True)
                
                # Check for "Securities" specifically as it's a known trouble item
                try:
                    if "Securities" in page.content():
                        print(f"{'  ' * depth}FOUND 'Securities' in page HTML! {page.content().split('Securities')[1][:200]}")
                except:
                    pass

                items = []
                
                # Pre-scan titles to detect loops
                current_titles = set()
                try:
                    # Quick scan of potential titles to compare with parent
                    # We use the same selectors as below
                    for sel in [".sub_catagory_item", ".product-card-item", ".product_card", "li[itemid*='Securities']"]:
                        count = context_scope.locator(sel).count()
                        for i in range(count):
                            txt = context_scope.locator(sel).nth(i).inner_text().split("\n")[0].strip()
                            if txt: current_titles.add(txt)
                    
                    # If we have items and they are exactly the same as parent, we are looping
                    if len(current_titles) > 0:
                        if current_titles == parent_titles:
                             print(f"{'  ' * depth}Loop detected: Items are identical to parent. Stopping recursion.")
                             return []
                        
                        # Global Cycle Detection
                        current_hash = hash(tuple(sorted(list(current_titles))))
                        if current_hash in visited_hashes:
                             print(f"{'  ' * depth}Cycle detected: Content hash seen before. Stopping recursion.")
                             return []
                        visited_hashes.add(current_hash)
                except:
                    pass
    
                # Determine active selector
                # Priority: sub_catagory_item (Parent) > product-card-item (Leaf Wrapper) > product_card (Standard)
                list_selector = ""
                is_button_selector = False
                
                # Debug: Always print headers to see what's available
                print(f"{'  ' * depth}Scanning page headers...")
                # Debug: Search for "Securities"
                content = page.content()
                if "Securities" in content:
                    idx = content.find("Securities")
                    start = max(0, idx - 100)
                    end = min(len(content), idx + 100)
                    print(f"{'  ' * depth}FOUND 'Securities' in page HTML! Context: ...{content[start:end]}...")
                else:
                    print(f"{'  ' * depth}'Securities' NOT found in page HTML.")
    
                try:
                    headers = page.locator("h3, h4, .product-title, .title").all_inner_texts()
                    for h in headers:
                        if len(h.strip()) > 0:
                            print(f"  [Header]: {h.strip()}")
                except:
                    pass
    
                # Collect items from multiple sources
                item_locators = []
                
                # 1. Standard Selectors
                if page.locator(".sub_catagory_item").count() > 0:
                    item_locators.extend([(".sub_catagory_item", i) for i in range(page.locator(".sub_catagory_item").count())])
                elif page.locator(".product-card-item").count() > 0:
                    item_locators.extend([(".product-card-item", i) for i in range(page.locator(".product-card-item").count())])
                elif page.locator(".product_card").count() > 0:
                    item_locators.extend([(".product_card", i) for i in range(page.locator(".product_card").count())])
                
                # 2. Specific Items (Securities)
                # 2. Known Header/Footer Items (to exclude or track)
                sec_count = context_scope.locator("li[itemid*='Securities']").count()
                if sec_count > 0:
                     item_locators.extend([("li[itemid*='Securities']", i) for i in range(sec_count)])
    
                # 3. Fallback Buttons (only if we have very few items, or to catch "Find More" ones)
                # The original logic used buttons as a fallback. 
                # But here we want to mix them.
                # Let's add buttons ONLY if they are not inside the items we already found?
                # Too complex. Let's just add them if we haven't found standard items, OR if we want to be comprehensive.
                # For this specific case, "Securities" has no button, others have buttons.
                # So we need BOTH.
                
                button_selector = "button:has-text('Find More'), button:has-text('Read More'), button:has-text('More')"
                if context_scope.locator(button_selector).count() > 0:
                     # We only add buttons if they are NOT inside the specific items we found?
                     # Actually, let's just add them. We might get duplicates, but we can dedupe by title.
                     item_locators.extend([(button_selector, i) for i in range(context_scope.locator(button_selector).count())])
    
                if not item_locators:
                    return []
    
                print(f"{'  ' * depth}Found {len(item_locators)} potential items.")
                
                local_data = []
                processed_titles = set()
    
                for selector, index in item_locators:
                    # Re-locate
                    # CRITICAL FIX: Check if the item still exists (e.g. after a reload)
                    current_count = context_scope.locator(selector).count()
                    if index >= current_count:
                        print(f"{'  ' * depth}Item at index {index} for selector '{selector}' no longer exists (Count: {current_count}). Skipping.")
                        continue

                    if selector == button_selector:
                        card_locator = context_scope.locator(selector).nth(index)
                        is_button_selector = True
                        list_selector = selector # For compatibility with below code
                    else:
                        card_locator = context_scope.locator(selector).nth(index)
                        is_button_selector = False
                        list_selector = selector

                    # HEADER/FOOTER CHECK
                    if is_in_header_footer(card_locator):
                        print(f"{'  ' * depth}Skipping item in header/footer: {selector} [{index}]")
                        continue
    
                    try:
                        if is_button_selector:
                            # If the selector IS the button, we need to look up for the summary
                            # Try to get the parent card (e.g., go up 2-3 levels)
                            # Usually button -> div -> div (card)
                            summary_container = card_locator.locator("xpath=../..") 
                            summary_text = summary_container.text_content(timeout=2000)
                            
                            # Try to extract title from the container
                            title = "Unknown Item"
                            try:
                                 # Try to find any header in the container or parent
                                 if summary_container.locator("h3").count() > 0:
                                     title = summary_container.locator("h3").first.text_content(timeout=2000).strip()
                                 elif summary_container.locator("h4").count() > 0:
                                     title = summary_container.locator("h4").first.text_content(timeout=2000).strip()
                                 else:
                                     # Try going up one more level
                                     parent_container = summary_container.locator("xpath=..")
                                     if parent_container.locator("h3").count() > 0:
                                         title = parent_container.locator("h3").first.text_content(timeout=2000).strip()
                            except:
                                pass
                        else:
                            summary_text = card_locator.text_content(timeout=2000)
                            # Try to get a title specifically if possible
                            title = "Unknown Item"
                            try:
                                # Try specific title classes first
                                if card_locator.locator("h3.gray-bg-1").count() > 0:
                                    title = card_locator.locator("h3.gray-bg-1").first.text_content(timeout=2000).strip()
                                elif card_locator.locator("h3").count() > 0:
                                    title = card_locator.locator("h3").first.text_content(timeout=2000).strip()
                                elif card_locator.locator("a[propertyid='Name']").count() > 0:
                                    title = card_locator.locator("a[propertyid='Name']").first.text_content(timeout=2000).strip()
                            except Exception as e:
                                print(f"Error extracting title: {e}")
                        
                        # Special handling for DCItem or Securities
                        if list_selector == ".DCItem" or "Securities" in list_selector:
                             try:
                                 # Try to get title from itemid or text
                                 if not title or title == "Unknown Item":
                                     item_id = card_locator.get_attribute("itemid")
                                     if item_id:
                                         title = item_id.split("_")[0]
                                     else:
                                         title = card_locator.text_content(timeout=2000).split("\n")[0].strip()
                             except:
                                 pass
    
                        # DUPLICATE CHECK
                        if title in processed_titles:
                            print(f"{'  ' * depth}Skipping duplicate item: '{title}'")
                            continue
                        processed_titles.add(title)
    
                        item_data = {
                            "product_name": title,
                            "summary_raw": summary_text,
                            "scraped_at": str(datetime.now())
                        }
                    except Exception as e:
                        print(f"Error scraping summary: {e}")
                        continue

                    # CHECK FOR NESTED ITEMS IN-PLACE (Mega Menu / Direct Children)
                    # Some items like "Digital Banking" have children directly in the HTML (ul#SubItems)
                    # We should scrape them here to preserve hierarchy and avoid navigation issues.
                    nested_children = []
                    try:
                        # Determine the container to search for nested items
                        # If card_locator is a button, we need to look at the parent/summary_container
                        search_container = card_locator
                        if is_button_selector:
                             # Try to find the closest list item or DCItem parent
                             # Go up to 5 levels looking for 'li' or '.DCItem'
                             try:
                                 ancestor = card_locator.locator("xpath=ancestor::li[contains(@class, 'DCItem') or contains(@class, 'megaMenuTheme')]").first
                                 if ancestor.count() > 0:
                                     search_container = ancestor
                                 else:
                                     # Fallback to just ancestor li
                                     ancestor_li = card_locator.locator("xpath=ancestor::li").first
                                     if ancestor_li.count() > 0:
                                         search_container = ancestor_li
                                     else:
                                         # Fallback to existing logic (../..)
                                         search_container = card_locator.locator("xpath=../..")
                             except:
                                 search_container = card_locator.locator("xpath=../..")

                        if "Digital Banking" in title:
                            print(f"{'  ' * depth}DEBUG: Checking nested items for '{title}'...")
                            print(f"{'  ' * depth}DEBUG: is_button_selector: {is_button_selector}")
                            try:
                                print(f"{'  ' * depth}DEBUG: Parent HTML: {card_locator.locator('xpath=..').inner_html()[:200]}...")
                                print(f"{'  ' * depth}DEBUG: Grandparent HTML: {card_locator.locator('xpath=../..').inner_html()[:200]}...")
                            except:
                                pass
                            print(f"{'  ' * depth}DEBUG: Search Container HTML snippet: {search_container.inner_html()[:200]}...")
                            
                        # Look for a nested list container
                        sub_items_container = search_container.locator("ul#SubItems, ul.sub-items, .mega-menu").first
                        if sub_items_container.count() > 0:
                            print(f"{'  ' * depth}Found in-place nested items (Mega Menu). Scraping children...")
                            
                            # Find children items within this container
                            # We use the same selectors as the main loop but scoped to this container
                            child_locs = sub_items_container.locator(".DCItem, .product_card, .sub_catagory_item")
                            count = child_locs.count()
                            
                            for i in range(count):
                                child = child_locs.nth(i)
                                # Extract basic info for child
                                child_title = "Unknown Child"
                                try:
                                    if child.locator("a[propertyid='Name']").count() > 0:
                                        child_title = child.locator("a[propertyid='Name']").first.inner_text().strip()
                                    else:
                                        child_title = child.inner_text().split("\n")[0].strip()
                                except:
                                    pass
                                
                                # Extract URL for child
                                child_url = extract_item_url(child)
                                
                                child_data = {
                                    "product_name": child_title,
                                    "url": child_url,
                                    "scraped_at": str(datetime.now())
                                }
                                
                                # If child has a URL, we might want to scrape it (recurse)
                                # But for now, let's just capture the link. 
                                # If deep scraping is needed for children, we would need to open them.
                                # Let's try to open them if they have a URL
                                if child_url:
                                    # We can't easily recurse here without opening a tab/window because we are inside a loop
                                    # and we don't want to navigate the current page away.
                                    # So we just store the URL. 
                                    # OPTIONAL: We could call a helper to open a tab for this child.
                                    pass
                                    
                                nested_children.append(child_data)
                                
                            if nested_children:
                                item_data["children"] = nested_children
                                print(f"{'  ' * depth}Extracted {len(nested_children)} nested children.")
                                # If we found children, we might skip the "New Tab" / "Legacy" navigation 
                                # UNLESS the parent itself also leads somewhere. 
                                # Usually mega menus don't lead anywhere themselves.
                    except Exception as e:
                        print(f"Error checking nested items: {e}")

                    # NEW TAB STRATEGY
                    # Only proceed if we haven't already found children
                    if not nested_children:
                            target_url = extract_item_url(card_locator)
                        
                            # If we have a button, maybe the URL is on the parent?
                            if not target_url and is_button_selector:
                                 try:
                                     parent = card_locator.locator("xpath=../..")
                                     target_url = extract_item_url(parent)
                                 except:
                                     pass
        
                            if target_url:
                                print(f"{'  ' * depth}Found URL: {target_url}")
                                print(f"{'  ' * depth}Opening in NEW TAB...")
                        
                                try:
                                    new_page = context.new_page()
                                    new_page.goto(target_url, wait_until="domcontentloaded", timeout=60000)
                            
                                    # Check if we need to wait for content
                                    try:
                                        new_page.wait_for_selector(".product_card, .sub_catagory_item, .product-card-item, .product-details, #divProductCatalogProductDetails, .catagory_landing", timeout=15000)
                                    except:
                                        pass
                            
                                    # Recurse in new tab
                                    # Check if it's a details page or list page
                                    is_details = "ProductDetails" in new_page.url
                                    has_children = new_page.locator(".product_card, .sub_catagory_item, .product-card-item").count() > 0
                            
                                    if has_children and not is_details:
                                         print(f"{'  ' * depth}Found nested items in new tab. Recursing...")
                                         children_data = scrape_current_view(new_page, depth + 1, parent_titles=current_titles)
                                 
                                         # If recursion returned data, assign it.
                                         # If it returned empty list, it might be a content page that looked like a list page (or we failed to find items).
                                         # In that case, treat as leaf node.
                                         if children_data:
                                             item_data["children"] = children_data
                                         else:
                                             print(f"{'  ' * depth}Recursion returned no items. Treating as leaf node...")
                                             # Scrape details from new page
                                             details_text = ""
                                             details_container = None
                                             if new_page.locator(".product-details").count() > 0:
                                                 details_container = new_page.locator(".product-details")
                                             elif new_page.locator("#divProductCatalogProductDetails").count() > 0:
                                                 details_container = new_page.locator("#divProductCatalogProductDetails")
                                             elif new_page.locator(".catagory_landing").count() > 0:
                                                 details_container = new_page.locator(".catagory_landing")
                                             elif new_page.locator(".section.gray-txt-1").count() > 0:
                                                 details_container = new_page.locator(".section.gray-txt-1")
                                             else:
                                                 details_container = new_page.locator("body")
        
                                             details_text = details_container.inner_text()
                                     
                                             # Extract tables if any
                                             tables = []
                                             if details_container.locator("table").count() > 0:
                                                 for i in range(details_container.locator("table").count()):
                                                     tbl = details_container.locator("table").nth(i)
                                                     rows = []
                                                     row_locs = tbl.locator("tr")
                                                     for r in range(row_locs.count()):
                                                         cols = row_locs.nth(r).locator("td, th")
                                                         row_data = [cols.nth(c).inner_text().strip() for c in range(cols.count())]
                                                         rows.append(row_data)
                                                     tables.append(rows)

                                             item_data["details"] = {
                                                 "full_text": details_text,
                                                 "url": new_page.url,
                                                 "tables": tables
                                             }
                                    else:
                                         # Scrape details from new page
                                         print(f"{'  ' * depth}Leaf node in new tab. Scraping details...")
                                 
                                         details_text = ""
                                         details_container = None
                                         if new_page.locator(".product-details").count() > 0:
                                             details_container = new_page.locator(".product-details")
                                         elif new_page.locator("#divProductCatalogProductDetails").count() > 0:
                                             details_container = new_page.locator("#divProductCatalogProductDetails")
                                         elif new_page.locator(".catagory_landing").count() > 0:
                                             details_container = new_page.locator(".catagory_landing")
                                         elif new_page.locator(".section.gray-txt-1").count() > 0:
                                             details_container = new_page.locator(".section.gray-txt-1")
                                         else:
                                             details_container = new_page.locator("body")
    
                                         details_text = details_container.inner_text()
                                 
                                         # Extract tables if any
                                         tables = []
                                         if details_container.locator("table").count() > 0:
                                             for i in range(details_container.locator("table").count()):
                                                 tbl = details_container.locator("table").nth(i)
                                                 rows = []
                                                 row_locs = tbl.locator("tr")
                                                 for r in range(row_locs.count()):
                                                     cols = row_locs.nth(r).locator("td, th")
                                                     row_data = [cols.nth(c).inner_text().strip() for c in range(cols.count())]
                                                     rows.append(row_data)
                                                 tables.append(rows)

                                         item_data["details"] = {
                                             "full_text": details_text,
                                             "url": new_page.url,
                                             "tables": tables 
                                         }
                            
                                    new_page.close()
                                    print(f"{'  ' * depth}Tab closed. Returned to parent.")
                            
                                except Exception as e:
                                    print(f"{'  ' * depth}New tab navigation failed: {e}")
                                    try:
                                        new_page.close()
                                    except:
                                        pass
                    
                            else:
                                # FALLBACK: CLICK AND BACK (Legacy)
                                # Only if we couldn't find a URL
                        
                                # Click Find More OR Read More OR More
                                if is_button_selector:
                                    find_more_btn = card_locator # The locator IS the button
                                elif list_selector == ".DCItem" or "Securities" in list_selector:
                                    # For DCItem, look for a link or click the item itself
                                    if card_locator.locator("a").count() > 0:
                                        find_more_btn = card_locator.locator("a").first
                                    else:
                                        find_more_btn = card_locator
                                else:
                                    find_more_btn = card_locator.locator("button", has_text=re.compile(r"Find More|Read More|More", re.IGNORECASE))
    
                                if find_more_btn.count() > 0 and (find_more_btn.is_visible() or "Securities" in list_selector):
                                    print(f"{'  ' * depth}No URL found. Clicking '{title}' (Legacy Mode)...")
                            
                                    try:
                                        # Wait for spinner to disappear if present
                                        try:
                                            page.wait_for_selector(".loader", state="hidden", timeout=2000)
                                        except:
                                            pass
    
                                        previous_url = page.url
                                        current_url = page.url 
                                
                                        # Capture state before click
                                        try:
                                            previous_first_text = page.locator(list_selector).first.inner_text()
                                        except:
                                            previous_first_text = ""
                                        # Prepare recursion scope candidate BEFORE clicking
                                        # This is crucial because the button might disappear/detach after click
                                        recursion_scope_candidate = None
                                        try:
                                            if is_button_selector:
                                                recursion_scope_candidate = card_locator.locator("xpath=..")
                                            else:
                                                recursion_scope_candidate = card_locator
                                        except:
                                            pass

                                        # Click the item
                                        # Try standard click first
                                        try:
                                            find_more_btn.scroll_into_view_if_needed()
                                            find_more_btn.click(timeout=5000, force=True) 
                                        except Exception as e:
                                            print(f"{'  ' * depth}Standard click failed: {e}")
                                            # Try JS click
                                            try:
                                                print(f"{'  ' * depth}Attempting JS click...")
                                                find_more_btn.evaluate("element => element.click()")
                                            except Exception as e2:
                                                print(f"{'  ' * depth}JS click failed: {e2}")
                                                continue
                                
                                        # IMPROVED NAVIGATION CHECK
                                        navigation_success = False
                                        url_changed = False
                                
                                        # 1. Wait for URL change (fast check)
                                        try:
                                            page.wait_for_url(lambda u: u != current_url, timeout=3000)
                                            navigation_success = True
                                            url_changed = True
                                        except:
                                            pass
                                
                                        # 2. If URL didn't change, check for content update
                                        if not navigation_success:
                                            print(f"{'  ' * depth}URL didn't change. Checking content update...")
                                            
                                            # DEBUG: If we clicked the Short Layout button, check what happened
                                            if "btnProductCatalogCategoryShortLayoutFindMore" in str(find_more_btn):
                                                 print(f"{'  ' * depth}DEBUG: Clicked Short Layout button. Checking DOM...")
                                                 # Print the parent container HTML to see if items were added
                                                 try:
                                                     parent = find_more_btn.locator("xpath=../..")
                                                     print(f"{'  ' * depth}DEBUG: Parent HTML after click: {parent.inner_html()[:1000]}...")
                                                 except:
                                                     pass

                                            for _ in range(30): # Wait up to 3 seconds
                                                # Check if the list disappeared (meaning we moved to details)
                                                new_list_count = page.locator(list_selector).count()
                                                if new_list_count == 0:
                                                    navigation_success = True
                                                    break
                                        
                                                # Check if a details container appeared
                                                if page.locator(".product-details, #divProductCatalogProductDetails, .catagory_landing").count() > 0:
                                                    navigation_success = True
                                                    break
    
                                                # Check if the first item changed (meaning list updated)
                                                try:
                                                    current_first_text = page.locator(list_selector).first.inner_text()
                                                    if current_first_text != previous_first_text:
                                                        navigation_success = True
                                                        break
                                                except:
                                                    pass
                                            
                                                time.sleep(0.1)
                                    
                                        page.wait_for_load_state("domcontentloaded")
                                
                                        if navigation_success:
                                            # 3. Smart Wait
                                            try:
                                                page.wait_for_selector(
                                                    ".product_card, .sub_catagory_item, .product-card-item, .product-details, #divProductCatalogProductDetails, .catagory_landing, button:has-text('Find More'), button:has-text('Read More'), button:has-text('More')",
                                                    timeout=15000
                                                )
                                            except:
                                                print("Warning: Content might not have loaded fully.")
                                    
                                            # RECURSION CHECK
                                            is_details_page = "ProductDetails" in page.url
                                    
                                            has_items = False
                                            if page.locator(".product_card, .sub_catagory_item, .product-card-item").count() > 0:
                                                has_items = True
                                            elif page.locator("button:has-text('Find More'), button:has-text('Read More'), button:has-text('More')").count() > 0:
                                                has_items = True
                                    
                                            children_data = []
                                            if has_items and not is_details_page:
                                                print(f"{'  ' * depth}Found nested items. Recursing...")
                                                
                                                # Determine scope for recursion
                                                recursion_scope = None
                                                if not url_changed:
                                                    recursion_scope = recursion_scope_candidate
                                                    if recursion_scope is None:
                                                        print(f"{'  ' * depth}DEBUG: recursion_scope_candidate is None!")
                                                    else:
                                                        print(f"{'  ' * depth}DEBUG: recursion_scope set to candidate.")
                                                
                                                children_data = scrape_current_view(page, depth + 1, parent_titles=current_titles, scope_element=recursion_scope)
                                    
                                            if children_data:
                                                item_data["children"] = children_data
                                            else:
                                                # Leaf node: Scrape details
                                                if has_items:
                                                     print(f"{'  ' * depth}Recursion returned no items. Treating as leaf node...")
                                                else:
                                                     print(f"{'  ' * depth}Leaf node. Scraping details...")
                                        
                                                details_text = ""
                                                details_container = None
                                                if page.locator(".product-details").count() > 0:
                                                    details_container = page.locator(".product-details")
                                                elif page.locator("#divProductCatalogProductDetails").count() > 0:
                                                    details_container = page.locator("#divProductCatalogProductDetails")
                                                elif page.locator(".catagory_landing").count() > 0:
                                                    details_container = page.locator(".catagory_landing")
                                                elif page.locator(".section.gray-txt-1").count() > 0:
                                                    details_container = page.locator(".section.gray-txt-1")
                                                else:
                                                    details_container = page.locator("body")
    
                                                details_text = details_container.inner_text()
                                        
                                                # Extract tables if any
                                                tables = []
                                                if details_container.locator("table").count() > 0:
                                                    for i in range(details_container.locator("table").count()):
                                                        tbl = details_container.locator("table").nth(i)
                                                        rows = []
                                                        row_locs = tbl.locator("tr")
                                                        for r in range(row_locs.count()):
                                                            cols = row_locs.nth(r).locator("td, th")
                                                            row_data = [cols.nth(c).inner_text().strip() for c in range(cols.count())]
                                                            rows.append(row_data)
                                                        tables.append(rows)

                                                item_data["details"] = {
                                                    "full_text": details_text,
                                                    "url": page.url,
                                                    "tables": tables 
                                                }
                                    
                                            # Go Back
                                            print(f"{'  ' * depth}Going back...")
                                            page.go_back()
                                    
                                            try:
                                                page.wait_for_url(current_url, timeout=10000, wait_until="domcontentloaded")
                                            except:
                                                print(f"Go back failed or timed out. Forcing navigation to {current_url}...")
                                                page.goto(current_url, wait_until="domcontentloaded")
                                    
                                            try:
                                                page.wait_for_selector(list_selector, timeout=30000)
                                            except:
                                                pass
                                        else:
                                            print(f"{'  ' * depth}Navigation failed. Skipping recursion for this item.")
                                
                                    except Exception as e:
                                        print(f"Error processing '{title}': {e}")
                                        if page.url != url and depth == 0:
                                            page.goto(url, wait_until="domcontentloaded")
                                            try:
                                                page.wait_for_selector(list_selector, timeout=10000)
                                            except:
                                                pass
                                else:
                                    print(f"No 'Find More' button found for '{title}'.")
                        
                    local_data.append(item_data)
                
                # Fallback: Content-Only Page
                # Check if we have any VALID items (not just failed ones or empty ones)
                valid_items = [item for item in local_data if item.get("details") or item.get("children")]
                
                if not valid_items:
                    print(f"{'  ' * depth}No valid list items found. Checking for direct page content...")
                    content_selectors = [
                        "#divProductCatalogProductDetails", 
                        ".section.gray-txt-1", 
                        ".AllPageContent",
                        "#PageContent"
                    ]
                    
                    content_found = False
                    for sel in content_selectors:
                        if page.locator(sel).count() > 0:
                            print(f"{'  ' * depth}Found content container: {sel}")
                            container = page.locator(sel).first
                            
                            # Extract text
                            full_text = container.inner_text()
                            
                            # Extract tables
                            tables = []
                            if container.locator("table").count() > 0:
                                for i in range(container.locator("table").count()):
                                    tbl = container.locator("table").nth(i)
                                    rows = []
                                    row_locs = tbl.locator("tr")
                                    for r in range(row_locs.count()):
                                        cols = row_locs.nth(r).locator("td, th")
                                        row_data = [cols.nth(c).inner_text().strip() for c in range(cols.count())]
                                        rows.append(row_data)
                                    tables.append(rows)
                            
                            # Create a single item for this page
                            page_title = "Page Content"
                            try:
                                page_title = page.title()
                            except:
                                pass
                                
                            item_data = {
                                "product_name": page_title,
                                "summary_raw": full_text[:200] + "...", # Brief summary
                                "scraped_at": str(datetime.now()),
                                "details": {
                                    "full_text": full_text,
                                    "tables": tables,
                                    "url": page.url
                                }
                            }
                            local_data.append(item_data)
                            content_found = True
                            break
                    
                    if not content_found:
                         print(f"{'  ' * depth}No content found on generic fallback.")

                # Incremental Save (Depth 0 only)
                if depth == 0:
                    try:
                        with open(output_path, 'w', encoding='utf-8') as f:
                            json.dump(local_data, f, indent=2, ensure_ascii=False)
                        print(f"{'  ' * depth}Saved progress to {output_path}")
                    except Exception as e:
                        print(f"Error saving progress: {e}")
                
                return local_data
                
                return local_data
    
            data = scrape_current_view(page)
            browser.close()

    except KeyboardInterrupt:
        print("\nScraping interrupted by user.")
    except Exception as e:
        print(f"\nAn error occurred: {e}")
    finally:
        # Save Data
        if data:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            print(f"\nScraping Complete (or Interrupted). Data saved to {output_path}")
        else:
            print("\nNo data collected to save.")

if __name__ == "__main__":
    print("Starting scraper...", flush=True)
    parser = argparse.ArgumentParser(description="Scrape NBE product pages.")
    parser.add_argument("url", nargs="?", help="Target URL to scrape or path to a text file containing URLs")
    parser.add_argument("-o", "--output", help="Output JSON file path (ignored for batch processing)")
    
    args = parser.parse_args()
    
    if args.url and args.url.endswith(".txt"):
        # Batch Processing
        try:
            with open(args.url, 'r') as f:
                urls = [line.strip() for line in f if line.strip()]
            
            print(f"Found {len(urls)} URLs in {args.url}. Starting batch processing...")
            
            for i, url in enumerate(urls):
                print(f"\n--- Processing URL {i+1}/{len(urls)}: {url} ---")
                try:
                    scrape_nbe_comprehensive(url)
                except Exception as e:
                    print(f"Failed to scrape {url}: {e}")
                    continue
                    
            print("\nBatch processing complete.")
            
        except Exception as e:
            print(f"Error reading batch file: {e}")
    else:
        # Single URL Processing
        scrape_nbe_comprehensive(args.url, args.output)
