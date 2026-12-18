const state = {
  student: null,
  isAdmin: false,
  quiz: null,
  answers: {},
  current: 0,
  lastResult: null,
  pendingQuizId: null,
};

const $ = (selector) => document.querySelector(selector);

async function parseJsonResponse(response, fallbackError = 'Request failed. Please retry.') {
  const raw = await response.text();
  let data = null;
  if (raw) {
    try {
      data = JSON.parse(raw);
    } catch (_) {
      throw new Error(
        response.ok
          ? 'Server returned an unexpected response format. Make sure QuizForge is served by Flask (app.py).'
          : `Server error (${response.status}). Make sure the QuizForge Flask server is running.`
      );
    }
  }
  if (!response.ok) {
    throw new Error((data && data.error) || fallbackError);
  }
  return data || {};
}

function showView(id) {
  document.querySelectorAll('.view').forEach((view) => view.classList.remove('active'));
  $(id).classList.add('active');
  window.scrollTo(0, 0);
}

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value ?? '';
  return div.innerHTML;
}

function formatDate(isoString) {
  if (!isoString) return '—';
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function fullShareUrl(sharePathOrId) {
  if (!sharePathOrId) return '';
  if (sharePathOrId.startsWith('http://') || sharePathOrId.startsWith('https://')) {
    return sharePathOrId;
  }
  const path = sharePathOrId.startsWith('/') ? sharePathOrId : `/?quiz_id=${encodeURIComponent(sharePathOrId)}`;
  return `${window.location.origin}${path}`;
}

async function copyText(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const helper = document.createElement('textarea');
  helper.value = text;
  helper.style.position = 'fixed';
  helper.style.opacity = '0';
  document.body.appendChild(helper);
  helper.select();
  document.execCommand('copy');
  document.body.removeChild(helper);
}

function extractQuizId(rawInput) {
  const trimmed = String(rawInput || '').trim();
  if (!trimmed) return '';
  try {
    const parsed = new URL(trimmed, window.location.origin);
    const param = parsed.searchParams.get('quiz_id');
    if (param) return param.trim();
  } catch (_) {
    // Fall back to raw ID handling below
  }
  if (trimmed.includes('quiz_id=')) {
    const match = trimmed.match(/quiz_id=([^&\s]+)/);
    if (match) return decodeURIComponent(match[1]);
  }
  return trimmed;
}

function syncHeader() {
  if (state.student) {
    $('#studentPill').textContent = `${state.student.username} · Roll ${state.student.rollNumber}`;
    $('#studentPill').hidden = false;
    $('#logoutButton').hidden = false;
    $('#dashStudentName').textContent = state.student.username;
    $('#dashRollNumber').textContent = state.student.rollNumber;
  } else {
    $('#studentPill').hidden = true;
    $('#logoutButton').hidden = true;
  }
}

async function loadConfig() {
  try {
    const response = await fetch('/api/config');
    const config = await parseJsonResponse(response);
    $('#providerBadge').textContent = config.provider === 'demo'
      ? 'Built-in DBMS demo'
      : `AI provider: ${config.provider}`;
    $('#fileHelp').textContent = `PDF, DOC, DOCX, PPT, or PPTX up to ${config.maxUploadMb} MB`;
  } catch (_) {
    $('#providerBadge').textContent = 'Provider status unavailable';
  }
}

async function loadDashboardStats() {
  if (!state.student) return;
  try {
    const response = await fetch('/api/my-results');
    if (!response.ok) return;
    const data = await parseJsonResponse(response);
    $('#dashAttemptsCount').textContent = data.summary.totalAttempts;
    $('#dashHighestScore').textContent = `${data.summary.highestPercentage}%`;
    $('#dashAverageScore').textContent = `${data.summary.averagePercentage}%`;
  } catch (_) {
    // Ignore transient stats error on dashboard load
  }
}

async function openQuizById(quizId) {
  const cleanId = extractQuizId(quizId);
  if (!cleanId) {
    throw new Error('Enter a valid quiz link or quiz ID.');
  }
  const response = await fetch(`/api/quizzes/${encodeURIComponent(cleanId)}`);
  const data = await parseJsonResponse(response, 'Could not load the shared quiz.');
  state.quiz = data;
  state.answers = {};
  state.current = 0;
  renderQuiz();
  showView('#quizView');
}

async function initSession() {
  const params = new URLSearchParams(window.location.search);
  const sharedQuizId = params.get('quiz_id');
  if (sharedQuizId) {
    state.pendingQuizId = sharedQuizId.trim();
    $('#sharedQuizBanner').hidden = false;
  }

  try {
    const response = await fetch('/api/auth/me');
    const auth = await parseJsonResponse(response);
    state.student = auth.student || null;
    state.isAdmin = Boolean(auth.isAdmin);
    syncHeader();

    if (state.student) {
      if (state.pendingQuizId) {
        const targetId = state.pendingQuizId;
        state.pendingQuizId = null;
        try {
          await openQuizById(targetId);
          return;
        } catch (err) {
          showView('#dashboardView');
          await loadDashboardStats();
          $('#joinError').textContent = err.message;
          $('#joinError').hidden = false;
          return;
        }
      }
      showView('#dashboardView');
      await loadDashboardStats();
    } else {
      showView('#loginView');
    }
  } catch (_) {
    showView('#loginView');
  }
}

// Login & Logout
$('#loginForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const error = $('#loginError');
  error.hidden = true;
  const username = $('#loginUsername').value.trim();
  const rollNumber = $('#loginRollNumber').value.trim();

  if (!username || !rollNumber) {
    error.textContent = 'Both Student Username and Student Roll Number are required.';
    error.hidden = false;
    return;
  }

  $('#loginSubmit').disabled = true;
  try {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, rollNumber }),
    });
    const data = await parseJsonResponse(response, 'Login failed.');

    state.student = data.student;
    state.isAdmin = Boolean(data.isAdmin);
    syncHeader();

    if (state.pendingQuizId) {
      const targetId = state.pendingQuizId;
      state.pendingQuizId = null;
      $('#sharedQuizBanner').hidden = true;
      try {
        await openQuizById(targetId);
        return;
      } catch (err) {
        showView('#dashboardView');
        await loadDashboardStats();
        $('#joinError').textContent = err.message;
        $('#joinError').hidden = false;
        return;
      }
    }

    showView('#dashboardView');
    await loadDashboardStats();
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  } finally {
    $('#loginSubmit').disabled = false;
  }
});

