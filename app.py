import os
import re
import math
import json
from collections import Counter
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import google.generativeai as genai
import pdfplumber
import PyPDF2 # Keep for page count if needed, or switch to pdfplumber

# Serve static files (CSS, JS) from the same directory as app.py
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=BASE_DIR, static_url_path='')
CORS(app)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
STORE_FILE = os.path.join(BASE_DIR, 'document_store.json')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

genai.configure(api_key="AIzaSyAvPiq3cDGqsxC1dJemPh3PvTlfeDjkX4E")
model = genai.GenerativeModel('gemma-3-27b-it')
chat_session = model.start_chat(history=[])

# ---------------------------------------------------------------------------
# Persistent document store (saved to JSON so it survives restarts)
# ---------------------------------------------------------------------------
# Each entry: {"filename": str, "chunks": [str, ...]}
document_store: list[dict] = []


def save_store():
    """Save document store to disk."""
    with open(STORE_FILE, 'w', encoding='utf-8') as f:
        json.dump(document_store, f, ensure_ascii=False)


def load_store():
    """Load document store from disk on startup."""
    global document_store
    if os.path.exists(STORE_FILE):
        try:
            with open(STORE_FILE, 'r', encoding='utf-8') as f:
                document_store = json.load(f)
            print(f"Loaded {len(document_store)} document(s) from store.")
        except Exception as e:
            print(f"Warning: Could not load store: {e}")
            document_store = []
    else:
        document_store = []


# Load existing documents on startup
load_store()


def extract_text_from_pdf(filepath: str) -> str:
    """Read every page of a PDF using pdfplumber and return the concatenated text."""
    text_parts = []
    try:
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception as e:
        print(f"Error in pdfplumber extraction: {e}")
    return "\n".join(text_parts)


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> list[str]:
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk.strip())
        start += chunk_size - overlap
    return chunks


# ---- lightweight TF-IDF retrieval (no external vector DB needed) ----------

def _tokenize(text: str) -> list[str]:
    return re.findall(r'\w+', text.lower())


def _compute_idf(corpus_tokens: list[list[str]]) -> dict[str, float]:
    n = len(corpus_tokens)
    doc_freq: Counter = Counter()
    for tokens in corpus_tokens:
        doc_freq.update(set(tokens))
    return {term: math.log((n + 1) / (df + 1)) + 1 for term, df in doc_freq.items()}


