# Defend this project

The main design decisions for each milestone, the alternatives, and 3 interview questions. The answers are mine to write.

## M0: Setup

**Decisions**

1. The AI sits behind one small interface, `LLMProvider`, with a fake version as the default. *Alternative:* call the AI's SDK directly and mock it in tests.
2. SQLite with plain SQL, and all connection code in one file. *Alternatives:* an ORM such as SQLAlchemy, or PostgreSQL from the start.
3. One server delivers both the API and the built frontend. *Alternative:* host them separately and configure CORS.
4. Fake, real and sample data live in separate database files. *Alternative:* one database with a "mode" column on every row.

**Questions**

1. What would you have to change to move from one AI provider to another, and what would stay the same?
2. Why did you choose SQLite, and at what point would it stop being a good choice?
3. Your tests block network access. What problem does that prevent, and what does it stop you from testing?

*My answers:*
