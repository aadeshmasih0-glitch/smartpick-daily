import datetime
import hashlib
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
DOCS_DIR = ROOT / "docs"
POSTS_DIR = DOCS_DIR / "posts"
CONFIG_FILE = ROOT / "config.json"
TOPICS_FILE = ROOT / "topics.json"
PUBLISHED_FILE = ROOT / "published_topics.json"

DEFAULT_CONFIG = {
    "site_title": "SmartPick Daily",
    "site_tagline": "Interactive gear builders, quick duels, and honest evergreen buying guides.",
    "site_url": "https://Aadeshmasih0-glitch.github.io/smartpick-daily",
    "author_name": "SmartPick Editorial",
    "amazon_domain": "amazon.in",
    "default_amazon_tag": "Adesh00308-21",
    "adsense_client_id": "",
    "ai_worker_url": ""
}

DEFAULT_TOPICS = [
    {"topic": "Best Budget Ergonomic Desk Accessories Under ₹2,000 for Long Work Hours", "category": "Workspace Gear"},
    {"topic": "How to Choose a Durable Laptop Stand for Better Posture at Home", "category": "Workspace Gear"},
    {"topic": "Essential Two-Wheeler Maintenance Kit Every Daily Commuter Should Keep", "category": "Bike & Commute"},
    {"topic": "Best Anti-Theft and Waterproof Laptop Backpacks for Daily Office Travel", "category": "Bike & Commute"},
    {"topic": "Top 5 Compact Power Banks for Travel and Emergency Backup in India", "category": "Everyday Tech"},
    {"topic": "How to Organize Desk Cables Cleanly on a Tight Budget", "category": "Workspace Gear"},
    {"topic": "Best Budget Mechanical Keyboards for Coding and Daily Typing", "category": "Everyday Tech"},
    {"topic": "Essential Helmet Care and Riding Gloves Guide for City Riders", "category": "Bike & Commute"},
    {"topic": "Smart LED Desk Lamps That Reduce Eye Strain During Night Study", "category": "Workspace Gear"},
    {"topic": "Best Portable SSDs and Pen Drives for Safe File Backups", "category": "Everyday Tech"},
    {"topic": "How to Pick a Reliable Surge Protector for Home Computers and Routers", "category": "Everyday Tech"},
    {"topic": "Must-Have Compact Tool Kit for Home and Basic Vehicle Repairs", "category": "Smart Essentials"},
    {"topic": "Best Wireless Mice for Comfort and Productivity Under ₹1,500", "category": "Workspace Gear"},
    {"topic": "Rainy Season Riding Gear: Waterproof Covers and Phone Mounts Guide", "category": "Bike & Commute"},
    {"topic": "How to Improve Wi-Fi Coverage in a Multi-Room Home Without Expensive Routers", "category": "Everyday Tech"},
    {"topic": "Best Insulated Water Bottles and Lunch Boxes for Office Commuters", "category": "Smart Essentials"},
    {"topic": "Simple Digital Minimalism Habits to Save 1 Hour Every Day", "category": "Productivity"},
    {"topic": "Best Noise-Isolating Earphones for Focus in Noisy Environments", "category": "Everyday Tech"},
    {"topic": "How to Maintain Your Laptop Battery Health for 4+ Years", "category": "Everyday Tech"},
    {"topic": "Essential Travel Organizer Pouches for Chargers, Cables, and Adapters", "category": "Smart Essentials"},
    {"topic": "Best Budget Microphones for Clear Online Meetings and Voiceovers", "category": "Workspace Gear"},
    {"topic": "How to Set Up a Distraction-Free Study Corner in a Small Room", "category": "Productivity"},
    {"topic": "Top Tire Inflators and Puncture Repair Kits for Stress-Free Rides", "category": "Bike & Commute"},
    {"topic": "Best USB-C Hubs and Multiport Adapters for Modern Laptops", "category": "Everyday Tech"},
    {"topic": "How to Clean Electronics Safely: Screens, Keyboards, and Ports", "category": "Smart Essentials"},
    {"topic": "Best Affordable Chair Cushions and Lumbar Supports for Back Comfort", "category": "Workspace Gear"},
    {"topic": "Smart Plugs and Timers: Simple Ways to Automate Home Appliances Safely", "category": "Everyday Tech"},
    {"topic": "How to Build a Weekly Meal and Expense Tracker in 15 Minutes", "category": "Productivity"},
    {"topic": "Best Compact Tripod and Phone Mounts for Hands-Free Video Calls", "category": "Workspace Gear"},
    {"topic": "Essential First-Aid and Emergency Car/Bike Kit Checklist", "category": "Smart Essentials"}
]

CATEGORY_THEMES = {
    "Workspace Gear": ("#0ea5e9", "#14b8a6"),
    "Everyday Tech": ("#6366f1", "#3b82f6"),
    "Bike & Commute": ("#f59e0b", "#ef4444"),
    "Smart Essentials": ("#8b5cf6", "#ec4899"),
    "Productivity": ("#10b981", "#06b6d4"),
}


def load_or_init_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(default, indent=2, ensure_ascii=False), encoding="utf-8")
    return default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:70] or f"post-{int(datetime.datetime.utcnow().timestamp())}"


def clean_api_key(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", raw)


def extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
        cleaned = re.sub(r"\n?```$", "", cleaned).strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def get_available_groq_models(api_key: str) -> list:
    url = "https://api.groq.com/openai/v1/models"
    headers = {"Authorization": f"Bearer {api_key}", "User-Agent": "Mozilla/5.0"}
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    blocked = ("whisper", "tts", "orpheus", "guard", "safeguard", "prompt-guard", "vision", "compound")
    models = []
    for m in data.get("data", []):
        mid = m.get("id", "")
        low = mid.lower()
        if mid and not any(b in low for b in blocked):
            models.append(mid)

    preferred = [
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
        "llama-3.1-8b-instant",
        "qwen/qwen3-32b",
    ]
    ordered = [m for m in preferred if m in models] + [m for m in models if m not in preferred]
    if not ordered:
        raise RuntimeError("No usable chat models found on Groq account.")
    return ordered


def call_ai(prompt: str, api_key: str) -> dict:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "Mozilla/5.0",
    }
    models = get_available_groq_models(api_key)
    last_error = None

    for model in models[:5]:
        for use_json_mode in (True, False):
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": "You are an expert product editor. Respond ONLY with a single valid JSON object and no markdown or extra text."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
            }
            if use_json_mode:
                payload["response_format"] = {"type": "json_object"}
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=60) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                parsed = extract_json_object(content)
                print(f"Generated successfully with Groq model: {model}")
                return parsed
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                last_error = f"{model} ({e.code}): {err_body}"
                if e.code in (400, 404, 422):
                    continue
                raise RuntimeError(f"Groq API Error {e.code}: {err_body}") from e
            except Exception as e:
                last_error = f"{model}: {e}"
                continue

    raise RuntimeError(f"All Groq models failed. Last error: {last_error}")


def replenish_topics(api_key: str, existing_topics: list, published: list):
    used_titles = {t["topic"] for t in existing_topics} | {p["topic"] for p in published}
    prompt = f"""Generate 15 new evergreen, 100% safe, practical buying-guide or how-to article topics in everyday tech, workspace gear, bike/commute essentials, and productivity.
Avoid medical, legal, financial, or get-rich-quick claims.
Do NOT repeat any of these existing topics: {json.dumps(list(used_titles)[:30])}
Return ONLY a JSON object with a single key "topics" containing an array of objects with keys "topic" and "category"."""
    parsed = call_ai(prompt, api_key)
    new_items = parsed.get("topics", []) if isinstance(parsed, dict) else parsed
    if isinstance(new_items, list):
        for item in new_items:
            if isinstance(item, dict) and "topic" in item and "category" in item:
                if item["topic"] not in used_titles:
                    existing_topics.append(item)
        save_json(TOPICS_FILE, existing_topics)


