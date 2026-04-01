import requests
import os

BASE_URL = "http://127.0.0.1:5000"

def test():
    # 1. Check existing docs
    print("Checking documents...")
    res = requests.get(f"{BASE_URL}/api/documents")
    print(f"Docs: {res.json()}")

    # 2. Clear docs
    print("\nClearing documents...")
    res = requests.post(f"{BASE_URL}/api/clear")
    print(f"Clear status: {res.json()}")

    # 3. Check docs again
    print("\nChecking documents again...")
    res = requests.get(f"{BASE_URL}/api/documents")
    print(f"Docs after clear: {res.json()}")

    # 4. Check if uploads folder is empty (should be except for gitkeeps if any)
    uploads_files = os.listdir("uploads")
    print(f"\nFiles in uploads folder: {uploads_files}")

if __name__ == "__main__":
    try:
        test()
    except Exception as e:
        print(f"Error: {e}")
