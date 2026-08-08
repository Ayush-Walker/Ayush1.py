from flask import Flask, request, jsonify, render_template_string
import os
import json
import re
from datetime import datetime

app = Flask(__name__)

# ============================================================
# AI EMAIL ASSISTANT
# Single-file Flask application
# ============================================================

# ------------------------------------------------------------
# Optional OpenAI integration
# ------------------------------------------------------------
# Set your API key before running:
#
# Windows PowerShell:
# $env:OPENAI_API_KEY="your-key"
#
# macOS/Linux:
# export OPENAI_API_KEY="your-key"
#
# If no API key is provided, the application uses a local
# rule-based fallback so the demo still works.
# ------------------------------------------------------------

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

try:
    from openai import OpenAI
    if OPENAI_API_KEY:
        client = OpenAI(api_key=OPENAI_API_KEY)
    else:
        client = None
except Exception:
    client = None


# ============================================================
# AI PROMPT
# ============================================================

SYSTEM_PROMPT = """
You are an AI Email Intelligence Assistant.

Analyze emails accurately and conservatively.

Your responsibilities:
1. Summarize the email.
2. Detect priority: LOW, MEDIUM, or HIGH.
3. Categorize the email.
4. Extract actionable tasks.
5. Extract deadlines and dates.
6. Detect spam and phishing risk.
7. Detect sentiment.
8. Detect meetings/events.
9. Generate a context-aware reply.

Never invent information.

If a value is unavailable, use null or an empty array.

Priority rules:
HIGH = urgent, immediate action, close deadline, security issue,
financial consequence, important opportunity, or critical request.

MEDIUM = action is required but not immediately urgent.

LOW = informational, promotional, casual, or non-actionable.

Phishing indicators:
- Requests for passwords, OTPs, credentials
- Suspicious links
- Unexpected payment requests
- Impersonation
- Suspicious attachments
- Fake account verification
- Excessive urgency
- Sender/domain mismatch

Return ONLY valid JSON with this structure:

{
  "summary": "...",
  "priority": "LOW|MEDIUM|HIGH",
  "category": "...",
  "sentiment": "POSITIVE|NEUTRAL|NEGATIVE",
  "spam_risk": "LOW|MEDIUM|HIGH",
  "phishing_risk": "LOW|MEDIUM|HIGH",
  "tasks": [
    {
      "task": "...",
      "deadline": "..."
    }
  ],
  "meetings": [
    {
      "title": "...",
      "date": "...",
      "time": "..."
    }
  ],
  "reply": "...",
  "follow_up_required": true
}
"""


# ============================================================
# LOCAL FALLBACK AI
# ============================================================

