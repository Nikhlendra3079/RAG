import React, { useState } from "react";
import axios from "axios";

function ChatInterface() {
  const [query, setQuery] = useState("");
  const [response, setResponse] = useState("");
  const [uploadStatus, setUploadStatus] = useState("");
  const [loading, setLoading] = useState(false);

  const handleFileChange = async (e) => {
    const selectedFile = e.target.files[0];

    if (selectedFile) {
      const formData = new FormData();
      formData.append("file", selectedFile);

      try {
        setUploadStatus("Uploading...");
        await axios.post("http://localhost:5000/upload", formData);
        setUploadStatus("✅ File uploaded");
      } catch (error) {
        console.error(error);
        setUploadStatus("❌ Upload failed");
      }
    }
  };

  const handleSendQuery = async () => {
  if (!query.trim()) return;

  try {
    setLoading(true);
    const res = await axios.post("http://localhost:5000/query", {
      question: query.trim(),  // ✅ Fix here
    });
    setResponse(res.data.response || "No response received.");
  } catch (error) {
    console.error(error);
    setResponse("❌ Error querying DeepSeek.");
  } finally {
    setLoading(false);
    setQuery("");
  }
  };


  return (
    <div style={styles.container}>
      <div style={styles.card}>
        <h2 style={styles.heading}>🧠 RAG Chat Interface</h2>

        <div style={styles.uploadSection}>
          <input type="file" onChange={handleFileChange} style={styles.fileInput} />
          <p style={styles.status}>{uploadStatus}</p>
        </div>

        <div style={styles.chatSection}>
          <input
            type="text"
            placeholder="Ask a question..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            style={styles.queryInput}
          />
          <button onClick={handleSendQuery} style={styles.sendButton} disabled={loading}>
            {loading ? "Sending..." : "Send"}
          </button>
        </div>

        <div style={styles.responseBox}>
          <strong>DeepSeek:</strong>
          <p>{response}</p>
        </div>
      </div>
    </div>
  );
}

const styles = {
  container: {
    display: "flex",
    justifyContent: "center",
    padding: "2rem",
  },
  card: {
    width: "100%",
    maxWidth: "600px",
    padding: "2rem",
    backgroundColor: "#fefefe",
    borderRadius: "12px",
    boxShadow: "0 4px 12px rgba(0, 0, 0, 0.1)",
  },
  heading: {
    textAlign: "center",
    marginBottom: "1.5rem",
  },
  uploadSection: {
    marginBottom: "1.5rem",
  },
  fileInput: {
    width: "100%",
    padding: "0.5rem",
    borderRadius: "6px",
    border: "1px solid #ccc",
  },
  status: {
    fontSize: "0.9rem",
    marginTop: "0.5rem",
    color: "#444",
    fontStyle: "italic",
  },
  chatSection: {
    display: "flex",
    gap: "0.5rem",
    marginBottom: "1.5rem",
  },
  queryInput: {
    flex: 1,
    padding: "0.5rem",
    borderRadius: "6px",
    border: "1px solid #ccc",
  },
  sendButton: {
    padding: "0.5rem 1rem",
    backgroundColor: "#007BFF",
    color: "white",
    border: "none",
    borderRadius: "6px",
    cursor: "pointer",
  },
  responseBox: {
    padding: "1rem",
    backgroundColor: "#f4f4f4",
    borderRadius: "8px",
    minHeight: "80px",
    color: "#222",
  },
};

export default ChatInterface;
