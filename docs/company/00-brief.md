# Project Brief: Legal Desk

Approved on 2026-12-17.

- **One-liner:** an assistant that tells a lawyer, before a client meeting, what the agreement in force says and when the next meeting is, with a source for each part.
- **Type:** Web + System, running locally.
- **Goal:** all seven acceptance tests pass, and the project is submitted by 5.1.2027.
- **Must-have:** two mock cases, separate case and public collections, filtering by case before the model, version comparison, one read-only MCP tool, visible retrieved passages.
- **Out of scope:** accounts, a real calendar, legal document creation, real client data, advanced design.
- **Business model:** none. **Data:** mock data only.
- **Team:** one student.
- **Language:** Hebrew interface and answers, English documentation.
- **Public sources:** at least two official pages on advance notice in employment.
- **Stack:** Python, FastAPI, official MCP SDK, plain HTML and JavaScript.
- **Answer mode:** free local mode by default; optional Claude mode with the user's own Anthropic key.
- **Must never happen:** a passage leaking between cases, an invented clause or meeting, a committed key.
- **Open question (student):** confirm with the lecturer that an individual submission is accepted.