def local_analyze(email):
    """
    Fallback analyzer used when no AI API key is available.
    This makes the application usable immediately.
    """

    text = email.lower()

    # -------------------------
    # Priority
    # -------------------------
    high_words = [
        "urgent", "immediately", "asap", "today", "deadline",
        "critical", "final notice", "payment due", "expires",
        "security alert", "action required"
    ]

    medium_words = [
        "please review", "please send", "request", "meeting",
        "reminder", "follow up", "submit"
    ]

    high_score = sum(1 for word in high_words if word in text)
    medium_score = sum(1 for word in medium_words if word in text)

    if high_score >= 2:
        priority = "HIGH"
    elif high_score == 1 or medium_score >= 2:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    # -------------------------
    # Category
    # -------------------------
    if any(x in text for x in ["invoice", "payment", "bank", "refund"]):
        category = "FINANCE"
    elif any(x in text for x in ["exam", "assignment", "professor", "college", "university"]):
        category = "ACADEMIC"
    elif any(x in text for x in ["meeting", "zoom", "teams", "calendar"]):
        category = "MEETING"
    elif any(x in text for x in ["job", "interview", "resume", "career"]):
        category = "CAREER"
    elif any(x in text for x in ["sale", "offer", "discount", "unsubscribe"]):
        category = "PROMOTIONAL"
    elif any(x in text for x in ["project", "client", "report", "deadline"]):
        category = "WORK"
    else:
        category = "GENERAL"

    # -------------------------
    # Sentiment
    # -------------------------
    positive_words = [
        "thank", "congratulations", "great", "happy",
        "excellent", "success", "welcome"
    ]

    negative_words = [
        "problem", "failed", "error", "angry", "complaint",
        "late", "issue", "warning"
    ]

    positive = sum(1 for x in positive_words if x in text)
    negative = sum(1 for x in negative_words if x in text)

    if positive > negative:
        sentiment = "POSITIVE"
    elif negative > positive:
        sentiment = "NEGATIVE"
    else:
        sentiment = "NEUTRAL"

    # -------------------------
    # Spam
    # -------------------------
    spam_words = [
        "winner", "lottery", "free money", "click here",
        "limited offer", "casino", "congratulations you won",
        "unsubscribe"
    ]

    spam_score = sum(1 for x in spam_words if x in text)

    if spam_score >= 3:
        spam_risk = "HIGH"
    elif spam_score >= 1:
        spam_risk = "MEDIUM"
    else:
        spam_risk = "LOW"

    # -------------------------
    # Phishing
    # -------------------------
    phishing_words = [
        "verify your account",
        "password",
        "otp",
        "one time password",
        "credit card",
        "login immediately",
        "confirm your identity",
        "security verification",
        "click the link"
    ]

    phishing_score = sum(1 for x in phishing_words if x in text)

    if phishing_score >= 2:
        phishing_risk = "HIGH"
    elif phishing_score == 1:
        phishing_risk = "MEDIUM"
    else:
        phishing_risk = "LOW"

    # -------------------------
    # Tasks
    # -------------------------
    tasks = []

    task_patterns = [
        r"please (.+?)(?:\.|$)",
        r"you need to (.+?)(?:\.|$)",
        r"you must (.+?)(?:\.|$)",
        r"remember to (.+?)(?:\.|$)",
        r"submit (.+?)(?:\.|$)",
        r"send (.+?)(?:\.|$)",
        r"review (.+?)(?:\.|$)"
    ]

    for pattern in task_patterns:
        matches = re.findall(pattern, email, re.IGNORECASE)

        for match in matches[:3]:
            task = match.strip()

            if len(task) > 5:
                tasks.append({
                    "task": task.capitalize(),
                    "deadline": None
                })

    # Explicit deadline detection
    deadline_patterns = [
        r"(today)",
        r"(tomorrow)",
        r"(monday)",
        r"(tuesday)",
        r"(wednesday)",
        r"(thursday)",
        r"(friday)",
        r"(saturday)",
        r"(sunday)",
        r"by ([^,.]+)"
    ]

    deadline = None

    for pattern in deadline_patterns:
        match = re.search(pattern, email, re.IGNORECASE)
        if match:
            deadline = match.group(1)
            break

    if deadline and tasks:
        tasks[0]["deadline"] = deadline

    # -------------------------
    # Meetings
    # -------------------------
    meetings = []

    if "meeting" in text or "zoom" in text or "teams" in text:
        meetings.append({
            "title": "Email Meeting",
            "date": deadline,
            "time": None
        })

    # -------------------------
    # Summary
    # -------------------------
    sentences = re.split(r'(?<=[.!?])\s+', email.strip())

    summary = " ".join(sentences[:2])

    if len(summary) > 450:
        summary = summary[:447] + "..."

    # -------------------------
    # Reply
    # -------------------------
    reply = generate_local_reply(priority, category, tasks)

    return {
        "summary": summary,
        "priority": priority,
        "category": category,
        "sentiment": sentiment,
        "spam_risk": spam_risk,
        "phishing_risk": phishing_risk,
        "tasks": tasks,
        "meetings": meetings,
        "reply": reply,
        "follow_up_required": len(tasks) > 0
    }


