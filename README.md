🧠 QURIO AI

Ask. Explore. Master.

Your intelligent AI-powered study companion.

QURIO AI is an autonomous AI-powered study and research assistant designed to transform ordinary study materials into intelligent learning experiences.

Upload your documents, ask questions, generate structured notes, create interactive quizzes and build personalised study plans — all in one place.

Built for the Agentware Hackathon 2026, QURIO AI focuses on intelligent learning, autonomous AI workflows and reliable document processing.

---

✨ Features

📚 Intelligent Document Analysis

- Upload PDF, DOCX and TXT documents.
- Extract and analyse document content.
- Identify important topics and concepts.
- Generate structured summaries.

🤖 AI Study Assistant

- Ask questions about uploaded documents.
- Understand difficult concepts in simple language.
- Get context-aware answers.
- Explore your learning materials conversationally.

📝 Smart Notes Generator

- Automatically generate revision notes.
- Extract key points and important concepts.
- Organise study materials.
- Copy and download generated notes.

🧩 AI Quiz Generator

- Generate multiple-choice questions.
- Create true/false questions.
- Test your understanding.
- Review answers and explanations.

📅 Smart Study Planner

- Generate study tasks.
- Organise learning activities.
- Set deadlines and priorities.
- Track completed and pending tasks.

🛡️ Security & Reliability

- Treat uploaded documents as untrusted data.
- Detect potential prompt injection attempts.
- Separate trusted instructions from document content.
- Handle conflicting instructions safely.
- Maintain security events and agent execution traces.

🔍 Transparent Agent Workflow

- Track agent execution stages.
- Inspect tool calls and results.
- Monitor successful and failed operations.
- Understand how the AI reaches its results.

---

🏗️ Technology Stack

Component| Technology
Frontend| HTML, CSS, JavaScript
Backend| Python, FastAPI
Database| SQLite
ORM| SQLAlchemy
AI| LLM API integration
Document Processing| PyPDF, python-docx
Charts| Chart.js
Icons| Lucide

---

🧠 How QURIO AI Works

1. Upload: Students upload their study materials.
2. Extract: The document reader extracts the content.
3. Protect: The safety layer checks untrusted content.
4. Analyse: AI analyses important topics and concepts.
5. Generate: The system creates notes, quizzes and study plans.
6. Interact: Students ask questions and explore their materials.
7. Track: Agent execution traces provide workflow transparency.

---

📂 Project Structure

qurio-ai/
│
├── frontend/
│   ├── index.html
│   ├── dashboard.html
│   ├── documents.html
│   ├── assistant.html
│   ├── notes.html
│   ├── planner.html
│   ├── quizzes.html
│   ├── security.html
│   ├── css/
│   ├── js/
│   └── assets/
│
├── backend/
│   ├── main.py
│   ├── routes/
│   ├── agents/
│   ├── services/
│   ├── models/
│   ├── security/
│   └── utils/
│
├── tests/
│   ├── results/
│   └── README.md
│
├── uploads/
├── requirements.txt
├── .env.example
├── .gitignore
├── API_CONTRACT.md
└── README.md

---

⚙️ Installation and Setup

Prerequisites

Install:

- Python 3.10 or newer.
- Git.
- A modern web browser.

1. Clone the repository

git clone https://github.com/YOUR-USERNAME/qurio-ai.git

cd qurio-ai

2. Create a virtual environment

Windows:

python -m venv venv

venv\Scripts\activate

3. Install dependencies

pip install -r requirements.txt

4. Configure environment variables

Copy ".env.example" to ".env".

Add your AI provider configuration:

LLM_API_KEY=your_api_key_here
LLM_MODEL=your_model_name
DATABASE_URL=sqlite:///./qurio.db

Never commit your actual API key.

5. Start the backend

uvicorn backend.main:app --reload

Adjust the command if the backend entry point differs.

6. Start the frontend

Serve the frontend using a local development server, such as VS Code Live Server.

Configure the frontend API URL to:

http://127.0.0.1:8000

Open the frontend in your browser.

---

🔐 Security Philosophy

QURIO AI treats external documents as untrusted input.

Our security approach includes:

- Explicit trust boundaries.
- Prompt injection resistance.
- Controlled AI tool execution.
- Input validation.
- Safe document processing.
- Secret management.
- Error handling.
- Execution trace monitoring.

Security decisions are enforced by the backend, not merely by frontend warnings.

---

🧪 Testing

Run automated tests:

pytest

The project includes a testing structure for evaluating document processing, API behaviour, prompt injection resistance and reliability.

Agentware Trap Pack results should be recorded only after actually running the tests.

---

🎯 Agentware Hackathon 2026

Track: Research & Study

Project: QURIO AI

Tagline: Ask. Explore. Master.

QURIO AI aims to make learning more intelligent, organised and accessible through autonomous AI agents.

Our primary focus is not just generating AI responses, but building a useful and reliable study workflow with transparent execution and secure handling of untrusted information.

---

👥 Team

Built by a two-member team.

Member| Responsibility
Member 1| Frontend Development & UI/UX
Member 2| Backend Development, AI Agents & Security

---

🗺️ Roadmap

- [x] Project concept and architecture planning
- [ ] Frontend development
- [ ] Backend API development
- [ ] AI integration
- [ ] Autonomous agent workflow
- [ ] Document processing
- [ ] Security and reliability testing
- [ ] Agentware Trap Pack evaluation
- [ ] Deployment and demo

---

📄 License

This project is licensed under the MIT License.

---

QURIO AI

Ask. Explore. Master.

Making every document an opportunity to learn.