$('#logoutButton').addEventListener('click', async () => {
  await fetch('/api/auth/logout', { method: 'POST' });
  state.student = null;
  state.isAdmin = false;
  state.quiz = null;
  state.answers = {};
  state.lastResult = null;
  state.pendingQuizId = null;
  $('#sharedQuizBanner').hidden = true;
  if (window.location.search) {
    window.history.replaceState({}, '', '/');
  }
  syncHeader();
  showView('#loginView');
});

// Navigation
function goToDashboard() {
  if (!state.student) {
    showView('#loginView');
    return;
  }
  showView('#dashboardView');
  loadDashboardStats();
}

$('#brandButton').addEventListener('click', goToDashboard);
$('#backHome').addEventListener('click', goToDashboard);
$('#quitQuiz').addEventListener('click', goToDashboard);
$('#resultHome').addEventListener('click', goToDashboard);
$('#backToDashboardResult').addEventListener('click', goToDashboard);
$('#historyBackBtn').addEventListener('click', goToDashboard);
$('#adminBackBtn').addEventListener('click', goToDashboard);
$('#createButton').addEventListener('click', () => {
  $('#createError').hidden = true;
  showView('#createView');
});

// Join Shared Quiz from Dashboard
$('#joinQuizForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const error = $('#joinError');
  error.hidden = true;
  try {
    await openQuizById($('#joinQuizInput').value);
    $('#joinQuizInput').value = '';
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  }
});

// Create Quiz
function updateCount(delta) {
  const input = $('#count');
  input.value = Math.max(5, Math.min(20, Number(input.value || 10) + delta));
}
$('#countDown').addEventListener('click', () => updateCount(-1));
$('#countUp').addEventListener('click', () => updateCount(1));

