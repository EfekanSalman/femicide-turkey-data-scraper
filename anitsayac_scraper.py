import requests
from bs4 import BeautifulSoup
import pandas as pd
import urllib3
import time
import re
import sys

# Suppress SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def parse_detail_page(soup):
    """
    Extracts structured data from the detail page text using regex patterns.
    """
    # Get all text, separating lines with newlines
    text = soup.get_text(separator="\n", strip=True)

    data = {}

    # Regex patterns for common fields (Turkish labels)
    # logic: Find the label (e.g., "Yaşı:") and capture everything until the end of the line
    patterns = {
        'Date': r'Tarih\s*[:]\s*(.*)',
        'Age': r'Yaşı\s*[:]\s*(.*)',
        'City': r'İl\s*[:]\s*(.*)',
        'District': r'İlçe\s*[:]\s*(.*)',
        'Reason': r'Neden\s*[:]\s*(.*)',
        'Perpetrator': r'Fail\s*[:]\s*(.*)',
        'Protection_Order': r'Korunma\s*[:]\s*(.*)',
        'Method_of_Killing': r'Yöntem\s*[:]\s*(.*)',
        'Status': r'Durum\s*[:]\s*(.*)'
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            # Clean up the extracted text
            value = match.group(1).strip()
            data[key] = value

    # Also store a snippet of the raw text as a backup/context
    # (Replacing newlines with pipes | to keep it on one line in CSV)
    data['Details_Raw'] = text[:500].replace("\n", " | ")

    return data


def scrape_anitsayac():
    url = "https://anitsayac.com/"
    print(f"Connecting to {url}...")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    try:
        response = requests.get(url, headers=headers, verify=False)
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    soup = BeautifulSoup(response.content, 'html.parser')

    data_list = []

    print("Scanning HTML for name links...")

    exclude_list = [
        'anasayfa', 'veriler', 'arama', 'duyurular', 'talep formu', 'iletişim',
        'english', 'giriş', 'kullanıcı', 'daha fazla', 'linkler', 'hakkında',
        'tıklayınız', 'instagram', 'facebook', 'twitter', 'youtube', '2024',
        '2023', '2008', 'açıklama', 'description'
    ]

    current_year = "Unknown"
    all_elements = soup.find_all(['a', 'h1', 'h2', 'div', 'span', 'p'])

    # 1. First Pass: Collect all Links
    for element in all_elements:
        text = element.get_text(strip=True)

        if text.isdigit() and 2008 <= int(text) <= 2025:
            current_year = text
            continue

        if element.name == 'a':
            name = text
            href = element.get('href', '')

            if not name: continue
            if len(name) < 3: continue
            if len(name) > 50: continue
            if any(ex in name.lower() for ex in exclude_list): continue
            if 'http' in name.lower(): continue

            full_link = href if 'http' in href else f"https://anitsayac.com/{href}"

            data_list.append({
                'Name': name,
                'Year': current_year,
                'Source_Link': full_link
            })

    print(f"Found {len(data_list)} records. Starting Deep Scrape...")
    print("Press Ctrl+C to stop safely at any time.\n")

    # 2. Second Pass: Deep Scrape
    detailed_data = []
    total = len(data_list)
    filename = "femicide_in_turkey_2008_2024.csv"

    try:
        for index, item in enumerate(data_list):
            print(f"[{index + 1}/{total}] Processing: {item['Name']}...", end="\r")

            try:
                # Polite delay
                time.sleep(0.5)

                det_resp = requests.get(item['Source_Link'], headers=headers, verify=False, timeout=10)

                if det_resp.status_code == 200:
                    det_soup = BeautifulSoup(det_resp.content, 'html.parser')
                    details = parse_detail_page(det_soup)
                    item.update(details)  # Merge new details into the item
                else:
                    item['Details_Raw'] = f"Error: Status {det_resp.status_code}"

            except Exception as e:
                # If a single link fails, don't crash the whole script
                item['Details_Raw'] = f"Error: {str(e)}"

            detailed_data.append(item)

            # AUTO-SAVE every 50 records
            if (index + 1) % 50 == 0:
                temp_df = pd.DataFrame(detailed_data)
                temp_df.to_csv(filename, index=False, encoding='utf-8-sig')

    except KeyboardInterrupt:
        print("\n\nScript stopped by user! Saving collected data...")
    except Exception as e:
        print(f"\n\nAn error occurred: {e}")
    finally:
        # Final Save
        df = pd.DataFrame(detailed_data)
        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"\n\nDone! {len(detailed_data)} records saved to {filename}")


if __name__ == "__main__":
    scrape_anitsayac()