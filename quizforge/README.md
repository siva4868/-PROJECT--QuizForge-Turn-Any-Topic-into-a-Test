# QuizForge — Turn Any Topic into a Test

QuizForge turns a topic, pasted study notes, or an uploaded study document (`PDF`, `DOC`, `DOCX`, `PPT`, `PPTX`) into an interactive quiz with student tracking, difficulty levels, shareable quiz links, and a teacher/admin performance dashboard.

## Architecture

- **Frontend:** Responsive HTML, CSS, and JavaScript SPA (`static/index.html`, `static/app.js`, `static/styles.css`).
- **Backend:** Flask (`app.py`) with HTTP-only session cookies, server-side validation, and server-side scoring.
- **Database:** SQLite (`quizforge.db`) with foreign keys enabled (`PRAGMA foreign_keys = ON`) and five relational tables:
  - `students` (`student_id`, `username`, `roll_number`, `created_at`)
  - `quizzes` (`id`, `topic`, `difficulty`, `created_by_student_id`, `source_kind`, `source_name`, `source_text`, `question_count`, `questions`, `created_at`, `expires_at`)
  - `questions` (`question_id`, `quiz_id`, `question_key`, `question_index`, `question_type`, `question`, `options`, `correct_answer`, `explanation`, `topic`)
  - `attempts` (`id`, `student_id`, `quiz_id`, `answers`, `score`, `objective_total`, `total_questions`, `total_marks`, `obtained_marks`, `wrong_answers`, `percentage`, `weak_topics`, `submitted_at`, `completed_at`)
  - `attempt_answers` (`answer_id`, `attempt_id`, `question_id`, `question_key`, `selected_answer`, `is_correct`)
- **AI:** Replaceable `AIProvider` interface supporting:
  - `demo` — built-in 10-question DBMS quizzes across **Easy**, **Moderate**, and **Hard** difficulties (no API key required).
  - `openai-compatible` — any OpenAI-compatible chat-completions endpoint (`QUIZFORGE_OPENAI_API_KEY`, `QUIZFORGE_OPENAI_BASE_URL`, `QUIZFORGE_OPENAI_MODEL`).
  - `gemini` — Google Gemini REST API (`QUIZFORGE_GEMINI_API_KEY` or `GEMINI_API_KEY`, `QUIZFORGE_GEMINI_MODEL`).
- **Documents:** Server-side extraction with `pypdf`, `python-docx`, and `python-pptx` (plus text recovery for legacy `.doc`).

## Key Features

1. **Student Login System:** Students sign in with a mandatory **Student Username** and **Student Roll Number** before accessing the dashboard or quizzes. Every quiz attempt is recorded under their roll number.
2. **Quiz Difficulty Selection:** Choose **Easy**, **Moderate**, or **Hard** when generating a quiz. Difficulty shapes AI prompts and demo question sets, is stored in SQLite, and appears during the quiz and on results.
3. **Shareable Quiz Links (`/?quiz_id=<id>`):** Every generated quiz gets a unique shareable link and a **Copy Link** button. When another student opens a shared link, they sign in first, are redirected straight to the same quiz with identical questions and choices, and submit an independent attempt.
4. **Enhanced Result Page:** Displays `QUIZ COMPLETED!`, Student Name, Roll Number, Topic, Difficulty, Total Questions, Correct Answers, Wrong Answers, Marks Obtained, Percentage, Performance label, focus areas, plus **View Correct Answers**, **Share Quiz**, **Retry Quiz**, and **Back to Dashboard** buttons.
5. **My Performance & Quiz History:** Students can view only their own attempt history, difficulty averages (`Easy`, `Moderate`, `Hard`), past answer reviews, and links to quizzes they created.
6. **Teacher / Admin Student Performance Dashboard:** Protected by `QUIZFORGE_ADMIN_PASSWORD` (or `QUIZFORGE_ADMIN_PASSWORD_HASH`). Displays total registered students, total attempts, highest score, average score, student history summaries, and a results table filterable by roll number, username, topic, difficulty, and date.