$('#fileInput').addEventListener('change', (event) => {
  const file = event.target.files[0];
  $('#fileLabel').textContent = file ? file.name : 'Choose a document';
});

$('#quizForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const error = $('#createError');
  error.hidden = true;
  const topic = $('#topic').value.trim();
  const text = $('#studyText').value.trim();
  const file = $('#fileInput').files[0];
  const difficultyInput = document.querySelector('input[name="difficulty"]:checked');
  const difficulty = difficultyInput ? difficultyInput.value : 'Moderate';
  const selectedTypes = [...document.querySelectorAll('input[name="types"]:checked')].map((input) => input.value);

  if (!topic && !text && !file) {
    error.textContent = 'Enter a topic, paste study text, or upload a document.';
    error.hidden = false;
    return;
  }
  if (!selectedTypes.length) {
    error.textContent = 'Select at least one question type.';
    error.hidden = false;
    return;
  }

  const formData = new FormData();
  formData.append('topic', topic);
  formData.append('text', text);
  formData.append('difficulty', difficulty);
  formData.append('count', $('#count').value);
  selectedTypes.forEach((type) => formData.append('types', type));
  if (file) formData.append('file', file);

  $('#generateButton').disabled = true;
  $('#loadingStatus').hidden = false;
  $('#loadingText').textContent = file
    ? `Reading document and generating ${difficulty} quiz...`
    : `Generating ${difficulty} quiz...`;

  try {
    const response = await fetch('/api/quizzes', { method: 'POST', body: formData });
    const data = await parseJsonResponse(response, 'Quiz generation failed. Please retry.');
    state.quiz = data;
    state.answers = {};
    state.current = 0;
    renderQuiz();
    showView('#quizView');
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  } finally {
    $('#generateButton').disabled = false;
    $('#loadingStatus').hidden = true;
  }
});

// Quiz Rendering & Submission
function renderQuiz() {
  const questions = state.quiz.questions;
  const difficulty = state.quiz.difficulty || 'Moderate';
  $('#quizTitle').textContent = state.quiz.topic;
  const badge = $('#quizDifficultyBadge');
  badge.textContent = `Difficulty: ${difficulty}`;
  badge.className = `diff-badge ${difficulty}`;

  $('#quizShareInput').value = fullShareUrl(state.quiz.shareUrl || state.quiz.quizId);
  $('#copyQuizFeedback').textContent = '';

  $('#questionNav').innerHTML = '';
  questions.forEach((question, index) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = index + 1;
    button.setAttribute('aria-label', `Go to question ${index + 1}`);
    button.addEventListener('click', () => { state.current = index; renderQuestion(); });
    $('#questionNav').appendChild(button);
  });
  renderQuestion();
}

$('#copyQuizLinkBtn').addEventListener('click', async () => {
  const link = $('#quizShareInput').value;
  if (!link) return;
  try {
    await copyText(link);
    $('#copyQuizFeedback').textContent = 'Share link copied to clipboard!';
  } catch (_) {
    $('#copyQuizFeedback').textContent = 'Copy the link directly from the box above.';
  }
});

function renderQuestion() {
  const questions = state.quiz.questions;
  const question = questions[state.current];
  $('#questionContent').innerHTML = '';
  const typeLabel = question.type === 'mcq' ? 'Multiple choice' : question.type === 'true_false' ? 'True or false' : 'Short answer';
  const heading = document.createElement('p');
  heading.className = 'question-type';
  heading.textContent = `Question ${state.current + 1} · ${typeLabel}`;
  const title = document.createElement('h2');
  title.textContent = question.prompt;
  $('#questionContent').append(heading, title);

  if (question.type === 'short_answer') {
    const textarea = document.createElement('textarea');
    textarea.className = 'short-answer';
    textarea.value = state.answers[question.id] || '';
    textarea.placeholder = 'Type your answer...';
    textarea.setAttribute('aria-label', 'Short answer');
    textarea.addEventListener('input', () => { state.answers[question.id] = textarea.value; updateProgress(); });
    $('#questionContent').appendChild(textarea);
  } else {
    const options = document.createElement('div');
    options.className = 'answer-options';
    question.choices.forEach((choice) => {
      const label = document.createElement('label');
      label.className = 'answer-option';
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = question.id;
      input.value = choice;
      input.checked = state.answers[question.id] === choice;
      input.addEventListener('change', () => { state.answers[question.id] = choice; updateProgress(); });
      const text = document.createElement('span');
      text.textContent = choice;
      label.append(input, text);
      options.appendChild(label);
    });
    $('#questionContent').appendChild(options);
  }

  $('#previousQuestion').disabled = state.current === 0;
  $('#nextQuestion').style.display = state.current === questions.length - 1 ? 'none' : 'inline-block';
  $('#submitQuiz').style.display = state.current === questions.length - 1 ? 'inline-block' : 'none';
  updateProgress();
}

