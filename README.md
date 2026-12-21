# 🔍 TruthLens: AI-Based Media Content Claim Analysis & Fact Verification System

> **A smart, AI-powered fact-checking pipeline that extracts claims from text, YouTube videos, and uploaded files — then verifies them against real-world evidence using NLP and large language models.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.x-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📖 Description

**TruthLens** is an AI-based media content claim analysis and fact verification system built as a college mini project. It accepts input in multiple formats — raw text, YouTube video URLs, or uploaded documents — and automatically extracts verifiable claims using a combination of NLP techniques and Google's Gemini API. Each extracted claim is then cross-referenced against evidence gathered from DuckDuckGo search results and Wikipedia, and a verdict is generated with confidence scores and detailed explanations. The system features a polished Streamlit-based web interface with user authentication, historical analysis tracking, and interactive data visualizations powered by Plotly.

---

## ✨ Features

- 🔤 **Multi-Format Input** — Analyze plain text, YouTube video transcripts, or uploaded text/PDF files
- 🧠 **Intelligent Claim Extraction** — Combines NLTK-based NLP preprocessing with Gemini API for accurate claim identification
- 🌐 **Automated Evidence Retrieval** — Searches DuckDuckGo and Wikipedia to gather supporting or contradicting evidence
- ✅ **AI-Powered Verification** — Uses Google Gemini to evaluate claims against retrieved evidence and assign verdicts
- 📊 **Interactive Dashboards** — Visualize verification results with Plotly charts and confidence breakdowns
- 🔐 **User Authentication** — Secure sign-up and login system with session management
- 🗄️ **Persistent History** — All analyses are stored in SQLite for review, comparison, and trend tracking
- 🎨 **Modern UI/UX** — Custom CSS design system with a clean, responsive interface
- 📋 **Detailed Reports** — Per-claim breakdown with verdict, confidence score, evidence sources, and reasoning

---

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| **Python 3.10+** | Core programming language |
| **Streamlit** | Web application framework & UI |
| **Google Gemini API** | Claim extraction & verification (LLM) |
| **NLTK** | Natural language preprocessing (tokenization, POS tagging) |
| **DuckDuckGo Search** | Web evidence retrieval |
| **Wikipedia API** | Supplementary evidence gathering |
| **YouTube Transcript API** | Extracting transcripts from YouTube videos |
| **SQLite** | Lightweight relational database for persistence |
| **Plotly** | Interactive charts & data visualization |
| **python-dotenv** | Environment variable management |

---

## 📁 Project Structure

```
Factify/
├── app.py                    # Main Streamlit application
├── requirements.txt          # Python dependencies
├── .env                      # API keys (not tracked)
├── .env.example              # Template for .env
├── .gitignore
├── README.md
├── assets/
│   └── styles.css            # Custom CSS design system
├── core/
│   ├── __init__.py
│   ├── input_handler.py      # Text, YouTube & file input processing
│   ├── claim_extractor.py    # NLP + Gemini claim extraction
│   ├── evidence_retriever.py # DuckDuckGo & Wikipedia search
│   └── verifier.py           # Gemini-based claim verification
├── database/
│   ├── __init__.py
│   └── db.py                 # SQLite schema, CRUD & seed data
└── ui/
    ├── __init__.py
    ├── components.py          # Reusable HTML UI components
    └── pages.py               # Page rendering functions
```

---

## 🚀 Setup Instructions

### Prerequisites

- Python 3.10 or higher
- A Google Gemini API key ([Get one here](https://aistudio.google.com/apikey))

### Installation

1. **Clone the repository**

   ```bash
   git clone https://github.com/your-username/Factify.git
   cd Factify
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv venv

   # Windows
   venv\Scripts\activate

   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Set up environment variables**

   ```bash
   cp .env.example .env
   ```

   Open `.env` and add your Gemini API key:

   ```env
   GEMINI_API_KEY=your_api_key_here
   ```

5. **Run the application**

   ```bash
   streamlit run app.py
   ```

   The app will open in your browser at `http://localhost:8501`.

---

## 🗄️ Database Schema

TruthLens uses a **SQLite** database with six interrelated tables:

| Table | Description |
|---|---|
| **Users** | Stores user accounts with hashed passwords and registration timestamps |
| **Media** | Records each submitted input (text, URL, or file) along with its type and metadata |
| **Claims** | Individual claims extracted from a media source, with their text and extraction order |
| **Sources** | Evidence sources retrieved from the web, including URLs, titles, and snippets |
| **Claim_Evidence** | Junction table linking claims to their supporting/contradicting evidence sources |
| **Analysis_Results** | Final verification results per claim — verdict, confidence score, and explanation |

```mermaid
erDiagram
    Users ||--o{ Media : submits
    Media ||--o{ Claims : contains
    Claims ||--o{ Claim_Evidence : has
    Sources ||--o{ Claim_Evidence : referenced_in
    Claims ||--|| Analysis_Results : produces
```

---

## ⚙️ How It Works

TruthLens follows a **four-stage verification pipeline**:

```
┌─────────┐    ┌──────────────────┐    ┌─────────────────────┐    ┌──────────────┐    ┌─────────┐
│  INPUT   │───▶│ CLAIM EXTRACTION │───▶│ EVIDENCE RETRIEVAL  │───▶│ VERIFICATION │───▶│ RESULTS │
└─────────┘    └──────────────────┘    └─────────────────────┘    └──────────────┘    └─────────┘
```

### 1️⃣ Input Processing
The user submits content via one of three methods:
- **Text** — Directly paste an article, statement, or paragraph
- **YouTube URL** — The system extracts the video's transcript automatically
- **File Upload** — Upload `.txt` or `.pdf` files for analysis

### 2️⃣ Claim Extraction
The input text is preprocessed using **NLTK** (sentence tokenization, POS tagging) and then passed to the **Gemini API**, which identifies discrete, verifiable factual claims.

### 3️⃣ Evidence Retrieval
For each extracted claim, TruthLens queries **DuckDuckGo** and **Wikipedia** to gather relevant evidence — articles, snippets, and reference material that may support or contradict the claim.

### 4️⃣ Verification & Verdict
Each claim is evaluated by the **Gemini API** against the retrieved evidence. The model assigns a **verdict**, a **confidence score** (0–100%), and a detailed **explanation** of its reasoning.

---

## 🏷️ Verdict Categories

Each verified claim is assigned one of the following verdicts:

| Verdict | Meaning |
|---|---|
| ✅ **Supported** | The claim is consistent with the retrieved evidence |
| ❌ **Contradicted** | The evidence directly contradicts the claim |
| ⚖️ **Mixed Evidence** | Some evidence supports the claim while other evidence contradicts it |
| ❓ **Insufficient Evidence** | Not enough reliable evidence was found to make a determination |
| 💬 **Opinion / Hypothesis** | The claim is subjective, speculative, or not empirically verifiable |

---

## 📸 Screenshots

> _Screenshots coming soon — run the application locally to explore the full interface._

<!--
Add screenshots here:
![Home Page](assets/screenshots/home.png)
![Analysis Results](assets/screenshots/results.png)
![Dashboard](assets/screenshots/dashboard.png)
-->

---

## 🤝 Contributing

Contributions are welcome! Feel free to open an issue or submit a pull request.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit your changes (`git commit -m "Add your feature"`)
4. Push to the branch (`git push origin feature/your-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  Built with ❤️ as a college mini project<br/>
  <strong>TruthLens</strong> — Because facts matter.
</p>
