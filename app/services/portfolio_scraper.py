import asyncio
import re
import json
import sys
from typing import Dict, List, Optional
from datetime import datetime
from urllib.parse import urljoin
from concurrent.futures import ThreadPoolExecutor

from playwright.sync_api import sync_playwright, Page
from bs4 import BeautifulSoup

# Fix Windows ProactorEventLoop not supporting subprocess
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


class PortfolioScraper:
    """Production-ready portfolio website scraper using Playwright (sync API for Windows compatibility)."""

    def __init__(self):
        self.portfolio_data = {
            "name": "",
            "title": "",
            "about": "",
            "skills": [],
            "projects": [],
            "experience": [],
            "education": [],
            "social_links": {
                "github": "",
                "linkedin": "",
                "twitter": "",
                "other": []
            },
            "contact": {},
            "scraped_at": "",
            "source_url": ""
        }

    async def scrape(self, url: str, wait_time: int = 5, max_scrolls: int = 20) -> Dict:
        """Main scraping method - runs sync Playwright in thread pool for Windows compatibility."""
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor() as executor:
            result = await loop.run_in_executor(
                executor, self._scrape_sync, url, max_scrolls
            )
        return result

    def _scrape_sync(self, url: str, max_scrolls: int) -> Dict:
        """Synchronous scraping logic using Playwright sync API."""
        # Must set event loop policy in each thread on Windows
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

        self.portfolio_data["source_url"] = url
        self.portfolio_data["scraped_at"] = datetime.now().isoformat()

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            )
            page = context.new_page()

            try:
                page.goto(url, wait_until="networkidle", timeout=60000)
                page.wait_for_timeout(2000)

                self._scroll_page(page, max_scrolls)
                page.wait_for_timeout(1000)

                content = page.content()
                soup = BeautifulSoup(content, "lxml")

                self._extract_name_and_title(soup, url)
                self._extract_about(soup)
                self._extract_skills(soup)
                self._extract_projects(soup, url)
                self._extract_experience(soup)
                self._extract_education(soup)
                self._extract_social_links(soup)
                self._extract_contact(soup)

                self._clean_data()

            except Exception as e:
                print(f"Scraping error: {str(e)}")
                raise
            finally:
                browser.close()

        return self.portfolio_data

    def _scroll_page(self, page: Page, max_scrolls: int):
        """Scroll page to load lazy content and handle infinite scroll."""
        scroll_count = 0
        previous_height = 0

        while scroll_count < max_scrolls:
            current_height = page.evaluate("document.body.scrollHeight")

            if current_height == previous_height:
                page.wait_for_timeout(1500)
                new_height = page.evaluate("document.body.scrollHeight")
                if new_height == current_height:
                    break

            page.evaluate("window.scrollBy(0, 500)")
            page.wait_for_timeout(300)
            previous_height = current_height
            scroll_count += 1

        page.evaluate("window.scrollTo(0, 0)")

    def _extract_name_and_title(self, soup: BeautifulSoup, url: str):
        """Extract name and title from the page."""
        selectors_name = [
            "h1", ".name", ".hero h1", "#hero h1", ".header h1",
            "[data-testid='hero-heading']", ".intro h1", "header h1",
            ".profile-name", ".person-name"
        ]

        for selector in selectors_name:
            elem = soup.select_one(selector)
            if elem:
                text = self._clean_text(elem.get_text())
                if text and len(text) < 50:
                    self.portfolio_data["name"] = text
                    break

        if not self.portfolio_data["name"]:
            title_tag = soup.find("title")
            if title_tag:
                text = self._clean_text(title_tag.get_text())
                parts = text.split("|") if "|" in text else text.split("-")
                self.portfolio_data["name"] = self._clean_text(parts[0]) if parts else text

        selectors_title = [
            ".title", ".subtitle", ".hero .subtitle", ".tagline",
            ".role", ".position", ".hero p", ".intro p",
            "header p", ".profile-title"
        ]

        for selector in selectors_title:
            elem = soup.select_one(selector)
            if elem:
                text = self._clean_text(elem.get_text())
                if text and 5 < len(text) < 150:
                    self.portfolio_data["title"] = text
                    break

    def _extract_about(self, soup: BeautifulSoup):
        """Extract about/description section."""
        about_keywords = ["about", "bio", "summary", "who i am", "about me"]

        for section in soup.find_all(["section", "div"], class_=True):
            classes = " ".join(section.get("class", [])).lower()
            if any(kw in classes for kw in about_keywords):
                paragraphs = section.find_all("p")
                texts = [self._clean_text(p.get_text()) for p in paragraphs]
                about_text = " ".join([t for t in texts if t])
                if about_text:
                    self.portfolio_data["about"] = about_text
                    return

        about_section = soup.find(id=lambda x: x and "about" in x.lower())
        if about_section:
            paragraphs = about_section.find_all("p")
            texts = [self._clean_text(p.get_text()) for p in paragraphs]
            about_text = " ".join([t for t in texts if t])
            if about_text:
                self.portfolio_data["about"] = about_text
                return

        hero_p = soup.select_one(".hero p, #hero p, header p")
        if hero_p:
            text = self._clean_text(hero_p.get_text())
            if len(text) > 30:
                self.portfolio_data["about"] = text

    def _extract_skills(self, soup: BeautifulSoup):
        """Extract skills/technologies section."""
        skill_keywords = ["skill", "tech", "technology", "tool", "stack", "expertise", "proficient"]

        for section in soup.find_all(["section", "div"], class_=True):
            classes = " ".join(section.get("class", [])).lower()
            if any(kw in classes for kw in skill_keywords):
                items = section.find_all(["li", "span", "a", "div", "p"])
                skills = []
                for item in items:
                    text = self._clean_text(item.get_text())
                    if text and 1 < len(text) < 40:
                        skills.extend([s.strip() for s in text.split(",") if s.strip()])

                if skills:
                    self.portfolio_data["skills"] = list(dict.fromkeys(skills))
                    return

        skill_section = soup.find(id=lambda x: x and "skill" in x.lower())
        if skill_section:
            items = skill_section.find_all(["li", "span", "a", "div"])
            skills = []
            for item in items:
                text = self._clean_text(item.get_text())
                if text and 1 < len(text) < 40:
                    skills.extend([s.strip() for s in text.split(",") if s.strip()])
            if skills:
                self.portfolio_data["skills"] = list(dict.fromkeys(skills))

    def _extract_projects(self, soup: BeautifulSoup, base_url: str):
        """Extract projects/portfolio items."""
        project_keywords = ["project", "portfolio", "work", "case-study", "showcase", "app"]

        projects_section = None
        for section in soup.find_all(["section", "div"], class_=True):
            classes = " ".join(section.get("class", [])).lower()
            if any(kw in classes for kw in project_keywords):
                projects_section = section
                break

        if not projects_section:
            projects_section = soup.find(id=lambda x: x and any(kw in x.lower() for kw in project_keywords))

        if projects_section:
            project_cards = projects_section.find_all(
                ["article", "div"],
                class_=lambda x: x and any(kw in x.lower() for kw in ["card", "item", "entry", "project"])
            )

            if not project_cards:
                project_cards = projects_section.find_all(["article", "div", "li"])

            for card in project_cards[:20]:
                project = self._parse_project_card(card, base_url)
                if project and project["title"]:
                    self.portfolio_data["projects"].append(project)

        if not self.portfolio_data["projects"]:
            cards = soup.select(".card, .project-card, .portfolio-item, .work-item")
            for card in cards[:20]:
                project = self._parse_project_card(card, base_url)
                if project and project["title"]:
                    self.portfolio_data["projects"].append(project)

    def _parse_project_card(self, card, base_url: str) -> Optional[Dict]:
        """Parse a single project card element."""
        project = {"title": "", "description": "", "tech": [], "link": "", "image": ""}

        title_elem = card.find(["h1", "h2", "h3", "h4", "a"], class_=True)
        if not title_elem:
            title_elem = card.find(["h1", "h2", "h3", "h4"])
        if title_elem:
            project["title"] = self._clean_text(title_elem.get_text())

        link_elem = card.find("a", href=True)
        if link_elem:
            href = link_elem["href"]
            project["link"] = urljoin(base_url, href) if href.startswith("/") else href

        desc_elem = card.find("p")
        if desc_elem:
            project["description"] = self._clean_text(desc_elem.get_text())

        img_elem = card.find("img")
        if img_elem:
            src = img_elem.get("src") or img_elem.get("data-src") or img_elem.get("data-lazy-src")
            if src:
                project["image"] = urljoin(base_url, src)

        tech_tags = card.find_all(["span", "a"], class_=lambda x: x and any(
            kw in x.lower() for kw in ["tag", "tech", "badge", "label"]
        ))
        for tag in tech_tags:
            tech = self._clean_text(tag.get_text())
            if tech and 1 < len(tech) < 30:
                project["tech"].append(tech)

        return project

    def _extract_experience(self, soup: BeautifulSoup):
        """Extract work experience section."""
        exp_keywords = ["experience", "work", "career", "employment", "job", "resume"]

        exp_section = None
        for section in soup.find_all(["section", "div"], class_=True):
            classes = " ".join(section.get("class", [])).lower()
            if any(kw in classes for kw in exp_keywords):
                exp_section = section
                break

        if not exp_section:
            exp_section = soup.find(id=lambda x: x and any(kw in x.lower() for kw in exp_keywords))

        if exp_section:
            items = exp_section.find_all(["div", "article", "li"], class_=True)
            if not items:
                items = exp_section.find_all(["div", "article", "li"])

            for item in items[:15]:
                exp = self._parse_experience_item(item)
                if exp and (exp["title"] or exp["company"]):
                    self.portfolio_data["experience"].append(exp)

    def _parse_experience_item(self, item) -> Optional[Dict]:
        """Parse a single experience item."""
        exp = {"title": "", "company": "", "duration": "", "description": "", "location": ""}

        headings = item.find_all(["h1", "h2", "h3", "h4", "h5"])
        if headings:
            exp["title"] = self._clean_text(headings[0].get_text())
            if len(headings) > 1:
                exp["company"] = self._clean_text(headings[1].get_text())

        date_elem = item.find(["time", "span", "p"], class_=lambda x: x and any(
            kw in x.lower() for kw in ["date", "time", "duration", "period"]
        ))
        if date_elem:
            exp["duration"] = self._clean_text(date_elem.get_text())

        desc_elem = item.find("p")
        if desc_elem:
            text = self._clean_text(desc_elem.get_text())
            if text != exp["title"] and text != exp["company"] and text != exp["duration"]:
                exp["description"] = text

        return exp

    def _extract_education(self, soup: BeautifulSoup):
        """Extract education section."""
        edu_keywords = ["education", "academic", "qualification", "degree", "university", "school", "college"]

        edu_section = None
        for section in soup.find_all(["section", "div"], class_=True):
            classes = " ".join(section.get("class", [])).lower()
            if any(kw in classes for kw in edu_keywords):
                edu_section = section
                break

        if not edu_section:
            edu_section = soup.find(id=lambda x: x and any(kw in x.lower() for kw in edu_keywords))

        if edu_section:
            items = edu_section.find_all(["div", "article", "li"])
            for item in items[:10]:
                edu = self._parse_education_item(item)
                if edu and (edu["degree"] or edu["institution"]):
                    self.portfolio_data["education"].append(edu)

    def _parse_education_item(self, item) -> Optional[Dict]:
        """Parse a single education item."""
        edu = {"degree": "", "institution": "", "year": "", "description": ""}

        headings = item.find_all(["h1", "h2", "h3", "h4", "h5"])
        if headings:
            edu["degree"] = self._clean_text(headings[0].get_text())
            if len(headings) > 1:
                edu["institution"] = self._clean_text(headings[1].get_text())

        date_elem = item.find(["time", "span"], class_=lambda x: x and any(
            kw in x.lower() for kw in ["date", "year", "time", "graduation"]
        ))
        if date_elem:
            edu["year"] = self._clean_text(date_elem.get_text())

        return edu

    def _extract_social_links(self, soup: BeautifulSoup):
        """Extract social media links."""
        links = soup.find_all("a", href=True)

        for link in links:
            href = link["href"]
            text = self._clean_text(link.get_text()).lower()

            if "github.com" in href:
                self.portfolio_data["social_links"]["github"] = href
            elif "linkedin.com" in href:
                self.portfolio_data["social_links"]["linkedin"] = href
            elif "twitter.com" in href or "x.com" in href:
                self.portfolio_data["social_links"]["twitter"] = href
            elif any(platform in href.lower() for platform in [
                "stackoverflow", "medium", "dev.to", "codepen",
                "gitlab", "bitbucket", "dribbble", "behance"
            ]):
                if href not in self.portfolio_data["social_links"]["other"]:
                    self.portfolio_data["social_links"]["other"].append(href)

    def _extract_contact(self, soup: BeautifulSoup):
        """Extract contact information."""
        contact_section = soup.find(id=lambda x: x and "contact" in x.lower())
        if not contact_section:
            contact_section = soup.find("section", class_=lambda x: x and "contact" in x.lower())

        if contact_section:
            email_elem = contact_section.find("a", href=lambda x: x and x.startswith("mailto:"))
            if email_elem:
                self.portfolio_data["contact"]["email"] = email_elem["href"].replace("mailto:", "")

            phone_elem = contact_section.find("a", href=lambda x: x and x.startswith("tel:"))
            if phone_elem:
                self.portfolio_data["contact"]["phone"] = phone_elem["href"].replace("tel:", "")

        email_pattern = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
        emails = email_pattern.findall(soup.get_text())
        if emails and "email" not in self.portfolio_data["contact"]:
            self.portfolio_data["contact"]["email"] = emails[0]

        if not self.portfolio_data["contact"].get("email"):
            mailto_links = soup.find_all("a", href=lambda x: x and x.startswith("mailto:"))
            if mailto_links:
                self.portfolio_data["contact"]["email"] = mailto_links[0]["href"].replace("mailto:", "")

        location_elem = soup.find(id=lambda x: x and "location" in x.lower())
        if location_elem:
            self.portfolio_data["contact"]["location"] = self._clean_text(location_elem.get_text())

    def _clean_data(self):
        """Remove duplicates and clean up data."""
        self.portfolio_data["skills"] = list(dict.fromkeys(self.portfolio_data["skills"]))

        seen_projects = set()
        unique_projects = []
        for proj in self.portfolio_data["projects"]:
            key = proj["title"].lower().strip()
            if key and key not in seen_projects:
                seen_projects.add(key)
                unique_projects.append(proj)
        self.portfolio_data["projects"] = unique_projects

        self.portfolio_data["social_links"]["other"] = list(
            dict.fromkeys(self.portfolio_data["social_links"]["other"])
        )

    @staticmethod
    def _clean_text(text: str) -> str:
        """Clean and normalize text."""
        if not text:
            return ""
        text = re.sub(r'\s+', ' ', text).strip()
        text = text.replace('\n', ' ').replace('\r', '')
        return text