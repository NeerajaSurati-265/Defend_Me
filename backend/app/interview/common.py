"""Common interview questions, written by hand. They cost no AI credits."""

from .question import Question

WALKTHROUGH = Question(
    kind="common",
    text="Walk me through this project.",
    area="Code knowledge",
    topic="project walkthrough",
    expected_points=[
        "What the project does and who it is for",
        "The main parts and how data moves between them",
        "What the candidate built themselves",
        "One important decision or result",
    ],
)

C, D, P, T = "Code knowledge", "Design decisions", "Problem solving", "Tools and docs"

_SHARED = [
    (P, "hardest bug", "What was the hardest bug you hit in this project, and how did you find it?",
     ["What went wrong", "How they narrowed it down", "The real cause", "The fix and how they checked it"]),
    (D, "do differently", "If you started this project again today, what would you do differently?",
     ["One specific change", "Why the current way is a problem", "What the change would cost or improve"]),
    (D, "biggest trade-off", "What is the biggest trade-off you made in this project?",
     ["The two options", "What they gave up", "Why it was right for this project"]),
    (P, "weakest part", "Which part of this project is the weakest, and what would you do about it?",
     ["Names a real weakness", "Its effect", "A realistic next step"]),
    (T, "learned a tool", "Tell me about a tool or library you had to learn for this project. How did you learn it?",
     ["The tool and why it was needed", "How they learned it", "Something specific they understood later"]),
    (P, "how tested", "How do you know this project works?",
     ["What is tested and how", "What is not tested", "How a mistake would be noticed"]),
    (D, "left out", "What did you decide to leave out of this project, and why?",
     ["Something specific left out", "The reason", "When they would add it"]),
    (C, "part most proud of", "Which piece of code here are you most proud of, and what does it do?",
     ["A specific piece of code", "What it does", "Why it is good"]),
    (P, "stuck", "Tell me about a time you were stuck on this project. What got you moving again?",
     ["The problem", "What they tried", "What worked and what they learned"]),
    (D, "first decision", "What was the first technical decision you made here, and do you still agree with it?",
     ["The decision", "The reason at the time", "An honest view now"]),
    (C, "explain simply", "Explain this project to someone who does not write code.",
     ["The problem in plain words", "What the project does about it", "No unexplained jargon"]),
    (P, "one more week", "If you had one more week on this project, what would you do first?",
     ["One clear priority", "Why it comes before other work", "How they would know it was done"]),
    (T, "dependency risk", "Which dependency in this project worries you most, and why?",
     ["A specific dependency", "The risk", "How they would reduce it"]),
    (C, "new teammate", "A new teammate joins tomorrow. Which file should they read first, and why?",
     ["A specific file", "What it shows", "How it connects to the rest"]),
]  # fmt: skip

_BY_ROLE = {
    "ai": [
        (P, "wrong model output", "What happens in your project when the model gives a wrong answer?",
         ["How it can be wrong here", "How it is noticed", "What the user sees", "How it could be reduced"]),
        (P, "measure ai quality", "How did you measure whether the AI part is good?",
         ["What was measured", "The data used", "The limits of that check"]),
        (D, "why a model", "Which part of this project really needs AI, and which part does not?",
         ["The part that needs it", "Why plain code is not enough there", "A part kept as plain code"]),
        (D, "model choice", "How did you choose the model you used?",
         ["Needs such as quality, cost and speed", "Alternatives considered", "How hard it would be to change"]),
        (P, "ai cost", "What would make the AI cost of this project grow, and how would you control it?",
         ["What drives cost", "A way to reduce it", "The effect on quality"]),
        (P, "prompt attack", "How could someone misuse the AI part of this project?",
         ["A realistic attack", "What protects against it now", "What is still open"]),
    ],
    "backend": [
        (C, "request path", "Pick one request and follow it from the moment it arrives until the response is sent.",
         ["Where it enters", "Checks and logic", "Data access", "The response and errors"]),
        (D, "data model", "How did you design the data in this project?",
         ["The main things stored", "How they relate", "Why this shape"]),
        (P, "failure", "What happens when something this project depends on goes down?",
         ["A specific dependency", "What the user sees", "How it recovers"]),
        (P, "slow request", "Users say it is slow. Where do you look first?",
         ["Measure before changing", "The likely slow part here", "One possible fix"]),
        (D, "input checks", "Where do you check input in this project, and why there?",
         ["Where the checks are", "What they stop", "What is not checked"]),
        (P, "two at once", "What happens if two users change the same thing at the same time?",
         ["What the code does now", "What could go wrong", "A way to prevent it"]),
    ],
    "devops": [
        (C, "commit to running", "Take me from a commit to the running app. What happens at each step?",
         ["Build", "Checks", "Release", "How it is started"]),
        (P, "bad release", "A release breaks the app. What do you do in the first ten minutes?",
         ["Notice it", "Go back or limit the damage", "Then find the cause"]),
        (D, "settings and secrets", "How does this project handle settings and secrets?",
         ["Where they are kept", "How they reach the app", "What would leak and how to respond"]),
        (P, "is it healthy", "How would you know this app is unhealthy before a user tells you?",
         ["What to watch", "What should raise an alert", "What exists today"]),
        (D, "why this hosting", "Why did you choose this way of running the app?",
         ["The choice", "Alternatives", "Limits such as cost or scale"]),
        (P, "server lost", "The server disappears tonight. What is lost, and how do you rebuild?",
         ["What data is lost", "What can be recreated", "Steps to recover"]),
    ],
    "fullstack": [
        (C, "click to database", "A user clicks the main button. What happens, all the way to the data and back?",
         ["The screen", "The API call", "Server logic and data", "What the user sees after"]),
        (D, "where logic lives", "How did you decide what runs in the browser and what runs on the server?",
         ["An example of each", "The reason", "What must never be trusted to the browser"]),
        (P, "slow network", "What does the user see on a slow connection, or when a request fails?",
         ["Loading state", "Error state", "What could be better"]),
        (D, "screen state", "How is state managed on the main screen, and why that way?",
         ["What state there is", "Where it lives", "An alternative"]),
        (P, "bad data from screen", "What stops bad data from the screen reaching your database?",
         ["Checks in the browser", "Checks on the server", "Why both matter"]),
        (T, "why this framework", "Why did you use this frontend framework instead of plain JavaScript?",
         ["What it gives this project", "What it costs", "When plain JavaScript would be enough"]),
    ],
}  # fmt: skip


def common_bank(role: str) -> list[Question]:
    """Role questions and shared questions, mixed so both kinds appear early."""
    own, shared = _BY_ROLE[role], _SHARED
    mixed = [row for pair in zip(shared, own, strict=False) for row in pair] + shared[len(own) :]
    return [Question("common", text, area, topic, points) for area, topic, text, points in mixed]
