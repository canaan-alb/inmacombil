"""
generate_profiles.py — InMacombIL Profile Page Generator
Reads businesses.json and generates individual HTML profile pages for every business.

Usage:
    python3 generate_profiles.py
    python3 generate_profiles.py --json path/to/businesses.json
    python3 generate_profiles.py --out path/to/output/folder

Output structure:
    businesses/
        diggers-college-city-bowl/
            index.html
        bold-brew-house-co/
            index.html
        ...
"""

import json
import os
import re
import argparse
import html as html_lib
from pathlib import Path

# ── Category config ──────────────────────────────────────────────────────────
CAT_CONFIG = {
    "Restaurants & Food":     {"emoji": "🍽️", "slug": "restaurants-and-food",    "schema": "FoodEstablishment"},
    "Retail & Shopping":      {"emoji": "🛍️", "slug": "retail-and-shopping",     "schema": "Store"},
    "Services":               {"emoji": "🤝", "slug": "services",                 "schema": "LocalBusiness"},
    "Entertainment & Events": {"emoji": "🎶", "slug": "entertainment-and-events", "schema": "EntertainmentBusiness"},
    "Stay":                   {"emoji": "🏨", "slug": "stay",                     "schema": "LodgingBusiness"},
    "Health & Wellness":      {"emoji": "💚", "slug": "health-and-wellness",      "schema": "HealthAndBeautyBusiness"},
}

BASE_URL   = "https://www.inmacombil.com"
FORM_URL   = "https://forms.gle/bVDYBaBRycof36rE9"
FB_GROUP   = "https://www.facebook.com/groups/eatandshopmacombil"

# ── Helpers ───────────────────────────────────────────────────────────────────
def esc(text):
    """HTML-escape a string safely."""
    return html_lib.escape(str(text or ""), quote=True)

def phone_digits(phone):
    return re.sub(r'\D', '', str(phone or ''))

def maps_url(b):
    if b.get('maps_url'):
        return b['maps_url']
    if b.get('address'):
        return f"https://maps.google.com/?q={esc(b['address']).replace(' ', '+')}"
    return ""

def maps_embed_url(b):
    if b.get('address'):
        q = b['address'].replace(' ', '+')
        return f"https://maps.google.com/maps?q={q}&output=embed&z=15"
    return ""

def get_related(b, all_businesses, limit=3):
    return [
        x for x in all_businesses
        if x['category'] == b['category']
        and x['slug'] != b['slug']
    ][:limit]

def street_address(full_address):
    """Extract street from 'Street, Macomb, IL 61455'"""
    parts = full_address.split(',')
    return parts[0].strip() if parts else full_address

# ── Schema builder ────────────────────────────────────────────────────────────
def build_schema(b):
    cat  = CAT_CONFIG.get(b['category'], CAT_CONFIG['Services'])
    schema_type = cat['schema']
    addr_parts = b.get('address', '').split(',')
    street = addr_parts[0].strip() if addr_parts else ''

    schema = {
        "@context": "https://schema.org",
        "@type": schema_type,
        "name": b['name'],
        "description": b.get('description', ''),
        "url": b.get('website', '') or f"{BASE_URL}/businesses/{b['slug']}/",
        "address": {
            "@type": "PostalAddress",
            "streetAddress": street,
            "addressLocality": "Macomb",
            "addressRegion": "IL",
            "postalCode": "61455",
            "addressCountry": "US"
        },
        "geo": {
            "@type": "GeoCoordinates",
            "latitude": 40.4592,
            "longitude": -90.6718
        },
        "isPartOf": {
            "@type": "WebSite",
            "name": "InMacombIL",
            "url": BASE_URL
        }
    }

    if b.get('phone'):
        schema['telephone'] = b['phone']

    same_as = []
    if b.get('social', {}).get('facebook'):
        same_as.append(b['social']['facebook'])
    if b.get('social', {}).get('instagram'):
        same_as.append(b['social']['instagram'])
    if same_as:
        schema['sameAs'] = same_as

    return json.dumps(schema, indent=2, ensure_ascii=False)

