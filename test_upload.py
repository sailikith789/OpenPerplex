import requests
import os

BASE_URL = "http://127.0.0.1:5000"

def test_upload():
    # Create a dummy PDF if none exist
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n4 0 obj\n<< /Length 15 >>\nstream\nBT /F1 12 Tf 0 0 Td (Hello World) Tj ET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000101 00000 n \n0000000213 00000 n \ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n278\n%%EOF"
    test_pdf = "test.pdf"
    with open(test_pdf, "wb") as f:
        f.write(pdf_content)

    print(f"Uploading {test_pdf}...")
    with open(test_pdf, "rb") as f:
        res = requests.post(f"{BASE_URL}/api/upload", files={"file": f})
    
    print(f"Status: {res.status_code}")
    print(f"Response: {res.json()}")

    # Cleanup
    if os.path.exists(test_pdf):
        os.remove(test_pdf)

if __name__ == "__main__":
    try:
        test_upload()
    except Exception as e:
        print(f"Error: {e}")
