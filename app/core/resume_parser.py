import re
import os
from pathlib import Path


def _common_skills_list() -> list[str]:
    return [
        "Python", "Java", "JavaScript", "TypeScript", "C++", "C#", "Go", "Rust",
        "Swift", "Kotlin", "PHP", "Ruby", "Scala", "R", "MATLAB", "Perl", "Lua",
        "Dart", "Elixir", "Haskell", "Clojure", "Groovy", "Shell", "Bash", "SQL",
        "NoSQL", "HTML", "CSS", "Sass", "Less",
        "React", "Angular", "Vue", "Svelte", "jQuery", "Bootstrap", "Tailwind",
        "Django", "Flask", "FastAPI", "Spring", "Spring Boot", ".NET", "ASP.NET",
        "Express", "Next.js", "Nuxt.js", "Node.js", "Deno", "Electron",
        "PyTorch", "TensorFlow", "Keras", "Scikit-learn", "Pandas", "NumPy",
        "OpenCV", "NLTK", "LangChain", "LLM", "RAG",
        "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Cassandra",
        "DynamoDB", "Elasticsearch", "MariaDB", "Firebase", "Supabase",
        "AWS", "Azure", "GCP", "Google Cloud", "Docker", "Kubernetes",
        "Terraform", "Ansible", "Jenkins", "GitHub Actions", "CircleCI",
        "GitLab CI", "CI/CD", "Helm", "Prometheus", "Grafana",
        "Git", "GitHub", "GitLab", "Bitbucket", "SVN",
        "Linux", "Unix", "Windows", "macOS",
        "REST", "GraphQL", "gRPC", "WebSocket", "OAuth", "JWT",
        "Agile", "Scrum", "Kanban", "Jira", "Confluence", "Trello",
        "Leadership", "Communication", "Teamwork", "Problem Solving",
        "Critical Thinking", "Project Management", "Mentoring",
        "Machine Learning", "Deep Learning", "Data Science", "Data Engineering",
        "Data Analysis", "Data Visualization", "Tableau", "Power BI",
        "NLP", "Computer Vision", "Generative AI", "AI",
        "React Native", "Flutter", "Android", "iOS",
        "Selenium", "Cypress", "Playwright", "Jest", "Mocha", "Chai",
        "Pytest", "Unit Testing", "TDD", "BDD",
        "RabbitMQ", "Kafka", "Nginx", "Apache", "Traefik",
        "Microservices", "Serverless", "Lambda", "S3", "EC2", "RDS",
        "SOAP", "XML", "JSON", "YAML", "TOML",
        "REST API", "API Design", "OpenAPI", "Swagger",
        "Postman", "Insomnia", "Figma", "Sketch", "Adobe XD",
        "Webpack", "Vite", "Babel", "ESLint", "Prettier",
        "NPM", "Yarn", "pnpm", "Maven", "Gradle", "Poetry", "Pip",
        "Monitoring", "Observability", "Datadog", "New Relic",
        "Security", "Cybersecurity", "Penetration Testing", "DevSecOps",
        "Blockchain", "Solidity", "Web3", "Smart Contracts",
        "Salesforce", "SAP", "Oracle", "HubSpot",
        "Excel", "Word", "PowerPoint", "Outlook", "SharePoint",
        "Photoshop", "Illustrator", "InDesign",
        "Spanish", "French", "German", "Mandarin", "Japanese",
    ]


_SKILLS_LOWER = {s.lower() for s in _common_skills_list()}


def _extract_phone(text: str) -> str:
    """Extract a phone number, preferring contact/header lines over body text."""
    year_range = re.compile(r"^\d{4}\s*[-–—]\s*\d{4}$")
    patterns = [
        re.compile(r"\(\d{3}\)\s*\d{3}[-.\s]?\d{4}"),
        re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}"),
    ]
    header = "\n".join(text.split("\n")[:6])
    for chunk in (header, text):
        for pattern in patterns:
            for match in pattern.finditer(chunk):
                candidate = match.group(0).strip()
                if year_range.match(candidate):
                    continue
                if sum(c.isdigit() for c in candidate) >= 10:
                    return candidate
    return ""


def _parse_skills_from_section(block: str) -> list[str]:
    """Parse skill labels from a skills/competencies section block."""
    skills: list[str] = []
    for line in block.split("\n"):
        line = line.strip()
        if not line:
            continue
        if re.match(
            r"^(RELEVANT|ADDITIONAL|PROFESSIONAL|WORK|EMPLOYMENT)\b",
            line,
            re.IGNORECASE,
        ):
            break
        if ":" in line:
            label = line.split(":", 1)[0].strip()
            if label and len(label) <= 80:
                skills.append(label)
            continue
        bullet = re.sub(r"^[-•*·▪]\s*", "", line)
        if bullet != line and bullet:
            label = bullet.split(":", 1)[0].strip()
            if label and len(label) <= 80:
                skills.append(label)
    return skills


