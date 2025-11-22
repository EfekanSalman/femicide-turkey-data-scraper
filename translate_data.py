import pandas as pd


def translate_csv():
    input_file = "femicide_in_turkey_2008_2024.csv"
    output_file = "femicide_turkey_english.csv"

    print(f"Reading {input_file}...")
    try:
        df = pd.read_csv(input_file)
    except FileNotFoundError:
        print(f"Error: Could not find {input_file}. Make sure it is in the same folder.")
        return

    print("Translating columns...")

    # --- 1. AGE TRANSLATION ---
    # Maps Turkish values to English.
    # If a value isn't in the list (like a specific number "25"), it stays as "25".
    age_mapping = {
        "Reşit": "Adult",
        "Reşit Değil": "Minor",
        "Bilinmiyor": "Unknown",
        "Yaşlı": "Elderly"
    }
    # 'map' translates matches, 'fillna' keeps original values for non-matches (like numbers)
    if 'Age' in df.columns:
        df['Age'] = df['Age'].map(age_mapping).fillna(df['Age'])

    # --- 2. PERPETRATOR TRANSLATION (Common Terms) ---
    perp_mapping = {
        "Koca": "Husband",
        "Eşi": "Spouse",
        "Erkek Arkadaş": "Boyfriend",
        "Baba": "Father",
        "Oğul": "Son",
        "Tanıdık": "Acquaintance",
        "Akraba": "Relative",
        "Bilinmiyor": "Unknown",
        "Eski Koca": "Ex-Husband",
        "Eski Erkek Arkadaş": "Ex-Boyfriend",
        "Yabancı": "Stranger",
        "Hırsız": "Thief",
        "Erkek Kardeş": "Brother",
        "Abi": "Brother (Older)",
        "Ağabey": "Brother (Older)"  # Added for completeness/robustness
    }
    if 'Perpetrator' in df.columns:
        df['Perpetrator'] = df['Perpetrator'].map(perp_mapping).fillna(df['Perpetrator'])

    # --- 3. REASON TRANSLATION ---
    reason_mapping = {
        "Şüpheli": "Suspicious Death",
        "Şüpheli Ölüm": "Suspicious Death",
        "Boşanmak istemesi": "Wanting Divorce",
        "Boşanma": "Divorce",
        "Bilinmiyor": "Unknown",
        "Kıskançlık": "Jealousy",
        "Ekonomik": "Economic",
        "Reddedilme": "Rejection",
        "Ayrılma isteği": "Wanting to break up",
        "Tartışma": "Argument"
    }
    if 'Reason' in df.columns:
        df['Reason'] = df['Reason'].map(reason_mapping).fillna(df['Reason'])

    # --- 4. STATUS TRANSLATION ---
    status_mapping = {
        "İntihar": "Suicide",
        "Tutuklu": "Arrested",
        "Firar": "Fugitive",
        "Bilinmiyor": "Unknown",
        "Serbest": "Released"
    }
    if 'Status' in df.columns:
        df['Status'] = df['Status'].map(status_mapping).fillna(df['Status'])

    # Save to a new English file
    df.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"Success! Translated data saved to: {output_file}")


if __name__ == "__main__":
    translate_csv()