def generate_article_data(topic: str, category: str, api_key: str) -> dict:
    prompt = f"""Write a helpful, honest, magazine-quality evergreen buying guide on: "{topic}" (Category: {category}).

Safety & Quality Rules:
- 100% original, practical, and easy to scan.
- No medical, legal, or financial advice. No fake prices or fake user reviews.
- Include exactly 3 distinct product-type recommendations (index 0, 1, 2) with clear pros, cons, and clean Amazon.in search keywords.
- Include a 2-question interactive "Quick Picker" quiz that maps each option to recommendation index 0, 1, or 2.

Return ONLY valid JSON with this exact schema:
{{
  "title": "Engaging, clear article title",
  "meta_description": "140-155 character SEO summary",
  "reading_time": "5 min read",
  "quick_verdict": "1-2 sentence bottom-line takeaway for busy readers",
  "intro": "2-3 sentence relatable introduction",
  "sections": [
    {{
      "heading": "Clear section heading",
      "body": "2-3 practical paragraphs (use \\n\\n between paragraphs)",
      "bullets": ["Actionable tip 1", "Actionable tip 2", "Actionable tip 3"]
    }}
  ],
  "recommendations": [
    {{
      "name": "Product Type Name",
      "best_for": "Short badge (e.g. Best Budget, Best Daily Driver, Best Premium)",
      "why_it_works": "1-2 sentences on what makes this type stand out",
      "key_strength": "Short phrase (3-5 words)",
      "watch_out": "Short honest caveat (3-6 words)",
      "pros": ["Pro 1", "Pro 2"],
      "cons": ["Con 1"],
      "search_keyword": "clean amazon search keyword"
    }}
  ],
  "quick_picker": [
    {{
      "question": "Short buyer question (e.g. What matters most to you?)",
      "options": [
        {{"label": "Option A", "pick_index": 0}},
        {{"label": "Option B", "pick_index": 1}},
        {{"label": "Option C", "pick_index": 2}}
      ]
    }}
  ],
  "faqs": [
    {{
      "question": "Common buyer question",
      "answer": "Clear, honest answer"
    }}
  ]
}}"""
    return call_ai(prompt, api_key)


def build_amazon_link(keyword: str, domain: str, tag: str) -> str:
    q = urllib.parse.quote_plus(keyword.strip())
    if tag:
        return f"https://www.{domain}/s?k={q}&tag={urllib.parse.quote_plus(tag)}"
    return f"https://www.{domain}/s?k={q}"


def adsense_snippet(client_id: str) -> str:
    if not client_id:
        return ""
    safe_id = html.escape(client_id)
    return f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={safe_id}" crossorigin="anonymous"></script>'


def hero_svg(title: str, category: str) -> str:
    c1, c2 = CATEGORY_THEMES.get(category, ("#0ea5e9", "#14b8a6"))
    seed = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:6], 16)
    cx1 = 120 + (seed % 180)
    cx2 = 520 + (seed % 220)
    return f"""<svg viewBox="0 0 800 220" class="hero-svg" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(category)} visual">
  <defs>
    <linearGradient id="g{seed}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="{c2}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="220" rx="18" fill="url(#g{seed})"/>
  <circle cx="{cx1}" cy="35" r="120" fill="#ffffff" fill-opacity="0.12"/>
  <circle cx="{cx2}" cy="200" r="150" fill="#000000" fill-opacity="0.14"/>
  <rect x="36" y="30" width="142" height="28" rx="14" fill="#ffffff" fill-opacity="0.22"/>
  <text x="107" y="49" fill="#ffffff" font-family="system-ui,sans-serif" font-size="12" font-weight="800" text-anchor="middle">{html.escape(category.upper()[:18])}</text>
  <text x="36" y="118" fill="#ffffff" font-family="system-ui,sans-serif" font-size="24" font-weight="800">{html.escape(title[:46])}{'...' if len(title) > 46 else ''}</text>
  <text x="36" y="154" fill="#ffffff" fill-opacity="0.9" font-family="system-ui,sans-serif" font-size="14">SmartPick Studio &bull; Interactive Match Finder &bull; Honest Trade-Offs</text>
</svg>"""