def extract_skills_from_text(text: str) -> list[str]:
    for section_name in ("skills", "competenc", "technical"):
        block = _parse_section(text, section_name)
        if block:
            section_skills = _parse_skills_from_section(block)
            if section_skills:
                return section_skills

    found = []
    for skill in _common_skills_list():
        if len(skill) <= 2:
            continue
        pattern = re.compile(r"\b" + re.escape(skill) + r"\b", re.IGNORECASE)
        if pattern.search(text):
            found.append(skill)
    return sorted(set(found), key=lambda s: s.lower())


_SECTION_HEADERS = re.compile(
    r"(^|\n)\s*("
    r"RELEVANT\s+EXPERIENCE|ADDITIONAL\s+EXPERIENCE|PROFESSIONAL\s+EXPERIENCE"
    r"|WORK\s*HISTORY|EMPLOYMENT|EXPERIENCE"
    r"|EDUCATION|ACADEMIC(?:\s+BACKGROUND)?"
    r"|CORE\s+COMPETENCIES|TECHNICAL\s+SKILLS|SKILLS"
    r"|CERTIFICATIONS|CERTIFICATION|LICENSES"
    r"|PROJECTS|PROJECT"
    r"|SUMMARY|PROFILE|OBJECTIVE"
    r"|PUBLICATIONS|AWARDS|HONORS|ADDITIONAL\s+NOTES"
    r"|LANGUAGES|INTERESTS"
    r")\s*[:\-]?\s*(\n|$)",
    re.IGNORECASE,
)


def _parse_section(text: str, section_name: str) -> str:
    matches = list(_SECTION_HEADERS.finditer(text))
    target = None
    next_start = len(text)
    needle = section_name.lower()
    for m in matches:
        header = m.group(2).strip().lower()
        if needle in header:
            target = m
            break
    if target is None:
        return ""
    for m in matches:
        if m.start() > target.end():
            next_start = m.start()
            break
    start = target.end()
    return text[start:next_start].strip()


def _parse_experience_lines(block: str) -> list[dict]:
    entries = []
    raw_blocks = re.split(r"\n\s*\n", block.strip())
    for rb in raw_blocks:
        lines = [l.strip() for l in rb.strip().split("\n") if l.strip()]
        if not lines:
            continue
        entry: dict = {"title": "", "company": "", "dates": "", "description": ""}
        entry["title"] = lines[0]
        if len(lines) > 1:
            second = lines[1]
            date_pat = re.search(
                r"(\d{4}\s*[-–—to]+\s*\d{4}|"
                r"\d{4}\s*[-–—to]+\s*(Present|Current|Now)|"
                r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s*\d{4}.*)"
                r"",
                second,
                re.IGNORECASE,
            )
            if date_pat:
                entry["dates"] = date_pat.group(0).strip()
                rest = date_pat.string[: date_pat.start()] + date_pat.string[date_pat.end() :]
                entry["company"] = rest.strip(" \t,;–—|")
            else:
                entry["company"] = second
        if len(lines) > 2:
            entry["description"] = "\n".join(lines[2:])
        entries.append(entry)
    return entries


def _parse_education_lines(block: str) -> list[dict]:
    entries = []
    raw_blocks = re.split(r"\n\s*\n", block.strip())
    for rb in raw_blocks:
        lines = [l.strip() for l in rb.strip().split("\n") if l.strip()]
        if not lines:
            continue
        entry: dict = {"degree": "", "institution": "", "year": ""}
        year_pat = re.search(r"(\d{4})\s*[-–—]?\s*(\d{4}|Present)?", lines[0])
        if year_pat:
            entry["year"] = year_pat.group(0).strip()
        entry["degree"] = lines[0] if not entry["year"] else lines[0]
        if len(lines) > 1:
            entry["institution"] = lines[1]
        if entry["year"] and entry["degree"] == entry["year"]:
            entry["degree"] = ""
        entries.append(entry)
    return entries


def parse_resume(filepath: str) -> dict:
    filepath = str(filepath)
    ext = Path(filepath).suffix.lower()

    raw_text = ""

    if ext == ".pdf":
        import pdfplumber

        with pdfplumber.open(filepath) as pdf:
            raw_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    elif ext == ".docx":
        import docx

        doc = docx.Document(filepath)
        raw_text = "\n".join(p.text for p in doc.paragraphs)
    else:
        with open(filepath, encoding="utf-8", errors="replace") as fh:
            raw_text = fh.read()

    lines = [l.strip() for l in raw_text.split("\n") if l.strip()]
    name = lines[0] if lines else ""

    email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw_text)
    email = email_match.group(0) if email_match else ""

    phone = _extract_phone(raw_text)

    skills = extract_skills_from_text(raw_text)

    exp_block = _parse_section(raw_text, "experience")
    experience = _parse_experience_lines(exp_block) if exp_block else []

    edu_block = _parse_section(raw_text, "education")
    education = _parse_education_lines(edu_block) if edu_block else []

    return {
        "name": name,
        "email": email,
        "phone": phone,
        "skills": skills,
        "experience": experience,
        "education": education,
        "raw_text": raw_text,
    }