function updateProgress() {
  const questions = state.quiz.questions;
  let answered = 0;
  [...$('#questionNav').children].forEach((button, index) => {
    button.classList.remove('active', 'answered');
    if (index === state.current) button.classList.add('active');
    if (String(state.answers[questions[index].id] || '').trim()) {
      answered += 1;
      button.classList.add('answered');
    }
  });
  $('#progressText').textContent = `${answered} of ${questions.length} answered`;
  $('#progressBar').style.width = `${(answered / questions.length) * 100}%`;
}

$('#previousQuestion').addEventListener('click', () => {
  if (state.current > 0) { state.current -= 1; renderQuestion(); }
});
$('#nextQuestion').addEventListener('click', () => {
  if (state.current < state.quiz.questions.length - 1) { state.current += 1; renderQuestion(); }
});

function unansweredCount() {
  return state.quiz.questions.filter((question) => !String(state.answers[question.id] || '').trim()).length;
}

async function submitQuiz() {
  const unanswered = unansweredCount();
  if (unanswered) {
    $('#dialogText').textContent = `${unanswered} question${unanswered === 1 ? '' : 's'} remain unanswered. Unanswered questions count as incorrect for objective scoring.`;
    $('#confirmDialog').hidden = false;
    return;
  }
  await submitAnswers();
}

async function submitAnswers() {
  $('#confirmDialog').hidden = true;
  $('#submitQuiz').disabled = true;
  try {
    const response = await fetch(`/api/quizzes/${state.quiz.quizId}/submit`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ answers: state.answers }),
    });
    const data = await parseJsonResponse(response, 'Submission failed. Please retry.');
    renderResults(data);
    showView('#resultView');
  } catch (err) {
    alert(err.message);
  } finally {
    $('#submitQuiz').disabled = false;
  }
}

$('#submitQuiz').addEventListener('click', submitQuiz);
$('#cancelSubmit').addEventListener('click', () => { $('#confirmDialog').hidden = true; });
$('#confirmSubmit').addEventListener('click', submitAnswers);

