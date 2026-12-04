import datetime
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
    "site_tagline": "Free everyday calculators and straightforward buying guides for Indian shoppers.",
    "site_url": "https://Aadeshmasih0-glitch.github.io/smartpick-daily",
    "author_name": "Aadesh Masih",
    "contact_email": "smartpickdaily.help@gmail.com",
    "amazon_domain": "amazon.in",
    "default_amazon_tag": "Adesh00308-21",
    "adsense_client_id": ""
}

DEFAULT_TOPICS = [
    {"topic": "Best Budget Ergonomic Desk Accessories Under ₹2,000 for Long Work Hours", "category": "Desk & Work"},
    {"topic": "How to Choose a Durable Laptop Stand for Better Posture at Home", "category": "Desk & Work"},
    {"topic": "Essential Two-Wheeler Maintenance Kit Every Daily Commuter Should Keep", "category": "Bike & Commute"},
    {"topic": "Best Anti-Theft and Waterproof Laptop Backpacks for Daily Office Travel", "category": "Bike & Commute"},
    {"topic": "Top 5 Compact Power Banks for Travel and Emergency Backup in India", "category": "Everyday Tech"},
    {"topic": "How to Organize Desk Cables Cleanly on a Tight Budget", "category": "Desk & Work"},
    {"topic": "Best Budget Mechanical Keyboards for Coding and Daily Typing", "category": "Everyday Tech"},
    {"topic": "Essential Helmet Care and Riding Gloves Guide for City Riders", "category": "Bike & Commute"},
    {"topic": "Smart LED Desk Lamps That Reduce Eye Strain During Night Study", "category": "Desk & Work"},
    {"topic": "Best Portable SSDs and Pen Drives for Safe File Backups", "category": "Everyday Tech"},
    {"topic": "How to Pick a Reliable Surge Protector for Home Computers and Routers", "category": "Everyday Tech"},
    {"topic": "Must-Have Compact Tool Kit for Home and Basic Vehicle Repairs", "category": "Home & Tools"},
    {"topic": "Best Wireless Mice for Comfort and Productivity Under ₹1,500", "category": "Desk & Work"},
    {"topic": "Rainy Season Riding Gear: Waterproof Covers and Phone Mounts Guide", "category": "Bike & Commute"},
    {"topic": "How to Improve Wi-Fi Coverage in a Multi-Room Home Without Expensive Routers", "category": "Everyday Tech"},
    {"topic": "Best Insulated Water Bottles and Lunch Boxes for Office Commuters", "category": "Home & Tools"},
    {"topic": "Best Noise-Isolating Earphones for Focus in Noisy Environments", "category": "Everyday Tech"},
    {"topic": "How to Maintain Your Laptop Battery Health for 4+ Years", "category": "Everyday Tech"},
    {"topic": "Essential Travel Organizer Pouches for Chargers, Cables, and Adapters", "category": "Home & Tools"},
    {"topic": "Best Budget Microphones for Clear Online Meetings and Voiceovers", "category": "Desk & Work"},
    {"topic": "Top Tire Inflators and Puncture Repair Kits for Stress-Free Rides", "category": "Bike & Commute"},
    {"topic": "Best USB-C Hubs and Multiport Adapters for Modern Laptops", "category": "Everyday Tech"},
    {"topic": "Best Affordable Chair Cushions and Lumbar Supports for Back Comfort", "category": "Desk & Work"},
    {"topic": "Smart Plugs and Timers: Simple Ways to Automate Home Appliances Safely", "category": "Everyday Tech"}
]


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
                    {
                        "role": "system",
                        "content": (
                            "You are a clear, trustworthy Indian consumer-tech editor. "
                            "Avoid hype and AI buzzwords ('game-changer', 'elevate', 'in today's fast-paced world', 'delve'). "
                            "Write short, practical, honest advice. Respond ONLY with a valid JSON object."
                        ),
                    },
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
    prompt = f"""Generate 15 practical, evergreen buying-guide topics for everyday Indian users (Desk & Work, Bike & Commute, Everyday Tech, Home & Tools).
Avoid medical, legal, or get-rich-quick topics.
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
    prompt = f"""Write a clear, honest, easy-to-scan buying guide on: "{topic}" (Category: {category}).

Trust & Quality Rules:
- Write for practical Indian buyers: mention real conditions (summer heat, dust, monsoon, power cuts, durability, value for money).
- Never use AI clichés or exaggerated claims. Never invent fake prices or fake user ratings.
- Include 3 distinct product-type recommendations with honest drawbacks and clean Amazon.in search keywords.
- Include a "What to Avoid" tip so readers know what gimmicks to skip.

