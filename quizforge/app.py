import os
import io
import re
import json
import sqlite3
import secrets
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta, date as dt_date

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("QUIZFORGE_DB", os.path.join(BASE_DIR, "quizforge.db"))
MAX_UPLOAD_MB = int(os.environ.get("QUIZFORGE_MAX_UPLOAD_MB", "10"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx"}
DIFFICULTY_LEVELS = ("Easy", "Moderate", "Hard")
ROLL_NUMBER_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,32}$")

app = Flask(__name__, static_folder="static")
app.secret_key = os.environ.get("QUIZFORGE_SECRET", secrets.token_hex(32))


def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execut    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin main    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin main    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin main    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin main    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin main    git add README.md quizforge/
    git commit -m "Initial commit"
    git push -u origin maine("PRAGMA foreign_keys = ON")
    return con


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def clean_text(text):
    return " ".join((text or "").replace("\x00", " ").split())


def performance_label(percentage):
    if percentage >= 90:
        return "Outstanding!"
    if percentage >= 75:
        return "Very Good!"
    if percentage >= 60:
        return "Good"
    return "Needs practice"


def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS students (
      student_id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT NOT NULL,
      roll_number TEXT NOT NULL UNIQUE COLLATE NOCASE,
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS quizzes (
      id TEXT PRIMARY KEY,
      topic TEXT NOT NULL,
      difficulty TEXT NOT NULL DEFAULT 'Moderate',
      created_by_student_id INTEGER REFERENCES students(student_id),
      creator_roll_number TEXT,
      source_kind TEXT NOT NULL,
      source_name TEXT,
      source_text TEXT,
      question_count INTEGER NOT NULL,
      questions TEXT NOT NULL,
      created_at TEXT NOT NULL,
      expires_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS questions (
      question_id INTEGER PRIMARY KEY AUTOINCREMENT,
      quiz_id TEXT NOT NULL,
      question_key TEXT NOT NULL,
      question_index INTEGER NOT NULL,
      question_type TEXT NOT NULL,
      question TEXT NOT NULL,
      options TEXT,
      correct_answer TEXT NOT NULL,
      explanation TEXT NOT NULL,
      topic TEXT NOT NULL,
      FOREIGN KEY(quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS attempts (
      id TEXT PRIMARY KEY,
      quiz_id TEXT NOT NULL,
      student_id INTEGER REFERENCES students(student_id),
      username TEXT,
      roll_number TEXT,
      answers TEXT NOT NULL,
      score INTEGER NOT NULL,
      objective_total INTEGER NOT NULL,
      total_questions INTEGER NOT NULL DEFAULT 0,
      total_marks INTEGER NOT NULL DEFAULT 0,
      obtained_marks INTEGER NOT NULL DEFAULT 0,
      wrong_answers INTEGER NOT NULL DEFAULT 0,
      percentage REAL NOT NULL,
      weak_topics TEXT NOT NULL,
      submitted_at TEXT NOT NULL,
      completed_at TEXT,
      FOREIGN KEY(quiz_id) REFERENCES quizzes(id)
    );
    CREATE TABLE IF NOT EXISTS attempt_answers (
      answer_id INTEGER PRIMARY KEY AUTOINCREMENT,
      attempt_id TEXT NOT NULL,
      question_id INTEGER NOT NULL,
      question_key TEXT NOT NULL,
      selected_answer TEXT,
      is_correct INTEGER,
      FOREIGN KEY(attempt_id) REFERENCES attempts(id) ON DELETE CASCADE,
      FOREIGN KEY(question_id) REFERENCES questions(question_id) ON DELETE CASCADE
    );
    """)

    quiz_columns = {row["name"] for row in con.execute("PRAGMA table_info(quizzes)").fetchall()}
    for name, definition in (
        ("difficulty", "TEXT NOT NULL DEFAULT 'Moderate'"),
        ("created_by_student_id", "INTEGER REFERENCES students(student_id)"),
        ("creator_roll_number", "TEXT"),
    ):
        if name not in quiz_columns:
            con.execute(f"ALTER TABLE quizzes ADD COLUMN {name} {definition}")

    attempt_columns = {row["name"] for row in con.execute("PRAGMA table_info(attempts)").fetchall()}
    for name, definition in (
        ("student_id", "INTEGER REFERENCES students(student_id)"),
        ("username", "TEXT"),
        ("roll_number", "TEXT"),
        ("total_questions", "INTEGER NOT NULL DEFAULT 0"),
        ("total_marks", "INTEGER NOT NULL DEFAULT 0"),
        ("obtained_marks", "INTEGER NOT NULL DEFAULT 0"),
        ("wrong_answers", "INTEGER NOT NULL DEFAULT 0"),
        ("completed_at", "TEXT"),
    ):
        if name not in attempt_columns:
            con.execute(f"ALTER TABLE attempts ADD COLUMN {name} {definition}")

    now = now_iso()
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    con.execute(
        "DELETE FROM attempts WHERE submitted_at < ? OR quiz_id IN (SELECT id FROM quizzes WHERE expires_at < ?)",
        (cutoff, now),
    )
    con.execute("DELETE FROM quizzes WHERE expires_at < ?", (now,))
    con.commit()
    con.close()


def extract_document(filename, content):
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type. Upload PDF, DOC, DOCX, PPT, or PPTX.")
    if len(content) == 0:
        raise ValueError("The uploaded file is empty.")

    text = ""
    try:
        if extension == "pdf":
            from pypdf import PdfReader
            text = "\n".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(content)).pages)
        elif extension == "docx":
            from docx import Document
            document = Document(io.BytesIO(content))
            text = "\n".join(p.text for p in document.paragraphs)
            for table in document.tables:
                text += "\n" + "\n".join(" | ".join(cell.text for cell in row.cells) for row in table.rows)
        elif extension in {"ppt", "pptx"}:
            from pptx import Presentation
            presentation = Presentation(io.BytesIO(content))
            for slide in presentation.slides:
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        text += "\n" + shape.text
        elif extension == "doc":
            for encoding in ("utf-16", "utf-8", "latin-1"):
                try:
                    candidate = clean_text(content.decode(encoding, errors="ignore"))
                    if len(candidate) >= 40:
                        text = candidate
                        break
                except UnicodeDecodeError:
                    continue
    except Exception as exc:
        raise ValueError("The document could not be read. It may be password-protected or damaged.") from exc

    text = clean_text(text)
    if len(text) < 40:
        raise ValueError("No readable study text was found in this document. Paste the text and retry.")
    if len(text) > 60000:
        text = text[:60000]
    return text


def validate_questions(payload, requested_count, topic):
    if not isinstance(payload, dict) or not isinstance(payload.get("questions"), list):
        raise ValueError("The AI response did not contain a valid question list.")
    questions = payload["questions"]
    if len(questions) != requested_count:
        raise ValueError(f"Expected {requested_count} questions but received {len(questions)}.")

    allowed_types = {"mcq", "true_false", "short_answer"}
    normalized = []
    seen = set()
    for index, question in enumerate(questions, 1):
        if not isinstance(question, dict):
            raise ValueError(f"Question {index} is malformed.")
        qtype = question.get("type")
        prompt = clean_text(question.get("prompt"))
        answer = clean_text(str(question.get("answer", "")))
        explanation = clean_text(question.get("explanation"))
        tag = clean_text(question.get("topic")) or topic
        if qtype not in allowed_types or not prompt or not answer or not explanation:
            raise ValueError(f"Question {index} is missing required fields.")
        if prompt.lower() in seen:
            raise ValueError("Duplicate questions were detected. Please retry generation.")
        seen.add(prompt.lower())

        item = {
            "id": f"q{index}",
            "type": qtype,
            "prompt": prompt,
            "answer": answer,
            "explanation": explanation,
            "topic": tag,
        }
        if qtype in {"mcq", "true_false"}:
            choices = question.get("choices")
            if not isinstance(choices, list) or len(choices) < 2:
                raise ValueError(f"Question {index} needs answer choices.")
            choices = [clean_text(str(choice)) for choice in choices]
            if answer not in choices:
                raise ValueError(f"Question {index} has an answer that is not in its choices.")
            if qtype == "true_false":
                normalized_choices = [choice.lower() for choice in choices]
                if set(normalized_choices) != {"true", "false"}:
                    raise ValueError("True/False questions must have exactly True and False choices.")
            item["choices"] = choices
        normalized.append(item)
    return normalized


def public_questions(questions):
    return [
        {k: v for k, v in question.items() if k not in {"answer", "explanation"}}
        for question in questions
    ]


def parse_ai_json(content):
    cleaned = (content or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```", 2)[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    return json.loads(cleaned)


def build_generation_prompt(topic, source_text, count, types, difficulty):
    source_note = (
        "The user's material is the source of truth. Use general knowledge only for supporting details not contradicted by it."
        if source_text
        else "No source material was supplied. Questions may rely on general knowledge."
    )
    difficulty_guidance = {
        "Easy": "Focus on foundational definitions, basic recall, and straightforward concepts.",
        "Moderate": "Focus on conceptual understanding, relationships, and practical application.",
        "Hard": "Focus on multi-step analytical reasoning, edge cases, trade-offs, and complex problem solving.",
    }[difficulty]
    return (
        f"Create exactly {count} {difficulty}-level quiz questions about {topic}. "
        f"Allowed types: {', '.join(types)}. {difficulty_guidance} {source_note}\n"
        f"Source text: {(source_text or topic)[:50000]}\n"
        "Return only JSON with key questions. Every item needs type, prompt, answer, explanation, topic, and choices for mcq/true_false. "
        "MCQ answer must exactly match one choice. True/False choices must exactly be True and False. Do not include markdown."
    )


class AIProvider:
    def generate(self, topic, source_text, count, types, difficulty="Moderate"):
        provider = os.environ.get("QUIZFORGE_AI_PROVIDER", "demo").lower()
        if provider == "demo":
            return DemoProvider().generate(topic, source_text, count, types, difficulty=difficulty)
        if provider in {"openai", "openai-compatible"}:
            return OpenAICompatibleProvider().generate(topic, source_text, count, types, difficulty=difficulty)
        if provider == "gemini":
            return GeminiProvider().generate(topic, source_text, count, types, difficulty=difficulty)
        raise RuntimeError("The configured AI provider is not supported.")


class DemoProvider:
    DBMS_QUESTIONS_BY_DIFFICULTY = {
        "Easy": [
            {"type": "mcq", "prompt": "What does DBMS stand for?", "choices": ["Database Management System", "Data Backup Monitoring Service", "Digital Block Memory Storage", "Dynamic Binary Mapping System"], "answer": "Database Management System", "explanation": "DBMS stands for Database Management System, software used to store, retrieve, and manage data.", "topic": "DBMS Basics"},
            {"type": "mcq", "prompt": "Which type of key uniquely identifies each row in a table?", "choices": ["Primary key", "Foreign key", "Check constraint", "View"], "answer": "Primary key", "explanation": "A primary key uniquely identifies each record in a table and cannot be NULL.", "topic": "Keys and constraints"},
            {"type": "true_false", "prompt": "A table in a relational database consists of rows and columns.", "choices": ["True", "False"], "answer": "True", "explanation": "Relational tables organize data into rows (tuples) and columns (attributes).", "topic": "Relational Model"},
            {"type": "mcq", "prompt": "Which SQL statement is used to retrieve data from a database?", "choices": ["SELECT", "INSERT", "DELETE", "DROP"], "answer": "SELECT", "explanation": "The SELECT statement queries and returns rows from one or more tables.", "topic": "SQL"},
            {"type": "mcq", "prompt": "Which SQL keyword removes duplicate values from query output?", "choices": ["DISTINCT", "ORDER BY", "GROUP BY", "WHERE"], "answer": "DISTINCT", "explanation": "SELECT DISTINCT eliminates duplicate rows in the result set.", "topic": "SQL"},
            {"type": "true_false", "prompt": "NULL represents the same value as zero in SQL.", "choices": ["True", "False"], "answer": "False", "explanation": "NULL indicates an unknown or missing value, which is distinct from 0 or an empty string.", "topic": "SQL"},
            {"type": "mcq", "prompt": "Which SQL clause filters rows based on a condition?", "choices": ["WHERE", "FROM", "INTO", "VALUES"], "answer": "WHERE", "explanation": "The WHERE clause specifies conditions that rows must satisfy to be selected.", "topic": "SQL"},
            {"type": "mcq", "prompt": "What is a row in a relational database table commonly called?", "choices": ["Tuple", "Attribute", "Schema", "Index"], "answer": "Tuple", "explanation": "In relational terminology, a row is a tuple and a column is an attribute.", "topic": "Relational Model"},
            {"type": "mcq", "prompt": "Which SQL command adds a new row to a table?", "choices": ["INSERT", "SELECT", "ALTER", "TRUNCATE"], "answer": "INSERT", "explanation": "INSERT INTO adds new records to a table.", "topic": "SQL"},
            {"type": "short_answer", "prompt": "What language is standard for querying and managing relational databases?", "answer": "SQL", "explanation": "SQL (Structured Query Language) is the standard language for relational database systems.", "topic": "SQL"},
        ],
        "Moderate": [
            {"type": "mcq", "prompt": "Which type of key references the primary key of another table?", "choices": ["Foreign key", "Candidate key", "Surrogate key", "Super key"], "answer": "Foreign key", "explanation": "A foreign key enforces referential integrity between two tables by linking to a primary or unique key.", "topic": "Keys and constraints"},
            {"type": "mcq", "prompt": "What does ACID describe in database systems?", "choices": ["Transaction properties", "Data types", "Network protocols", "Query languages"], "answer": "Transaction properties", "explanation": "ACID stands for Atomicity, Consistency, Isolation, and Durability of transactions.", "topic": "Transactions"},
            {"type": "true_false", "prompt": "A foreign key can refer to a primary key in another table.", "choices": ["True", "False"], "answer": "True", "explanation": "Foreign keys establish referential relationships between parent and child tables.", "topic": "Keys and constraints"},
            {"type": "mcq", "prompt": "Which normal form eliminates partial dependencies on a composite key?", "choices": ["Second normal form", "First normal form", "Third normal form", "Unnormalized form"], "answer": "Second normal form", "explanation": "2NF requires every non-prime attribute to be fully functionally dependent on the entire primary key.", "topic": "Normalization"},
            {"type": "mcq", "prompt": "Which SQL clause filters grouped rows after aggregation?", "choices": ["HAVING", "WHERE", "DISTINCT", "LIMIT"], "answer": "HAVING", "explanation": "HAVING filters groups created by GROUP BY, whereas WHERE filters individual rows before grouping.", "topic": "SQL"},
            {"type": "true_false", "prompt": "Normalization is primarily used to reduce data redundancy and update anomalies.", "choices": ["True", "False"], "answer": "True", "explanation": "Normalization decomposes tables cleanly to avoid duplicate data and modification anomalies.", "topic": "Normalization"},
            {"type": "mcq", "prompt": "Which join returns only rows with matching values in both tables?", "choices": ["Inner join", "Left join", "Full outer join", "Cross join"], "answer": "Inner join", "explanation": "An INNER JOIN returns rows when the join condition matches in both tables.", "topic": "Joins"},
            {"type": "mcq", "prompt": "Which index structure is most commonly used for range and equality lookups in DBMS?", "choices": ["B+ tree", "Stack", "Queue", "Adjacency matrix"], "answer": "B+ tree", "explanation": "B+ trees store sorted keys in balanced multi-way nodes, making range and exact lookups efficient.", "topic": "Indexing"},
            {"type": "mcq", "prompt": "Which isolation issue occurs when a transaction reads uncommitted changes from another transaction?", "choices": ["Dirty read", "Phantom read", "Deadlock", "Lost update"], "answer": "Dirty read", "explanation": "A dirty read happens when a transaction reads data written by an uncommitted transaction that may later roll back.", "topic": "Transactions"},
            {"type": "short_answer", "prompt": "What ACID property ensures that a failed transaction leaves the database unchanged?", "answer": "Atomicity", "explanation": "Atomicity guarantees all-or-nothing execution of a transaction.", "topic": "Transactions"},
        ],
        "Hard": [
            {"type": "mcq", "prompt": "Which normal form requires that for every non-trivial functional dependency X -> Y, X must be a superkey?", "choices": ["Boyce-Codd normal form", "Second normal form", "Third normal form", "First normal form"], "answer": "Boyce-Codd normal form", "explanation": "BCNF is stricter than 3NF and eliminates all anomalies caused by functional dependencies where the determinant is not a superkey.", "topic": "Normalization"},
            {"type": "mcq", "prompt": "Which concurrency phenomenon occurs when re-executing a range query sees newly inserted rows committed by another transaction?", "choices": ["Phantom read", "Dirty read", "Write skew", "Cascading rollback"], "answer": "Phantom read", "explanation": "Phantom reads occur when another transaction inserts or deletes rows matching a predicate between two reads.", "topic": "Transactions"},
            {"type": "true_false", "prompt": "Every schedule that is conflict-serializable is also view-serializable.", "choices": ["True", "False"], "answer": "True", "explanation": "Conflict-serializability is a strict subset of view-serializability; every conflict-serializable schedule is view-serializable.", "topic": "Concurrency Control"},
            {"type": "mcq", "prompt": "In Two-Phase Locking (2PL), what does Strict 2PL guarantee beyond basic 2PL?", "choices": ["Exclusive locks are held until commit or abort", "Deadlocks are impossible", "Shared locks are never needed", "Transactions never wait"], "answer": "Exclusive locks are held until commit or abort", "explanation": "Strict 2PL holds all exclusive locks until the transaction terminates, preventing cascading aborts.", "topic": "Concurrency Control"},
            {"type": "mcq", "prompt": "Under Write-Ahead Logging (WAL), what must happen before a modified data page is flushed to disk?", "choices": ["Its log record must be flushed to stable storage", "Its table must be locked exclusively for all users", "A checkpoint must complete first", "All secondary indexes must be rebuilt"], "answer": "Its log record must be flushed to stable storage", "explanation": "WAL requires undo/redo log records to reach stable storage before the corresponding dirty page is written to disk.", "topic": "Recovery"},
            {"type": "true_false", "prompt": "A decomposition into two relations R1 and R2 is lossless if (R1 ∩ R2) is a superkey of R1 or R2.", "choices": ["True", "False"], "answer": "True", "explanation": "By Heath's theorem, if the common attributes form a superkey of either decomposed relation, the natural join reconstructs R without spurious tuples.", "topic": "Normalization"},
            {"type": "mcq", "prompt": "Why does a B+ tree generally achieve higher fan-out than a B-tree for disk-based indexes?", "choices": ["Internal nodes store only keys and child pointers, not record pointers", "Leaf nodes are unsorted", "It avoids splitting nodes on overflow", "It uses hash buckets at the root"], "answer": "Internal nodes store only keys and child pointers, not record pointers", "explanation": "Omitting data/record pointers from internal nodes lets more keys fit per disk block, reducing tree height.", "topic": "Indexing"},
            {"type": "mcq", "prompt": "In SQL query optimization, pushing selection predicates below joins primarily reduces what?", "choices": ["Intermediate relation sizes", "Disk sector size", "Number of primary keys", "Transaction log retention"], "answer": "Intermediate relation sizes", "explanation": "Evaluating selections early shrinks the number of tuples entering expensive join operators.", "topic": "Query Optimization"},
            {"type": "mcq", "prompt": "Which recovery mechanism uses both REDO and UNDO passes after a crash?", "choices": ["ARIES recovery", "Shadow paging without logs", "Read-only replication", "Hash partitioning"], "answer": "ARIES recovery", "explanation": "ARIES uses Analysis, Redo (repeating history), and Undo passes with Write-Ahead Logging.", "topic": "Recovery"},
            {"type": "short_answer", "prompt": "What graph is checked for cycles to test whether a schedule is conflict-serializable?", "answer": "Precedence graph", "explanation": "A schedule is conflict-serializable if and only if its precedence (serialization) graph is acyclic.", "topic": "Concurrency Control"},
        ],
    }
    DBMS_QUESTIONS = DBMS_QUESTIONS_BY_DIFFICULTY["Moderate"]

    def generate(self, topic, source_text, count, types, difficulty="Moderate"):
        if "dbms" not in topic.lower() and "database" not in topic.lower():
            raise RuntimeError("Demo mode includes only the 10-question DBMS demo. Configure QUIZFORGE_AI_PROVIDER=openai or gemini for other topics.")
        bank = self.DBMS_QUESTIONS_BY_DIFFICULTY.get(difficulty, self.DBMS_QUESTIONS_BY_DIFFICULTY["Moderate"])
        questions = []
        for question in bank:
            if len(questions) >= count:
                break
            if question["type"] in types:
                questions.append(dict(question))
        if len(questions) != count:
            raise RuntimeError("Demo mode cannot satisfy that count and type combination. Use 10 questions with DBMS topics.")
        return {"questions": questions}


class OpenAICompatibleProvider:
    def generate(self, topic, source_text, count, types, difficulty="Moderate"):
        api_key = os.environ.get("QUIZFORGE_OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("AI credentials are missing. Set QUIZFORGE_OPENAI_API_KEY and optionally QUIZFORGE_OPENAI_BASE_URL.")
        base_url = os.environ.get("QUIZFORGE_OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("QUIZFORGE_OPENAI_MODEL", "gpt-4o-mini")
        prompt = build_generation_prompt(topic, source_text, count, types, difficulty)
        payload = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": "You generate strict, validated educational quizzes. Never invent unsupported facts."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }).encode()
        req = urllib.request.Request(
            base_url + "/chat/completions",
            data=payload,
            headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError("The AI service rejected the request. Verify provider credentials and model settings.") from exc
        except Exception as exc:
            raise RuntimeError("The AI service is unavailable or timed out. Please retry.") from exc
        try:
            return parse_ai_json(data["choices"][0]["message"]["content"])
        except Exception as exc:
            raise RuntimeError("The AI service returned malformed or incomplete output. Please retry.") from exc


class GeminiProvider:
    def generate(self, topic, source_text, count, types, difficulty="Moderate"):
        api_key = os.environ.get("QUIZFORGE_GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("Gemini credentials are missing. Set QUIZFORGE_GEMINI_API_KEY or GEMINI_API_KEY.")
        model = os.environ.get("QUIZFORGE_GEMINI_MODEL", "gemini-2.0-flash")
        prompt = build_generation_prompt(topic, source_text, count, types, difficulty)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
        }).encode()
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError("The Gemini service rejected the request. Verify API key and model settings.") from exc
        except Exception as exc:
            raise RuntimeError("The Gemini service is unavailable or timed out. Please retry.") from exc
        try:
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return parse_ai_json(text)
        except Exception as exc:
            raise RuntimeError("The Gemini service returned malformed or incomplete output. Please retry.") from exc


@app.errorhandler(404)
def api_not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(error="API endpoint not found.", path=request.path), 404
    return send_from_directory(app.static_folder, "index.html")


@app.errorhandler(405)
def api_method_not_allowed(error):
    return jsonify(error="Method not allowed for this endpoint."), 405


@app.errorhandler(500)
def api_internal_error(error):
    app.logger.exception("Unhandled server error on %s", request.path)
    if request.path.startswith("/api/"):
        return jsonify(error="An unexpected server error occurred. Please retry."), 500
    return jsonify(error="Internal server error."), 500


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/static/<path:filename>")
def static_file(filename):
    return send_from_directory(app.static_folder, filename)


@app.post("/api/auth/login")
def auth_login():
    data = request.get_json(silent=True) or {}
    username = clean_text(str(data.get("username", "")))
    roll_number = clean_text(str(data.get("rollNumber", ""))).upper()
    if not username or not roll_number:
        return jsonify(error="Student username and roll number are required."), 400
    if len(username) > 80:
        return jsonify(error="Username is too long."), 400
    if not ROLL_NUMBER_PATTERN.fullmatch(roll_number):
        return jsonify(error="Roll number may contain only letters, numbers, hyphens, and underscores."), 400

    con = db()
    try:
        row = con.execute(
            "SELECT student_id, username, roll_number FROM students WHERE roll_number = ?",
            (roll_number,),
        ).fetchone()
        if row:
            if row["username"].strip().lower() != username.strip().lower():
                return jsonify(error="This roll number is already registered under a different student name."), 409
            student = {
                "studentId": row["student_id"],
                "username": row["username"],
                "rollNumber": row["roll_number"].upper(),
            }
        else:
            cur = con.execute(
                "INSERT INTO students (username, roll_number, created_at) VALUES (?, ?, ?)",
                (username, roll_number, now_iso()),
            )
            con.commit()
            student = {
                "studentId": cur.lastrowid,
                "username": username,
                "rollNumber": roll_number,
            }
    finally:
        con.close()

    session["student"] = student
    return jsonify(authenticated=True, student=student, isAdmin=bool(session.get("isAdmin", False)))


@app.get("/api/auth/me")
def auth_me():
    student = session.get("student")
    return jsonify(authenticated=bool(student), student=student, isAdmin=bool(session.get("isAdmin", False)))


@app.post("/api/auth/logout")
def auth_logout():
    session.pop("student", None)
    session.pop("isAdmin", None)
    return jsonify(loggedOut=True, authenticated=False)


def verify_admin_password(password):
    password_hash = os.environ.get("QUIZFORGE_ADMIN_PASSWORD_HASH")
    if password_hash:
        return check_password_hash(password_hash, password)
    configured = os.environ.get("QUIZFORGE_ADMIN_PASSWORD", "admin")
    return bool(password) and secrets.compare_digest(password, configured)


@app.post("/api/auth/admin")
def auth_admin():
    data = request.get_json(silent=True) or {}
    password = str(data.get("password", ""))
    if not verify_admin_password(password):
        return jsonify(error="Incorrect teacher/admin password."), 401
    session["isAdmin"] = True
    return jsonify(isAdmin=True)


@app.post("/api/auth/admin/logout")
def auth_admin_logout():
    session["isAdmin"] = False
    return jsonify(loggedOut=True)


@app.post("/api/quizzes")
def create_quiz():
    student = session.get("student")
    if not student:
        return jsonify(error="Sign in to create a quiz."), 401

    topic = clean_text(request.form.get("topic"))
    pasted_text = clean_text(request.form.get("text"))
    raw_difficulty = clean_text(request.form.get("difficulty"))
    difficulty = raw_difficulty or "Moderate"
    if difficulty not in DIFFICULTY_LEVELS:
        return jsonify(error="Choose Easy, Moderate, or Hard difficulty."), 400
    try:
        count = int(request.form.get("count", "10"))
    except (TypeError, ValueError):
        return jsonify(error="Choose a valid question count."), 400
    types = [item for item in request.form.getlist("types") if item]
    if not types:
        types = ["mcq", "true_false", "short_answer"]

    if count not in range(5, 21):
        return jsonify(error="Choose a question count between 5 and 20."), 400
    if not topic and not pasted_text and "file" not in request.files:
        return jsonify(error="Enter a topic, paste study text, or upload a document."), 400
    if topic and pasted_text:
        topic = clean_text(f"{topic}: {pasted_text[:80]}")

    source_text = pasted_text
    source_name = None
    source_kind = "topic"
    try:
        uploaded = request.files.get("file")
        if uploaded and uploaded.filename:
            filename = secure_filename(uploaded.filename)
            extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
            if extension not in ALLOWED_EXTENSIONS:
                raise ValueError("Unsupported file type. Upload PDF, DOC, DOCX, PPT, or PPTX.")
            content = uploaded.read(MAX_UPLOAD_BYTES + 1)
            if len(content) > MAX_UPLOAD_BYTES:
                raise ValueError(f"The file exceeds the {MAX_UPLOAD_MB} MB upload limit.")
            source_text = extract_document(filename, content)
            source_name = filename
            source_kind = "document"
        if not topic:
            topic = clean_text(source_name or "Study material")

        payload = AIProvider().generate(topic, source_text, count, types, difficulty=difficulty)
        questions = validate_questions(payload, count, topic)

        quiz_id = secrets.token_urlsafe(12)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=24)
        con = db()
        try:
            con.execute(
                """
                INSERT INTO quizzes (
                    id, topic, difficulty, created_by_student_id, creator_roll_number,
                    source_kind, source_name, source_text, question_count, questions, created_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    quiz_id,
                    topic,
                    difficulty,
                    student["studentId"],
                    student["rollNumber"],
                    source_kind,
                    source_name,
                    source_text,
                    count,
                    json.dumps(questions),
                    now.isoformat(),
                    expires.isoformat(),
                ),
            )
            for idx, q in enumerate(questions, 1):
                con.execute(
                    """
                    INSERT INTO questions (
                        quiz_id, question_key, question_index, question_type,
                        question, options, correct_answer, explanation, topic
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        quiz_id,
                        q["id"],
                        idx,
                        q["type"],
                        q["prompt"],
                        json.dumps(q.get("choices")) if "choices" in q else None,
                        q["answer"],
                        q["explanation"],
                        q["topic"],
                    ),
                )
            con.commit()
        finally:
            con.close()

        return jsonify({
            "quizId": quiz_id,
            "topic": topic,
            "sourceKind": source_kind,
            "difficulty": difficulty,
            "questions": public_questions(questions),
            "shareUrl": f"/?quiz_id={quiz_id}",
            "provider": os.environ.get("QUIZFORGE_AI_PROVIDER", "demo"),
        })
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except RuntimeError as exc:
        return jsonify(error=str(exc)), 502
    except Exception:
        app.logger.exception("Quiz generation failed")
        return jsonify(error="Generation failed unexpectedly. Your input was preserved; please retry."), 500


@app.delete("/api/quizzes/<quiz_id>")
def delete_quiz(quiz_id):
    student = session.get("student")
    if not student and not session.get("isAdmin"):
        return jsonify(error="Sign in to delete a quiz."), 401

    con = db()
    try:
        row = con.execute(
            "SELECT id, created_by_student_id, creator_roll_number FROM quizzes WHERE id = ?",
            (quiz_id,),
        ).fetchone()
        if not row:
            return jsonify(error="This quiz could not be found."), 404
        is_owner = student and (
            row["created_by_student_id"] == student["studentId"]
            or (row["creator_roll_number"] and row["creator_roll_number"].upper() == student["rollNumber"].upper())
        )
        if not is_owner and not session.get("isAdmin"):
            return jsonify(error="You do not have permission to delete this quiz."), 403
        con.execute("DELETE FROM attempts WHERE quiz_id = ?", (quiz_id,))
        con.execute("DELETE FROM quizzes WHERE id = ?", (quiz_id,))
        con.commit()
    finally:
        con.close()
    return jsonify(deleted=True)


@app.get("/api/quizzes/<quiz_id>")
def get_quiz(quiz_id):
    if not session.get("student") and not session.get("isAdmin"):
        return jsonify(error="Sign in to access quizzes."), 401

    con = db()
    try:
        row = con.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
        if not row:
            return jsonify(error="This quiz could not be found or has expired."), 404
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            return jsonify(error="This quiz has expired."), 410
        questions = json.loads(row["questions"])
    finally:
        con.close()

    return jsonify({
        "quizId": row["id"],
        "topic": row["topic"],
        "sourceKind": row["source_kind"],
        "difficulty": row["difficulty"] or "Moderate",
        "questions": public_questions(questions),
        "shareUrl": f"/?quiz_id={row['id']}",
        "provider": "stored",
    })


@app.post("/api/quizzes/<quiz_id>/submit")
def submit_quiz(quiz_id):
    student = session.get("student")
    if not student:
        return jsonify(error="Sign in to submit quiz answers."), 401

    data = request.get_json(silent=True) or {}
    answers = data.get("answers")
    if not isinstance(answers, dict):
        return jsonify(error="Answers are missing or malformed."), 400

    con = db()
    try:
        row = con.execute("SELECT * FROM quizzes WHERE id = ?", (quiz_id,)).fetchone()
        if not row:
            return jsonify(error="This quiz could not be found or has expired."), 404
        questions = json.loads(row["questions"])
        db_questions = con.execute(
            "SELECT question_id, question_key FROM questions WHERE quiz_id = ? ORDER BY question_index",
            (quiz_id,),
        ).fetchall()
        key_to_qid = {q["question_key"]: q["question_id"] for q in db_questions}

        objective_total = 0
        correct = 0
        review = []
        weak_counts = {}
        answer_rows = []
        for question in questions:
            user_answer = clean_text(str(answers.get(question["id"], "")))
            if question["type"] == "short_answer":
                review.append({
                    "id": question["id"],
                    "prompt": question["prompt"],
                    "type": question["type"],
                    "userAnswer": user_answer or None,
                    "correctAnswer": question["answer"],
                    "explanation": question["explanation"],
                    "topic": question["topic"],
                    "objective": False,
                    "estimate": "Needs self-review; short answers require a reference answer comparison.",
                })
                answer_rows.append((question["id"], user_answer or None, None))
                continue

            objective_total += 1
            is_correct = user_answer.lower() == question["answer"].lower()
            if is_correct:
                correct += 1
            else:
                tag = question["topic"]
                weak_counts[tag] = weak_counts.get(tag, 0) + 1
            review.append({
                "id": question["id"],
                "prompt": question["prompt"],
                "type": question["type"],
                "userAnswer": user_answer or None,
                "correctAnswer": question["answer"],
                "explanation": question["explanation"],
                "topic": question["topic"],
                "objective": True,
                "correct": is_correct,
            })
            answer_rows.append((question["id"], user_answer or None, 1 if is_correct else 0))

        percentage = round((correct / objective_total * 100) if objective_total else 0, 1)
        weak_topics = [
            {
                "topic": topic,
                "incorrect": count,
                "suggestion": f"Review {topic} and complete a few focused practice questions.",
            }
            for topic, count in sorted(weak_counts.items(), key=lambda item: (-item[1], item[0]))
        ]

        attempt_id = secrets.token_urlsafe(12)
        submitted_at = now_iso()
        total_questions = len(questions)
        wrong_answers = objective_total - correct
        con.execute(
            """
            INSERT INTO attempts (
                id, quiz_id, student_id, username, roll_number, answers,
                score, objective_total, total_questions, total_marks,
                obtained_marks, wrong_answers, percentage, weak_topics,
                submitted_at, completed_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                attempt_id,
                quiz_id,
                student["studentId"],
                student["username"],
                student["rollNumber"],
                json.dumps(answers),
                correct,
                objective_total,
                total_questions,
                objective_total,
                correct,
                wrong_answers,
                percentage,
                json.dumps(weak_topics),
                submitted_at,
                submitted_at,
            ),
        )
        for q_key, selected, is_correct_int in answer_rows:
            qid = key_to_qid.get(q_key)
            if qid is not None:
                con.execute(
                    """
                    INSERT INTO attempt_answers (
                        attempt_id, question_id, question_key, selected_answer, is_correct
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (attempt_id, qid, q_key, selected, is_correct_int),
                )
        con.commit()
    finally:
        con.close()

    performance = performance_label(percentage)
    return jsonify({
        "attemptId": attempt_id,
        "quizId": quiz_id,
        "shareUrl": f"/?quiz_id={quiz_id}",
        "score": correct,
        "objectiveTotal": objective_total,
        "incorrect": wrong_answers,
        "wrongAnswers": wrong_answers,
        "percentage": percentage,
        "weakTopics": weak_topics,
        "review": review,
        "topic": row["topic"],
        "difficulty": row["difficulty"] or "Moderate",
        "username": student["username"],
        "rollNumber": student["rollNumber"],
        "totalQuestions": total_questions,
        "obtainedMarks": correct,
        "totalMarks": objective_total,
        "performanceMessage": performance,
        "completedAt": submitted_at,
    })


@app.get("/api/my-results")
def my_results():
    student = session.get("student")
    if not student:
        return jsonify(error="Sign in to view student results."), 401

    con = db()
    try:
        attempts = con.execute(
            """
            SELECT a.*, q.topic, q.difficulty, q.question_count
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            WHERE a.student_id = ? OR UPPER(COALESCE(a.roll_number, '')) = ?
            ORDER BY a.submitted_at DESC
            """,
            (student["studentId"], student["rollNumber"].upper()),
        ).fetchall()

        created = con.execute(
            """
            SELECT * FROM quizzes
            WHERE created_by_student_id = ? OR UPPER(COALESCE(creator_roll_number, '')) = ?
            ORDER BY created_at DESC
            """,
            (student["studentId"], student["rollNumber"].upper()),
        ).fetchall()
    finally:
        con.close()

    attempt_items = []
    percentages = []
    by_difficulty = {"Easy": [], "Moderate": [], "Hard": []}
    for row in attempts:
        percentages.append(row["percentage"])
        difficulty = row["difficulty"] or "Moderate"
        by_difficulty.setdefault(difficulty, []).append(row["percentage"])
        performance = performance_label(row["percentage"])
        attempt_items.append({
            "attemptId": row["id"],
            "quizId": row["quiz_id"],
            "topic": row["topic"],
            "difficulty": difficulty,
            "obtainedMarks": row["score"],
            "totalMarks": row["objective_total"],
            "wrongAnswers": row["objective_total"] - row["score"],
            "percentage": row["percentage"],
            "performanceMessage": performance,
            "completedAt": row["completed_at"] or row["submitted_at"],
        })

    difficulty_summary = {
        difficulty: {"averagePercentage": round(sum(values) / len(values), 1) if values else 0}
        for difficulty, values in by_difficulty.items()
    }

    created_items = [
        {
            "quizId": row["id"],
            "topic": row["topic"],
            "difficulty": row["difficulty"] or "Moderate",
            "questionCount": row["question_count"],
            "createdAt": row["created_at"],
            "shareUrl": f"/?quiz_id={row['id']}",
        }
        for row in created
    ]

    summary = {
        "totalAttempts": len(attempt_items),
        "highestPercentage": round(max(percentages), 1) if percentages else 0,
        "averagePercentage": round(sum(percentages) / len(percentages), 1) if percentages else 0,
        "createdQuizzesCount": len(created_items),
        "byDifficulty": difficulty_summary,
    }
    return jsonify(summary=summary, attempts=attempt_items, createdQuizzes=created_items)


@app.get("/api/my-results/<attempt_id>")
def my_result_detail(attempt_id):
    student = session.get("student")
    if not student:
        return jsonify(error="Sign in to view student results."), 401

    con = db()
    try:
        row = con.execute(
            """
            SELECT a.*, q.topic, q.difficulty, q.question_count, q.questions,
                   COALESCE(s.username, a.username, ?) AS student_username,
                   COALESCE(s.roll_number, a.roll_number, ?) AS student_roll
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            LEFT JOIN students s ON s.student_id = a.student_id
            WHERE a.id = ? AND (a.student_id = ? OR UPPER(COALESCE(a.roll_number, '')) = ?)
            """,
            (student["username"], student["rollNumber"], attempt_id, student["studentId"], student["rollNumber"].upper()),
        ).fetchone()
    finally:
        con.close()
    if not row:
        return jsonify(error="Result not found."), 404

    answers = json.loads(row["answers"])
    questions = json.loads(row["questions"])
    review = []
    for question in questions:
        user_answer = clean_text(str(answers.get(question["id"], "")))
        if question["type"] == "short_answer":
            objective = False
            is_correct = None
        else:
            objective = True
            is_correct = user_answer.lower() == question["answer"].lower()
        review.append({
            "id": question["id"],
            "prompt": question["prompt"],
            "type": question["type"],
            "userAnswer": user_answer or None,
            "correctAnswer": question["answer"],
            "explanation": question["explanation"],
            "topic": question["topic"],
            "objective": objective,
            "correct": is_correct,
            "estimate": "Needs self-review; short answers require a reference answer comparison." if not objective else None,
        })

    performance = performance_label(row["percentage"])
    return jsonify({
        "attemptId": row["id"],
        "quizId": row["quiz_id"],
        "shareUrl": f"/?quiz_id={row['quiz_id']}",
        "topic": row["topic"],
        "difficulty": row["difficulty"] or "Moderate",
        "username": row["student_username"],
        "rollNumber": row["student_roll"],
        "score": row["score"],
        "objectiveTotal": row["objective_total"],
        "incorrect": row["objective_total"] - row["score"],
        "wrongAnswers": row["objective_total"] - row["score"],
        "percentage": row["percentage"],
        "weakTopics": json.loads(row["weak_topics"]),
        "review": review,
        "totalQuestions": row["question_count"],
        "obtainedMarks": row["score"],
        "totalMarks": row["objective_total"],
        "performanceMessage": performance,
        "completedAt": row["completed_at"] or row["submitted_at"],
    })


@app.get("/api/admin/dashboard")
def admin_dashboard():
    if not session.get("isAdmin"):
        return jsonify(error="Teacher/admin authorization required."), 403

    roll = clean_text(request.args.get("roll_number"))
    username = clean_text(request.args.get("username"))
    topic = clean_text(request.args.get("topic"))
    difficulty = clean_text(request.args.get("difficulty"))
    date_filter = clean_text(request.args.get("date"))

    if difficulty and difficulty not in DIFFICULTY_LEVELS:
        return jsonify(error="Invalid difficulty filter. Choose Easy, Moderate, or Hard."), 400
    if date_filter:
        try:
            dt_date.fromisoformat(date_filter)
        except ValueError:
            return jsonify(error="Invalid date filter. Use YYYY-MM-DD."), 400

    clauses = []
    params = []
    if roll:
        clauses.append("UPPER(COALESCE(s.roll_number, a.roll_number, '')) LIKE ?")
        params.append(f"%{roll.upper()}%")
    if username:
        clauses.append("LOWER(COALESCE(s.username, a.username, '')) LIKE ?")
        params.append(f"%{username.lower()}%")
    if topic:
        clauses.append("LOWER(q.topic) LIKE ?")
        params.append(f"%{topic.lower()}%")
    if difficulty:
        clauses.append("q.difficulty = ?")
        params.append(difficulty)
    if date_filter:
        clauses.append("date(COALESCE(a.completed_at, a.submitted_at)) = date(?)")
        params.append(date_filter)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""

    con = db()
    try:
        attempts = con.execute(
            """
            SELECT a.*, q.topic, q.difficulty, q.question_count,
                   COALESCE(s.username, a.username, 'Unknown') AS student_username,
                   COALESCE(s.roll_number, a.roll_number, '—') AS student_roll
            FROM attempts a
            JOIN quizzes q ON q.id = a.quiz_id
            LEFT JOIN students s ON s.student_id = a.student_id
            """ + where + " ORDER BY a.submitted_at DESC",
            params,
        ).fetchall()
        students = con.execute("SELECT * FROM students ORDER BY username").fetchall()

        results = [
            {
                "username": row["student_username"],
                "rollNumber": row["student_roll"],
                "topic": row["topic"],
                "difficulty": row["difficulty"] or "Moderate",
                "obtainedMarks": row["score"],
                "wrongAnswers": row["objective_total"] - row["score"],
                "totalMarks": row["objective_total"],
                "percentage": row["percentage"],
                "completedAt": row["completed_at"] or row["submitted_at"],
            }
            for row in attempts
        ]

        student_items = []
        for stu in students:
            stats = con.execute(
                """
                SELECT COUNT(*) AS count,
                       COALESCE(MAX(percentage), 0) AS high,
                       COALESCE(AVG(percentage), 0) AS avg,
                       MAX(COALESCE(completed_at, submitted_at)) AS last_at
                FROM attempts
                WHERE student_id = ? OR UPPER(COALESCE(roll_number, '')) = ?
                """,
                (stu["student_id"], stu["roll_number"].upper()),
            ).fetchone()
            student_items.append({
                "username": stu["username"],
                "rollNumber": stu["roll_number"],
                "attemptsCount": stats["count"],
                "highestPercentage": round(stats["high"], 1),
                "averagePercentage": round(stats["avg"], 1),
                "lastAttemptAt": stats["last_at"],
            })
    finally:
        con.close()

    percentages = [row["percentage"] for row in attempts]
    summary = {
        "totalStudents": len(students),
        "totalAttempts": len(attempts),
        "highestPercentage": round(max(percentages), 1) if percentages else 0,
        "averagePercentage": round(sum(percentages) / len(percentages), 1) if percentages else 0,
    }
    return jsonify(summary=summary, results=results, students=student_items)


@app.get("/api/config")
def config():
    provider = os.environ.get("QUIZFORGE_AI_PROVIDER", "demo")
    admin_configured = bool(
        os.environ.get("QUIZFORGE_ADMIN_PASSWORD")
        or os.environ.get("QUIZFORGE_ADMIN_PASSWORD_HASH")
        or "admin"
    )
    return jsonify({
        "provider": provider,
        "maxUploadMb": MAX_UPLOAD_MB,
        "allowedExtensions": sorted(ALLOWED_EXTENSIONS),
        "retentionHours": 24,
        "difficultyLevels": list(DIFFICULTY_LEVELS),
        "adminConfigured": admin_configured,
    })


@app.get("/health")
def health():
    return jsonify(status="ok")


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("QUIZFORGE_DEBUG") == "1")