def _tfidf_vector(tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
    tf = Counter(tokens)
    return {t: (1 + math.log(c)) * idf.get(t, 1.0) for t, c in tf.items()}


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    common = set(a) & set(b)
    if not common:
        return 0.0
    dot = sum(a[k] * b[k] for k in common)
    mag_a = math.sqrt(sum(v * v for v in a.values()))
    mag_b = math.sqrt(sum(v * v for v in b.values()))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot / (mag_a * mag_b)


def retrieve_relevant_chunks(query: str, top_k: int = 5) -> list[dict]:
    """Return the top-k most relevant chunks across all uploaded documents."""
    all_chunks: list[tuple[str, str]] = []  # (filename, chunk_text)
    for doc in document_store:
        for chunk in doc["chunks"]:
            all_chunks.append((doc["filename"], chunk))

    if not all_chunks:
        return []

    corpus_tokens = [_tokenize(c) for _, c in all_chunks]
    query_tokens = _tokenize(query)
    corpus_tokens_with_query = corpus_tokens + [query_tokens]
    idf = _compute_idf(corpus_tokens_with_query)

    query_vec = _tfidf_vector(query_tokens, idf)
    scored = []
    for idx, (fname, chunk_text) in enumerate(all_chunks):
        chunk_vec = _tfidf_vector(corpus_tokens[idx], idf)
        score = _cosine(query_vec, chunk_vec)
        scored.append({"filename": fname, "text": chunk_text, "score": score})

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route('/')
def serve_index():
    """Serve the frontend HTML page."""
    return send_from_directory(BASE_DIR, 'index.html')

@app.route('/api/upload', methods=['POST'])
def upload_pdf():
    """Accept a PDF file, extract text, chunk it, and store it for RAG."""
    if 'file' not in request.files:
        return jsonify({"error": "No file part in request"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400

    if not file.filename.lower().endswith('.pdf'):
        return jsonify({"error": "Only PDF files are supported"}), 400

    # Save the file
    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    try:
        raw_text = extract_text_from_pdf(filepath)
        if not raw_text.strip():
            return jsonify({"error": "Could not extract any text from the PDF. It may be image-based."}), 400

        chunks = chunk_text(raw_text)

        # Store and persist to disk
        document_store.append({"filename": file.filename, "chunks": chunks})
        save_store()

        return jsonify({
            "status": "success",
            "filename": file.filename,
            "pages_extracted": len(PyPDF2.PdfReader(filepath).pages),
            "chunks_created": len(chunks),
            "text_preview": raw_text[:300] + ("..." if len(raw_text) > 300 else "")
        })
    except Exception as e:
        print(f"Error processing PDF: {e}")
        return jsonify({"error": f"Failed to process PDF: {str(e)}"}), 500


@app.route('/api/documents', methods=['GET'])
def list_documents():
    """Return a list of all uploaded documents."""
    docs = [{"filename": d["filename"], "chunks": len(d["chunks"])} for d in document_store]
    return jsonify({"documents": docs})


@app.route('/api/clear', methods=['POST'])
def clear_documents():
    """Clear all documents from memory, disk, and the uploads folder. Also resets chat session."""
    global document_store
    document_store = []
    save_store()

    # Optional: Clear physical files in uploads folder
    try:
        for filename in os.listdir(UPLOAD_FOLDER):
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)
    except Exception as e:
        print(f"Error clearing uploads folder: {e}")

    return jsonify({"status": "success", "message": "Document store and uploads cleared."})


@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json

    if not data or 'message' not in data:
        return jsonify({"error": "No message provided"}), 400

    user_message = data['message']

    try:
        # ---- RAG: retrieve context if documents exist ----
        context_block = ""
        sources = []

        if document_store:
            # Check if user is asking a broad/summary question
            broad_keywords = ['summarize', 'summary', 'overview', 'what is this',
                              'about', 'explain', 'describe', 'tell me', 'contents',
                              'main points', 'key points', 'pdf', 'document', 'file']
            is_broad_query = any(kw in user_message.lower() for kw in broad_keywords)

            if is_broad_query:
                # For broad queries, grab the first chunks from each document
                # to give the model a wide overview
                context_parts = []
                for doc in document_store:
                    # Take the first 5 chunks (roughly the beginning of the doc)
                    sample_chunks = doc["chunks"][:5]
                    for chunk in sample_chunks:
                        context_parts.append(f"[Source: {doc['filename']}]\n{chunk}")
                    if doc['filename'] not in sources:
                        sources.append(doc['filename'])
                context_block = "\n\n---\n\n".join(context_parts)
            else:
                # For specific queries, use TF-IDF retrieval
                relevant = retrieve_relevant_chunks(user_message, top_k=5)
                # Always include context if we have documents (no score threshold)
                if relevant:
                    context_parts = []
                    for r in relevant:
                        context_parts.append(f"[Source: {r['filename']}]\n{r['text']}")
                        if r['filename'] not in sources:
                            sources.append(r['filename'])
                    context_block = "\n\n---\n\n".join(context_parts)

        if context_block:
            augmented_prompt = (
                "You are a helpful assistant. The user has uploaded PDF documents. "
                "Use the following document excerpts to answer the user's question accurately. "
                "Always reference the content from the documents in your answer.\n\n"
                "=== DOCUMENT CONTEXT ===\n"
                f"{context_block}\n"
                "=== END CONTEXT ===\n\n"
                f"User question: {user_message}"
            )
        else:
            augmented_prompt = user_message

        response = chat_session.send_message(augmented_prompt)

        return jsonify({
            "response": response.text,
            "status": "success",
            "sources": sources
        })
    except Exception as e:
        print(f"Error generating response: {e}")
        return jsonify({
            "error": "Failed to generate response from Gemini API.",
            "details": str(e)
        }), 500


if __name__ == '__main__':
    print("Starting Flask server on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
