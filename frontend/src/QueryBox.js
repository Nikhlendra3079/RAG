import React, { useState } from "react";
import axios from "axios";

function QueryBox() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");

  const handleQuery = async () => {
    try {
      const res = await axios.post("http://localhost:5000/query", {
        question: question
      });
      setAnswer(res.data.answer || "No answer returned");
    } catch (err) {
      console.error(err);
      setAnswer("Error fetching answer");
    }
  };

  return (
    <div>
      <h2>Ask a Question</h2>
      <textarea value={question} onChange={e => setQuestion(e.target.value)} />
      <button onClick={handleQuery}>Ask</button>
      <p><strong>Answer:</strong> {answer}</p>
    </div>
  );
}

export default QueryBox;