def generate_local_reply(priority, category, tasks):
    if tasks:
        task_text = tasks[0]["task"]

        return (
            f"Thank you for the email. I have noted the request to "
            f"{task_text.lower()}. I will take care of it and follow up "
            f"once it is completed."
        )

    if priority == "HIGH":
        return (
            "Thank you for reaching out. I have received your message "
            "and will review it as soon as possible."
        )

    return (
        "Thank you for your email. I have received your message and "
        "will get back to you shortly."
    )


# ============================================================
# OPENAI ANALYSIS
# ============================================================

def ai_analyze(email):
    if not client:
        return local_analyze(email)

    try:
        response = client.responses.create(
            model="gpt-5-mini",
            instructions=SYSTEM_PROMPT,
            input=email
        )

        result_text = response.output_text.strip()

        # Remove accidental markdown fences
        result_text = result_text.replace("```json", "")
        result_text = result_text.replace("```", "")
        result_text = result_text.strip()

        result = json.loads(result_text)

        return result

    except Exception as e:
        print("AI error:", e)
        return local_analyze(email)


# ============================================================
# FLASK ROUTES
# ============================================================

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json()

    email = data.get("email", "").strip()

    if not email:
        return jsonify({
            "error": "Please enter an email."
        }), 400

    result = ai_analyze(email)

    return jsonify(result)


@app.route("/reply", methods=["POST"])
def customize_reply():
    data = request.get_json()

    email = data.get("email", "")
    tone = data.get("tone", "professional")

    if not email:
        return jsonify({
            "error": "Email is required."
        }), 400

    prompt = f"""
Generate a reply to this email.

EMAIL:
{email}

Tone:
{tone}

Rules:
- Do not invent facts.
- Keep it concise.
- Directly address the sender.
- Maintain important dates and requests.
- Return only the reply.
"""

    if client:
        try:
            response = client.responses.create(
                model="gpt-5-mini",
                input=prompt
            )

            return jsonify({
                "reply": response.output_text.strip()
            })

        except Exception as e:
            print(e)

    result = local_analyze(email)

    return jsonify({
        "reply": result["reply"]
    })


# ============================================================
# FRONTEND
# ============================================================

