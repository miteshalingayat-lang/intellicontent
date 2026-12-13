"""IntelliContent - AI Content Creation & SEO Assistant (Flask backend)."""
import functools
import json
import os
import re
import secrets
import time
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from google import genai
from google.genai import types
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
from seo import analyze_seo

load_dotenv()

IS_PRODUCTION = bool(os.getenv("RENDER") or os.getenv("VERCEL"))

app = Flask(__name__)


def load_secret_key():
    """Use SECRET_KEY from .env, otherwise create and remember a random one."""
    env_key = os.getenv("SECRET_KEY", "").strip()
    if env_key:
        return env_key
    path = Path(__file__).with_name(".secret_key")
    try:
        if not path.exists():
            path.write_text(secrets.token_hex(32))
        return path.read_text().strip()
    except OSError:
        # Read-only hosting: use a temporary key (set SECRET_KEY in production!)
        return secrets.token_hex(32)


app.config.update(
    SECRET_KEY=load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=IS_PRODUCTION,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)

if IS_PRODUCTION:
    # Hosting platforms sit behind a proxy; trust its forwarded headers.
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
client = genai.Client(api_key=GEMINI_API_KEY) if GEMINI_API_KEY else None

MAX_TEXT = 20000

CONTENT_TYPES = [
    "Blog Article", "Social Media Post", "Product Description",
    "Website Content", "Marketing Content", "Informative Article",
]
TONES = ["Professional", "Friendly", "Conversational", "Informative", "Persuasive", "Creative"]
LENGTHS = {"Short": "about 300 words", "Medium": "about 600 words", "Long": "about 1000 words"}
OBJECTIVES = [
    "Grammar correction", "Readability improvement", "SEO enhancement",
    "Better sentence structure", "Professional rewriting", "Engagement improvement",
]


# ---------------------------------------------------------------- helpers
class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


@app.errorhandler(ApiError)
def handle_api_error(err):
    return jsonify({"error": err.message}), err.status


@app.errorhandler(404)
def handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"error": "API endpoint not found."}), 404
    return "Page not found", 404


def get_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("Invalid request. Please send JSON data.")
    return data


def field(data, name, label, required=True, max_len=500, choices=None):
    value = str(data.get(name, "") or "").strip()
    if required and not value:
        raise ApiError(f"{label} is required.")
    if len(value) > max_len:
        raise ApiError(f"{label} is too long (maximum {max_len} characters).")
    if choices and value and value not in choices:
        raise ApiError(f"Invalid {label.lower()} selected.")
    return value


def ask_gemini(prompt, as_json=False):
    if client is None:
        raise ApiError(
            "Gemini API key is not configured. Add GEMINI_API_KEY to your .env file and restart the server.",
            500,
        )
    config = types.GenerateContentConfig(response_mime_type="application/json") if as_json else None
    try:
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt, config=config)
        text = (response.text or "").strip()
    except Exception as exc:  # network errors, quota, invalid key, etc.
        app.logger.exception("Gemini request failed")
        raise ApiError(f"The AI service could not complete the request: {exc}", 502)
    if not text:
        raise ApiError("The AI returned an empty response. Please try again.", 502)
    return text


def parse_json(text):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass
    raise ApiError("The AI response could not be understood. Please try again.", 502)


def str_list(value):
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


# ---------------------------------------------------------- authentication
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_failed_logins = {}  # "ip|email" -> list of timestamps (simple brute-force protection)


def current_user():
    user_id = session.get("user_id")
    return db.get_user_by_id(user_id) if user_id else None


def login_required(view):
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            session.clear()
            if request.path.startswith("/api/"):
                return jsonify({"error": "Please log in to continue."}), 401
            return redirect(url_for("login_page"))
        return view(*args, **kwargs)
    return wrapper


def start_session(user_id):
    session.clear()
    session["user_id"] = user_id
    session.permanent = True