STUDIO_CSS = """
:root {
  --bg: #070b14;
  --surface: rgba(17, 24, 39, 0.78);
  --surface-solid: #111827;
  --surface-2: rgba(30, 41, 59, 0.75);
  --text: #f8fafc;
  --muted: #94a3b8;
  --accent: #14b8a6;
  --accent-2: #38bdf8;
  --accent-3: #a855f7;
  --accent-soft: rgba(20, 184, 166, 0.16);
  --border: rgba(148, 163, 184, 0.18);
  --glow: 0 0 36px rgba(20, 184, 166, 0.22);
}
[data-theme="light"] {
  --bg: #f1f5f9;
  --surface: rgba(255, 255, 255, 0.88);
  --surface-solid: #ffffff;
  --surface-2: #f8fafc;
  --text: #0f172a;
  --muted: #475569;
  --accent: #0f766e;
  --accent-2: #0284c7;
  --accent-3: #7c3aed;
  --accent-soft: rgba(15, 118, 110, 0.12);
  --border: rgba(15, 23, 42, 0.12);
  --glow: 0 12px 30px rgba(15, 23, 42, 0.08);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.65;
  overflow-x: hidden;
  padding-bottom: 76px;
}
#bg-canvas {
  position: fixed; inset: 0; width: 100vw; height: 100vh;
  z-index: -1; pointer-events: none; opacity: 0.75;
}
[data-theme="light"] #bg-canvas { opacity: 0.25; }
#progress-bar {
  position: fixed; top: 0; left: 0; height: 3px; width: 0%;
  background: linear-gradient(90deg, var(--accent), var(--accent-2), var(--accent-3));
  z-index: 999;
}
header {
  position: sticky; top: 0; z-index: 60;
  background: color-mix(in srgb, var(--surface-solid) 82%, transparent);
  backdrop-filter: blur(16px);
  border-bottom: 1px solid var(--border);
  padding: 0.85rem 1.2rem;
}
.nav-inner {
  max-width: 1080px; margin: 0 auto;
  display: flex; justify-content: space-between; align-items: center; gap: 1rem;
}
.brand {
  font-size: 1.2rem; font-weight: 900; color: var(--text); text-decoration: none;
  display: flex; align-items: center; gap: 0.5rem; letter-spacing: -0.02em;
}
.pulse-dot {
  width: 10px; height: 10px; border-radius: 50%; background: var(--accent);
  box-shadow: 0 0 12px var(--accent); animation: pulse 2s infinite;
}
@keyframes pulse {
  0%, 100% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.35); opacity: 0.65; }
}
.nav-links { display: flex; align-items: center; gap: 0.65rem; }
.chip-btn {
  background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
  padding: 0.42rem 0.8rem; border-radius: 999px; cursor: pointer; font-size: 0.82rem; font-weight: 700;
  text-decoration: none; transition: transform 0.15s, border-color 0.15s;
}
.chip-btn:hover { transform: translateY(-1px); border-color: var(--accent); }
.container { max-width: 1080px; margin: 1.5rem auto; padding: 0 1.1rem; }
.article-wrap { max-width: 840px; margin: 1.5rem auto; padding: 0 1.1rem; }

/* Hero Studio */
.studio-hero {
  position: relative; overflow: hidden;
  background: linear-gradient(135deg, rgba(15, 23, 42, 0.92), rgba(15, 118, 110, 0.45) 55%, rgba(88, 28, 135, 0.42));
  border: 1px solid var(--border); border-radius: 24px;
  padding: 2rem 1.5rem; margin-bottom: 1.75rem; box-shadow: var(--glow);
}
[data-theme="light"] .studio-hero {
  background: linear-gradient(135deg, #0f172a 0%, #0f766e 60%, #4338ca 100%);
  color: #ffffff;
}
.studio-hero h1 {
  margin: 0.5rem 0 0.6rem; font-size: clamp(1.8rem, 4.5vw, 2.8rem);
  line-height: 1.1; letter-spacing: -0.03em; color: #ffffff;
}
.studio-hero p { margin: 0 0 1.25rem; color: rgba(255,255,255,0.86); max-width: 640px; font-size: 1rem; }
.live-pill {
  display: inline-flex; align-items: center; gap: 0.45rem;
  background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.22);
  color: #ffffff; padding: 0.28rem 0.75rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700;
}
.hero-cta-row { display: flex; flex-wrap: wrap; gap: 0.65rem; }
.primary-btn {
  background: linear-gradient(135deg, #14b8a6, #38bdf8); color: #04131a !important;
  border: none; padding: 0.7rem 1.25rem; border-radius: 12px; font-weight: 800;
  font-size: 0.92rem; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 0.4rem;
  box-shadow: 0 10px 24px rgba(20, 184, 166, 0.32); transition: transform 0.16s;
}
.primary-btn:hover { transform: translateY(-2px); }
.ghost-btn {
  background: rgba(255,255,255,0.12); color: #ffffff !important; border: 1px solid rgba(255,255,255,0.28);
  padding: 0.7rem 1.15rem; border-radius: 12px; font-weight: 700; font-size: 0.92rem;
  cursor: pointer; text-decoration: none;
}

/* Studio Sections & Glass Panels */
.studio-section { margin-bottom: 2.25rem; scroll-margin-top: 80px; }
.section-head {
  display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap;
  gap: 0.75rem; margin-bottom: 1rem;
}
.section-head h2 { margin: 0; font-size: 1.45rem; letter-spacing: -0.02em; }
.section-sub { color: var(--muted); font-size: 0.9rem; margin: 0.15rem 0 0; }
.glass-panel {
  background: var(--surface); backdrop-filter: blur(14px);
  border: 1px solid var(--border); border-radius: 20px; padding: 1.35rem;
  box-shadow: var(--glow);
}

/* Interactive Setup Builder */
.mode-tabs { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 1.1rem; }
.mode-tab {
  background: var(--surface-2); border: 1px solid var(--border); color: var(--muted);
  padding: 0.5rem 0.95rem; border-radius: 12px; cursor: pointer; font-weight: 700; font-size: 0.86rem;
  transition: all 0.15s;
}
.mode-tab.active {
  background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #04131a; border-color: transparent;
}
.slider-row {
  display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap;
  margin-bottom: 0.65rem;
}
.budget-val {
  font-size: 1.6rem; font-weight: 900;
  background: linear-gradient(90deg, var(--accent), var(--accent-2));
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
input[type="range"] {
  width: 100%; accent-color: var(--accent); height: 8px; cursor: pointer; margin-bottom: 1.1rem;
}
.meter-track {
  height: 10px; background: var(--surface-2); border-radius: 999px; overflow: hidden; margin-bottom: 1.1rem;
  border: 1px solid var(--border);
}
.meter-fill {
  height: 100%; width: 50%; background: linear-gradient(90deg, var(--accent), var(--accent-2), var(--accent-3));
  transition: width 0.25s ease;
}
.gear-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 0.85rem; }
.gear-item {
  background: var(--surface-2); border: 1px solid var(--border); border-radius: 14px;
  padding: 1rem; display: flex; flex-direction: column; justify-content: space-between;
  transition: transform 0.18s, border-color 0.18s;
}
.gear-item:hover { transform: translateY(-3px); border-color: var(--accent); }
.gear-price { font-size: 0.82rem; font-weight: 800; color: var(--accent-2); }

/* Gear Battle Arena */
.battle-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1rem; margin-top: 1rem; }
.battle-card {
  position: relative; background: var(--surface-2); border: 2px solid var(--border);
  border-radius: 18px; padding: 1.35rem; cursor: pointer; text-align: left; color: var(--text);
  transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.battle-card:hover { transform: translateY(-4px) scale(1.01); border-color: var(--accent-2); box-shadow: var(--glow); }
.battle-tag { font-size: 0.75rem; font-weight: 800; color: var(--accent); text-transform: uppercase; letter-spacing: 0.05em; }
.dna-result {
  margin-top: 1rem; padding: 1.1rem; border-radius: 14px;
  background: var(--accent-soft); border: 1px solid var(--accent); display: none;
}

/* Guides Grid + 3D Tilt */
.search-input {
  width: 100%; max-width: 420px; background: var(--surface-2); border: 1px solid var(--border);
  color: var(--text); padding: 0.65rem 1rem; border-radius: 12px; font-size: 0.92rem; outline: none;
}
.search-input:focus { border-color: var(--accent); }
.pills { display: flex; flex-wrap: wrap; gap: 0.45rem; margin: 0.85rem 0 1.2rem; }
.pill {
  background: var(--surface-2); border: 1px solid var(--border); color: var(--muted);
  padding: 0.38rem 0.85rem; border-radius: 999px; cursor: pointer; font-size: 0.82rem; font-weight: 700;
}
.pill.active, .pill:hover { background: var(--accent); color: #04131a; border-color: var(--accent); }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1.15rem; }
.card {
  background: var(--surface); backdrop-filter: blur(12px);
  border: 1px solid var(--border); border-radius: 18px; padding: 1.3rem;
  display: flex; flex-direction: column; justify-content: space-between;
  transition: transform 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
  transform-style: preserve-3d;
}
.post-card:hover { border-color: var(--accent); box-shadow: var(--glow); }
.badge {
  display: inline-block; font-size: 0.72rem; font-weight: 800; color: var(--accent);
  background: var(--accent-soft); padding: 0.2rem 0.6rem; border-radius: 999px;
  text-transform: uppercase; letter-spacing: 0.04em; width: fit-content;
}
.meta { color: var(--muted); font-size: 0.83rem; margin: 0.4rem 0 0.75rem; }
.btn {
  display: inline-block; margin-top: 0.75rem; background: linear-gradient(135deg, var(--accent), var(--accent-2));
  color: #04131a !important; text-decoration: none; padding: 0.58rem 0.95rem; border-radius: 10px;
  font-weight: 800; font-size: 0.88rem; text-align: center;
}
.btn:hover { opacity: 0.92; }

/* Article Specific */
.hero-svg { width: 100%; height: auto; border-radius: 16px; margin: 0.75rem 0 1.2rem; display: block; }
.verdict-box { background: var(--accent-soft); border-left: 4px solid var(--accent); padding: 1rem 1.2rem; border-radius: 12px; margin: 1.1rem 0; }
.disclosure { background: rgba(245, 158, 11, 0.14); border: 1px solid rgba(245, 158, 11, 0.35); padding: 0.75rem 1rem; border-radius: 12px; font-size: 0.84rem; margin: 1rem 0; }
.toc { background: var(--surface-2); border: 1px solid var(--border); border-radius: 14px; padding: 1rem 1.2rem; margin: 1.1rem 0; }
.toc a { color: var(--accent-2); text-decoration: none; font-size: 0.92rem; }
.quiz-box { background: var(--surface-2); border: 1px solid var(--border); border-radius: 16px; padding: 1.2rem; margin: 1.4rem 0; }
.quiz-opts { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.6rem; }
.quiz-btn { background: var(--surface-solid); border: 1px solid var(--border); color: var(--text); padding: 0.5rem 0.9rem; border-radius: 10px; cursor: pointer; font-weight: 700; font-size: 0.86rem; }
.quiz-btn.selected { background: var(--accent); color: #04131a; border-color: var(--accent); }
.rec-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 1rem; margin: 1.2rem 0; }
.rec-card { border: 2px solid var(--border); border-radius: 16px; padding: 1.15rem; background: var(--surface-2); display: flex; flex-direction: column; justify-content: space-between; }
.rec-card.matched { border-color: var(--accent); box-shadow: 0 0 0 4px var(--accent-soft); }
.match-tag { display: none; background: var(--accent); color: #04131a; font-size: 0.72rem; font-weight: 800; padding: 0.2rem 0.55rem; border-radius: 6px; margin-bottom: 0.45rem; width: fit-content; }
.rec-card.matched .match-tag { display: inline-block; }
.table-wrap { overflow-x: auto; margin: 1.2rem 0; }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
th, td { text-align: left; padding: 0.7rem; border-bottom: 1px solid var(--border); }
th { background: var(--surface-2); font-weight: 800; }
.share-row { display: flex; flex-wrap: wrap; gap: 0.6rem; margin-top: 1.4rem; }
.share-btn { background: var(--surface-2); border: 1px solid var(--border); color: var(--text); padding: 0.5rem 0.9rem; border-radius: 10px; text-decoration: none; font-size: 0.85rem; font-weight: 700; cursor: pointer; }

/* AI Buddy Chat Drawer */
.assistant-drawer {
  position: fixed; bottom: 82px; right: 16px; width: min(390px, calc(100vw - 32px));
  background: var(--surface-solid); border: 1px solid var(--border); border-radius: 20px;
  box-shadow: 0 24px 55px rgba(0,0,0,0.45); z-index: 95; display: none; overflow: hidden;
}
.assistant-drawer.open { display: flex; flex-direction: column; }
.drawer-head {
  background: linear-gradient(135deg, #0f766e, #0284c7); color: #ffffff;
  padding: 0.9rem 1rem; display: flex; justify-content: space-between; align-items: center; font-weight: 800;
}
.drawer-body { padding: 0.95rem; max-height: 320px; overflow-y: auto; font-size: 0.89rem; display: flex; flex-direction: column; gap: 0.65rem; }
.msg-ai { background: var(--surface-2); border: 1px solid var(--border); padding: 0.7rem 0.85rem; border-radius: 14px 14px 14px 4px; }
.msg-user { background: var(--accent-soft); border: 1px solid var(--accent); padding: 0.6rem 0.85rem; border-radius: 14px 14px 4px 14px; align-self: flex-end; }
.quick-chips { display: flex; flex-wrap: wrap; gap: 0.4rem; padding: 0.5rem 0.9rem; border-top: 1px solid var(--border); }
.quick-chip { background: var(--surface-2); border: 1px solid var(--border); color: var(--text); font-size: 0.75rem; padding: 0.3rem 0.6rem; border-radius: 999px; cursor: pointer; }
.drawer-input { display: flex; border-top: 1px solid var(--border); }
.drawer-input input { flex: 1; border: none; padding: 0.8rem; background: var(--surface-solid); color: var(--text); outline: none; font-size: 0.9rem; }
.drawer-input button { border: none; background: var(--accent); color: #04131a; padding: 0 1.1rem; font-weight: 800; cursor: pointer; }

/* Mobile App Bottom Bar */
.bottom-nav {
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 80;
  background: color-mix(in srgb, var(--surface-solid) 90%, transparent);
  backdrop-filter: blur(16px); border-top: 1px solid var(--border);
  display: flex; justify-content: space-around; padding: 0.55rem 0.4rem;
}
.bnav-item {
  background: none; border: none; color: var(--muted); text-decoration: none;
  font-size: 0.74rem; font-weight: 700; display: flex; flex-direction: column; align-items: center; gap: 0.15rem; cursor: pointer;
}
.bnav-item:hover, .bnav-item.active { color: var(--accent-2); }
footer { text-align: center; color: var(--muted); font-size: 0.84rem; padding: 2rem 1rem; border-top: 1px solid var(--border); margin-top: 2.5rem; }
a { color: var(--accent-2); }
"""

