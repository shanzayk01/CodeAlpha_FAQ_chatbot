# Wayfarer Travel Desk FAQ Chatbot

A small travel-agency customer support project built with plain HTML, CSS, vanilla JavaScript and Python. Business-specific questions are grounded in the local JSON FAQ database; general questions can use Google Gemini. If Gemini is unavailable, the backend falls back to NLTK + TF-IDF + cosine similarity for travel-desk questions.

## Stack

- HTML, CSS and vanilla JavaScript
- Python `BaseHTTPRequestHandler`
- NLTK tokenizer + Snowball stemmer
- scikit-learn TF-IDF + cosine similarity
- JSON FAQ database
- Google Gemini API, server-side only
- Vercel Python runtime

## Gemini models

The backend uses:

1. `gemini-3.5-flash-lite` — primary
2. `gemini-3.1-flash-lite` — fallback

The model IDs are kept in `lib/gemini_client.py` so they are easy to update later.

## Security

`GEMINI_API_KEY` is read only by the Python backend. It is sent to Google in the `x-goog-api-key` request header and is never embedded in HTML, JavaScript, URLs, JSON responses or logs.

Never commit a real `.env` file. `.env.example` contains only the required variable name and placeholder.

## Local setup

Python 3.14 is configured because it is the newest Python version currently supported by Vercel's Python runtime.

```bash
python -m venv .venv
```

Activate the environment, then install dependencies:

```bash
pip install -r requirements.txt
```

Set your key locally without committing it:

macOS/Linux:

```bash
export GEMINI_API_KEY="your_key_here"
```

PowerShell:

```powershell
$env:GEMINI_API_KEY="your_key_here"
```

Start the project:

```bash
python dev_server.py
```

Open `http://127.0.0.1:8000`.

## Routes

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Chat UI |
| `/index.html` | GET | Chat UI |
| `/styles.css` | GET | Styles |
| `/script.js` | GET | Frontend JavaScript |
| `/api/chat` | GET | Health status |
| `/api/chat` | POST | Chat question |

The Vercel rewrites attach an internal `asset` marker when routing UI assets through the Python handler. This prevents the root URL from accidentally returning `/api/chat` health JSON.

## Chat request

```json
{
  "question": "What are your Saturday hours?"
}
```

## How answers are selected

1. The FAQ engine ranks the local JSON records with TF-IDF and cosine similarity.
2. A business-specific question sends the most relevant FAQ records to Gemini as trusted context.
3. Gemini is explicitly instructed not to invent agency policies, fees, contact information, business hours, booking status or other business-specific facts.
4. A general non-business question can be answered by Gemini without business context.
5. If Gemini fails, the closest local FAQ answer is returned for business/travel-desk questions.

## FAQ database

`data/faqs.json` preserves the original travel knowledge. `data/agency_faqs.json` adds the consistent fictional Wayfarer Travel Desk profile, resolves placeholders at runtime, adds paraphrases, and supplies office hours, weekend/holiday guidance, payments and business policies.

The fictional business details are:

- Wayfarer Travel Desk
- 214 Harbor Avenue, Suite 3B, Portland, ME 04101, USA
- +1 (207) 555-0148
- help@wayfarertraveldesk.example
- Monday–Friday 9:00 AM–6:00 PM ET
- Saturday 10:00 AM–3:00 PM ET
- Sunday closed

## Validate before deployment

```bash
python validate_project.py
python -m unittest discover -s tests -v
```

The validation script checks Python syntax, TOML, JSON, duplicate FAQ IDs/questions, route files, client-side secret exposure and the expected `.env.example` content.

## Deploy to Vercel

1. Push this repository to GitHub.
2. Import the repository in Vercel.
3. In **Project Settings → Environment Variables**, add `GEMINI_API_KEY` with your Gemini API key.
4. Deploy the `main` branch.
5. Open `/api/chat` and confirm `"gemini_configured": true`.
6. Open `/` and confirm the chat UI loads.

No key is required in GitHub.
