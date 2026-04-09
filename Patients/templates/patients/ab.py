import os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from tqdm import tqdm

# 👉 Put your website URL here
BASE_URL = "https://www.einfosoft.com/templates/admin/redstar/source/light/index.html"

# 👉 Folder to save website
OUTPUT_DIR = "dashbos"

# Create folders
os.makedirs(OUTPUT_DIR, exist_ok=True)
ASSETS_DIR = os.path.join(OUTPUT_DIR, "assets")
os.makedirs(ASSETS_DIR, exist_ok=True)

headers = {
    "User-Agent": "Mozilla/5.0"
}

visited = set()


def download_file(url):
    try:
        response = requests.get(url, headers=headers, stream=True, timeout=10)
        if response.status_code == 200:
            filename = os.path.basename(urlparse(url).path)
            if not filename:
                filename = "file"

            filepath = os.path.join(ASSETS_DIR, filename)

            with open(filepath, "wb") as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)

            return filepath
    except:
        pass
    return None


def scrape_page(url):
    if url in visited:
        return
    visited.add(url)

    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.text, "html.parser")

        # Download CSS, JS, Images
        for tag in soup.find_all(["link", "script", "img"]):
            attr = "href" if tag.name == "link" else "src"
            file_url = tag.get(attr)

            if file_url:
                full_url = urljoin(url, file_url)

                if full_url.startswith("http"):
                    local_path = download_file(full_url)

                    if local_path:
                        tag[attr] = os.path.relpath(local_path, OUTPUT_DIR)

        # Save HTML
        filename = "index.html"
        filepath = os.path.join(OUTPUT_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(str(soup))

        print(f"Downloaded: {url}")

    except Exception as e:
        print(f"Error: {url} -> {e}")


# Run
scrape_page(BASE_URL)

print("\n✅ Website template downloaded successfully!")