SHARED_JS = """
const savedTheme = localStorage.getItem('sp_theme') || 'dark';
document.documentElement.setAttribute('data-theme', savedTheme);
function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', cur);
  localStorage.setItem('sp_theme', cur);
}
window.addEventListener('scroll', () => {
  const bar = document.getElementById('progress-bar');
  if (!bar) return;
  const h = document.documentElement;
  const pct = (h.scrollTop / (h.scrollHeight - h.clientHeight || 1)) * 100;
  bar.style.width = Math.min(100, Math.max(0, pct)) + '%';
});
// Animated particle mesh background
(function initParticles() {
  const canvas = document.getElementById('bg-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let w, h, pts;
  function resize() {
    w = canvas.width = window.innerWidth;
    h = canvas.height = window.innerHeight;
    pts = Array.from({length: 28}, () => ({
      x: Math.random() * w, y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.45, vy: (Math.random() - 0.5) * 0.45,
      r: 1.5 + Math.random() * 2.2
    }));
  }
  resize();
  window.addEventListener('resize', resize);
  function loop() {
    ctx.clearRect(0, 0, w, h);
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i];
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0 || p.x > w) p.vx *= -1;
      if (p.y < 0 || p.y > h) p.vy *= -1;
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(56, 189, 248, 0.45)';
      ctx.fill();
      for (let j = i + 1; j < pts.length; j++) {
        const q = pts[j];
        const d = Math.hypot(p.x - q.x, p.y - q.y);
        if (d < 130) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(q.x, q.y);
          ctx.strokeStyle = 'rgba(20, 184, 166, ' + (0.14 * (1 - d / 130)) + ')';
          ctx.stroke();
        }
      }
    }
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
})();
"""


def render_post_html(article: dict, category: str, date_str: str, cfg: dict, tag: str, related: list) -> str:
    title = html.escape(article["title"])
    desc = html.escape(article.get("meta_description", ""))
    read_time = html.escape(article.get("reading_time", "5 min read"))
    verdict = html.escape(article.get("quick_verdict", ""))
    intro = html.escape(article.get("intro", ""))
    site_title = html.escape(cfg["site_title"])
    site_url = cfg["site_url"].rstrip("/")

    toc_items = []
    sections_html = []
    for idx, sec in enumerate(article.get("sections", [])):
        sec_id = f"sec-{idx}"
        h = html.escape(sec.get("heading", ""))
        toc_items.append(f'<li><a href="#{sec_id}">{h}</a></li>')
        paras = "".join(f"<p>{html.escape(p.strip())}</p>" for p in sec.get("body", "").split("\n\n") if p.strip())
        bullets = sec.get("bullets", [])
        bullets_html = f"<ul>{''.join(f'<li>{html.escape(b)}</li>' for b in bullets)}</ul>" if bullets else ""
        sections_html.append(f'<section id="{sec_id}"><h2>{h}</h2>{paras}{bullets_html}</section>')

    recs = article.get("recommendations", [])
    recs_html = []
    table_rows = []
    for i, rec in enumerate(recs):
        r_name = html.escape(rec.get("name", ""))
        r_best = html.escape(rec.get("best_for", "Top Pick"))
        r_why = html.escape(rec.get("why_it_works", ""))
        r_str = html.escape(rec.get("key_strength", r_best))
        r_caveat = html.escape(rec.get("watch_out", "Check specs"))
        pros = "".join(f"<li>&#10003; {html.escape(p)}</li>" for p in rec.get("pros", [])[:3])
        cons = "".join(f"<li>&#10007; {html.escape(c)}</li>" for c in rec.get("cons", [])[:2])
        link = html.escape(build_amazon_link(rec.get("search_keyword", r_name), cfg["amazon_domain"], tag))
        recs_html.append(f"""
        <div class="rec-card" id="rec-{i}">
          <div>
            <span class="match-tag">&#10024; Best Match For You</span>
            <span class="badge">{r_best}</span>
            <h3 style="margin:0.5rem 0 0.35rem;">{r_name}</h3>
            <p style="font-size:0.9rem; color:var(--muted); margin:0 0 0.55rem;">{r_why}</p>
            {f'<ul style="padding-left:1rem; margin:0.4rem 0; font-size:0.85rem;">{pros}{cons}</ul>' if (pros or cons) else ''}
          </div>
          <a class="btn" href="{link}" target="_blank" rel="nofollow sponsored noopener">Check Options on Amazon &rarr;</a>
        </div>""")
        table_rows.append(f'<tr><td><strong>{r_name}</strong></td><td>{r_best}</td><td>{r_str}</td><td>{r_caveat}</td><td><a href="{link}" target="_blank" rel="nofollow sponsored noopener">View &rarr;</a></td></tr>')

    quiz_html = ""
    picker = article.get("quick_picker", [])
    if picker and recs:
        q_blocks = []
        for qi, q in enumerate(picker[:2]):
            q_text = html.escape(q.get("question", ""))
            opts = []
            for opt in q.get("options", [])[:3]:
                lbl = html.escape(opt.get("label", ""))
                pidx = int(opt.get("pick_index", 0)) % len(recs)
                opts.append(f'<button type="button" class="quiz-btn" onclick="pickMatch(this,{qi},{pidx})">{lbl}</button>')
            q_blocks.append(f'<div style="margin-bottom:0.75rem;"><div style="font-weight:700; font-size:0.95rem;">{q_text}</div><div class="quiz-opts">{"".join(opts)}</div></div>')
        quiz_html = f"""
        <div class="quiz-box">
          <div style="font-size:0.76rem; font-weight:800; color:var(--accent); text-transform:uppercase; letter-spacing:0.05em;">Interactive 10-Second Finder</div>
          <h3 style="margin:0.2rem 0 0.8rem;">Tap your priority to highlight your exact match:</h3>
          {''.join(q_blocks)}
          <div id="quiz-result" style="margin-top:0.65rem; font-weight:800; color:var(--accent-2);"></div>
        </div>"""

    faqs = article.get("faqs", [])
    faqs_html = [f"<div style='margin-bottom:1rem; padding-bottom:0.75rem; border-bottom:1px solid var(--border);'><strong>{html.escape(f.get('question',''))}</strong><p style='margin:0.25rem 0 0; color:var(--muted);'>{html.escape(f.get('answer',''))}</p></div>" for f in faqs]

    related_html = ""
    if related:
        rel_cards = "".join(
            f'<a href="{html.escape(r["slug"])}.html" class="card post-card" style="text-decoration:none; color:var(--text); padding:1rem;">'
            f'<span class="badge">{html.escape(r["category"])}</span>'
            f'<div style="font-weight:800; margin-top:0.45rem;">{html.escape(r["title"])}</div></a>'
            for r in related[:3]
        )
        related_html = f'<section style="margin-top:2rem;"><h2>More From SmartPick Studio</h2><div class="grid">{rel_cards}</div></section>'

    schema_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f.get("question", ""), "acceptedAnswer": {"@type": "Answer", "text": f.get("answer", "")}}
            for f in faqs
        ]
    })

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | {site_title}</title><meta name="description" content="{desc}">
  <script type="application/ld+json">{schema_json}</script>
  {adsense_snippet(cfg.get("adsense_client_id", ""))}<style>{STUDIO_CSS}</style>