// Results View
function renderResults(data) {
  state.lastResult = data;
  $('#resultTitle').textContent = data.topic;
  $('#resultPerformanceMsg').textContent = `Performance: ${data.performanceMessage || 'Completed'}`;
  $('#resStudentName').textContent = data.username || (state.student && state.student.username) || '—';
  $('#resRollNumber').textContent = data.rollNumber || (state.student && state.student.rollNumber) || '—';
  $('#resTopic').textContent = data.topic || '—';
  $('#resDifficulty').textContent = data.difficulty || 'Moderate';
  $('#resTotalQuestions').textContent = data.totalQuestions ?? data.objectiveTotal;
  $('#resMarksObtained').textContent = `${data.obtainedMarks ?? data.score} / ${data.totalMarks ?? data.objectiveTotal}`;

  $('#scorePercent').textContent = `${data.percentage}%`;
  $('#scoreText').textContent = `${data.obtainedMarks ?? data.score} / ${data.totalMarks ?? data.objectiveTotal}`;
  $('#correctCount').textContent = data.score;
  $('#incorrectCount').textContent = data.incorrect;
  const degrees = data.percentage * 3.6;
  $('#scoreChart').style.background = `conic-gradient(var(--green) ${degrees}deg, #e9edf3 ${degrees}deg)`;
  $('#scoreChart').setAttribute('aria-label', `Score: ${data.score} correct out of ${data.objectiveTotal} objective questions, ${data.percentage} percent`);

  const weak = $('#weakAreas');
  weak.innerHTML = '';
  if (data.weakTopics && data.weakTopics.length) {
    data.weakTopics.forEach((item) => {
      const box = document.createElement('div');
      box.className = 'weak-item';
      box.innerHTML = `<strong>${escapeHtml(item.topic)}</strong><span>${escapeHtml(item.suggestion)} · ${item.incorrect} missed</span>`;
      weak.appendChild(box);
    });
  } else {
    weak.innerHTML = '<p class="weak-empty">No incorrect objective answers were recorded. Topic-level weak areas are not applicable.</p>';
  }

  $('#answerReview').innerHTML = '';
  data.review.forEach((item, index) => {
    const card = document.createElement('article');
    card.className = 'review-card';
    if (item.objective) card.classList.add(item.correct ? 'correct' : 'incorrect');
    else card.classList.add('estimate');
    card.innerHTML = `<h3>Q${index + 1}. ${escapeHtml(item.prompt)}</h3>
      <p><strong>Your answer:</strong> ${escapeHtml(item.userAnswer || 'Unanswered')}</p>
      <p><strong>Correct answer:</strong> ${escapeHtml(item.correctAnswer)}</p>
      <p>${escapeHtml(item.explanation)}</p>
      ${item.type === 'short_answer' ? '<p><strong>Estimate:</strong> Short-answer scoring is not available automatically. Compare with the reference answer.</p>' : ''}`;
    $('#answerReview').appendChild(card);
  });
  $('#shareResultQuizBtn').textContent = 'Share Quiz';
}

$('#viewAnswersBtn').addEventListener('click', () => {
  $('#answerReviewSection').scrollIntoView({ behavior: 'smooth', block: 'start' });
});

$('#shareResultQuizBtn').addEventListener('click', async () => {
  if (!state.lastResult) return;
  const link = fullShareUrl(state.lastResult.shareUrl || state.lastResult.quizId);
  try {
    await copyText(link);
    $('#shareResultQuizBtn').textContent = 'Link Copied!';
    setTimeout(() => { $('#shareResultQuizBtn').textContent = 'Share Quiz'; }, 2200);
  } catch (_) {
    prompt('Copy this shareable quiz link:', link);
  }
});

$('#retryQuizBtn').addEventListener('click', async () => {
  if (!state.lastResult || !state.lastResult.quizId) return;
  try {
    await openQuizById(state.lastResult.quizId);
  } catch (err) {
    alert(err.message);
  }
});

