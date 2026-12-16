import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

# Flux RSS publics de bons plans / tech / conso (faciles à modifier ou compléter)
RSS_FEEDS = [
    "https://feeds.feedburner.com/TheVerge",
    "https://www.frandroid.com/feed",
    "https://www.lesnumeriques.com/rss.xml",
]

ALLOWED_CATS = {
    "hightech": "High-Tech & Gaming",
    "electromenager": "Électroménager",
    "maison": "Maison & Bricolage",
    "mode": "Mode & Vêtements",
}


def fetch_rss_items(limit_per_feed=8):
    collected = []
    headers = {"User-Agent": "DealPulseBot/1.0"}
    for url in RSS_FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            count = 0
            for item in root.findall(".//item"):
                title_el = item.find("title")
                link_el = item.find("link")
                desc_el = item.find("description")
                title = (title_el.text or "").strip() if title_el is not None else ""
                link = (link_el.text or "").strip() if link_el is not None else ""
                desc = (desc_el.text or "").strip() if desc_el is not None else ""
                desc_clean = re.sub(r"<[^>]+>", " ", desc)
                desc_clean = re.sub(r"\s+", " ", desc_clean).strip()[:220]
                if title and link.startswith(("http://", "https://")):
                    collected.append({
                        "title": title,
                        "url": link,
                        "summary": desc_clean,
                    })
                    count += 1
                    if count >= limit_per_feed:
                        break
        except Exception as e:
            print(f"Erreur sur le flux {url}: {e}")
    return collected


def call_gemini(raw_items, api_key):
    prompt = f"""
Tu es un assistant qui sélectionne et classe des bons plans / promos / produits pour un site de deals.
Voici une liste d'articles bruts récupérés via RSS :
{json.dumps(raw_items, ensure_ascii=False)}

Ta mission :
1. Garde au maximum 12 éléments pertinents (bons plans, promos, remises, produits intéressants).
2. Pour chaque élément gardé, renvoie un objet avec :
   - "cat": une des clés exactes suivantes : "hightech", "electromenager", "maison", "mode"
   - "catText": le libellé exact correspondant :
       * "hightech" -> "High-Tech & Gaming"
       * "electromenager" -> "Électroménager"
       * "maison" -> "Maison & Bricolage"
       * "mode" -> "Mode & Vêtements"
   - "title": un titre court et clair en français
   - "now": le prix ou la mention de promo (ex: "299 €", "-30 %", ou "Voir l'offre" si aucun prix n'est précisé)
   - "old": ancien prix si connu (ex: "399 €"), sinon ""
   - "url": l'URL exacte fournie dans les données brutes

Réponds UNIQUEMENT avec un JSON valide de la forme :
{{"deals": [ ... ]}}
Sans texte avant ni après, sans balises ```json.
"""

    endpoint = (
        "[https://generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/)"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
    text = re.sub(r"^```json\s*|\s*```$", "", text).strip()
    parsed = json.loads(text)
    raw_deals = parsed.get("deals", []) if isinstance(parsed, dict) else []

    cleaned = []
    for d in raw_deals:
        if not isinstance(d, dict):
            continue
        cat = str(d.get("cat", "")).strip()
        if cat not in ALLOWED_CATS:
            continue
        url = str(d.get("url", "")).strip()
        if not url.startswith(("http://", "https://")):
            continue
        title = str(d.get("title", "")).strip()
        if not title:
            continue
        now_price = str(d.get("now", "")).strip() or "Voir l'offre"
        old_price = str(d.get("old", "")).strip()
        cleaned.append({
            "cat": cat,
            "catText": ALLOWED_CATS[cat],
            "title": title,
            "now": now_price,
            "old": old_price,
            "url": url,
        })
    return cleaned


def main():
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("Variable d'environnement GEMINI_API_KEY manquante.")

    raw_items = fetch_rss_items()
    deals = call_gemini(raw_items, api_key) if raw_items else []

    output = {
        "updated": datetime.now(timezone.utc).strftime("%d/%m/%Y à %H:%M UTC"),
        "deals": deals,
    }
    with open("deals.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"Mise à jour terminée : {len(deals)} deals enregistrés.")


if __name__ == "__main__":
    main()