</head>
<body>
  <canvas id="bg-canvas"></canvas>
  <div id="progress-bar"></div>
  <header>
    <div class="nav-inner">
      <a class="brand" href="../index.html"><span class="pulse-dot"></span>{site_title}</a>
      <div class="nav-links">
        <a class="chip-btn" href="../index.html#builder">Setup Builder</a>
        <button class="chip-btn" onclick="toggleTheme()">&#9788; Theme</button>
      </div>
    </div>
  </header>
  <main class="article-wrap">
    <article class="glass-panel">
      <span class="badge">{html.escape(category)}</span>
      <h1 style="margin:0.5rem 0 0.25rem; font-size:clamp(1.6rem,3.5vw,2.2rem); line-height:1.18;">{title}</h1>
      <div class="meta">Updated {html.escape(date_str)} &bull; {read_time}</div>
      {hero_svg(article["title"], category)}
      <div class="disclosure"><strong>Transparency Note:</strong> As an Amazon Associate, we earn from qualifying purchases at no extra cost to you.</div>
      {f'<div class="verdict-box"><strong>Quick Verdict:</strong> {verdict}</div>' if verdict else ''}
      <p style="font-size:1.05rem;">{intro}</p>
      {f'<nav class="toc"><strong>Quick Jump</strong><ul>{"".join(toc_items)}<li><a href="#top-picks">Comparison Table</a></li><li><a href="#faqs">FAQs</a></li></ul></nav>' if toc_items else ''}
      {quiz_html}
      {''.join(sections_html)}
      <h2 id="top-picks">Quick Comparison Table</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Option</th><th>Best For</th><th>Key Strength</th><th>Watch Out</th><th>Link</th></tr></thead>
          <tbody>{''.join(table_rows)}</tbody>
        </table>
      </div>
      <h2>Top Practical Picks</h2>
      <div class="rec-grid">{''.join(recs_html)}</div>
      <h2 id="faqs">Frequently Asked Questions</h2>
      {''.join(faqs_html)}
      <div class="share-row">
        <a class="share-btn" target="_blank" rel="noopener" href="https://wa.me/?text={urllib.parse.quote_plus(article['title'] + ' - ' + site_url + '/posts/' + slugify(article['title']) + '.html')}">Share on WhatsApp</a>
        <button class="share-btn" onclick="navigator.clipboard.writeText(window.location.href); this.textContent='Copied!';">Copy Link</button>
      </div>
    </article>
    {related_html}
  </main>
  <nav class="bottom-nav">
    <a class="bnav-item" href="../index.html">&#9889;<span>Studio</span></a>
    <a class="bnav-item" href="../index.html#builder">&#128295;<span>Builder</span></a>
    <a class="bnav-item" href="../index.html#battle">&#9876;&#65039;<span>Battle</span></a>
    <a class="bnav-item active" href="../index.html#guides">&#128218;<span>Guides</span></a>
  </nav>
  <footer>&copy; {datetime.datetime.utcnow().year} {site_title} Studio.</footer>
  <script>{SHARED_JS}
  function pickMatch(btn, qi, idx) {{
    btn.parentElement.querySelectorAll('.quiz-btn').forEach(b => b.classList.remove('selected'));
    btn.classList.add('selected');
    document.querySelectorAll('.rec-card').forEach(c => c.classList.remove('matched'));
    const target = document.getElementById('rec-' + idx);
    if (target) {{
      target.classList.add('matched');
      const name = target.querySelector('h3')?.textContent || 'Top Pick';
      document.getElementById('quiz-result').innerHTML = 'Best Match: <u>' + name + '</u> &mdash; <a href="#rec-' + idx + '">Jump to pick &darr;</a>';
    }}
  }}
  </script>
