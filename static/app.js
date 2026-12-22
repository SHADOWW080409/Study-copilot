const pdfInput = document.getElementById("pdfInput");
const uploadStatus = document.getElementById("uploadStatus");
const docSelect = document.getElementById("docSelect");
const chatBox = document.getElementById("chatBox");
const askForm = document.getElementById("askForm");
const questionInput = document.getElementById("questionInput");
const quizBtn = document.getElementById("quizBtn");

// Register Service Worker so browsers allow installing as an App (PWA)
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/static/sw.js");
}

async function loadDocs() {
  const res = await fetch("/api/docs");
  const data = await res.json();
  docSelect.innerHTML = '<option value="">All Documents</option>';
  data.documents.forEach((doc) => {
    const opt = document.createElement("option");
    opt.value = doc;
    opt.textContent = doc;
    docSelect.appendChild(opt);
  });
}

function addMessage(text, role, citations = []) {
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.textContent = text;

  if (citations.length) {
    const citeWrap = document.createElement("div");
    citeWrap.className = "citations";
    const seen = new Set();
    citations.forEach((c) => {
      const key = `${c.filename}-p${c.page}`;
      if (seen.has(key)) return;
      seen.add(key);
      const badge = document.createElement("span");
      badge.className = "cite-badge";
      badge.textContent = `${c.filename} · p.${c.page}`;
      badge.title = c.snippet;
      citeWrap.appendChild(badge);
    });
    div.appendChild(citeWrap);
  }

  chatBox.appendChild(div);
  chatBox.scrollTop = chatBox.scrollHeight;
  return div;
}

pdfInput.addEventListener("change", async () => {
  const file = pdfInput.files[0];
  if (!file) return;
  uploadStatus.textContent = `Indexing ${file.name}...`;

  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch("/api/upload", { method: "POST", body: formData });
  const data = await res.json();
  if (res.ok) {
    uploadStatus.textContent = `Indexed ${data.chunks_indexed} chunks from ${data.filename}`;
    await loadDocs();
    docSelect.value = data.filename;
  } else {
    uploadStatus.textContent = data.detail || "Upload failed.";
  }
});

askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question) return;

  addMessage(question, "user");
  questionInput.value = "";
  const loading = addMessage("Searching your notes...", "bot");

  const res = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, filename: docSelect.value || null }),
  });
  const data = await res.json();
  loading.remove();
  addMessage(data.answer, "bot", data.citations || []);
});

quizBtn.addEventListener("click", async () => {
  const filename = docSelect.value;
  if (!filename) {
    alert("Select a specific PDF from 'Your Notes' first.");
    return;
  }
  const loading = addMessage(`Generating practice quiz from ${filename}...`, "bot");
  const res = await fetch("/api/quiz", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename, num_questions: 5 }),
  });
  const data = await res.json();
  loading.remove();

  const container = addMessage(`Practice Quiz — ${filename}`, "bot");
  data.questions.forEach((q, idx) => {
    const card = document.createElement("div");
    card.className = "quiz-card";
    card.innerHTML = `<strong>Q${idx + 1}. ${q.question}</strong>`;

    q.options.forEach((optText, i) => {
      const btn = document.createElement("button");
      btn.className = "quiz-opt";
      btn.textContent = optText;
      btn.onclick = () => {
        btn.classList.add(i === q.answer_index ? "correct" : "wrong");
        const exp = document.createElement("p");
        exp.style.marginTop = "6px";
        exp.style.fontSize = "0.85rem";
        exp.textContent = `Page ${q.page}: ${q.explanation}`;
        if (!card.querySelector("p")) card.appendChild(exp);
      };
      card.appendChild(btn);
    });
    container.appendChild(card);
  });
});

loadDocs();
