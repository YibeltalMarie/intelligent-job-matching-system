"""Synthetic CVs and vacancies for development, demos and benchmarks.

Every generated record stores its role in ``meta["role"]`` so a silver
standard relevance label can be derived for pipeline testing (same role =
2, related role = 1, otherwise 0). Real evaluation must use human labels.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

ROLES: dict[str, dict] = {
    "python_backend": {
        "titles": ["Backend Engineer (Python)", "Python Developer", "Django Developer"],
        "core": ["python", "django", "postgresql", "rest_api"],
        "extra": ["fastapi", "flask", "django_rest", "docker", "redis", "git", "unit_testing", "linux", "aws"],
    },
    "java_backend": {
        "titles": ["Java Backend Developer", "Spring Boot Engineer", "Software Engineer (Java)"],
        "core": ["java", "spring_boot", "sql", "rest_api"],
        "extra": ["spring", "hibernate", "mysql", "microservices", "kafka", "docker", "unit_testing", "git", "oop"],
    },
    "frontend": {
        "titles": ["Frontend Developer", "React Developer", "UI Engineer"],
        "core": ["javascript", "react", "html", "css"],
        "extra": ["typescript", "redux", "nextjs", "tailwind", "sass", "webpack", "figma", "unit_testing", "git"],
    },
    "fullstack_js": {
        "titles": ["Full Stack Developer (MERN)", "Full Stack JavaScript Engineer"],
        "core": ["javascript", "nodejs", "react", "mongodb"],
        "extra": ["express", "typescript", "nestjs", "rest_api", "docker", "graphql", "git", "redis"],
    },
    "mobile": {
        "titles": ["Mobile Developer", "Flutter Developer", "Android Engineer"],
        "core": ["flutter", "dart", "android"],
        "extra": ["kotlin", "java", "react_native", "ios", "swift", "rest_api", "git", "figma", "jetpack_compose"],
    },
    "data_analyst": {
        "titles": ["Data Analyst", "Business Intelligence Analyst"],
        "core": ["sql", "excel", "data_analysis", "power_bi"],
        "extra": ["python", "pandas", "tableau", "statistics", "r", "postgresql", "etl"],
    },
    "data_scientist": {
        "titles": ["Data Scientist", "Machine Learning Engineer", "AI Engineer"],
        "core": ["python", "machine_learning", "pandas", "scikit_learn"],
        "extra": [
            "deep_learning",
            "pytorch",
            "tensorflow",
            "nlp",
            "numpy",
            "statistics",
            "sql",
            "llm",
            "transformers",
            "mlops",
            "computer_vision",
        ],
    },
    "devops": {
        "titles": ["DevOps Engineer", "Site Reliability Engineer", "Cloud Engineer"],
        "core": ["docker", "kubernetes", "linux", "ci_cd"],
        "extra": ["aws", "terraform", "ansible", "bash", "prometheus", "nginx", "azure", "gcp", "python", "git"],
    },
    "data_engineer": {
        "titles": ["Data Engineer", "Big Data Engineer"],
        "core": ["python", "sql", "spark", "etl"],
        "extra": ["airflow", "kafka", "hadoop", "postgresql", "aws", "docker", "scala", "cassandra"],
    },
}

RELATED_ROLES = {
    "python_backend": {"java_backend", "fullstack_js", "data_engineer", "devops"},
    "java_backend": {"python_backend", "fullstack_js"},
    "frontend": {"fullstack_js", "mobile"},
    "fullstack_js": {"frontend", "python_backend", "java_backend"},
    "mobile": {"frontend"},
    "data_analyst": {"data_scientist", "data_engineer"},
    "data_scientist": {"data_analyst", "data_engineer"},
    "devops": {"python_backend", "data_engineer"},
    "data_engineer": {"data_scientist", "data_analyst", "python_backend", "devops"},
}

FIRST = [
    "Abebe",
    "Hana",
    "Dawit",
    "Selam",
    "Yonas",
    "Meron",
    "Samuel",
    "Liya",
    "Kebede",
    "Tigist",
    "Bereket",
    "Ruth",
    "Natnael",
    "Eden",
    "Mikias",
    "Bethlehem",
    "Henok",
    "Saron",
    "Amanuel",
    "Mahlet",
    "Daniel",
    "Sara",
    "Robel",
    "Hiwot",
    "Fitsum",
    "Lidya",
    "Biniyam",
    "Kalkidan",
    "Elias",
    "Rahel",
]
LAST = [
    "Tesfaye",
    "Bekele",
    "Alemu",
    "Girma",
    "Haile",
    "Mengistu",
    "Tadesse",
    "Wolde",
    "Kebede",
    "Assefa",
    "Desta",
    "Getachew",
    "Negash",
    "Mulugeta",
    "Abate",
    "Yohannes",
    "Fikre",
    "Ayele",
    "Gebre",
    "Lemma",
]
CITIES = ["Addis Ababa", "Adama", "Bahir Dar", "Hawassa", "Mekelle", "Dire Dawa", "Remote"]
# Fictional employers, so demo jobs are never mistaken for real postings.
COMPANIES = [
    "Abay Software",
    "Entoto Labs",
    "Sheger Fintech",
    "Simien Data",
    "Tana Cloud",
    "Lalibela Systems",
    "Blue Nile Analytics",
    "Gondar Robotics",
    "Harar Payments",
    "Rift Valley Health Tech",
    "Wenchi Logistics",
    "Bale Mobile",
]
UNIVERSITIES = [
    "Addis Ababa Science and Technology University",
    "Adama Science and Technology University",
    "Addis Ababa University",
    "Bahir Dar University",
    "Hawassa University",
    "Mekelle University",
]

# small typo set: realistic misspellings the extractor should still catch
TYPOS = {
    "javascript": "Javscript",
    "kubernetes": "Kubernets",
    "tensorflow": "Tensorflw",
    "postgresql": "Postgressql",
    "typescript": "Typescipt",
    "terraform": "Terrafrom",
    "django": "Djnago",
}


@dataclass
class SyntheticCandidate:
    name: str
    email: str
    location: str
    headline: str
    years: int
    cv_text: str
    role: str


@dataclass
class SyntheticVacancy:
    title: str
    company: str
    location: str
    description: str
    min_years: int
    openings: int
    role: str
    required_skills: list[str]


class Generator:
    def __init__(self, taxonomy, seed: int = 42) -> None:
        self.taxonomy = taxonomy
        self.rng = random.Random(seed)

    def _skill_text(self, sid: str, allow_typo: bool) -> str:
        skill = self.taxonomy.skills.get(sid)
        if skill is None:
            return ""
        if allow_typo and sid in TYPOS and self.rng.random() < 0.25:
            return TYPOS[sid]
        options = [skill.name] + [a for a in skill.aliases if len(a) > 2]
        return skill.name if self.rng.random() < 0.6 else self.rng.choice(options)

    def _pick_skills(self, role: str) -> list[str]:
        spec = ROLES[role]
        core = [s for s in spec["core"] if self.rng.random() < 0.9]
        extra = [s for s in spec["extra"] if s in self.taxonomy.skills]
        chosen = core + self.rng.sample(extra, k=min(len(extra), self.rng.randint(2, 5)))
        # occasionally a skill from a related role
        if self.rng.random() < 0.3:
            other = self.rng.choice(sorted(RELATED_ROLES[role]))
            chosen.append(self.rng.choice(ROLES[other]["core"]))
        return list(dict.fromkeys(chosen))

    def candidate(self) -> SyntheticCandidate:
        role = self.rng.choice(sorted(ROLES))
        spec = ROLES[role]
        first, last = self.rng.choice(FIRST), self.rng.choice(LAST)
        years = self.rng.choice([0, 1, 1, 2, 2, 3, 3, 4, 5, 6, 8, 10])
        skills = self._pick_skills(role)
        names = [self._skill_text(s, allow_typo=True) for s in skills]
        title = self.rng.choice(spec["titles"])
        company = self.rng.choice(COMPANIES)
        lines = [
            f"{first} {last}",
            f"{title} | {self.rng.choice(CITIES)}",
            "",
            "SUMMARY",
            (f"{title} with {years} years of experience" if years else f"Junior {title.lower()} and recent graduate")
            + f" building products with {', '.join(names[:3])}.",
            "",
            "EXPERIENCE",
            f"{title}, {company} ({max(1, years)} yrs)",
            f"- Delivered features using {', '.join(names[1:4])} for production systems.",
            f"- Worked with {', '.join(names[3:6]) or names[0]} in an agile team.",
            "",
            "SKILLS",
            ", ".join(names),
            "",
            "EDUCATION",
            f"B.Sc. in Software Engineering, {self.rng.choice(UNIVERSITIES)}",
        ]
        return SyntheticCandidate(
            name=f"{first} {last}",
            email=f"{first.lower()}.{last.lower()}{self.rng.randint(1, 99)}@example.com",
            location=self.rng.choice(CITIES),
            headline=title,
            years=years,
            cv_text="\n".join(lines),
            role=role,
        )

    def vacancy(self) -> SyntheticVacancy:
        role = self.rng.choice(sorted(ROLES))
        spec = ROLES[role]
        title = self.rng.choice(spec["titles"])
        company = self.rng.choice(COMPANIES)
        required = [s for s in spec["core"] if s in self.taxonomy.skills]
        nice = self.rng.sample([s for s in spec["extra"] if s in self.taxonomy.skills], k=3)
        min_years = self.rng.choice([0, 1, 2, 3, 3, 5])
        req_names = ", ".join(self.taxonomy.name(s) for s in required)
        nice_names = ", ".join(self.taxonomy.name(s) for s in nice)
        description = "\n".join(
            [
                f"{company} is hiring a {title}.",
                "",
                "Requirements:",
                f"- Hands on experience with {req_names}.",
                f"- {min_years}+ years of professional experience." if min_years else "- Fresh graduates are welcome.",
                "",
                "Nice to have:",
                f"- {nice_names}.",
                "",
                "You will design, build and maintain reliable software with a collaborative team.",
            ]
        )
        return SyntheticVacancy(
            title, company, self.rng.choice(CITIES), description, min_years, self.rng.choice([1, 1, 2, 3]), role, required
        )

    def near_duplicate(self, original: SyntheticCandidate) -> SyntheticCandidate:
        """Copy of a CV with a new name and a few edited lines."""
        first, last = self.rng.choice(FIRST), self.rng.choice(LAST)
        lines = original.cv_text.splitlines()
        lines[0] = f"{first} {last}"
        lines[-1] = f"B.Sc. in Computer Science, {self.rng.choice(UNIVERSITIES)}"
        return SyntheticCandidate(
            f"{first} {last}",
            f"{first.lower()}.{last.lower()}@example.com",
            original.location,
            original.headline,
            original.years,
            "\n".join(lines),
            original.role,
        )


def silver_grade(candidate_role: str | None, vacancy_role: str | None) -> int:
    if not candidate_role or not vacancy_role:
        return 0
    if candidate_role == vacancy_role:
        return 2
    return 1 if candidate_role in RELATED_ROLES.get(vacancy_role, set()) else 0