def build_breadcrumb_schema(b, cat_config):
    return json.dumps({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home",
             "item": f"{BASE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": b['category'],
             "item": f"{BASE_URL}/categories/{cat_config['slug']}/"},
            {"@type": "ListItem", "position": 3, "name": b['name']}
        ]
    }, indent=2)

# ── Info rows builder ─────────────────────────────────────────────────────────
def build_info_rows(b):
    rows = []
    mu = maps_url(b)

    if b.get('address'):
        addr_display = esc(b['address']).replace(', ', '<br>')
        link = f'<a href="{esc(mu)}" target="_blank" rel="noopener">{addr_display}</a>' if mu else addr_display
        rows.append(('📍', 'Address', link))

    if b.get('phone'):
        digits = phone_digits(b['phone'])
        rows.append(('📞', 'Phone', f'<a href="tel:{digits}">{esc(b["phone"])}</a>'))

    if b.get('hours'):
        rows.append(('🕐', 'Hours', esc(b['hours'])))

    if b.get('website'):
        display = b['website'].replace('https://', '').replace('http://', '').rstrip('/')
        rows.append(('🌐', 'Website', f'<a href="{esc(b["website"])}" target="_blank" rel="noopener">{esc(display)} ↗</a>'))

    html = ''
    for icon, label, value in rows:
        html += f'''
          <div class="info-row">
            <div class="info-icon">{icon}</div>
            <div>
              <div class="info-label">{label}</div>
              <div class="info-value">{value}</div>
            </div>
          </div>'''
    return html

# ── Social links builder ──────────────────────────────────────────────────────
def build_social_links(b):
    links = []
    mu = maps_url(b)

    fb = b.get('social', {}).get('facebook', '')
    ig = b.get('social', {}).get('instagram', '')

    if fb:
        links.append(f'''
            <a class="social-btn" href="{esc(fb)}" target="_blank" rel="noopener">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/></svg>
              Facebook
            </a>''')

    if ig:
        links.append(f'''
            <a class="social-btn" href="{esc(ig)}" target="_blank" rel="noopener">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/></svg>
              Instagram
            </a>''')

    if mu:
        links.append(f'''
            <a class="social-btn" href="{esc(mu)}" target="_blank" rel="noopener">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/></svg>
              Google Maps
            </a>''')

    if not links:
        return '<p style="color:var(--muted);font-size:0.85rem;">No social links available yet.</p>'

    return f'<div class="social-row">{"".join(links)}</div>'

# ── Related businesses builder ────────────────────────────────────────────────
def build_related(related, cat_emoji):
    if not related:
        return '<p style="color:var(--muted);font-size:0.85rem;">More listings coming soon.</p>'
    html = '<div class="related-grid">'
    for r in related:
        html += f'''
            <a class="related-item" href="/businesses/{esc(r['slug'])}/">
              <div class="related-emoji">{cat_emoji}</div>
              <div>
                <div class="related-name">{esc(r['name'])}</div>
                <div class="related-cat">{esc(r['category'])}</div>
              </div>
            </a>'''
    html += '</div>'
    return html

# ── Hero badges builder ───────────────────────────────────────────────────────
def build_badges(b, cat_emoji, cat_name):
    badges = f'<span class="badge badge-cat">{cat_emoji} {esc(cat_name)}</span>'
    if not b.get('chain', False):
        badges += '\n          <span class="badge badge-local">★ Locally Owned</span>'
    if b.get('community_member', False):
        badges += '\n          <span class="badge badge-member">💜 Community Member</span>'
    return badges