</body>
</html>"""


def rebuild_index_and_feeds(published: list, cfg: dict):
    site_title = html.escape(cfg["site_title"])
    tagline = html.escape(cfg["site_tagline"])
    site_url = cfg["site_url"].rstrip("/")
    domain = cfg.get("amazon_domain", "amazon.in")
    tag = cfg.get("default_amazon_tag", "Adesh00308-21")
    worker_url = cfg.get("ai_worker_url", "").strip()
    categories = sorted({item["category"] for item in published})

    search_data = [
        {
            "title": item["title"],
            "desc": item.get("meta_description", ""),
            "cat": item["category"],
            "date": item["date"],
            "url": f"posts/{item['slug']}.html",
        }
        for item in reversed(published)
    ]
    save_json(DOCS_DIR / "search_index.json", search_data)

    pills_html = ['<button class="pill active" onclick="filterCat(\'ALL\', this)">All Guides</button>']
    for cat in categories:
        pills_html.append(f'<button class="pill" onclick="filterCat({json.dumps(cat)}, this)">{html.escape(cat)}</button>')

    cards_html = []
    for item in reversed(published):
        t = html.escape(item["title"])
        d = html.escape(item.get("meta_description", ""))
        c = html.escape(item["category"])
        dt = html.escape(item["date"])
        slug = html.escape(item["slug"])
        cards_html.append(f"""
        <article class="card post-card tilt-card" data-cat="{c}" data-search="{html.escape((item['title'] + ' ' + item['category'] + ' ' + item.get('meta_description','')).lower())}">
          <div>
            <span class="badge">{c}</span>
            <h3 style="margin:0.55rem 0 0.25rem; font-size:1.12rem; line-height:1.3;"><a href="posts/{slug}.html" style="text-decoration:none; color:var(--text);">{t}</a></h3>
            <div class="meta">{dt}</div>
            <p style="margin:0 0 0.85rem; color:var(--muted); font-size:0.9rem;">{d}</p>
          </div>
          <a href="posts/{slug}.html" class="btn">Open Interactive Guide &rarr;</a>
        </article>""")

    if not cards_html:
        cards_html.append('<div class="card"><p>First evergreen guide publishing shortly...</p></div>')

    builder_catalog = {
        "coding": {
            "label": "Coding & Work Desk",
            "items": [
                {"name": "Aluminum Laptop Stand", "est": 800, "why": "Fixes neck posture & improves laptop cooling", "kw": "foldable aluminum laptop stand"},
                {"name": "Ergonomic Wireless Mouse", "est": 900, "why": "Smooth scrolling & zero wrist fatigue", "kw": "ergonomic wireless mouse under 1000"},
                {"name": "Desk Cable Management Tray", "est": 700, "why": "Hides messy charger bricks cleanly", "kw": "under desk cable organizer tray"},
                {"name": "Eye-Care LED Desk Lamp", "est": 1200, "why": "Adjustable warm light for late-night focus", "kw": "led desk lamp eye care study"},
                {"name": "Compact Mechanical Keyboard", "est": 2400, "why": "Crisp tactile typing for long coding hours", "kw": "budget mechanical keyboard india"},
                {"name": "USB-C Multiport Hub", "est": 1800, "why": "Connects monitor, drives & power in 1 cable", "kw": "usb c hub hdmi adapter"},
                {"name": "Lumbar Support Cushion", "est": 1400, "why": "Upgrades any normal chair into ergonomic seating", "kw": "memory foam lumbar support cushion"}
            ]
        },
        "commute": {
            "label": "Bike & Daily Commute",
            "items": [
                {"name": "Waterproof Phone Mount", "est": 650, "why": "Safe maps navigation in sun or rain", "kw": "waterproof bike mobile holder"},
                {"name": "Microfiber Helmet Care Kit", "est": 550, "why": "Keeps visor scratch-free & fresh daily", "kw": "helmet visor cleaner microfiber kit"},
                {"name": "Anti-Theft Laptop Backpack", "est": 1600, "why": "Rain cover + padded laptop protection", "kw": "waterproof anti theft laptop backpack"},
                {"name": "Breathable Riding Gloves", "est": 950, "why": "Better grip & knuckle safety in city traffic", "kw": "motorcycle riding gloves india"},
                {"name": "Portable Tire Inflator", "est": 2200, "why": "Never get stranded with a low tire", "kw": "portable digital tire inflator bike car"},
                {"name": "Insulated Steel Flask", "est": 850, "why": "Keeps water cold for 12+ hours on the road", "kw": "insulated stainless steel water bottle 1 litre"}
            ]
        },
        "student": {
            "label": "Study & Focus Corner",
            "items": [
                {"name": "Extended Desk Mat", "est": 500, "why": "Clean writing + mouse surface in one", "kw": "large desk mat waterproof"},
                {"name": "Clip-On Study Lamp", "est": 750, "why": "Zero desk clutter with bright focused beam", "kw": "rechargeable clip on study lamp"},
                {"name": "Noise-Isolating Earphones", "est": 1100, "why": "Blocks background noise in hostels or cafes", "kw": "wired noise isolating earphones"},
                {"name": "Compact Phone Tripod", "est": 600, "why": "Hands-free online classes & video calls", "kw": "compact desk phone tripod stand"},
                {"name": "20,000mAh Fast Power Bank", "est": 1700, "why": "All-day backup during power cuts or travel", "kw": "20000mah fast charging power bank india"},
                {"name": "Portable SSD Backup Drive", "est": 4500, "why": "Fast, shockproof backup for projects & notes", "kw": "portable ssd 500gb"}
            ]
        }
    }

    battle_rounds = [
        {
            "title": "Round 1: Desk Setup Style",
            "a": {"name": "Portable Minimalist", "desc": "Foldable laptop stand + slim wireless gear you can carry anywhere", "kw": "foldable aluminum laptop stand", "trait": "Nomad"},
            "b": {"name": "Rock-Solid Battlestation", "desc": "Fixed riser + mechanical keyboard + full desk mat for max comfort", "kw": "mechanical keyboard desk setup", "trait": "Power User"}
        },
        {
            "title": "Round 2: Power & Backup",
            "a": {"name": "Pocket-Sized Speed", "desc": "Slim 10,000mAh fast charger that disappears in your pocket", "kw": "10000mah slim fast power bank", "trait": "Light Packer"},
            "b": {"name": "Heavy-Duty Endurance", "desc": "20,000mAh multi-port beast for multi-day trips & emergencies", "kw": "20000mah fast power bank", "trait": "Prepared Pro"}
        },
        {
            "title": "Round 3: Audio & Focus",
            "a": {"name": "Zero-Lag Wired Focus", "desc": "Never charge, zero latency, crisp mic for calls & study", "kw": "noise isolating wired earphones with mic", "trait": "Practical"},
            "b": {"name": "True Wireless Freedom", "desc": "Move freely around your room or commute with zero cables", "kw": "anc wireless earbuds budget india", "trait": "Wireless First"}
        }
    ]

    index_html = f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{site_title} — Interactive AI Gear Studio</title>
  <meta name="description" content="{tagline}">
  {adsense_snippet(cfg.get("adsense_client_id", ""))}<style>{STUDIO_CSS}</style>
</head>
<body>
  <canvas id="bg-canvas"></canvas>
  <div id="progress-bar"></div>
  <header>
    <div class="nav-inner">
      <a class="brand" href="index.html"><span class="pulse-dot"></span>{site_title}</a>
      <div class="nav-links">
        <button class="chip-btn" onclick="openBuddy()">&#10024; AI Buddy</button>
        <button class="chip-btn" onclick="toggleTheme()">&#9788; Theme</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="studio-hero" id="top">
      <span class="live-pill"><span class="pulse-dot"></span> Live AI Gear Studio &bull; {len(published)} Evergreen Guides</span>
      <h1>Don't Just Read Reviews.<br>Build Your Exact Setup Live.</h1>
      <p>Slide your budget, battle gear head-to-head, or ask SmartPick Buddy for instant, honest Amazon.in recommendations.</p>
      <div class="hero-cta-row">
        <a href="#builder" class="primary-btn">&#128295; Launch Setup Builder</a>
        <a href="#battle" class="ghost-btn">&#9876;&#65039; Play Gear Battle</a>
        <button class="ghost-btn" onclick="openBuddy()">&#129302; Ask AI Buddy</button>
      </div>
    </section>

    <section class="studio-section" id="builder">
      <div class="section-head">
        <div>
          <h2>&#128295; Live Budget Setup Builder</h2>
          <p class="section-sub">Pick your lifestyle and slide your budget — watch your ideal gear kit assemble in real time.</p>
        </div>
      </div>
      <div class="glass-panel">
        <div class="mode-tabs" id="mode-tabs"></div>
        <div class="slider-row">
          <div><strong>Your Target Budget</strong><div style="font-size:0.8rem; color:var(--muted);">Drag to unlock higher-tier essentials</div></div>
          <div class="budget-val" id="budget-display">&#8377;3,500</div>
        </div>
        <input type="range" id="budget-slider" min="1000" max="10000" step="500" value="3500" oninput="renderBuilder()">
        <div class="meter-track"><div class="meter-fill" id="budget-meter"></div></div>
        <div style="display:flex; justify-content:space-between; font-size:0.84rem; color:var(--muted); margin-bottom:1rem;">
          <span id="builder-summary"></span>
          <span id="builder-total" style="font-weight:800; color:var(--accent-2);"></span>
        </div>
        <div class="gear-grid" id="builder-grid"></div>
      </div>
    </section>

    <section class="studio-section" id="battle">
      <div class="section-head">
        <div>
          <h2>&#9876;&#65039; 3-Round Gear Battle Arena</h2>
          <p class="section-sub">Tap your pick in 3 quick face-offs to unlock your personalized Gear DNA &amp; top picks.</p>
        </div>
        <button class="chip-btn" onclick="resetBattle()">Reset Arena</button>
      </div>
      <div class="glass-panel">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <strong id="battle-round-title"></strong>
          <span class="badge" id="battle-step">Round 1 / 3</span>
        </div>
        <div class="battle-grid" id="battle-arena"></div>
        <div class="dna-result" id="dna-result"></div>
      </div>
    </section>

    <section class="studio-section" id="guides">
      <div class="section-head">
        <div>
          <h2>&#128218; Auto-Updated Evergreen Guides</h2>
          <p class="section-sub">Fresh, practical buying guides published automatically with interactive match pickers.</p>
        </div>
        <input id="site-search" class="search-input" type="search" placeholder="Search guides (e.g. laptop, bike, desk)..." oninput="applyFilters()">
      </div>
      <div class="pills">{''.join(pills_html)}</div>
      <div class="grid" id="posts-grid">{''.join(cards_html)}</div>
      <p id="empty-msg" style="display:none; text-align:center; color:var(--muted); padding:2rem;">No matching guides yet — ask AI Buddy below!</p>
    </section>
  </main>

  <div class="assistant-drawer" id="assistant-drawer">
    <div class="drawer-head">
      <span>&#10024; SmartPick AI Buddy</span>
      <button onclick="toggleDrawer()" style="background:none; border:none; color:#fff; font-size:1.25rem; cursor:pointer;">&times;</button>
    </div>
    <div class="drawer-body" id="drawer-body">
      <div class="msg-ai"><strong>Hey!</strong> Tell me what you need + your budget (e.g. <em>"best laptop stand under 1500"</em> or <em>"bike rain gear"</em>) and I'll match you with the best guides &amp; Amazon picks.</div>
    </div>
    <div class="quick-chips">
      <button class="quick-chip" onclick="sendQuick('Desk setup under 2000')">Desk under &#8377;2,000</button>
      <button class="quick-chip" onclick="sendQuick('Best bike commute gear')">Bike commute</button>
      <button class="quick-chip" onclick="sendQuick('Budget wireless mouse')">Budget mouse</button>
    </div>
    <form class="drawer-input" onsubmit="askBuddy(event)">
      <input id="finder-q" type="text" placeholder="Ask for gear or budget..." required>
      <button type="submit">Send</button>
    </form>
  </div>

  <nav class="bottom-nav">
    <a class="bnav-item active" href="#top">&#9889;<span>Studio</span></a>
    <a class="bnav-item" href="#builder">&#128295;<span>Builder</span></a>
    <a class="bnav-item" href="#battle">&#9876;&#65039;<span>Battle</span></a>
    <a class="bnav-item" href="#guides">&#128218;<span>Guides</span></a>
    <button class="bnav-item" onclick="toggleDrawer()">&#129302;<span>AI Buddy</span></button>
  </nav>

  <footer>&copy; {datetime.datetime.utcnow().year} {site_title} Studio &bull; <a href="sitemap.xml">Sitemap</a> &bull; <a href="rss.xml">RSS</a> &bull; As an Amazon Associate we earn from qualifying purchases.</footer>

  <script>{SHARED_JS}
  const INDEX_DATA = {json.dumps(search_data)};
  const BUILDER_DATA = {json.dumps(builder_catalog)};
  const BATTLE_ROUNDS = {json.dumps(battle_rounds)};
  const AMZ_DOMAIN = {json.dumps(domain)};
  const AMZ_TAG = {json.dumps(tag)};
  const AI_WORKER_URL = {json.dumps(worker_url)};

  function amzUrl(kw) {{
    return `https://www.${{AMZ_DOMAIN}}/s?k=${{encodeURIComponent(kw)}}&tag=${{encodeURIComponent(AMZ_TAG)}}`;
  }}

  // 1. Live Setup Builder
  let activeMode = 'coding';
  function initBuilderTabs() {{
    const wrap = document.getElementById('mode-tabs');
    wrap.innerHTML = Object.entries(BUILDER_DATA).map(([k, v]) =>
      `<button class="mode-tab ${{k===activeMode?'active':''}}" onclick="setMode('${{k}}')">${{v.label}}</button>`
    ).join('');
  }}
  function setMode(m) {{
    activeMode = m;
    initBuilderTabs();
    renderBuilder();
  }}
  function renderBuilder() {{
    const budget = parseInt(document.getElementById('budget-slider').value, 10);
    document.getElementById('budget-display').textContent = '₹' + budget.toLocaleString('en-IN');
    const items = BUILDER_DATA[activeMode].items;
    let spent = 0;
    const picked = [];
    for (const it of items) {{
      if (spent + it.est <= budget) {{
        picked.push(it);
        spent += it.est;
      }}
    }}
    const pct = Math.min(100, Math.round((spent / budget) * 100));
    document.getElementById('budget-meter').style.width = pct + '%';
    document.getElementById('builder-summary').textContent = `${{picked.length}} of ${{items.length}} gear pieces unlocked`;
    document.getElementById('builder-total').textContent = `Est. Kit Total: ~₹${{spent.toLocaleString('en-IN')}}`;
    document.getElementById('builder-grid').innerHTML = picked.map(it => `
      <div class="gear-item">
        <div>
          <div class="gear-price">Est. ~₹${{it.est.toLocaleString('en-IN')}}</div>
          <div style="font-weight:800; margin:0.25rem 0;">${{it.name}}</div>
          <div style="font-size:0.84rem; color:var(--muted);">${{it.why}}</div>
        </div>
        <a class="btn" href="${{amzUrl(it.kw)}}" target="_blank" rel="nofollow sponsored noopener">Check on Amazon &rarr;</a>
      </div>`).join('');
  }}
  initBuilderTabs();
  renderBuilder();

  // 2. Gear Battle Arena
  let bIdx = 0;
  let bPicks = [];
  function renderBattle() {{
    const res = document.getElementById('dna-result');
    const arena = document.getElementById('battle-arena');
    if (bIdx >= BATTLE_ROUNDS.length) {{
      document.getElementById('battle-round-title').textContent = 'Your Gear DNA Unlocked!';
      document.getElementById('battle-step').textContent = 'Complete';
      arena.innerHTML = '';
      res.style.display = 'block';
      const traits = bPicks.map(p => p.trait).join(' + ');
      res.innerHTML = `<div style="font-weight:900; font-size:1.05rem; margin-bottom:0.4rem;">&#127942; Profile: ${{traits}}</div>
        <div style="font-size:0.88rem; color:var(--muted); margin-bottom:0.8rem;">Your top 3 matched Amazon.in categories based on your picks:</div>
        <div class="gear-grid">${{bPicks.map(p => `<div class="gear-item"><div><strong>${{p.name}}</strong><div style="font-size:0.82rem; color:var(--muted);">${{p.desc}}</div></div><a class="btn" href="${{amzUrl(p.kw)}}" target="_blank" rel="nofollow sponsored noopener">Explore &rarr;</a></div>`).join('')}}</div>`;
      return;
    }}
    res.style.display = 'none';
    const r = BATTLE_ROUNDS[bIdx];
    document.getElementById('battle-round-title').textContent = r.title;
    document.getElementById('battle-step').textContent = `Round ${{bIdx + 1}} / ${{BATTLE_ROUNDS.length}}`;
    arena.innerHTML = ['a', 'b'].map(side => `
      <button type="button" class="battle-card" onclick="voteBattle('${{side}}')">
        <span class="battle-tag">Option ${{side.toUpperCase()}}</span>
        <h3 style="margin:0.35rem 0;">${{r[side].name}}</h3>
        <p style="margin:0; font-size:0.88rem; color:var(--muted);">${{r[side].desc}}</p>
      </button>`).join('');
  }}
  function voteBattle(side) {{
    bPicks.push(BATTLE_ROUNDS[bIdx][side]);
    bIdx++;
    renderBattle();
  }}
  function resetBattle() {{
    bIdx = 0; bPicks = [];
    renderBattle();
  }}
  renderBattle();

  // 3. Guides Filter & 3D Tilt
  let activeCat = 'ALL';
  function filterCat(cat, btn) {{
    activeCat = cat;
    document.querySelectorAll('.pill').forEach(p => p.classList.remove('active'));
    if (btn) btn.classList.add('active');
    applyFilters();
  }}
  function applyFilters() {{
    const q = (document.getElementById('site-search').value || '').toLowerCase().trim();
    let visible = 0;
    document.querySelectorAll('#posts-grid .post-card').forEach(card => {{
      const okCat = activeCat === 'ALL' || card.dataset.cat === activeCat;
      const okQ = !q || card.dataset.search.includes(q);
      const show = okCat && okQ;
      card.style.display = show ? 'flex' : 'none';
      if (show) visible++;
    }});
    document.getElementById('empty-msg').style.display = visible === 0 ? 'block' : 'none';
  }}
  document.querySelectorAll('.tilt-card').forEach(card => {{
    card.addEventListener('mousemove', e => {{
      const r = card.getBoundingClientRect();
      const x = ((e.clientX - r.left) / r.width - 0.5) * 8;
      const y = ((e.clientY - r.top) / r.height - 0.5) * -8;
      card.style.transform = `perspective(700px) rotateX(${{y}}deg) rotateY(${{x}}deg) translateY(-3px)`;
    }});
    card.addEventListener('mouseleave', () => {{ card.style.transform = ''; }});
  }});

  // 4. SmartPick AI Buddy (Instant Local Mode + Optional Live Cloudflare Worker Groq Mode)
  function toggleDrawer() {{ document.getElementById('assistant-drawer').classList.toggle('open'); }}
  function openBuddy() {{ document.getElementById('assistant-drawer').classList.add('open'); }}
  function sendQuick(text) {{
    document.getElementById('finder-q').value = text;
    askBuddy(new Event('submit'));
  }}
  async function askBuddy(e) {{
    e.preventDefault();
    const inp = document.getElementById('finder-q');
    const raw = inp.value.trim();
    if (!raw) return;
    inp.value = '';
    const body = document.getElementById('drawer-body');
    const userDiv = document.createElement('div');
    userDiv.className = 'msg-user';
    userDiv.textContent = raw;
    body.appendChild(userDiv);

    const aiDiv = document.createElement('div');
    aiDiv.className = 'msg-ai';
    aiDiv.textContent = 'Thinking...';
    body.appendChild(aiDiv);
    body.scrollTop = body.scrollHeight;

    if (AI_WORKER_URL) {{
      try {{
        const resp = await fetch(AI_WORKER_URL, {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify({{ query: raw, guides: INDEX_DATA.slice(0, 12) }})
        }});
        if (resp.ok) {{
          const data = await resp.json();
          const kw = data.amazon_keyword || raw;
          aiDiv.innerHTML = `${{data.reply || 'Here are my top picks:'}}<br><a class="btn" style="margin-top:0.5rem; display:inline-block;" href="${{amzUrl(kw)}}" target="_blank" rel="nofollow sponsored noopener">See Top Picks on Amazon &rarr;</a>`;
          body.scrollTop = body.scrollHeight;
          return;
        }}
      }} catch (_) {{}}
    }}

    const q = raw.toLowerCase();
    const words = q.split(/\\s+/).filter(w => w.length > 2);
    const hits = INDEX_DATA.filter(item => {{
      const hay = (item.title + ' ' + item.cat + ' ' + item.desc).toLowerCase();
      return words.some(w => hay.includes(w));
    }}).slice(0, 3);
    const allGear = Object.values(BUILDER_DATA).flatMap(m => m.items);
    const gearHits = allGear.filter(g => words.some(w => (g.name + ' ' + g.why + ' ' + g.kw).toLowerCase().includes(w))).slice(0, 2);

    let out = '';
    if (hits.length) {{
      out += '<strong>Matching SmartPick Guides:</strong><ul style="padding-left:1rem; margin:0.35rem 0;">' +
        hits.map(h => `<li><a href="${{h.url}}">${{h.title}}</a></li>`).join('') + '</ul>';
    }}
    if (gearHits.length) {{
      out += '<strong>Quick Gear Matches:</strong><ul style="padding-left:1rem; margin:0.35rem 0;">' +
        gearHits.map(g => `<li><a href="${{amzUrl(g.kw)}}" target="_blank" rel="nofollow sponsored">${{g.name}} (~₹${{g.est}}) &rarr;</a></li>`).join('') + '</ul>';
    }}
    if (!out) {{
      out = `I searched our studio for <strong>"${{raw.replace(/</g,'&lt;')}}"</strong>. Check live options directly on Amazon.in:`;
    }}
    out += `<br><a class="btn" style="margin-top:0.45rem;" href="${{amzUrl(raw)}}" target="_blank" rel="nofollow sponsored noopener">Shop "${{raw.replace(/</g,'&lt;')}}" on Amazon &rarr;</a>`;
    aiDiv.innerHTML = out;
    body.scrollTop = body.scrollHeight;
  }}
  </script>
</body>
</html>"""
    (DOCS_DIR / "index.html").write_text(index_html, encoding="utf-8")

    urls = [f"  <url><loc>{site_url}/index.html</loc></url>"] + [
        f"  <url><loc>{site_url}/posts/{i['slug']}.html</loc><lastmod>{i['date']}</lastmod></url>" for i in published
    ]
    (DOCS_DIR / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>",
        encoding="utf-8",
    )

    rss_items = [
        f"  <item><title>{html.escape(i['title'])}</title><link>{site_url}/posts/{i['slug']}.html</link><description>{html.escape(i.get('meta_description',''))}</description></item>"
        for i in reversed(published[-20:])
    ]
    (DOCS_DIR / "rss.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{site_title}</title><link>{site_url}</link><description>{tagline}</description>\n' + "\n".join(rss_items) + "\n</channel></rss>",
        encoding="utf-8",
    )