## Security Notes

- Keep API keys, `QUIZFORGE_SECRET`, and `QUIZFORGE_ADMIN_PASSWORD` inside `.env` (gitignored) or server deployment environment variables—never in frontend code or source control.
- Student username and roll number identify a student record for classroom/practice tracking; they do not replace password/SSO authentication for high-stakes exams.
- Reference answers and explanations are stripped from `GET /api/quizzes/<quiz_id>` and `POST /api/quizzes` until the student submits their attempt.
- All database queries use parameterized SQL, and students cannot access other students' private results or the admin dashboard.

## Run Locally (Windows PowerShell)

```powershell
cd d:\project\quizforge
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env to set QUIZFORGE_SECRET and QUIZFORGE_ADMIN_PASSWORD (and optional AI keys)
.\.venv\Scripts\python.exe app.py
```

Open `http://localhost:5000`.

### Run Automated Tests

```powershell
cd d:\project\quizforge
.\.venv\Scripts\python.exe -m pytest test_app.py -v
```

## AI Configuration Examples

Built-in DBMS demo (Easy, Moderate, Hard):

```powershell
$env:QUIZFORGE_AI_PROVIDER="demo"
$env:QUIZFORGE_ADMIN_PASSWORD="your-teacher-password"
.\.venv\Scripts\python.exe app.py
```

Gemini API:

```powershell
$env:QUIZFORGE_AI_PROVIDER="gemini"
$env:QUIZFORGE_GEMINI_API_KEY="your-gemini-api-key"
$env:QUIZFORGE_GEMINI_MODEL="gemini-2.0-flash"
$env:QUIZFORGE_ADMIN_PASSWORD="your-teacher-password"
.\.venv\Scripts\python.exe app.py
```

OpenAI-compatible API:

```powershell
$env:QUIZFORGE_AI_PROVIDER="openai-compatible"
$env:QUIZFORGE_OPENAI_API_KEY="your-secret-key"
$env:QUIZFORGE_OPENAI_BASE_URL="https://api.openai.com/v1"
$env:QUIZFORGE_OPENAI_MODEL="gpt-4o-mini"
$env:QUIZFORGE_ADMIN_PASSWORD="your-teacher-password"
.\.venv\Scripts\python.exe app.py
```

## Deployment Notes

- Run behind HTTPS in production with a persistent `QUIZFORGE_SECRET`, `QUIZFORGE_DB`, and `QUIZFORGE_ADMIN_PASSWORD` (or `QUIZFORGE_ADMIN_PASSWORD_HASH`).
- Shared quiz links (`https://<your-domain>/?quiz_id=<quiz_id>`) resolve directly through `GET /` and load the target quiz immediately after student sign-in.

## Deploy on Render

GitHub Pages only hosts static files; it cannot run this Flask application or its `/api/...` endpoints. Deploy QuizForge as a Render web service instead. The repository-root `render.yaml` configures the service to use `quizforge/` as its root directory.

1. In Render, choose **New +** and create a **Blueprint** from your GitHub repository.
2. Render reads `render.yaml`, installs `requirements.txt`, and starts the app with `gunicorn --bind 0.0.0.0:$PORT app:app`.
3. Set the prompted `QUIZFORGE_ADMIN_PASSWORD` environment variable to a strong teacher password. `QUIZFORGE_SECRET` is generated by Render.
4. Wait for the deploy to finish, then open the service URL. The `/health` endpoint is used for health checks.

The Blueprint mounts a 1 GB persistent disk at `/var/data` and sets `QUIZFORGE_DB=/var/data/quizforge.db`. This keeps student accounts, quiz records, and results across deploys. Render persistent disks require a paid web-service plan. Do not remove the disk or change its mount path unless you also move the database and preserve its existing contents.

The default AI provider is `demo`, which works without API keys. To use Gemini or an OpenAI-compatible provider, set the corresponding API key and provider environment variables in the Render dashboard. For local development, keep using `python app.py`; run tests with `python -m pytest test_app.py -v`.