// Student History & Performance
async function openHistoryView() {
  showView('#historyView');
  const attemptsBody = $('#myAttemptsBody');
  const createdBody = $('#myCreatedBody');
  attemptsBody.innerHTML = '<tr><td colspan="7" class="empty-row">Loading your history...</td></tr>';
  createdBody.innerHTML = '<tr><td colspan="5" class="empty-row">Loading your quizzes...</td></tr>';

  try {
    const response = await fetch('/api/my-results');
    const data = await parseJsonResponse(response, 'Unable to load history.');

    $('#histTotalAttempts').textContent = data.summary.totalAttempts;
    $('#histHighest').textContent = `${data.summary.highestPercentage}%`;
    $('#histAverage').textContent = `${data.summary.averagePercentage}%`;
    const byDiff = data.summary.byDifficulty || {};
    const easyAvg = byDiff.Easy ? byDiff.Easy.averagePercentage : 0;
    const modAvg = byDiff.Moderate ? byDiff.Moderate.averagePercentage : 0;
    const hardAvg = byDiff.Hard ? byDiff.Hard.averagePercentage : 0;
    $('#histDiffBreakdown').textContent = `${easyAvg}% / ${modAvg}% / ${hardAvg}%`;

    attemptsBody.innerHTML = '';
    if (!data.attempts.length) {
      attemptsBody.innerHTML = '<tr><td colspan="7" class="empty-row">No quiz attempts yet. Create or join a quiz to get started!</td></tr>';
    } else {
      data.attempts.forEach((item) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${escapeHtml(item.topic)}</strong></td>
          <td><span class="diff-badge ${escapeHtml(item.difficulty)}">${escapeHtml(item.difficulty)}</span></td>
          <td>${item.obtainedMarks} / ${item.totalMarks}</td>
          <td><strong>${item.percentage}%</strong></td>
          <td>${escapeHtml(item.performanceMessage)}</td>
          <td>${escapeHtml(formatDate(item.completedAt))}</td>
          <td class="table-actions">
            <button class="secondary small-btn view-attempt-btn" type="button" data-attempt="${escapeHtml(item.attemptId)}">View Result</button>
            <button class="secondary small-btn retry-quiz-btn" type="button" data-quiz="${escapeHtml(item.quizId)}">Retry</button>
          </td>`;
        attemptsBody.appendChild(tr);
      });
    }

    createdBody.innerHTML = '';
    if (!data.createdQuizzes.length) {
      createdBody.innerHTML = '<tr><td colspan="5" class="empty-row">You have not created any quizzes yet.</td></tr>';
    } else {
      data.createdQuizzes.forEach((quiz) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${escapeHtml(quiz.topic)}</strong></td>
          <td><span class="diff-badge ${escapeHtml(quiz.difficulty)}">${escapeHtml(quiz.difficulty)}</span></td>
          <td>${quiz.questionCount}</td>
          <td>${escapeHtml(formatDate(quiz.createdAt))}</td>
          <td class="table-actions">
            <button class="secondary small-btn copy-created-btn" type="button" data-url="${escapeHtml(quiz.shareUrl)}">Copy Link</button>
            <button class="primary small-btn open-created-btn" type="button" data-quiz="${escapeHtml(quiz.quizId)}">Start</button>
          </td>`;
        createdBody.appendChild(tr);
      });
    }
  } catch (err) {
    attemptsBody.innerHTML = `<tr><td colspan="7" class="empty-row">${escapeHtml(err.message)}</td></tr>`;
  }
}

$('#openHistoryButton').addEventListener('click', openHistoryView);

$('#myAttemptsBody').addEventListener('click', async (event) => {
  const viewBtn = event.target.closest('.view-attempt-btn');
  const retryBtn = event.target.closest('.retry-quiz-btn');
  if (viewBtn) {
    try {
      const response = await fetch(`/api/my-results/${encodeURIComponent(viewBtn.dataset.attempt)}`);
      const data = await parseJsonResponse(response, 'Could not load result.');
      renderResults(data);
      showView('#resultView');
    } catch (err) {
      alert(err.message);
    }
  } else if (retryBtn) {
    try {
      await openQuizById(retryBtn.dataset.quiz);
    } catch (err) {
      alert(err.message);
    }
  }
});

$('#myCreatedBody').addEventListener('click', async (event) => {
  const copyBtn = event.target.closest('.copy-created-btn');
  const openBtn = event.target.closest('.open-created-btn');
  if (copyBtn) {
    const link = fullShareUrl(copyBtn.dataset.url);
    try {
      await copyText(link);
      copyBtn.textContent = 'Copied!';
      setTimeout(() => { copyBtn.textContent = 'Copy Link'; }, 1800);
    } catch (_) {
      prompt('Copy this shareable quiz link:', link);
    }
  } else if (openBtn) {
    try {
      await openQuizById(openBtn.dataset.quiz);
    } catch (err) {
      alert(err.message);
    }
  }
});

// Teacher / Admin Portal
function openAdminEntry() {
  if (state.isAdmin) {
    showView('#adminView');
    loadAdminDashboard();
    return;
  }
  $('#adminLoginError').hidden = true;
  $('#adminPasswordInput').value = '';
  $('#adminLoginDialog').hidden = false;
  $('#adminPasswordInput').focus();
}

$('#adminPortalButton').addEventListener('click', openAdminEntry);
$('#openAdminFromDash').addEventListener('click', openAdminEntry);
$('#cancelAdminLogin').addEventListener('click', () => { $('#adminLoginDialog').hidden = true; });

