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

        # Check for year headers to update context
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
                'Year': current_year,  # This value is now considered temporary/unreliable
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
                    item.update(details)  # Merge new details into the item (including reliable 'Date')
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

        # --- DATA CLEANUP: FIX FLAWED 'Year' COLUMN ---
        if 'Date' in df.columns:
            print("Correcting 'Year' column using reliable 'Date' data...")
            # 1. Convert 'Date' column (in DD/MM/YYYY string format) to datetime objects
            df['Corrected_Date'] = pd.to_datetime(df['Date'], format='%d/%m/%Y', errors='coerce')

            # 2. Extract the correct year and overwrite the potentially flawed 'Year' column
            # Fill NaNs (where date parsing failed) with 0 and convert to integer
            df['Year'] = df['Corrected_Date'].dt.year.fillna(0).astype(int)

            # 3. Drop the temporary datetime column used for calculation
            df.drop(columns=['Corrected_Date'], inplace=True)

        # --- TRANSLATION BLOCK START ---
        print("Translating key columns to English...")

        # Age Mapping
        age_map = {"Reşit": "Adult", "Reşit Değil": "Minor", "Bilinmiyor": "Unknown"}
        if 'Age' in df.columns:
            df['Age'] = df['Age'].map(age_map).fillna(df['Age'])

        # Perpetrator Mapping (Common terms)
        perp_map = {
            "Koca": "Husband", "Eşi": "Spouse", "Erkek Arkadaş": "Boyfriend",
            "Eski Koca": "Ex-Husband", "Baba": "Father", "Oğul": "Son",
            "Tanıdık": "Acquaintance", "Akraba": "Relative", "Bilinmiyor": "Unknown"
        }
        if 'Perpetrator' in df.columns:
            df['Perpetrator'] = df['Perpetrator'].map(perp_map).fillna(df['Perpetrator'])

        # Reason Mapping
        reason_map = {
            "Şüpheli": "Suspicious Death", "Boşanmak istemesi": "Wanting Divorce",
            "Kıskançlık": "Jealousy", "Reddedilme": "Rejection"
        }
        if 'Reason' in df.columns:
            df['Reason'] = df['Reason'].map(reason_map).fillna(df['Reason'])
        # --- TRANSLATION BLOCK END ---

        df.to_csv(filename, index=False, encoding='utf-8-sig')
        print(f"\n\nDone! {len(detailed_data)} records saved to {filename}")


if __name__ == "__main__":
    scrape_anitsayac()