"""Roles, levels and areas, in one place."""

from typing import Literal

ROLES = {"ai": "AI / GenAI", "backend": "Backend", "devops": "DevOps / Cloud", "fullstack": "Full stack"}
LEVELS = {"simple": "Simple", "medium": "Medium", "high": "High"}

Role = Literal["ai", "backend", "devops", "fullstack"]
Level = Literal["simple", "medium", "high"]

# Communication is judged on every answer (English and clarity), not asked about.
Area = Literal["Code knowledge", "Design decisions", "Problem solving", "Tools and docs"]
COMMUNICATION = "Communication"
AREAS = ["Code knowledge", "Design decisions", "Problem solving", "Tools and docs", COMMUNICATION]

QUESTIONS_PER_INTERVIEW = 10
COMMON_QUESTIONS = 3

LEVEL_STYLE = {
    "simple": 'Ask "what does it do?" questions, such as "What does this endpoint return?". Most should be Code knowledge.',
    "medium": 'Ask "why this way?" questions, such as "Why this database and not another?". Most should be Design decisions.',
    "high": 'Ask "what if?" questions, such as "Traffic is 100x tomorrow. What breaks first?". Be tough on the '
    "design, never rude to the person. Most should be Problem solving or Design decisions.",
}
ROLE_FOCUS = {
    "ai": "models, prompts, retrieval, embeddings, evaluation, cost and failure cases",
    "backend": "APIs, data storage, errors, security, testing and scaling",
    "devops": "builds, deployment, configuration, containers, monitoring and recovery",
    "fullstack": "the path from the screen to the database, state, APIs, errors and user experience",
}
