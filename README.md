# IntelliContent – AI Content Creation & SEO Assistant
**Create Smarter. Rank Higher. Grow Faster.**

A full-stack web app (Flask + SQLite + Google Gemini) with five modules:
AI Content Writer, SEO Analyzer, Keyword Research, Content Enhancer and Content Library.

## Run on Windows

1. Install Python 3.10+ (3.13 works) from python.org and tick "Add Python to PATH".
2. Open Command Prompt inside this folder and run:

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

3. Get a free API key at https://aistudio.google.com/apikey, open `.env` in Notepad and set
   `GEMINI_API_KEY=your_key`. (The model name is in `GEMINI_MODEL`; change it there if your key
   does not support it.)
4. Start the app:

```
python app.py
```

5. Open http://127.0.0.1:5000 in your browser.

## Project structure

```
app.py            Flask routes, validation, Gemini calls
seo.py            Rule-based SEO scoring (no AI, fully transparent)
database.py       SQLite helpers (intellicontent.db is created automatically)
templates/        index.html (single page app shell)
static/css/       style.css
static/js/        app.js (Fetch API calls and UI logic)
```

## API endpoints

| Method | Route | Purpose |
|---|---|---|
| POST | /api/generate | Generate content with Gemini |
| POST | /api/analyze | Rule-based SEO analysis |
| POST | /api/keywords | AI keyword ideas |
| POST | /api/enhance | Improve existing content |
| POST | /api/save | Save content to SQLite |
| GET | /api/library | List saved content |
| DELETE | /api/library/<id> | Delete saved content |
| GET | /api/stats | Dashboard counts + recent items |

## Viva notes

- The API key stays on the server in `.env`; the browser never sees it.
- The SEO score (out of 100) is calculated by `seo.py` from word count (20), keyword density (25),
  keyword in the first 100 words (10), headings (15), sentence length (15) and Flesch readability (15).
  It is not a Google ranking.
- Keyword suggestions are AI ideas, not real search-volume or competition data.

## Deploying

**Environment variables** (set these in the hosting dashboard; never commit `.env`):

| Name | Value |
|---|---|
| GEMINI_API_KEY | your Gemini key |
| SECRET_KEY | a long random string, e.g. `python -c "import secrets; print(secrets.token_hex(32))"` |
| GEMINI_MODEL | optional, defaults to gemini-3.5-flash-lite |

**Render:** New > Web Service > connect the GitHub repo. Build command `pip install -r requirements.txt`,
start command `gunicorn app:app`.

**Vercel:** import the GitHub repo (Flask is detected from `app.py`). Static files are served from
`public/static` (run `python copy_static.py` after editing anything in `static/`).

**Important:** the app stores data in a SQLite file. Free hosting does not keep that file permanently
(Render free instances reset it on redeploy/restart; Vercel functions cannot keep it at all), so accounts and
saved content can disappear online. For permanent storage, move to a hosted database such as PostgreSQL.
