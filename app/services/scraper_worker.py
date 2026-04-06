"""Standalone scraper worker - uses requests + BeautifulSoup (no Playwright needed)."""
import sys
import json
import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime
from urllib.parse import urljoin


def scrape(url: str, max_scrolls: int = 20) -> dict:
    portfolio_data = {
        "name": "", "title": "", "about": "", "skills": [],
        "projects": [], "experience": [], "education": [],
        "social_links": {"github": "", "linkedin": "", "twitter": "", "other": []},
        "contact": {}, "scraped_at": datetime.now().isoformat(), "source_url": url
    }

    def clean_text(text):
        if not text:
            return ""
        return re.sub(r'\s+', ' ', text).strip()

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    response = requests.get(url, headers=headers, timeout=30, verify=True)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "lxml")

    # Extract name
    for sel in ["h1", ".name", ".hero h1", "#hero h1", "header h1"]:
        elem = soup.select_one(sel)
        if elem:
            t = clean_text(elem.get_text())
            if t and len(t) < 50:
                portfolio_data["name"] = t
                break
    if not portfolio_data["name"]:
        title = soup.find("title")
        if title:
            portfolio_data["name"] = clean_text(title.get_text().split("|")[0].split("-")[0])

    # Extract title
    for sel in [".subtitle", ".tagline", ".hero p", "header p"]:
        elem = soup.select_one(sel)
        if elem:
            t = clean_text(elem.get_text())
            if 5 < len(t) < 150:
                portfolio_data["title"] = t
                break

    # Extract about
    for section in soup.find_all(["section", "div"], class_=True):
        classes = " ".join(section.get("class", [])).lower()
        if any(kw in classes for kw in ["about", "bio"]):
            texts = [clean_text(p.get_text()) for p in section.find_all("p")]
            about = " ".join([t for t in texts if t])
            if about:
                portfolio_data["about"] = about
                break

    # Extract skills
    for section in soup.find_all(["section", "div"], class_=True):
        classes = " ".join(section.get("class", [])).lower()
        if any(kw in classes for kw in ["skill", "tech", "stack"]):
            skills = []
            for item in section.find_all(["li", "span", "a"]):
                t = clean_text(item.get_text())
                if 1 < len(t) < 40:
                    skills.extend([s.strip() for s in t.split(",") if s.strip()])
            if skills:
                portfolio_data["skills"] = list(dict.fromkeys(skills))
                break

    # Extract projects
    for section in soup.find_all(["section", "div"], class_=True):
        classes = " ".join(section.get("class", [])).lower()
        if any(kw in classes for kw in ["project", "portfolio", "work"]):
            for card in section.find_all(["article", "div", "li"])[:20]:
                proj = {"title": "", "description": "", "tech": [], "link": "", "image": ""}
                title_elem = card.find(["h1", "h2", "h3", "h4", "a"])
                if title_elem:
                    proj["title"] = clean_text(title_elem.get_text())
                link_elem = card.find("a", href=True)
                if link_elem:
                    proj["link"] = urljoin(url, link_elem["href"]) if link_elem["href"].startswith("/") else link_elem["href"]
                desc = card.find("p")
                if desc:
                    proj["description"] = clean_text(desc.get_text())
                img = card.find("img")
                if img:
                    src = img.get("src") or img.get("data-src")
                    if src:
                        proj["image"] = urljoin(url, src)
                for tag in card.find_all(["span", "a"], class_=lambda x: x and any(k in x.lower() for k in ["tag", "tech", "badge"])):
                    t = clean_text(tag.get_text())
                    if 1 < len(t) < 30:
                        proj["tech"].append(t)
                if proj["title"]:
                    portfolio_data["projects"].append(proj)
            break

    # Extract experience
    for section in soup.find_all(["section", "div"], class_=True):
        classes = " ".join(section.get("class", [])).lower()
        if any(kw in classes for kw in ["experience", "work", "career"]):
            for item in section.find_all(["div", "article"])[:15]:
                headings = item.find_all(["h1", "h2", "h3", "h4"])
                exp = {"title": "", "company": "", "duration": "", "description": "", "location": ""}
                if headings:
                    exp["title"] = clean_text(headings[0].get_text())
                    if len(headings) > 1:
                        exp["company"] = clean_text(headings[1].get_text())
                if exp["title"] or exp["company"]:
                    portfolio_data["experience"].append(exp)
            break

    # Extract education
    for section in soup.find_all(["section", "div"], class_=True):
        classes = " ".join(section.get("class", [])).lower()
        if any(kw in classes for kw in ["education", "academic"]):
            for item in section.find_all(["div", "article"])[:10]:
                headings = item.find_all(["h1", "h2", "h3", "h4"])
                edu = {"degree": "", "institution": "", "year": "", "description": ""}
                if headings:
                    edu["degree"] = clean_text(headings[0].get_text())
                    if len(headings) > 1:
                        edu["institution"] = clean_text(headings[1].get_text())
                if edu["degree"] or edu["institution"]:
                    portfolio_data["education"].append(edu)
            break

    # Social links
    for link in soup.find_all("a", href=True):
        href = link["href"]
        if "github.com" in href:
            portfolio_data["social_links"]["github"] = href
        elif "linkedin.com" in href:
            portfolio_data["social_links"]["linkedin"] = href
        elif "twitter.com" in href or "x.com" in href:
            portfolio_data["social_links"]["twitter"] = href
        elif any(p in href.lower() for p in ["stackoverflow", "medium", "dev.to"]):
            if href not in portfolio_data["social_links"]["other"]:
                portfolio_data["social_links"]["other"].append(href)

    # Contact
    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', soup.get_text())
    if email_match:
        portfolio_data["contact"]["email"] = email_match.group()
    mailto = soup.find("a", href=lambda x: x and x.startswith("mailto:"))
    if mailto:
        portfolio_data["contact"]["email"] = mailto["href"].replace("mailto:", "")

    return portfolio_data


if __name__ == "__main__":
    url = sys.argv[1]
    max_scrolls = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    result = scrape(url, max_scrolls)
    print(json.dumps(result, indent=2, ensure_ascii=False))