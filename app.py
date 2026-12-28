from flask import Flask, render_template, request, session, redirect, url_for, send_file, send_from_directory
import os
import re
from PyPDF2 import PdfReader
from io import BytesIO

app = Flask(__name__)
app.secret_key = "supersecretkey"

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# ---------------- USERS ---------------- #
users = {"test": "test"}  # default test user

# ---------------- PDF FUNCTIONS ---------------- #
def extract_text_from_pdf(filepath):
    reader = PdfReader(filepath)
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + " "
    return text

def get_best_match(text, question):
    question = re.sub(r'[^\w\s]', '', question.lower())
    question_words = question.split()
    chunks = text.split(". ")
    scored_chunks = []
    for chunk in chunks:
        chunk_clean = re.sub(r'[^\w\s]', '', chunk.lower())
        score = sum(2 for word in question_words if word in chunk_clean)
        if score > 0:
            scored_chunks.append((score, chunk.strip()))
    scored_chunks.sort(reverse=True, key=lambda x: x[0])
    if not scored_chunks:
        return "No relevant answer found in document."
    # Highlight matching words
    highlighted = []
    for score, chunk in scored_chunks[:5]:
        temp = chunk
        for word in question_words:
            temp = re.sub(f"(?i)\\b({re.escape(word)})\\b", r"<mark>\1</mark>", temp)
        highlighted.append(temp)
    return "\n\n".join(highlighted)

def summarize_text(text):
    sentences = text.split(". ")
    if len(sentences) <= 5:
        return ". ".join(sentences)
    sentences.sort(key=lambda x: len(x), reverse=True)
    return ". ".join(sentences[:5])

# Serve PDFs
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ---------------- LOGIN / REGISTER ---------------- #
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        if username in users and users[username] == password:
            session["username"] = username
            return redirect(url_for("index"))
        else:
            return "Invalid credentials! Try again."
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        if username in users:
            return "Username exists! Try another."
        users[username] = password
        session["username"] = username
        return redirect(url_for("index"))
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.pop("username", None)
    session.pop("uploaded_files", None)
    session.pop("chat_history", None)
    return redirect(url_for("login"))

# ---------------- MAIN DASHBOARD ---------------- #
@app.route("/", methods=["GET", "POST"])
def index():
    if "username" not in session:
        return redirect(url_for("login"))

    answer = ""
    summary = ""
    uploaded_files = session.get("uploaded_files", [])
    selected_file = uploaded_files[0] if uploaded_files else ""
    chat_history = session.get("chat_history", [])

    if request.method == "POST":
        # Upload new PDF
        if "pdf_file" in request.files:
            file = request.files["pdf_file"]
            if file.filename != "":
                filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
                file.save(filepath)
                if file.filename not in uploaded_files:
                    uploaded_files.append(file.filename)
                session["uploaded_files"] = uploaded_files
                selected_file = file.filename

        # Select PDF from dropdown
        selected_file_form = request.form.get("selected_file")
        if selected_file_form:
            selected_file = selected_file_form

        # PDF Summary
        if "summary_btn" in request.form and selected_file:
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], selected_file)
            text = extract_text_from_pdf(filepath)
            summary = summarize_text(text)

        # Question
        question = request.form.get("question")
        if question and selected_file:
            filepath = os.path.join(app.config["UPLOAD_FOLDER"], selected_file)
            text = extract_text_from_pdf(filepath)
            answer = get_best_match(text, question)
            chat_history.append({"pdf": selected_file, "question": question, "answer": answer})
            session["chat_history"] = chat_history

        # Download answer
        if "download_btn" in request.form and answer:
            buffer = BytesIO()
            buffer.write(answer.encode("utf-8"))
            buffer.seek(0)
            return send_file(buffer, as_attachment=True, download_name="answer.txt", mimetype="text/plain")

    return render_template(
        "index.html",
        answer=answer,
        uploaded_files=uploaded_files,
        selected_file=selected_file,
        summary=summary,
        chat_history=chat_history,
        username=session["username"]
    )

if __name__ == "__main__":
    app.run(debug=True)