Return ONLY valid JSON with this exact schema:
{{
  "title": "Clear, natural guide title",
  "deck": "1-sentence summary explaining who this guide is for",
  "meta_description": "140-155 character SEO summary",
  "reading_time": "4 min read",
  "quick_answer": "2-sentence direct answer for busy readers",
  "what_to_avoid": "1-2 sentences on common mistakes or gimmicks to skip",
  "intro": "2-3 clear sentences on the everyday problem",
  "sections": [
    {{
      "heading": "Plain, specific section heading",
      "body": "2 short paragraphs (use \\n\\n between paragraphs)",
      "bullets": ["Practical check 1", "Practical check 2", "Practical check 3"]
    }}
  ],
  "recommendations": [
    {{
      "name": "Product Type Name",
      "best_for": "Short label (e.g. Best Overall, Best on a Budget, Best for Travel)",
      "why_it_works": "2 honest sentences explaining what to look for",
      "drawback": "1 honest limitation",
      "search_keyword": "clean amazon.in search keyword"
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


TRUST_CSS = """
:root {
  --bg: #f8fafc;
  --white: #ffffff;
  --navy: #0f2942;
  --navy-2: #163a5c;
  --teal: #0d9488;
  --teal-soft: #f0fdfa;
  --text: #1e293b;
  --muted: #64748b;
  --border: #e2e8f0;
  --shadow: 0 1px 3px rgba(15, 41, 66, 0.06), 0 4px 14px rgba(15, 41, 66, 0.04);
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  background: var(--bg);
  color: var(--text);
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
}
a { color: var(--navy); }

/* Header */
.topbar {
  background: var(--white);
  border-bottom: 1px solid var(--border);
  position: sticky; top: 0; z-index: 50;
}
.topbar-inner {
  max-width: 1080px; margin: 0 auto; padding: 0.85rem 1.25rem;
  display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap;
}
.logo {
  display: flex; align-items: center; gap: 0.55rem;
  text-decoration: none; color: var(--navy); font-weight: 800; font-size: 1.2rem; letter-spacing: -0.02em;
}
.logo-mark {
  width: 30px; height: 30px; border-radius: 7px; background: var(--navy); color: #ffffff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 0.95rem; font-weight: 900;
}
.nav { display: flex; align-items: center; gap: 1.25rem; flex-wrap: wrap; }
.nav a {
  text-decoration: none; color: var(--muted); font-size: 0.9rem; font-weight: 600;
}
.nav a:hover { color: var(--navy); }

/* Hero */
.hero {
  background: var(--white);
  border-bottom: 1px solid var(--border);
  padding: 2.25rem 1.25rem 2rem;
}
.hero-inner { max-width: 1080px; margin: 0 auto; }
.hero-kicker {
  display: inline-block; font-size: 0.78rem; font-weight: 700; color: var(--teal);
  background: var(--teal-soft); padding: 0.25rem 0.65rem; border-radius: 999px; margin-bottom: 0.75rem;
}
.hero h1 {
  margin: 0 0 0.6rem; font-size: clamp(1.65rem, 3.6vw, 2.35rem);
  color: var(--navy); line-height: 1.2; letter-spacing: -0.025em; max-width: 720px;
}
.hero p { margin: 0 0 1.25rem; color: var(--muted); max-width: 660px; font-size: 1rem; }
.trust-strip {
  display: flex; flex-wrap: wrap; gap: 1.25rem; font-size: 0.84rem; color: var(--muted); font-weight: 600;
}
.trust-strip span::before { content: "✓ "; color: var(--teal); font-weight: 800; }

/* Main Container */
.container { max-width: 1080px; margin: 2rem auto; padding: 0 1.25rem; }
.article-container { max-width: 780px; margin: 2rem auto; padding: 0 1.25rem; }
.section-title {
  display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap;
  gap: 0.75rem; margin: 0 0 1rem;
}
.section-title h2 { margin: 0; font-size: 1.35rem; color: var(--navy); letter-spacing: -0.015em; }
.section-title p { margin: 0; font-size: 0.88rem; color: var(--muted); }

/* Live Calculators Hub */
.tool-card {
  background: var(--white); border: 1px solid var(--border); border-radius: 12px;
  box-shadow: var(--shadow); overflow: hidden; margin-bottom: 2.5rem;
}
.tool-tabs {
  display: flex; border-bottom: 1px solid var(--border); background: #f1f5f9; overflow-x: auto;
}
.tool-tab {
  flex: 1; min-width: 170px; background: none; border: none; border-bottom: 3px solid transparent;
  padding: 0.95rem 1rem; font-size: 0.9rem; font-weight: 700; color: var(--muted); cursor: pointer;
  white-space: nowrap;
}
.tool-tab.active { background: var(--white); color: var(--navy); border-bottom-color: var(--teal); }
.tool-body { padding: 1.5rem; }
.calc-grid { display: grid; grid-template-columns: 1.1fr 0.9fr; gap: 1.5rem; align-items: start; }
@media (max-width: 760px) { .calc-grid { grid-template-columns: 1fr; } }
.field { margin-bottom: 1rem; }
.field label { display: block; font-size: 0.84rem; font-weight: 700; color: var(--navy); margin-bottom: 0.35rem; }
.field input, .field select {
  width: 100%; padding: 0.65rem 0.85rem; border: 1px solid #cbd5e1; border-radius: 8px;
  font-size: 0.95rem; color: var(--text); background: var(--white); outline: none;
}
.field input:focus { border-color: var(--teal); box-shadow: 0 0 0 3px rgba(13, 148, 136, 0.12); }
.result-box {
  background: #f8fafc; border: 1px solid var(--border); border-radius: 10px; padding: 1.25rem;
}
.result-big { font-size: 2rem; font-weight: 800; color: var(--navy); line-height: 1.15; margin: 0.2rem 0 0.75rem; }
.result-row {
  display: flex; justify-content: space-between; font-size: 0.9rem;
  padding: 0.45rem 0; border-top: 1px solid var(--border);
}
.result-tip {
  margin-top: 0.85rem; padding: 0.7rem 0.85rem; background: var(--teal-soft);
  border-radius: 8px; font-size: 0.84rem; color: #115e59;
}
.check-item {
  display: flex; justify-content: space-between; align-items: center; gap: 0.75rem;
  padding: 0.6rem 0; border-bottom: 1px solid var(--border); font-size: 0.9rem;
}
.check-item label { display: flex; align-items: center; gap: 0.55rem; cursor: pointer; font-weight: 600; }

/* Guides Section */
.filter-bar {
  display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;
  gap: 0.75rem; margin-bottom: 1.15rem;
}
.filter-pills { display: flex; flex-wrap: wrap; gap: 0.45rem; }
.fpill {
  background: var(--white); border: 1px solid var(--border); color: var(--muted);
  padding: 0.4rem 0.85rem; border-radius: 999px; font-size: 0.84rem; font-weight: 600; cursor: pointer;
}
.fpill.active { background: var(--navy); color: #ffffff; border-color: var(--navy); }
.search-box {
  padding: 0.5rem 0.85rem; border: 1px solid #cbd5e1; border-radius: 8px;
  font-size: 0.88rem; width: 240px; outline: none; background: var(--white);
}
.search-box:focus { border-color: var(--teal); }
.guides-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 1.15rem; }
.guide-card {
  background: var(--white); border: 1px solid var(--border); border-radius: 10px;
  padding: 1.3rem; box-shadow: var(--shadow); display: flex; flex-direction: column; justify-content: space-between;
  transition: border-color 0.15s, transform 0.15s;
}
.guide-card:hover { border-color: var(--teal); transform: translateY(-2px); }
.cat-tag {
  display: inline-block; font-size: 0.74rem; font-weight: 700; color: var(--teal);
  text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 0.4rem;
}
.guide-card h3 { margin: 0 0 0.45rem; font-size: 1.08rem; line-height: 1.35; color: var(--navy); }
.guide-card h3 a { text-decoration: none; color: inherit; }
.guide-card p { margin: 0 0 1rem; font-size: 0.89rem; color: var(--muted); }
.card-foot {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 0.82rem; color: var(--muted); padding-top: 0.75rem; border-top: 1px solid var(--border);
}
.read-cta { color: var(--navy); font-weight: 700; text-decoration: none; }
.read-cta:hover { color: var(--teal); }

/* Article Styles */
.paper {
  background: var(--white); border: 1px solid var(--border); border-radius: 12px;
  padding: 1.75rem; box-shadow: var(--shadow);
}
.paper h1 { margin: 0.35rem 0 0.55rem; font-size: clamp(1.6rem, 3.5vw, 2.15rem); color: var(--navy); line-height: 1.22; }
.paper h2 { margin: 1.85rem 0 0.6rem; font-size: 1.3rem; color: var(--navy); padding-top: 0.75rem; border-top: 1px solid var(--border); }
.disclosure-bar {
  font-size: 0.83rem; color: var(--muted); background: #f8fafc; border: 1px solid var(--border);
  padding: 0.65rem 0.9rem; border-radius: 8px; margin: 1rem 0 1.25rem;
}
.answer-box {
  background: var(--teal-soft); border-left: 4px solid var(--teal);
  padding: 1rem 1.15rem; border-radius: 6px; margin: 1.15rem 0; font-size: 0.95rem;
}
.avoid-box {
  background: #fff7ed; border: 1px solid #fed7aa; color: #7c2d12;
  padding: 0.95rem 1.15rem; border-radius: 8px; margin: 1.25rem 0; font-size: 0.92rem;
}
.pick-box {
  border: 1px solid var(--border); border-radius: 10px; padding: 1.15rem; margin: 0.9rem 0;
  display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap;
}
.pick-cta {
  background: var(--navy); color: #ffffff !important; text-decoration: none;
  padding: 0.6rem 1.05rem; border-radius: 8px; font-weight: 700; font-size: 0.86rem; white-space: nowrap;
}
.pick-cta:hover { background: var(--navy-2); }

/* Footer */
footer {
  background: var(--white); border-top: 1px solid var(--border);
  margin-top: 3rem; padding: 2rem 1.25rem; color: var(--muted); font-size: 0.85rem;
}
.footer-grid {
  max-width: 1080px; margin: 0 auto; display: grid;
  grid-template-columns: 1.5fr 1fr; gap: 1.5rem;
}
@media (max-width: 700px) { .footer-grid { grid-template-columns: 1fr; } .search-box { width: 100%; } }
.footer-links { display: flex; flex-wrap: wrap; gap: 1rem; justify-content: flex-end; align-content: start; }
@media (max-width: 700px) { .footer-links { justify-content: flex-start; } }
.footer-links a { color: var(--muted); text-decoration: none; font-weight: 600; }
.footer-links a:hover { color: var(--navy); }
"""


def site_header(site_title: str, prefix: str = "") -> str:
    return f"""<header class="topbar">
  <div class="topbar-inner">
    <a class="logo" href="{prefix}index.html"><span class="logo-mark">S</span>{site_title}</a>
    <nav class="nav">
      <a href="{prefix}index.html#calculators">Free Calculators</a>
      <a href="{prefix}index.html#guides">Buying Guides</a>
      <a href="{prefix}about.html">About</a>
      <a href="{prefix}contact.html">Contact</a>
    </nav>
  </div>
</header>"""


def site_footer(site_title: str, prefix: str = "") -> str:
    yr = datetime.datetime.utcnow().year
    return f"""<footer>
  <div class="footer-grid">
    <div>
      <strong style="color:var(--navy); font-size:0.95rem;">{site_title}</strong>
      <p style="margin:0.35rem 0 0;">Free everyday utility calculators and plain-spoken buying guides built for Indian shoppers. As an Amazon Associate, we earn from qualifying purchases at no extra cost to you.</p>
    </div>
    <div>
      <div class="footer-links">
        <a href="{prefix}about.html">About Us</a>
        <a href="{prefix}privacy.html">Privacy Policy</a>
        <a href="{prefix}disclaimer.html">Affiliate Disclosure</a>
        <a href="{prefix}contact.html">Contact</a>
        <a href="{prefix}sitemap.xml">Sitemap</a>
      </div>
      <div style="text-align:right; margin-top:0.65rem; font-size:0.8rem;">&copy; {yr} {site_title}</div>
    </div>
  </div>
</footer>"""


def write_trust_pages(cfg: dict):
    site_title = html.escape(cfg["site_title"])
    author = html.escape(cfg.get("author_name", "Aadesh Masih"))
    email = html.escape(cfg.get("contact_email", "smartpickdaily.help@gmail.com"))

    pages = {
        "about.html": (
            f"About {site_title}",
            f"<p><strong>{site_title}</strong> was built with one straightforward goal: give everyday Indian users quick, accurate free calculators (fuel cost, EMI affordability, and desk budget planning) alongside honest, clutter-free buying guides.</p>"
            f"<h2>How We Choose Recommendations</h2>"
            f"<p>Instead of listing dozens of overpriced gadgets, our guides focus on build quality, repairability, and real-world durability in Indian conditions—heat, dust, monsoon commutes, and power cuts. We also clearly point out drawbacks and gimmicks worth skipping.</p>"
            f"<h2>Editorial Independence</h2>"
            f"<p>Maintained by {author}. No brand pays to be featured in our guides. Reader support comes solely from optional Amazon.in affiliate links and non-intrusive ads.</p>"
        ),
        "privacy.html": (
            "Privacy Policy",
            f"<p>At <strong>{site_title}</strong>, your privacy comes first. All calculators on this website run 100% locally inside your browser—we never collect, store, or transmit the numbers you enter.</p>"
            f"<h2>Cookies &amp; Third-Party Links</h2>"
            f"<p>We do not require account signups or collect personal data directly. If you click an external Amazon.in link, Amazon's own privacy and cookie policies apply. Standard analytics or advertising partners (such as Google AdSense, if enabled) may use cookies to measure traffic and serve relevant ads.</p>"
            f"<h2>Contact</h2>"
            f"<p>For any privacy questions, email us at <a href='mailto:{email}'>{email}</a>.</p>"
        ),
        "disclaimer.html": (
            "Affiliate Disclosure &amp; Disclaimer",
            f"<p><strong>Amazon Associate Disclosure:</strong> {site_title} participates in the Amazon Services LLC / Amazon.in Associates Program, an affiliate advertising program designed to provide a means for sites to earn advertising fees by advertising and linking to Amazon.in.</p>"
            f"<p>When you click a product link and make a purchase, we may earn a small commission at <strong>zero extra cost to you</strong>. Prices and availability on Amazon.in change frequently; always verify the final price and seller rating on Amazon before ordering.</p>"
            f"<p><strong>Calculator Disclaimer:</strong> Our EMI, fuel, and budget calculators provide quick estimates for personal planning and do not constitute formal financial advice.</p>"
        ),
        "contact.html": (
            "Contact Us",
            f"<p>Have a question, spotted a broken link, or want us to add a new calculator or buying guide? We'd love to hear from you.</p>"
            f"<p><strong>Email:</strong> <a href='mailto:{email}'>{email}</a></p>"
            f"<p>We typically respond within 2–3 business days.</p>"
        ),
    }

    for fname, (heading, body_html) in pages.items():
        page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{heading} | {site_title}</title>
  {adsense_snippet(cfg.get("adsense_client_id", ""))}<style>{TRUST_CSS}</style>
</head>
<body>
  {site_header(site_title)}
  <main class="article-container">
    <article class="paper">
      <h1>{heading}</h1>
      {body_html}
    </article>
  </main>
  {site_footer(site_title)}
</body>
</html>"""
        (DOCS_DIR / fname).write_text(page_html, encoding="utf-8")


def render_post_html(article: dict, category: str, date_str: str, cfg: dict, tag: str, related: list) -> str:
    title = html.escape(article["title"])
    deck = html.escape(article.get("deck", article.get("meta_description", "")))
    desc = html.escape(article.get("meta_description", ""))
    read_time = html.escape(article.get("reading_time", "4 min read"))
    quick_answer = html.escape(article.get("quick_answer", ""))
    what_to_avoid = html.escape(article.get("what_to_avoid", ""))
    intro = html.escape(article.get("intro", ""))
    site_title = html.escape(cfg["site_title"])
    author = html.escape(cfg.get("author_name", "Aadesh Masih"))
    site_url = cfg["site_url"].rstrip("/")

    sections_html = []
    for sec in article.get("sections", []):
        h = html.escape(sec.get("heading", ""))
        paras = "".join(f"<p>{html.escape(p.strip())}</p>" for p in sec.get("body", "").split("\n\n") if p.strip())
        bullets = sec.get("bullets", [])
        bullets_html = f"<ul>{''.join(f'<li>{html.escape(b)}</li>' for b in bullets)}</ul>" if bullets else ""
        sections_html.append(f"<section><h2>{h}</h2>{paras}{bullets_html}</section>")

    picks_html = []
    for rec in article.get("recommendations", []):
        r_name = html.escape(rec.get("name", ""))
        r_best = html.escape(rec.get("best_for", "Recommended"))
        r_why = html.escape(rec.get("why_it_works", ""))
        r_draw = html.escape(rec.get("drawback", ""))
        link = html.escape(build_amazon_link(rec.get("search_keyword", r_name), cfg["amazon_domain"], tag))
        picks_html.append(f"""
        <div class="pick-box">
          <div style="flex:1; min-width:230px;">
            <span class="cat-tag">{r_best}</span>
            <h3 style="margin:0.15rem 0 0.35rem; color:var(--navy);">{r_name}</h3>
            <p style="margin:0 0 0.35rem; font-size:0.92rem;">{r_why}</p>
            {f'<p style="margin:0; font-size:0.84rem; color:var(--muted);"><strong>Drawback:</strong> {r_draw}</p>' if r_draw else ''}
          </div>
          <a class="pick-cta" href="{link}" target="_blank" rel="nofollow sponsored noopener">Compare on Amazon.in &rarr;</a>
        </div>""")

    faqs = article.get("faqs", [])
    faqs_html = "".join(
        f'<div style="margin-bottom:1rem;"><strong>{html.escape(f.get("question",""))}</strong>'
        f'<p style="margin:0.25rem 0 0; color:var(--muted);">{html.escape(f.get("answer",""))}</p></div>'
        for f in faqs
    )

    related_html = ""
    if related:
        rel_cards = "".join(
            f'<div class="guide-card"><span class="cat-tag">{html.escape(r["category"])}</span>'
            f'<h3><a href="{html.escape(r["slug"])}.html">{html.escape(r["title"])}</a></h3>'
            f'<a class="read-cta" href="{html.escape(r["slug"])}.html">Read guide &rarr;</a></div>'
            for r in related[:3]
        )
        related_html = f'<section style="margin-top:2rem;"><div class="section-title"><h2>More Guides</h2></div><div class="guides-grid">{rel_cards}</div></section>'

    schema_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": f.get("question", ""), "acceptedAnswer": {"@type": "Answer", "text": f.get("answer", "")}}
            for f in faqs
        ]
    })

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} | {site_title}</title><meta name="description" content="{desc}">
  <script type="application/ld+json">{schema_json}</script>
  {adsense_snippet(cfg.get("adsense_client_id", ""))}<style>{TRUST_CSS}</style>
</head>
<body>
  {site_header(site_title, prefix="../")}
  <main class="article-container">
    <article class="paper">
      <span class="cat-tag">{html.escape(category)}</span>
      <h1>{title}</h1>
      <p style="color:var(--muted); margin:0 0 0.6rem; font-size:1.02rem;">{deck}</p>
      <div style="font-size:0.83rem; color:var(--muted);">By {author} &bull; Updated {html.escape(date_str)} &bull; {read_time}</div>
      <div class="disclosure-bar"><strong>Transparency:</strong> Links to Amazon.in on this page are affiliate links. If you buy, we may earn a small commission at no extra cost to you.</div>
      {f'<div class="answer-box"><strong>Quick Answer:</strong> {quick_answer}</div>' if quick_answer else ''}
      <p>{intro}</p>
      {''.join(sections_html)}
      <h2>Recommended Types to Compare</h2>
      {''.join(picks_html)}
      {f'<div class="avoid-box"><strong>What to Avoid:</strong> {what_to_avoid}</div>' if what_to_avoid else ''}
      <h2>Frequently Asked Questions</h2>
      {faqs_html}
      <div style="margin-top:1.5rem; padding-top:1rem; border-top:1px solid var(--border); display:flex; gap:0.75rem; flex-wrap:wrap;">
        <a class="fpill" style="text-decoration:none;" target="_blank" rel="noopener" href="https://wa.me/?text={urllib.parse.quote_plus(article['title'] + ' - ' + site_url + '/posts/' + slugify(article['title']) + '.html')}">Share on WhatsApp</a>
        <a class="fpill" style="text-decoration:none;" href="../index.html#calculators">Use Free Calculators &rarr;</a>
      </div>
    </article>
    {related_html}
  </main>
  {site_footer(site_title, prefix="../")}
</body>
</html>"""


def rebuild_index_and_feeds(published: list, cfg: dict):
    write_trust_pages(cfg)
    site_title = html.escape(cfg["site_title"])
    tagline = html.escape(cfg["site_tagline"])
    site_url = cfg["site_url"].rstrip("/")
    domain = cfg.get("amazon_domain", "amazon.in")
    tag = cfg.get("default_amazon_tag", "Adesh00308-21")
    categories = sorted({item["category"] for item in published})

    pills = ['<button class="fpill active" onclick="filterCat(\'ALL\', this)">All Guides</button>']
    for c in categories:
        pills.append(f'<button class="fpill" onclick="filterCat({json.dumps(c)}, this)">{html.escape(c)}</button>')

    cards = []
    for item in reversed(published):
        t = html.escape(item["title"])
        d = html.escape(item.get("meta_description", ""))
        c = html.escape(item["category"])
        dt = html.escape(item["date"])
        slug = html.escape(item["slug"])
        cards.append(f"""
        <article class="guide-card" data-cat="{c}" data-search="{html.escape((item['title'] + ' ' + item['category'] + ' ' + item.get('meta_description','')).lower())}">
          <div>
            <span class="cat-tag">{c}</span>
            <h3><a href="posts/{slug}.html">{t}</a></h3>
            <p>{d}</p>
          </div>
          <div class="card-foot">
            <span>{dt}</span>
            <a class="read-cta" href="posts/{slug}.html">Read guide &rarr;</a>
          </div>
        </article>""")

    if not cards:
        cards.append('<div class="guide-card"><p>First buying guide publishing shortly.</p></div>')

    desk_items = [
        {"name": "Aluminum Laptop Stand", "est": 800, "kw": "foldable aluminum laptop stand"},
        {"name": "Silent Wireless Mouse", "est": 900, "kw": "ergonomic wireless mouse under 1000"},
        {"name": "Extended Waterproof Desk Mat", "est": 500, "kw": "large desk mat waterproof"},
        {"name": "Eye-Care LED Desk Lamp", "est": 1100, "kw": "led desk lamp eye care"},
        {"name": "Surge Protector Power Strip", "est": 750, "kw": "surge protector extension board india"},
        {"name": "Memory Foam Lumbar Cushion", "est": 1300, "kw": "memory foam lumbar support cushion"}
    ]

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{site_title} — Free Indian Calculators &amp; Honest Buying Guides</title>
  <meta name="description" content="{tagline}">
  {adsense_snippet(cfg.get("adsense_client_id", ""))}<style>{TRUST_CSS}</style>
</head>
<body>
  {site_header(site_title)}

  <section class="hero">
    <div class="hero-inner">
      <span class="hero-kicker">Free Tools &amp; Independent Guides for India</span>
      <h1>Calculate Your Real Costs First. Buy Smarter Every Time.</h1>
      <p>Use our instant fuel, EMI, and setup budget calculators right here—then read straightforward buying guides written for everyday Indian use.</p>
      <div class="trust-strip">
        <span>100% Free &amp; No Login Required</span>
        <span>Runs Privately in Your Browser</span>
        <span>Honest Pros, Cons &amp; What to Skip</span>
      </div>
    </div>
  </section>

  <main class="container">
    <section id="calculators">
      <div class="section-title">
        <h2>Free Everyday Calculators</h2>
        <p>Instant estimates — change any number to calculate live</p>
      </div>
      <div class="tool-card">
        <div class="tool-tabs">
          <button class="tool-tab active" onclick="openTab('fuel', this)">1. Bike / Car Fuel Cost</button>
          <button class="tool-tab" onclick="openTab('emi', this)">2. Gadget EMI Checker</button>
          <button class="tool-tab" onclick="openTab('desk', this)">3. Desk Budget Planner</button>
        </div>

        <div class="tool-body" id="tab-fuel">
          <div class="calc-grid">
            <div>
              <div class="field"><label for="f-km">Daily Round-Trip Distance (km)</label><input id="f-km" type="number" value="25" min="1" oninput="calcFuel()"></div>
              <div class="field"><label for="f-mil">Vehicle Mileage (km per litre)</label><input id="f-mil" type="number" value="45" min="5" oninput="calcFuel()"></div>
              <div class="field"><label for="f-price">Petrol / Diesel Price (&#8377; per litre)</label><input id="f-price" type="number" value="106" min="50" oninput="calcFuel()"></div>
              <div class="field"><label for="f-days">Commute Days per Month</label><input id="f-days" type="number" value="24" min="1" max="31" oninput="calcFuel()"></div>
            </div>
            <div class="result-box">
              <div style="font-size:0.82rem; font-weight:700; color:var(--muted); text-transform:uppercase;">Estimated Monthly Fuel Cost</div>
              <div class="result-big" id="fuel-month">&#8377;0</div>
              <div class="result-row"><span>Cost per Day</span><strong id="fuel-day">&#8377;0</strong></div>
              <div class="result-row"><span>Cost per Year</span><strong id="fuel-year">&#8377;0</strong></div>
              <div class="result-row"><span>Fuel Used / Month</span><strong id="fuel-litres">0 L</strong></div>
              <div class="result-tip"><strong>Tip:</strong> Keeping tire pressure right improves real-world mileage by 3–5%. <a href="https://www.{domain}/s?k=portable+digital+tire+inflator+bike&tag={tag}" target="_blank" rel="nofollow sponsored noopener">Compare portable tire inflators on Amazon.in &rarr;</a></div>
            </div>
          </div>
        </div>

        <div class="tool-body" id="tab-emi" style="display:none;">
          <div class="calc-grid">
            <div>
              <div class="field"><label for="e-price">Product Price (&#8377;)</label><input id="e-price" type="number" value="35000" min="1000" step="500" oninput="calcEmi()"></div>
              <div class="field"><label for="e-down">Down Payment (&#8377;)</label><input id="e-down" type="number" value="5000" min="0" step="500" oninput="calcEmi()"></div>
              <div class="field"><label for="e-rate">Annual Interest Rate (%)</label><input id="e-rate" type="number" value="15" min="0" max="40" step="0.5" oninput="calcEmi()"></div>
              <div class="field"><label for="e-months">Tenure (Months)</label><input id="e-months" type="number" value="12" min="3" max="60" oninput="calcEmi()"></div>
            </div>
            <div class="result-box">
              <div style="font-size:0.82rem; font-weight:700; color:var(--muted); text-transform:uppercase;">Monthly EMI</div>
              <div class="result-big" id="emi-monthly">&#8377;0</div>
              <div class="result-row"><span>Loan Amount</span><strong id="emi-loan">&#8377;0</strong></div>
              <div class="result-row"><span>Extra Interest Paid</span><strong id="emi-interest">&#8377;0</strong></div>
              <div class="result-row"><span>Total Cost of Product</span><strong id="emi-total">&#8377;0</strong></div>
              <div class="result-tip" id="emi-verdict">Check whether the extra interest is worth paying over saving up.</div>
            </div>
          </div>
        </div>

        <div class="tool-body" id="tab-desk" style="display:none;">
          <div class="calc-grid">
            <div id="desk-checklist"></div>
            <div class="result-box">
              <div style="font-size:0.82rem; font-weight:700; color:var(--muted); text-transform:uppercase;">Estimated Setup Total</div>
              <div class="result-big" id="desk-total">&#8377;0</div>
              <div class="result-row"><span>Selected Items</span><strong id="desk-count">0</strong></div>
              <div class="result-tip">Tick only what you actually need right now. Every link opens live Amazon.in search results so you can compare current prices and ratings yourself.</div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section id="guides">
      <div class="section-title">
        <h2>Practical Buying Guides</h2>
        <p>{len(published)} guides published &bull; Updated automatically</p>
      </div>
      <div class="filter-bar">
        <div class="filter-pills">{''.join(pills)}</div>
        <input id="site-search" class="search-box" type="search" placeholder="Search guides..." oninput="applyFilters()">
      </div>
      <div class="guides-grid" id="posts-grid">{''.join(cards)}</div>
      <p id="empty-msg" style="display:none; color:var(--muted); padding:1rem 0;">No guides matched your search.</p>
    </section>
  </main>

  {site_footer(site_title)}

  <script>
  const DESK_ITEMS = {json.dumps(desk_items)};
  const AMZ_DOMAIN = {json.dumps(domain)};
  const AMZ_TAG = {json.dumps(tag)};

  function inr(n) {{ return '₹' + Math.round(n).toLocaleString('en-IN'); }}

  function openTab(name, btn) {{
    ['fuel', 'emi', 'desk'].forEach(t => document.getElementById('tab-' + t).style.display = t === name ? 'block' : 'none');
    document.querySelectorAll('.tool-tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }}

  function calcFuel() {{
    const km = Math.max(0, parseFloat(document.getElementById('f-km').value) || 0);
    const mil = Math.max(1, parseFloat(document.getElementById('f-mil').value) || 45);
    const price = Math.max(0, parseFloat(document.getElementById('f-price').value) || 0);
    const days = Math.max(1, parseFloat(document.getElementById('f-days').value) || 24);
    const dailyL = km / mil;
    const dailyCost = dailyL * price;
    const monthCost = dailyCost * days;
    document.getElementById('fuel-day').textContent = inr(dailyCost);
    document.getElementById('fuel-month').textContent = inr(monthCost);
    document.getElementById('fuel-year').textContent = inr(monthCost * 12);
    document.getElementById('fuel-litres').textContent = (dailyL * days).toFixed(1) + ' L';
  }}

  function calcEmi() {{
    const price = Math.max(0, parseFloat(document.getElementById('e-price').value) || 0);
    const down = Math.min(price, Math.max(0, parseFloat(document.getElementById('e-down').value) || 0));
    const rate = Math.max(0, parseFloat(document.getElementById('e-rate').value) || 0);
    const n = Math.max(1, parseInt(document.getElementById('e-months').value, 10) || 12);
    const P = price - down;
    const r = rate / 12 / 100;
    const emi = r === 0 ? P / n : (P * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1);
    const totalPaid = emi * n + down;
    const interest = Math.max(0, totalPaid - price);
    document.getElementById('emi-monthly').textContent = inr(emi);
    document.getElementById('emi-loan').textContent = inr(P);
    document.getElementById('emi-interest').textContent = inr(interest);
    document.getElementById('emi-total').textContent = inr(totalPaid);
    const pct = price > 0 ? ((interest / price) * 100).toFixed(1) : 0;
    document.getElementById('emi-verdict').innerHTML = interest === 0
      ? '<strong>No-Cost EMI:</strong> You pay ₹0 extra interest—just verify if there is a processing fee.'
      : `<strong>Reality Check:</strong> You pay <strong>${{pct}}% extra (${{inr(interest)}})</strong> in interest over the sticker price.`;
  }}

  function initDesk() {{
    const wrap = document.getElementById('desk-checklist');
    wrap.innerHTML = DESK_ITEMS.map((it, idx) => {{
      const url = 'https://www.' + AMZ_DOMAIN + '/s?k=' + encodeURIComponent(it.kw) + '&tag=' + encodeURIComponent(AMZ_TAG);
      const checked = idx < 3 ? 'checked' : '';
      return `<div class="check-item"><label><input type="checkbox" data-est="${{it.est}}" ${{checked}} onchange="calcDesk()"> ${{it.name}} <span style="color:var(--muted); font-weight:400;">(~${{inr(it.est)}})</span></label><a href="${{url}}" target="_blank" rel="nofollow sponsored noopener" style="font-size:0.82rem; font-weight:700; white-space:nowrap;">Compare &rarr;</a></div>`;
    }}).join('');
    calcDesk();
  }}

  function calcDesk() {{
    let total = 0, count = 0;
    document.querySelectorAll('#desk-checklist input[type="checkbox"]:checked').forEach(cb => {{
      total += parseInt(cb.dataset.est, 10) || 0;
      count++;
    }});
    document.getElementById('desk-total').textContent = inr(total);
    document.getElementById('desk-count').textContent = count + ' of ' + DESK_ITEMS.length;
  }}

  let activeCat = 'ALL';
  function filterCat(cat, btn) {{
    activeCat = cat;
    document.querySelectorAll('.fpill').forEach(b => b.classList.remove('active'));
    if (btn) btn.classList.add('active');
    applyFilters();
  }}
  function applyFilters() {{
    const q = (document.getElementById('site-search').value || '').toLowerCase().trim();
    let visible = 0;
    document.querySelectorAll('#posts-grid .guide-card').forEach(card => {{
      const okCat = activeCat === 'ALL' || card.dataset.cat === activeCat;
      const okQ = !q || card.dataset.search.includes(q);
      const show = okCat && okQ;
      card.style.display = show ? 'flex' : 'none';
      if (show) visible++;
    }});
    document.getElementById('empty-msg').style.display = visible === 0 ? 'block' : 'none';
  }}

  calcFuel();
  calcEmi();
  initDesk();
  </script>
</body>
</html>"""
    (DOCS_DIR / "index.html").write_text(index_html, encoding="utf-8")

    urls = [
        f"  <url><loc>{site_url}/index.html</loc></url>",
        f"  <url><loc>{site_url}/about.html</loc></url>",
        f"  <url><loc>{site_url}/privacy.html</loc></url>",
        f"  <url><loc>{site_url}/disclaimer.html</loc></url>",
        f"  <url><loc>{site_url}/contact.html</loc></url>",
    ] + [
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
            "title": "How to Pick a Laptop Stand That Won't Wobble While You Type",
            "deck": "Most cheap plastic stands flex within a month. Here is what holds up on a small desk.",
            "meta_description": "Practical notes on choosing an aluminum laptop stand that fixes posture without wobbling.",
            "reading_time": "4 min read",
            "quick_answer": "Skip thin plastic stands. Pick a 3mm aluminum foldable stand if you commute, or a fixed metal riser for a home desk.",
            "what_to_avoid": "Avoid stands with built-in USB fans—they add noise and cool less effectively than open-back aluminum airflow.",
            "intro": "Hunching over a laptop strains your neck within hours. Raising the screen fixes posture immediately if the stand stays rigid.",
            "sections": [
                {
                    "heading": "Why Metal Matters Over Plastic",
                    "body": "Plastic hinges loosen quickly in warm rooms.\n\nA rigid aluminum frame stays steady and improves passive laptop cooling.",
                    "bullets": ["Check for thick silicone anti-slip pads", "Ensure open airflow under laptop vents", "Skip overly complex 10-joint hinges"]
                }
            ],
            "recommendations": [
                {"name": "Foldable Aluminum Stand", "best_for": "Best for Commuters", "why_it_works": "Folds flat into a laptop sleeve and adjusts across six heights.", "drawback": "Works best with an external keyboard.", "search_keyword": "foldable aluminum laptop stand"}
            ],
            "faqs": [{"question": "Do I need an external keyboard?", "answer": "Yes, typing on a tilted laptop keyboard tires your wrists quickly."}]
        }
        date_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
        slug = slugify(sample["title"])
        (POSTS_DIR / f"{slug}.html").write_text(render_post_html(sample, "Desk & Work", date_str, cfg, tag, published), encoding="utf-8")
        published.append({"topic": sample["title"], "title": sample["title"], "meta_description": sample["meta_description"], "category": "Desk & Work", "date": date_str, "slug": slug})
        rebuild_index_and_feeds(published, cfg)
        print("DRY_RUN v5 succeeded.")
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
    print(f"Published v5: {article['title']} -> docs/posts/{slug}.html")


if __name__ == "__main__":
    main()