@app.route("/login")
def login_page():
    if current_user():
        return redirect(url_for("index"))
    return render_template("login.html")


@app.route("/register")
def register_page():
    if current_user():
        return redirect(url_for("index"))
    return render_template("register.html")


@app.route("/api/register", methods=["POST"])
def register():
    data = get_body()
    name = field(data, "name", "Name", max_len=60)
    email = field(data, "email", "Email", max_len=120).lower()
    password = str(data.get("password", ""))
    if len(name) < 2:
        raise ApiError("Name must be at least 2 characters long.")
    if not EMAIL_RE.match(email):
        raise ApiError("Please enter a valid email address.")
    if len(password) < 8:
        raise ApiError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ApiError("Password is too long (maximum 128 characters).")
    user_id = db.create_user(name, email, generate_password_hash(password))
    if user_id is None:
        raise ApiError("An account with this email already exists. Please log in.", 409)
    start_session(user_id)
    return jsonify({"message": "Account created.", "redirect": url_for("index")}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = get_body()
    email = field(data, "email", "Email", max_len=120).lower()
    password = str(data.get("password", ""))
    if not password:
        raise ApiError("Password is required.")
    key = f"{request.remote_addr}|{email}"
    now = time.time()
    recent = [t for t in _failed_logins.get(key, []) if now - t < 300]
    if len(recent) >= 5:
        raise ApiError("Too many failed attempts. Please wait 5 minutes and try again.", 429)
    user = db.get_user_by_email(email)
    if not user or not check_password_hash(user["password_hash"], password):
        recent.append(now)
        _failed_logins[key] = recent
        raise ApiError("Invalid email or password.", 401)
    _failed_logins.pop(key, None)
    start_session(user["id"])
    return jsonify({"message": "Logged in.", "redirect": url_for("index")})


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out.", "redirect": url_for("login_page")})


# ----------------------------------------------------------------- pages
@app.route("/")
@login_required
def index():
    return render_template(
        "index.html",
        user=current_user(),
        content_types=CONTENT_TYPES, tones=TONES,
        lengths=list(LENGTHS), objectives=OBJECTIVES,
    )


# ------------------------------------------------ module 1: content writer
@app.route("/api/generate", methods=["POST"])
@login_required
def generate():
    data = get_body()
    topic = field(data, "topic", "Topic", max_len=300)
    ctype = field(data, "content_type", "Content type", choices=CONTENT_TYPES)
    audience = field(data, "audience", "Target audience", max_len=200)
    tone = field(data, "tone", "Writing tone", choices=TONES)
    keyword = field(data, "keyword", "Focus keyword", max_len=100)
    length = field(data, "length", "Content length", choices=list(LENGTHS))

    prompt = f"""You are an expert content writer and SEO specialist.
Write an original, engaging {ctype} on the topic: "{topic}".

Requirements:
- Target audience: {audience}
- Tone: {tone}
- Length: {LENGTHS[length]}
- Focus keyword: "{keyword}" (use it naturally in the title/first paragraph and a few times in the body; do not stuff it)
- Use a clear title and helpful headings written in Markdown (# and ##) where suitable for this content type.
- Do not include any commentary before or after the content. Output only the content."""
    return jsonify({"content": ask_gemini(prompt)})


# ------------------------------------------------- module 2: SEO analyzer
@app.route("/api/analyze", methods=["POST"])
@login_required
def analyze():
    data = get_body()
    text = field(data, "content", "Content", max_len=MAX_TEXT)
    keyword = field(data, "keyword", "Target keyword", max_len=100)
    try:
        return jsonify(analyze_seo(text, keyword))
    except ValueError as exc:
        raise ApiError(str(exc))


# ----------------------------------------------- module 3: keyword research
@app.route("/api/keywords", methods=["POST"])
@login_required
def keywords():
    data = get_body()
    topic = field(data, "topic", "Topic or niche", max_len=200)
    audience = field(data, "audience", "Target audience", max_len=200)
    industry = field(data, "industry", "Industry", required=False, max_len=100)

    prompt = f"""You are an SEO keyword research expert.
Suggest keywords for the topic "{topic}". Target audience: {audience}.{f' Industry: {industry}.' if industry else ''}

Respond ONLY with JSON in exactly this shape:
{{
  "primary": ["3-5 main keywords"],
  "secondary": ["5-8 supporting keywords"],
  "long_tail": ["6-10 long-tail keyword phrases"],
  "related": ["5-8 related keyword ideas"],
  "search_intent": "One short paragraph describing the likely search intent (informational, commercial, transactional, navigational).",
  "usage_tips": ["3-5 short tips on where and how to use these keywords"]
}}
Do not include search volume or competition numbers."""
    result = parse_json(ask_gemini(prompt, as_json=True))
    if not isinstance(result, dict):
        raise ApiError("The AI response could not be understood. Please try again.", 502)
    return jsonify({
        "primary": str_list(result.get("primary")),
        "secondary": str_list(result.get("secondary")),
        "long_tail": str_list(result.get("long_tail")),
        "related": str_list(result.get("related")),
        "search_intent": str(result.get("search_intent", "")).strip(),
        "usage_tips": str_list(result.get("usage_tips")),
        "disclaimer": "These are AI-generated ideas, not real Google search volume or competition data.",
    })


# ------------------------------------------------ module 4: content enhancer
@app.route("/api/enhance", methods=["POST"])
@login_required
def enhance():
    data = get_body()
    content = field(data, "content", "Existing content", max_len=MAX_TEXT)
    keyword = field(data, "keyword", "Focus keyword", required=False, max_len=100)
    tone = field(data, "tone", "Desired tone", choices=TONES)
    objective = field(data, "objective", "Improvement objective", choices=OBJECTIVES)

    prompt = f"""You are an expert editor and SEO copywriter.
Improve the content below.

Objective: {objective}
Desired tone: {tone}
{f'Focus keyword: "{keyword}" (include it naturally).' if keyword else ''}
Keep the original meaning and facts. Do not invent new facts.

Respond ONLY with JSON in exactly this shape:
{{
  "enhanced_content": "the full improved content",
  "summary": ["3-6 short bullet points describing what you changed"]
}}

CONTENT:
\"\"\"
{content}
\"\"\""""
    result = parse_json(ask_gemini(prompt, as_json=True))
    enhanced = str(result.get("enhanced_content", "")).strip() if isinstance(result, dict) else ""
    if not enhanced:
        raise ApiError("The AI did not return enhanced content. Please try again.", 502)
    return jsonify({
        "original": content,
        "enhanced": enhanced,
        "summary": str_list(result.get("summary")),
    })


# ------------------------------------------------- module 5: content library
@app.route("/api/save", methods=["POST"])
@login_required
def save():
    data = get_body()
    title = field(data, "title", "Title", max_len=150)
    content = field(data, "content", "Content", max_len=MAX_TEXT * 2)
    ctype = field(data, "content_type", "Content type", max_len=50)
    new_id = db.add_content(session["user_id"], title, content, ctype)
    return jsonify({"id": new_id, "message": "Saved to your content library."}), 201


@app.route("/api/library", methods=["GET"])
@login_required
def library():
    return jsonify({"items": db.list_contents(session["user_id"])})


@app.route("/api/library/<int:content_id>", methods=["DELETE"])
@login_required
def delete_item(content_id):
    if not db.delete_content(session["user_id"], content_id):
        raise ApiError("That item no longer exists.", 404)
    return jsonify({"message": "Deleted."})


@app.route("/api/stats", methods=["GET"])
@login_required
def stats():
    result = db.get_stats(session["user_id"])
    result["recent"] = db.list_contents(session["user_id"], limit=5)
    return jsonify(result)


db.init_db()

if __name__ == "__main__":
    app.run(debug=not IS_PRODUCTION, port=5000)
