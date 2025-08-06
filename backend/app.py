from flask import Flask, request, jsonify
from flask_cors import CORS
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader, CSVLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.chat_models import ChatOllama
from langchain.schema import Document
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import os, re, pandas as pd, logging, mysql.connector
from datetime import datetime

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app, origins=["http://localhost:3000"])

UPLOAD_FOLDER = "documents"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Setup logging
logging.basicConfig(filename='app.log', level=logging.INFO, format='%(asctime)s %(levelname)s:%(message)s')

# Models and paths
embeddings = OllamaEmbeddings(model="deepseek-r1:8b")
llm = ChatOllama(model="deepseek-r1:8b")
faiss_path = "faiss_index"
vectorstore = None

# ------------------ DB Connection ------------------ #
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("MYSQL_HOST"),
        user=os.getenv("MYSQL_USER"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE")
    )

# ------------------ Load & Process Document ------------------ #
def load_and_process(path):
    docs = []
    try:
        if path.endswith(".pdf"):
            docs.extend(PyPDFLoader(path).load())
        elif path.endswith(".docx"):
            docs.extend(Docx2txtLoader(path).load())
        elif path.endswith(".csv"):
            docs.extend(CSVLoader(path).load())
        elif path.endswith(".txt"):
            with open(path, "r", encoding="utf-8") as f:
                docs.append(Document(page_content=f.read()))
        elif path.endswith(".xlsx"):
            df = pd.read_excel(path, sheet_name=None)
            for _, data in df.items():
                docs.append(Document(page_content=data.to_string(index=False)))
        else:
            raise ValueError("Unsupported file format")

        chunks = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50).split_documents(docs)
        vs = FAISS.from_documents(chunks, embedding=embeddings)
        vs.save_local(faiss_path)
        return vs
    except Exception as e:
        logging.error(f"Error processing document: {e}")
        raise

# ------------------ Upload Endpoint ------------------ #
@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400

    save_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(save_path)
    global vectorstore
    try:
        vectorstore = load_and_process(save_path)
        return jsonify({"status": "processed"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ------------------ Query Endpoint ------------------ #
@app.route("/query", methods=["POST"])
def query():
    data = request.json
    question = data.get("question")
    session_id = data.get("session_id")

    if not question or not session_id:
        return jsonify({"error": "Missing required fields"}), 400

    global vectorstore
    if not vectorstore:
        vectorstore = FAISS.load_local(faiss_path, embeddings, allow_dangerous_deserialization=True)

    try:
        retriever = vectorstore.as_retriever()
        docs = retriever.invoke(question)
        context = "\n".join(doc.page_content for doc in docs[:3])
        prompt = f"Based on the context below, answer the user's question concisely.\n\nContext:\n{context}\n\nQuestion: {question}\nAnswer:"
        raw_response = llm.invoke(prompt).content
        cleaned_response = re.sub(r"<think>.*?</think>", "", raw_response, flags=re.DOTALL).strip()

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO messages (session_id, sender, message) VALUES (%s, %s, %s)", (session_id, "user", question))
        cursor.execute("INSERT INTO messages (session_id, sender, message) VALUES (%s, %s, %s)", (session_id, "bot", cleaned_response))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"response": cleaned_response})

    except Exception as e:
        logging.error(f"Query error: {e}")
        return jsonify({"error": "Failed to generate response"}), 500

# ------------------ Session Creation ------------------ #
@app.route("/session", methods=["POST"])
def create_session():
    user_id = request.json.get("user_id", 1)
    title = request.json.get("title", "New Chat")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO sessions (user_id, title) VALUES (%s, %s)", (user_id, title))
    conn.commit()
    session_id = cursor.lastrowid
    cursor.close()
    conn.close()
    return jsonify({"session_id": session_id})

# ------------------ Get All Messages ------------------ #
@app.route("/messages/<int:session_id>", methods=["GET"])
def get_messages(session_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM messages WHERE session_id = %s ORDER BY timestamp ASC", (session_id,))
    messages = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(messages)

# ------------------ Delete a Message ------------------ #
@app.route("/message/<int:message_id>", methods=["DELETE"])
def delete_message(message_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM messages WHERE id = %s", (message_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"status": "deleted"})

# ------------------ Register ------------------ #
@app.route("/register", methods=["POST"])
def register():
    data = request.json
    username = data.get("username")
    password = data.get("password")

    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    password_hash = generate_password_hash(password)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", (username, password_hash))
        conn.commit()
        return jsonify({"status": "registered"}), 201
    except mysql.connector.IntegrityError:
        return jsonify({"error": "Username already exists"}), 409
    finally:
        cursor.close()
        conn.close()

# ------------------ Login ------------------ #
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username")
    password = data.get("password")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if user and check_password_hash(user["password_hash"], password):
        return jsonify({"status": "success", "user_id": user["id"]})
    else:
        return jsonify({"error": "Invalid username or password"}), 401

if __name__ == "__main__":
    app.run(debug=True)