HTML = r"""
<!DOCTYPE html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta name="viewport"
      content="width=device-width, initial-scale=1.0">

<title>AI Email Assistant</title>

<style>

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    font-family:
        Inter,
        Arial,
        sans-serif;

    background:
        linear-gradient(
            135deg,
            #0f172a,
            #111827
        );

    color: #f8fafc;

    min-height: 100vh;
}

.container {
    max-width: 1400px;
    margin: auto;
    padding: 30px;
}

.header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 25px;
}

.logo {
    font-size: 28px;
    font-weight: 800;
}

.logo span {
    color: #8b5cf6;
}

.badge {
    background: #1e293b;
    padding: 8px 14px;
    border-radius: 20px;
    color: #c4b5fd;
}

.stats {
    display: grid;
    grid-template-columns:
        repeat(4, 1fr);

    gap: 15px;

    margin-bottom: 20px;
}

.stat {
    background: rgba(30, 41, 59, .85);

    border:
        1px solid
        #334155;

    border-radius: 16px;

    padding: 20px;
}

.stat-number {
    font-size: 30px;
    font-weight: 800;
}

.stat-label {
    color: #94a3b8;
}

.main {
    display: grid;

    grid-template-columns:
        1fr 1fr;

    gap: 20px;
}

.card {
    background:
        rgba(15, 23, 42, .92);

    border:
        1px solid
        #334155;

    border-radius: 18px;

    padding: 24px;

    box-shadow:
        0 20px 60px
        rgba(0,0,0,.25);
}

textarea {
    width: 100%;
    min-height: 350px;

    resize: vertical;

    background: #020617;

    color: white;

    border:
        1px solid
        #334155;

    border-radius: 12px;

    padding: 16px;

    font-size: 15px;

    line-height: 1.6;

    outline: none;
}

textarea:focus {
    border-color: #8b5cf6;
}

button {
    border: none;

    border-radius: 10px;

    padding: 12px 18px;

    font-weight: 700;

    cursor: pointer;

    transition: .2s;
}

button:hover {
    transform: translateY(-1px);
}

.primary {
    background:
        linear-gradient(
            135deg,
            #7c3aed,
            #8b5cf6
        );

    color: white;

    width: 100%;

    margin-top: 15px;
}

.secondary {
    background: #1e293b;

    color: white;

    margin: 5px;
}

.result {
    display: none;
}

.summary {
    color: #cbd5e1;

    line-height: 1.7;

    background: #020617;

    padding: 15px;

    border-radius: 12px;
}

.grid {
    display: grid;

    grid-template-columns:
        repeat(2, 1fr);

    gap: 12px;

    margin: 15px 0;
}

.info {
    background: #1e293b;

    padding: 15px;

    border-radius: 12px;
}

.label {
    color: #94a3b8;

    font-size: 12px;

    text-transform: uppercase;

    margin-bottom: 5px;
}

.value {
    font-weight: 800;
}

.HIGH {
    color: #fb7185;
}

.MEDIUM {
    color: #fbbf24;
}

.LOW {
    color: #4ade80;
}

.security {
    padding: 15px;

    background:
        rgba(127, 29, 29, .25);

    border:
        1px solid
        #7f1d1d;

    border-radius: 12px;

    margin-top: 15px;
}

.task {
    display: flex;

    justify-content: space-between;

    gap: 15px;

    padding: 12px;

    margin: 8px 0;

    background: #1e293b;

    border-radius: 10px;
}

.reply {
    background:
        linear-gradient(
            135deg,
            #1e1b4b,
            #312e81
        );

    padding: 18px;

    border-radius: 12px;

    line-height: 1.7;

    margin-top: 15px;
}

.reply-buttons {
    display: flex;

    flex-wrap: wrap;

    margin-top: 10px;
}

.loader {
    display: none;

    text-align: center;

    color: #c4b5fd;

    padding: 20px;
}

.demo {
    margin-top: 12px;

    color: #a5b4fc;

    cursor: pointer;

    text-align: center;
}

.empty {
    color: #64748b;

    text-align: center;

    padding: 100px 20px;
}

@media(max-width: 850px) {

    .main {
        grid-template-columns: 1fr;
    }

    .stats {
        grid-template-columns:
            repeat(2, 1fr);
    }

}

</style>

</head>

<body>

<div class="container">

    <div class="header">

        <div class="logo">
            ✉️ <span>MailMind</span>
            AI Email Assistant
        </div>

        <div class="badge">
            AI Powered
        </div>

    </div>


    <div class="stats">

        <div class="stat">
            <div
                class="stat-number"
                id="highCount">
                0
            </div>

            <div class="stat-label">
                High Priority
            </div>
        </div>

        <div class="stat">
            <div
                class="stat-number"
                id="taskCount">
                0
            </div>

            <div class="stat-label">
                Tasks Found
            </div>
        </div>

        <div class="stat">
            <div
                class="stat-number"
                id="deadlineCount">
                0
            </div>

            <div class="stat-label">
                Deadlines
            </div>
        </div>

        <div class="stat">
            <div
                class="stat-number"
                id="riskCount">
                0
            </div>

            <div class="stat-label">
                Security Risks
            </div>
        </div>

    </div>


    <div class="main">

        <!-- INPUT -->

        <div class="card">

            <h2>📧 Analyze Email</h2>

            <p style="color:#94a3b8">
                Paste an email below and let AI
                identify what matters.
            </p>

            <textarea
                id="email"
                placeholder="Paste email content here..."
            ></textarea>

            <button
                class="primary"
                onclick="analyzeEmail()">

                ✨ Analyze Email

            </button>

            <div
                class="demo"
                onclick="loadDemo()">

                Try Demo Email →

            </div>

        </div>


        <!-- RESULTS -->

        <div class="card">

            <div
                id="empty"
                class="empty">

                <div style="font-size:50px">
                    🤖
                </div>

                <h3>
                    Your AI analysis
                </h3>

                <p>
                    Summary, priority, tasks,
                    deadlines and smart replies
                    will appear here.
                </p>

            </div>


            <div
                id="loader"
                class="loader">

                🧠 AI is analyzing your email...

            </div>


            <div
                id="result"
                class="result">

                <h2>
                    ✨ AI Insights
                </h2>


                <div
                    class="summary"
                    id="summary">
                </div>


                <div class="grid">

                    <div class="info">

                        <div class="label">
                            Priority
                        </div>

                        <div
                            id="priority"
                            class="value">
                        </div>

                    </div>


                    <div class="info">

                        <div class="label">
                            Category
                        </div>

                        <div
                            id="category"
                            class="value">
                        </div>

                    </div>


                    <div class="info">

                        <div class="label">
                            Sentiment
                        </div>

                        <div
                            id="sentiment"
                            class="value">
                        </div>

                    </div>


                    <div class="info">

                        <div class="label">
                            Follow-up
                        </div>

                        <div
                            id="followup"
                            class="value">
                        </div>

                    </div>

                </div>


                <div id="security"></div>


                <h3>
                    ✅ Tasks & Deadlines
                </h3>

                <div id="tasks"></div>


                <h3>
                    📅 Meetings
                </h3>

                <div id="meetings"></div>


                <h3>
                    🤖 Suggested Reply
                </h3>

                <div
                    class="reply"
                    id="reply">
                </div>


                <div class="reply-buttons">

                    <button
                        class="secondary"
                        onclick="customize('professional')">
                        Professional
                    </button>

                    <button
                        class="secondary"
                        onclick="customize('friendly')">
                        Friendly
                    </button>

                    <button
                        class="secondary"
                        onclick="customize('short')">
                        Short
                    </button>

                    <button
                        class="secondary"
                        onclick="customize('formal')">
                        Formal
                    </button>

                </div>

            </div>

        </div>

    </div>

</div>


<script>

let currentEmail = "";
let currentData = null;


function loadDemo() {

    document.getElementById("email").value =
`Subject: Urgent Project Submission

Hello,

This is a reminder that your final project report must be submitted by Friday at 5 PM.

Please review the document, submit the final PDF, and send me a confirmation email once the submission is complete.

This deadline is important because the client presentation is scheduled for next week.

Thank you.`;

}


async function analyzeEmail() {

    const email =
        document.getElementById("email").value.trim();

    if (!email) {

        alert("Please paste an email first.");

        return;
    }

    currentEmail = email;

    document.getElementById("empty")
        .style.display = "none";

    document.getElementById("result")
        .style.display = "none";

    document.getElementById("loader")
        .style.display = "block";


    try {

        const response =
            await fetch("/analyze", {

                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    email: email
                })

            });


        const data =
            await response.json();


        if (data.error) {

            alert(data.error);

            return;
        }


        currentData = data;

        showResults(data);

    }

    catch(error) {

        alert(
            "Unable to analyze email."
        );

        console.error(error);

    }

    finally {

        document.getElementById("loader")
            .style.display = "none";

    }

}


function showResults(data) {

    document.getElementById("result")
        .style.display = "block";


    document.getElementById("summary")
        .textContent =
        data.summary || "No summary available.";


    const priority =
        document.getElementById("priority");

    priority.textContent =
        data.priority || "LOW";

    priority.className =
        "value " + (data.priority || "LOW");


    document.getElementById("category")
        .textContent =
        data.category || "GENERAL";


    document.getElementById("sentiment")
        .textContent =
        data.sentiment || "NEUTRAL";


    document.getElementById("followup")
        .textContent =
        data.follow_up_required
        ? "YES"
        : "NO";


    // Security

    const security =
        document.getElementById("security");


    if (
        data.phishing_risk === "HIGH" ||
        data.spam_risk === "HIGH"
    ) {

        security.innerHTML = `
            <div class="security">
                🛡️ <strong>Security Warning</strong>
                <br><br>
                Spam Risk:
                <strong>${data.spam_risk}</strong>
                <br>
                Phishing Risk:
                <strong>${data.phishing_risk}</strong>
            </div>
        `;

    } else {

        security.innerHTML = `
            <div
                style="
                    margin-top:15px;
                    padding:15px;
                    background:#052e16;
                    border:1px solid #166534;
                    border-radius:12px;
                ">

                🛡️ Security analysis:
                <strong>LOW RISK</strong>

            </div>
        `;
    }


    // Tasks

    const tasks =
        document.getElementById("tasks");

    tasks.innerHTML = "";


    if (
        !data.tasks ||
        data.tasks.length === 0
    ) {

        tasks.innerHTML =
            `<p style="color:#64748b">
                No actionable tasks detected.
            </p>`;

    } else {

        data.tasks.forEach(task => {

            tasks.innerHTML += `
                <div class="task">

                    <span>
                        ☐ ${escapeHtml(task.task)}
                    </span>

                    <span style="color:#fbbf24">
                        ${
                            task.deadline
                            ? "⏰ " +
                              escapeHtml(
                                  task.deadline
                              )
                            : ""
                        }
                    </span>

                </div>
            `;

        });

    }


    // Meetings

    const meetings =
        document.getElementById("meetings");

    meetings.innerHTML = "";


    if (
        !data.meetings ||
        data.meetings.length === 0
    ) {

        meetings.innerHTML =
            `<p style="color:#64748b">
                No meeting detected.
            </p>`;

    } else {

        data.meetings.forEach(meeting => {

            meetings.innerHTML += `
                <div class="task">

                    📅
                    ${escapeHtml(
                        meeting.title ||
                        "Meeting"
                    )}

                    <span>
                        ${escapeHtml(
                            meeting.date || ""
                        )}
                    </span>

                </div>
            `;

        });

    }


    document.getElementById("reply")
        .textContent =
        data.reply || "";


    // Dashboard counters

    if (data.priority === "HIGH") {

        document.getElementById("highCount")
            .textContent = "1";

    } else {

        document.getElementById("highCount")
            .textContent = "0";

    }


    document.getElementById("taskCount")
        .textContent =
        data.tasks
        ? data.tasks.length
        : 0;


    document.getElementById("deadlineCount")
        .textContent =
        data.tasks
        ? data.tasks.filter(
            x => x.deadline
          ).length
        : 0;


    const risks =
        (data.spam_risk === "HIGH" ? 1 : 0) +
        (data.phishing_risk === "HIGH" ? 1 : 0);


    document.getElementById("riskCount")
        .textContent = risks;

}


async function customize(tone) {

    if (!currentEmail) return;


    const reply =
        document.getElementById("reply");

    reply.textContent =
        "Generating customized reply...";


    try {

        const response =
            await fetch("/reply", {

                method: "POST",

                headers: {
                    "Content-Type":
                        "application/json"
                },

                body: JSON.stringify({
                    email: currentEmail,
                    tone: tone
                })

            });


        const data =
            await response.json();


        reply.textContent =
            data.reply || "Unable to generate reply.";

    }

    catch(error) {

        reply.textContent =
            "Unable to generate reply.";

    }

}


function escapeHtml(text) {

    const div =
        document.createElement("div");

    div.textContent =
        text || "";

    return div.innerHTML;

}

</script>

</body>
</html>
"""


# ============================================================
# RUN SERVER
# ============================================================

if __name__ == "__main__":

    print("")
    print("==========================================")
    print("      MAILMIND AI EMAIL ASSISTANT")
    print("==========================================")
    print("")
    print("Open in browser:")
    print("http://127.0.0.1:5000")
    print("")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