def main():
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    POSTS_DIR.mkdir(parents=True, exist_ok=True)

    cfg = load_or_init_json(CONFIG_FILE, DEFAULT_CONFIG)
    topics = load_or_init_json(TOPICS_FILE, DEFAULT_TOPICS)
    published = load_or_init_json(PUBLISHED_FILE, [])
    tag = os.environ.get("AMAZON_TAG", "").strip() or cfg.get("default_amazon_tag", "")

    if os.environ.get("DRY_RUN") == "1":
        sample = {
            "title": "How to Choose a Durable Laptop Stand for Better Posture at Home",
            "meta_description": "A practical, evergreen guide to picking an ergonomic laptop stand for comfort and cooling.",
            "reading_time": "4 min read",
            "quick_verdict": "Pick a solid aluminum foldable stand if you travel, or a fixed riser if you type on an external keyboard all day.",
            "intro": "Working on a low laptop screen strains your neck and shoulders. A sturdy stand fixes your eye level in seconds.",
            "sections": [
                {
                    "heading": "What Actually Matters When Buying",
                    "body": "Look for solid aluminum construction rather than flimsy plastic hinges that wobble while typing.",
                    "bullets": ["Check weight capacity (at least 4-5 kg)", "Ensure open airflow under the laptop", "Pick foldable models if you commute"]
                }
            ],
            "recommendations": [
                {"name": "Foldable Aluminum Stand", "best_for": "Best Portable", "why_it_works": "Lightweight and fits in any backpack.", "key_strength": "6-level height adjustment", "watch_out": "Needs external keyboard", "pros": ["Very portable", "Sturdy metal"], "cons": ["Slight bounce if typing directly"], "search_keyword": "foldable aluminum laptop stand"},
                {"name": "Fixed Desk Riser", "best_for": "Best Stability", "why_it_works": "Zero wobble for heavy laptops.", "key_strength": "Rock-solid desk mount", "watch_out": "Not foldable", "pros": ["Zero wobble", "Space underneath"], "cons": ["Stays on desk"], "search_keyword": "aluminum laptop desk riser stand"},
                {"name": "Rotating Swivel Stand", "best_for": "Best For Calls", "why_it_works": "360-degree base makes sharing screens effortless.", "key_strength": "Smooth 360 swivel", "watch_out": "Slightly heavier", "pros": ["Great for meetings", "Strong hinges"], "cons": ["Costs a bit more"], "search_keyword": "360 rotating aluminum laptop stand"}
            ],
            "quick_picker": [
                {"question": "How do you use your laptop most?", "options": [{"label": "Carry in backpack daily", "pick_index": 0}, {"label": "Fixed home desk setup", "pick_index": 1}, {"label": "Frequent video calls", "pick_index": 2}]}
            ],
            "faqs": [{"question": "Do I need an external keyboard?", "answer": "Yes, for long sessions an external keyboard keeps your wrists comfortable."}]
        }
        date_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
        slug = slugify(sample["title"])
        (POSTS_DIR / f"{slug}.html").write_text(render_post_html(sample, "Workspace Gear", date_str, cfg, tag, published), encoding="utf-8")
        published.append({"topic": sample["title"], "title": sample["title"], "meta_description": sample["meta_description"], "category": "Workspace Gear", "date": date_str, "slug": slug})
        rebuild_index_and_feeds(published, cfg)
        print("DRY_RUN v3 succeeded.")
        return

    api_key = clean_api_key(os.environ.get("GEMINI_API_KEY", ""))
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable.")

    published_topics = {p["topic"] for p in published}
    pending = [t for t in topics if t["topic"] not in published_topics]
    if len(pending) < 2:
        replenish_topics(api_key, topics, published)
        topics = load_or_init_json(TOPICS_FILE, DEFAULT_TOPICS)
        pending = [t for t in topics if t["topic"] not in published_topics]
    if not pending:
        return

    chosen = pending[0]
    article = generate_article_data(chosen["topic"], chosen["category"], api_key)
    date_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    slug = slugify(article["title"])

    (POSTS_DIR / f"{slug}.html").write_text(render_post_html(article, chosen["category"], date_str, cfg, tag, list(reversed(published[-3:]))), encoding="utf-8")
    published.append({
        "topic": chosen["topic"],
        "title": article["title"],
        "meta_description": article.get("meta_description", ""),
        "category": chosen["category"],
        "date": date_str,
        "slug": slug,
    })
    save_json(PUBLISHED_FILE, published)
    rebuild_index_and_feeds(published, cfg)
    print(f"Published v3: {article['title']} -> docs/posts/{slug}.html")


if __name__ == "__main__":
    main()
