# Wayfarer Travel Desk FAQ Chatbot

A simple travel-agency customer support chatbot designed to answer frequently asked questions about **Wayfarer Travel Desk**.

The chatbot uses a local FAQ knowledge base for business-specific questions and can use **Google Gemini** for general questions. If Gemini is unavailable, the system falls back to **NLTK + TF-IDF + cosine similarity** to provide relevant travel-desk answers.

## 🚀 Live Demo Vercel

Try the chatbot here:

👉 **[Wayfarer Travel Desk FAQ Chatbot](https://code-alpha-faq-chatbot-six.vercel.app/)**

## ✨ Features

* Interactive customer support chat interface
* Answers travel-agency FAQ questions
* Business-specific answers grounded in a local JSON FAQ database
* Google Gemini integration for general questions
* Automatic fallback using TF-IDF and cosine similarity
* NLTK-based text processing
* Clean and simple chat interface
* Real-time question and answer interaction
* Secure server-side Gemini API key handling
* Vercel deployment support

## 🖥️ Interface

The chatbot provides a simple customer-support style interface:

* **Header:** Displays the "Travel support" title
* **Welcome Message:** Greets the customer when they open the chatbot
* **Chat Area:** Shows user questions and chatbot responses
* **Input Box:** Allows users to type their travel-related questions
* **Send Button:** Submits the question to the chatbot
* **Scrollable Conversation:** Allows users to view previous messages

## 🛠️ Technology Stack

* **HTML5**
* **CSS3**
* **Vanilla JavaScript**
* **Python**
* **Python `BaseHTTPRequestHandler`**
* **NLTK**
* **scikit-learn**
* **JSON**
* **Google Gemini API**
* **Vercel Python Runtime**

## 🤖 Gemini Models

The backend uses two Gemini models:

1. `gemini-3.5-flash-lite` — Primary model
2. `gemini-3.1-flash-lite` — Fallback model

The model IDs are stored in `lib/gemini_client.py`, making them easy to update when needed.

## 🔐 Security

The Gemini API key is handled securely on the server side.

* `GEMINI_API_KEY` is accessed only by the Python backend
* The key is sent to Google through the `x-goog-api-key` request header
* The API key is never included in HTML, JavaScript, URLs, JSON responses, or logs
* Real `.env` files should never be committed to GitHub
* `.env.example` contains only the required variable name and a placeholder

## 🧠 How the Chatbot Works

1. The user's question is received by the backend.
2. The FAQ engine compares the question against the local FAQ database.
3. TF-IDF and cosine similarity are used to find the most relevant FAQ records.
4. For business-specific questions, the relevant FAQ information is provided to Gemini as trusted context.
5. Gemini is instructed not to invent business-specific information such as prices, policies, opening hours, contact details, or booking status.
6. General questions can be answered by Gemini without business-specific context.
7. If Gemini is unavailable, the system falls back to the most relevant local FAQ answer.

### Wayfarer Travel Desk

**Address:**
214 Harbor Avenue, Suite 3B, Portland, ME 04101, USA

**Phone:**
+1 (207) 555-0148

**Email:**
[help@wayfarertraveldesk.example](mailto:help@wayfarertraveldesk.example)

**Opening Hours:**

* Monday–Friday: 9:00 AM–6:00 PM ET
* Saturday: 10:00 AM–3:00 PM ET
* Sunday: Closed

## 📂 Project Structure

```text
Wayfarer-Travel-Desk/
│
├── data/
│   ├── faqs.json
│   └── agency_faqs.json
│
├── lib/
│   └── gemini_client.py
│
├── tests/
│
├── index.html
├── styles.css
├── script.js
├── dev_server.py
├── validate_project.py
├── requirements.txt
├── .env.example
└── README.md
```

## 📌 API Route

The chatbot uses the following backend routes:

| Route         | Method | Purpose                         |
| ------------- | ------ | ------------------------------- |
| `/`           | GET    | Chat interface                  |
| `/index.html` | GET    | Chat interface                  |
| `/styles.css` | GET    | Frontend styles                 |
| `/script.js`  | GET    | Frontend JavaScript             |
| `/api/chat`   | GET    | API health status               |
| `/api/chat`   | POST   | Sends a question to the chatbot |

## 💬 Example Request

```json
{
  "question": "What are your Saturday hours?"
}
```

## 🎯 Project Purpose

This project was created as part of the **CodeAlpha Internship** to demonstrate practical skills in:

* AI-powered chatbot development
* Natural Language Processing
* FAQ-based information retrieval
* TF-IDF and cosine similarity
* Google Gemini API integration
* Python backend development
* Frontend web development
* Secure API key management
* Vercel deployment

## 👩‍💻 Author

**Shanzay Kamran**

Artificial Intelligence Student 

