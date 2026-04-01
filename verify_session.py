import requests

BASE_URL = "http://127.0.0.1:5000"

def test_session_persistence():
    # 1. Set context in chat
    print("Setting context: 'My favorite color is Blue'...")
    res = requests.post(f"{BASE_URL}/api/chat", json={"message": "My favorite color is Blue. Remember that."})
    print(f"Status Code: {res.status_code}")
    print(f"Full Response: {res.text}")
    
    if res.status_code == 200:
        print(f"AI Response: {res.json().get('response', 'NO RESPONSE KEY')}")

    # 2. Upload a dummy PDF
    print("\nUploading test.pdf...")
    with open("app.py", "rb") as f:
        res = requests.post(f"{BASE_URL}/api/upload", files={"file": ("test.pdf", f)})
    print(f"Upload Status: {res.status_code}")

    # 3. Clear (Click "New Thread")
    print("\nClearing (New Thread)...")
    requests.post(f"{BASE_URL}/api/clear")

    # 4. Verify PDF is gone
    print("\nChecking documents...")
    res = requests.get(f"{BASE_URL}/api/documents")
    print(f"Docs: {res.json()}")

    # 5. Verify Chat History persists
    print("\nAsking: 'What is my favorite color?'...")
    res = requests.post(f"{BASE_URL}/api/chat", json={"message": "What is my favorite color?"})
    print(f"Status Code: {res.status_code}")
    print(f"Full Response: {res.text}")
    if res.status_code == 200:
        print(f"AI Response: {res.json().get('response', 'NO RESPONSE KEY')}")

if __name__ == "__main__":
    try:
        test_session_persistence()
    except Exception as e:
        print(f"Error: {e}")