$('#adminLoginForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const error = $('#adminLoginError');
  error.hidden = true;
  const password = $('#adminPasswordInput').value;
  try {
    const response = await fetch('/api/auth/admin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ password }),
    });
    const data = await parseJsonResponse(response, 'Admin login failed.');
    state.isAdmin = true;
    $('#adminLoginDialog').hidden = true;
    showView('#adminView');
    await loadAdminDashboard();
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  }
});

$('#adminLogoutBtn').addEventListener('click', async () => {
  await fetch('/api/auth/admin/logout', { method: 'POST' });
  state.isAdmin = false;
  goToDashboard();
});

async function loadAdminDashboard() {
  const resultsBody = $('#adminResultsBody');
  const studentsBody = $('#adminStudentsBody');
  resultsBody.innerHTML = '<tr><td colspan="8" class="empty-row">Loading student records...</td></tr>';

  const params = new URLSearchParams();
  const roll = $('#filterRoll').value.trim();
  const user = $('#filterUser').value.trim();
  const topic = $('#filterTopic').value.trim();
  const difficulty = $('#filterDifficulty').value;
  const date = $('#filterDate').value;
  if (roll) params.set('roll_number', roll);
  if (user) params.set('username', user);
  if (topic) params.set('topic', topic);
  if (difficulty) params.set('difficulty', difficulty);
  if (date) params.set('date', date);

  try {
    const query = params.toString();
    const response = await fetch(`/api/admin/dashboard${query ? `?${query}` : ''}`);
    const data = await parseJsonResponse(response, 'Failed to load dashboard.');

    $('#admTotalStudents').textContent = data.summary.totalStudents;
    $('#admTotalAttempts').textContent = data.summary.totalAttempts;
    $('#admHighest').textContent = `${data.summary.highestPercentage}%`;
    $('#admAverage').textContent = `${data.summary.averagePercentage}%`;

    resultsBody.innerHTML = '';
    if (!data.results.length) {
      resultsBody.innerHTML = '<tr><td colspan="8" class="empty-row">No matching quiz attempts found.</td></tr>';
    } else {
      data.results.forEach((row) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${escapeHtml(row.username)}</strong></td>
          <td>${escapeHtml(row.rollNumber)}</td>
          <td>${escapeHtml(row.topic)}</td>
          <td><span class="diff-badge ${escapeHtml(row.difficulty)}">${escapeHtml(row.difficulty)}</span></td>
          <td>${row.obtainedMarks} / ${row.wrongAnswers}</td>
          <td>${row.obtainedMarks} / ${row.totalMarks}</td>
          <td><strong>${row.percentage}%</strong></td>
          <td>${escapeHtml(formatDate(row.completedAt))}</td>`;
        resultsBody.appendChild(tr);
      });
    }

    studentsBody.innerHTML = '';
    if (!data.students.length) {
      studentsBody.innerHTML = '<tr><td colspan="6" class="empty-row">No registered students yet.</td></tr>';
    } else {
      data.students.forEach((stu) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td><strong>${escapeHtml(stu.username)}</strong></td>
          <td>${escapeHtml(stu.rollNumber)}</td>
          <td>${stu.attemptsCount}</td>
          <td>${stu.highestPercentage}%</td>
          <td>${stu.averagePercentage}%</td>
          <td>${escapeHtml(formatDate(stu.lastAttemptAt))}</td>`;
        studentsBody.appendChild(tr);
      });
    }
  } catch (err) {
    resultsBody.innerHTML = `<tr><td colspan="8" class="empty-row">${escapeHtml(err.message)}</td></tr>`;
  }
}

$('#adminFiltersForm').addEventListener('submit', (event) => {
  event.preventDefault();
  loadAdminDashboard();
});

$('#clearFiltersBtn').addEventListener('click', () => {
  $('#filterRoll').value = '';
  $('#filterUser').value = '';
  $('#filterTopic').value = '';
  $('#filterDifficulty').value = '';
  $('#filterDate').value = '';
  loadAdminDashboard();
});

loadConfig();
initSession();