# ── Main page template ────────────────────────────────────────────────────────
def build_page(b, all_businesses):
    cat     = CAT_CONFIG.get(b['category'], CAT_CONFIG['Services'])
    emoji   = cat['emoji']
    cat_slug = cat['slug']
    related = get_related(b, all_businesses)
    murl    = maps_url(b)
    logo    = b.get('logo', '')
    bname = esc(b['name'])
    logo_html = f'<img src="{logo}" alt="{bname} logo" loading="lazy" />' if logo else emoji
    embed   = maps_embed_url(b)
    digits  = phone_digits(b.get('phone', ''))

    title       = f"{esc(b['name'])} | Macomb, IL — InMacombIL"
    desc        = esc(b.get('description') or f"Learn more about {b['name']}, located in Macomb, Illinois.")
    canon       = f"{BASE_URL}/businesses/{b['slug']}/"
    og_img      = f"{BASE_URL}/courthouse.jpg"
    schema      = build_schema(b)
    bc_schema   = build_breadcrumb_schema(b, cat)
    info_rows   = build_info_rows(b)
    social_html = build_social_links(b)
    related_html= build_related(related, emoji)
    badges_html = build_badges(b, emoji, b['category'])
    cat_display = esc(b['category']).replace('&amp;', '&amp;')
    call_btn    = f'<a class="btn btn-primary" href="tel:{digits}"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07A19.5 19.5 0 0 1 4.69 12 19.79 19.79 0 0 1 1.58 3.45 2 2 0 0 1 3.56 1.27h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L7.91 8.8a16 16 0 0 0 5.29 5.29l.9-.9a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/></svg>Call Now</a>' if digits else ''

    map_section = ""
    if embed:
        map_section = f'''
      <!-- Map -->
      <div class="map-wrap">
        <iframe
          title="Map showing location of {esc(b['name'])}"
          src="{embed}"
          allowfullscreen
          loading="lazy"
          referrerpolicy="no-referrer-when-downgrade">
        </iframe>
      </div>'''

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{title}</title>
  <meta name="description" content="Visit {bname} in Macomb, IL — find hours, phone number, address, and directions. Listed on InMacombIL, the local business directory for Macomb, Illinois." />
  <link rel="canonical" href="{canon}" />
  <meta property="og:type" content="business.business" />
  <meta property="og:url" content="{canon}" />
  <meta property="og:title" content="{esc(b['name'])} — Macomb, IL" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:image" content="{og_img}" />
  <meta property="og:site_name" content="InMacombIL" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(b['name'])} — Macomb, IL" />
  <meta name="twitter:description" content="{desc}" />
  <meta name="twitter:image" content="{og_img}" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="alternate icon" type="image/png" href="/favicon.png" />
  <script type="application/ld+json">{schema}</script>
  <script type="application/ld+json">{bc_schema}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Source+Sans+3:wght@300;400;500;600&display=swap" rel="stylesheet" />
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{
      --espresso:    #1e0a38;
      --purple:      #7B4FA6;
      --purple-soft: #ede7f6;
      --gold:        #c9973a;
      --gold-light:  #f5e9d0;
      --ink:         #2c2030;
      --muted:       #7a6e82;
      --border:      #e8e2ef;
      --bg:          #faf9fb;
      --white:       #ffffff;
      --radius:      12px;
      --shadow-sm:   0 1px 4px rgba(30,10,56,0.07);
      --shadow-md:   0 4px 20px rgba(30,10,56,0.10);
      --shadow-lg:   0 8px 40px rgba(30,10,56,0.13);
    }}
    html {{ scroll-behavior: smooth; }}
    body {{ font-family: 'Source Sans 3', sans-serif; font-weight: 400; background: var(--bg); color: var(--ink); line-height: 1.6; min-height: 100vh; }}
    a {{ color: inherit; text-decoration: none; }}
    .topbar {{ background: var(--espresso); padding: 0 24px; height: 52px; display: flex; align-items: center; justify-content: space-between; position: sticky; top: 0; z-index: 100; box-shadow: 0 2px 12px rgba(0,0,0,0.2); }}
    .topbar-logo {{ font-family: 'Playfair Display', serif; font-size: 1.1rem; color: var(--white); letter-spacing: 0.02em; }}
    .topbar-logo span {{ color: var(--gold); }}
    .topbar-actions {{ display: flex; align-items: center; gap: 12px; }}
    .topbar-back {{ display: flex; align-items: center; gap: 6px; font-size: 0.82rem; color: rgba(255,255,255,0.7); transition: color 0.2s; }}
    .topbar-back:hover {{ color: var(--white); }}
    .topbar-submit {{ background: var(--gold); color: var(--espresso); font-size: 0.78rem; font-weight: 700; padding: 6px 14px; border-radius: 50px; letter-spacing: 0.04em; transition: background 0.2s; }}
    .topbar-submit:hover {{ background: #dba832; }}
    .breadcrumb {{ max-width: 860px; margin: 0 auto; padding: 16px 24px 0; display: flex; align-items: center; gap: 6px; font-size: 0.78rem; color: var(--muted); flex-wrap: wrap; }}
    .breadcrumb a:hover {{ color: var(--purple); }}
    .breadcrumb-sep {{ color: var(--border); }}
    .breadcrumb-current {{ color: var(--ink); font-weight: 500; }}
    .hero {{ max-width: 860px; margin: 20px auto 0; padding: 0 24px; }}
    .hero-card {{ background: var(--white); border-radius: 20px; box-shadow: var(--shadow-lg); overflow: visible; border: 1px solid var(--border); }}
    .hero-banner {{ height: 140px; background: linear-gradient(135deg, var(--espresso) 0%, #3d1a6e 50%, #5a2d8a 100%); position: relative; overflow: hidden; border-radius: 20px 20px 0 0; }}
    .hero-banner::before {{ content: ''; position: absolute; inset: 0; background: url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%23ffffff' fill-opacity='0.03'%3E%3Ccircle cx='30' cy='30' r='20'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E"); }}
    .hero-banner-emoji {{ position: absolute; bottom: -8px; right: 24px; font-size: 5rem; opacity: 0.12; line-height: 1; user-select: none; }}
    .hero-body {{ padding: 24px 28px 28px; }}
    .hero-top {{ display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; flex-wrap: wrap; }}
    .hero-icon {{ width: 72px; height: 72px; background: var(--white); border-radius: 16px; display: flex; align-items: center; justify-content: center; font-size: 1.8rem; flex-shrink: 0; margin-top: -36px; border: 4px solid var(--white); box-shadow: var(--shadow-md); position: relative; z-index: 2; overflow: hidden; }}
    .hero-icon img {{ width: 100%; height: 100%; object-fit: contain; padding: 4px; border-radius: 12px; }}
    .hero-badges {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }}
    .badge {{ display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 50px; font-size: 0.72rem; font-weight: 600; letter-spacing: 0.04em; text-transform: uppercase; }}
    .badge-cat {{ background: var(--purple-soft); color: var(--purple); }}
    .badge-local {{ background: var(--gold-light); color: #8a6020; }}
    .badge-member {{ background: #e8f5e9; color: #2e7d32; }}
    .hero-actions {{ display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }}
    .btn {{ display: inline-flex; align-items: center; gap: 7px; padding: 9px 18px; border-radius: 50px; font-size: 0.84rem; font-weight: 600; cursor: pointer; border: none; transition: all 0.2s; font-family: inherit; }}
    .btn-primary {{ background: var(--purple); color: var(--white); box-shadow: 0 2px 8px rgba(123,79,166,0.3); }}
    .btn-primary:hover {{ background: #6a3f96; transform: translateY(-1px); }}
    .btn-ghost {{ background: var(--bg); color: var(--muted); border: 1.5px solid var(--border); }}
    .btn-ghost:hover {{ background: var(--border); color: var(--ink); }}
    .hero-name {{ font-family: 'Playfair Display', serif; font-size: clamp(1.5rem, 4vw, 2rem); font-weight: 700; color: var(--espresso); line-height: 1.2; margin: 14px 0 6px; }}
    .hero-desc {{ font-size: 1rem; color: var(--muted); line-height: 1.65; max-width: 580px; }}
    .layout {{ max-width: 860px; margin: 24px auto 60px; padding: 0 24px; display: grid; grid-template-columns: 1fr 300px; gap: 24px; align-items: start; }}
    @media (max-width: 680px) {{ .layout {{ grid-template-columns: 1fr; }} .topbar-submit {{ display: none; }} }}
    .card {{ background: var(--white); border-radius: var(--radius); border: 1px solid var(--border); box-shadow: var(--shadow-sm); overflow: hidden; margin-bottom: 20px; }}
    .card-header {{ padding: 16px 20px 12px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 8px; }}
    .card-header h2 {{ font-family: 'Playfair Display', serif; font-size: 0.95rem; font-weight: 600; color: var(--espresso); }}
    .card-header-icon {{ width: 28px; height: 28px; background: var(--purple-soft); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 0.85rem; }}
    .card-body {{ padding: 20px; }}
    .info-row {{ display: flex; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--border); align-items: flex-start; }}
    .info-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .info-row:first-child {{ padding-top: 0; }}
    .info-icon {{ width: 34px; height: 34px; background: var(--bg); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 0.9rem; flex-shrink: 0; border: 1px solid var(--border); }}
    .info-label {{ font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 600; margin-bottom: 2px; }}
    .info-value {{ font-size: 0.92rem; color: var(--ink); font-weight: 500; }}
    .info-value a {{ color: var(--purple); }}
    .info-value a:hover {{ text-decoration: underline; }}
    .map-wrap {{ border-radius: var(--radius); overflow: hidden; border: 1px solid var(--border); box-shadow: var(--shadow-sm); margin-bottom: 20px; }}
    .map-wrap iframe {{ display: block; width: 100%; height: 240px; border: none; }}
    .social-row {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .social-btn {{ display: inline-flex; align-items: center; gap: 7px; padding: 8px 16px; border-radius: 8px; font-size: 0.82rem; font-weight: 600; border: 1.5px solid var(--border); color: var(--ink); background: var(--white); transition: all 0.2s; }}
    .social-btn:hover {{ border-color: var(--purple); color: var(--purple); background: var(--purple-soft); }}
    .related-grid {{ display: flex; flex-direction: column; gap: 10px; }}
    .related-item {{ display: flex; align-items: center; gap: 12px; padding: 12px; border-radius: 10px; border: 1px solid var(--border); background: var(--bg); transition: all 0.2s; }}
    .related-item:hover {{ border-color: var(--purple); background: var(--purple-soft); transform: translateX(3px); }}
    .related-emoji {{ width: 38px; height: 38px; background: var(--white); border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.1rem; border: 1px solid var(--border); flex-shrink: 0; }}
    .related-name {{ font-size: 0.88rem; font-weight: 600; color: var(--espresso); line-height: 1.3; }}
    .related-cat {{ font-size: 0.72rem; color: var(--muted); margin-top: 2px; }}
    .update-cta {{ background: linear-gradient(135deg, var(--espresso) 0%, #3d1a6e 100%); border-radius: var(--radius); padding: 20px; text-align: center; margin-bottom: 20px; }}
    .update-cta h3 {{ font-family: 'Playfair Display', serif; color: var(--white); font-size: 0.95rem; margin-bottom: 6px; }}
    .update-cta p {{ font-size: 0.78rem; color: rgba(255,255,255,0.6); margin-bottom: 14px; line-height: 1.5; }}
    .update-cta .btn {{ background: var(--gold); color: var(--espresso); font-size: 0.8rem; }}
    .update-cta .btn:hover {{ background: #dba832; }}
    .share-toast {{ position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%) translateY(80px); background: var(--espresso); color: var(--white); padding: 10px 20px; border-radius: 50px; font-size: 0.84rem; font-weight: 500; box-shadow: var(--shadow-lg); transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1); pointer-events: none; z-index: 999; }}
    .share-toast.show {{ transform: translateX(-50%) translateY(0); }}
    .footer {{ background: var(--espresso); padding: 24px; text-align: center; }}
    .footer-logo {{ font-family: 'Playfair Display', serif; font-size: 1rem; color: var(--white); margin-bottom: 6px; }}
    .footer-logo span {{ color: var(--gold); }}
    .footer-sub {{ font-size: 0.76rem; color: rgba(255,255,255,0.4); }}
    .footer-sub a {{ color: rgba(255,255,255,0.5); }}
    .footer-sub a:hover {{ color: var(--white); }}
  </style>
</head>
<body>

  <nav class="topbar">
    <a class="topbar-logo" href="/">In<span>Macomb</span>IL</a>
    <div class="topbar-actions">
      <a class="topbar-back" href="/">← Back to Directory</a>
      <a class="topbar-submit" href="{FORM_URL}" target="_blank" rel="noopener">✚ Submit a Business</a>
    </div>
  </nav>

  <nav class="breadcrumb" aria-label="Breadcrumb">
    <a href="/">Home</a>
    <span class="breadcrumb-sep">›</span>
    <a href="/categories/{cat_slug}/">{esc(b['category'])}</a>
    <span class="breadcrumb-sep">›</span>
    <span class="breadcrumb-current">{esc(b['name'])}</span>
  </nav>

  <div class="hero">
    <div class="hero-card">
      <div class="hero-banner">
        <div class="hero-banner-emoji">{emoji}</div>
      </div>
      <div class="hero-body">
        <div class="hero-top">
          <div class="hero-icon">
            {logo_html}
          </div>
          <div class="hero-actions">
            <button class="btn btn-ghost" onclick="shareProfile()" aria-label="Share this page">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>
              Share
            </button>
            {call_btn}
          </div>
        </div>
        <div class="hero-badges">
          {badges_html}
        </div>
        <h1 class="hero-name">{esc(b['name'])}</h1>
        <p class="hero-desc">{esc(b.get('description') or '')}</p>
      </div>
    </div>
  </div>

  <div class="layout">
    <div>
      <div class="card">
        <div class="card-header">
          <div class="card-header-icon">📋</div>
          <h2>Business Info</h2>
        </div>
        <div class="card-body">{info_rows}</div>
      </div>
      <div class="card">
        <div class="card-header">
          <div class="card-header-icon">🔗</div>
          <h2>Find Us Online</h2>
        </div>
        <div class="card-body">{social_html}</div>
      </div>
    </div>

    <div>
      {map_section}
      <div class="update-cta">
        <h3>Is this your business?</h3>
        <p>Keep your listing accurate — update hours, add your website, or fix any details for free.</p>
        <a class="btn" href="{FORM_URL}" target="_blank" rel="noopener">✏️ Update This Listing</a>
      </div>
      <div class="card">
        <div class="card-header">
          <div class="card-header-icon">🗂️</div>
          <h2>More {esc(b['category'])}</h2>
        </div>
        <div class="card-body">{related_html}</div>
      </div>
    </div>
  </div>

  <footer class="footer">
    <div class="footer-logo">In<span>Macomb</span>IL</div>
    <div class="footer-sub">
      The community directory for Macomb, Illinois &nbsp;·&nbsp;
      <a href="/">Browse all businesses</a> &nbsp;·&nbsp;
      Managed by <a href="https://www.studio36west.com" target="_blank" rel="noopener">Studio 36 West Digital Marketing</a>
    </div>
  </footer>

  <div class="share-toast" id="shareToast">✅ Link copied to clipboard!</div>

  <script>
    function shareProfile() {{
      const url = window.location.href;
      if (navigator.clipboard) {{
        navigator.clipboard.writeText(url).then(() => showToast());
      }} else {{
        const el = document.createElement('textarea');
        el.value = url;
        document.body.appendChild(el);
        el.select();
        document.execCommand('copy');
        document.body.removeChild(el);
        showToast();
      }}
    }}
    function showToast() {{
      const toast = document.getElementById('shareToast');
      toast.classList.add('show');
      setTimeout(() => toast.classList.remove('show'), 2500);
    }}
  </script>
</body>
</html>'''

# ── Run generator ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description='Generate InMacombIL profile pages')
    parser.add_argument('--json', default='businesses.json')
    parser.add_argument('--out',  default='.')
    args = parser.parse_args()

    with open(args.json) as f:
        businesses = json.load(f)

    out_base = Path(args.out) / 'businesses'
    out_base.mkdir(parents=True, exist_ok=True)

    generated = 0
    errors = []

    for b in businesses:
        slug = b.get('slug')
        if not slug:
            print(f"  ⚠️  Skipping '{b['name']}' — no slug")
            continue
        try:
            folder = out_base / slug
            folder.mkdir(parents=True, exist_ok=True)
            page = build_page(b, businesses)
            (folder / 'index.html').write_text(page, encoding='utf-8')
            generated += 1
            print(f"  ✅ {b['name']}")
        except Exception as e:
            errors.append((b['name'], str(e)))
            print(f"  ❌ {b['name']} — {e}")

    print(f"\n{'='*50}")
    print(f"Generated: {generated} pages")
    if errors:
        print(f"Errors:    {len(errors)}")
        for name, err in errors:
            print(f"  {name}: {err}")
    print(f"\nOutput: {out_base.resolve()}")
    print(f"Upload the entire 'businesses' folder to Netlify alongside index.html")

if __name__ == '__main__':
    main()
