# Code standards

1. Keep it simple, do not overcomplicate.
2. Comments only when necessary.
3. Be concise: a short README and no emojis.
4. IMPORTANT: avoid overly defensive code. Handle exceptions only when necessary.
5. Use uv: ALWAYS `uv run`, NEVER `python3`.
6. TypeScript: strict mode, never `any`.

## Structure

7. One way to do each thing. The agent reaches the backend only through `agent/api.py` and the dashboard only through `dashboard/src/api.ts`, each with one function per backend operation, named after it. The base URL and each path are written once, there, and no other module builds a URL or sends a request.
8. Each module has one job, and its name says what it is. A module uses another through what that module is for, and never borrows its helpers. A helper two modules need goes in a module of its own. No circular imports. Tests follow the same rule: shared test helpers live in their own module, never in another test file.
9. Write a literal once. A URL, a path, a status or a message used in more than one place is named once, in the module that owns it.
10. Use the framework's own way before writing your own: FastAPI dependencies and models, LangChain's agents and tools with `ToolRuntime` for what a tool needs to know, LangChain middleware for what happens around model and tool calls, and React's hooks and shared components. Check the documentation for the installed version.
11. A function does one job. Split one that mixes levels of detail, such as setting up a run, driving the agent and reporting the result.
12. When you extend code, bring it up to these standards first. Never copy a pattern they rule out.

## Correctness

13. **The code supplies what it already knows.** A tool takes from the model only what the model has to decide. Ids, the current claim and the current run come from `ToolRuntime`.
14. **A rule on stored data is enforced in the write.** Put the condition in the `UPDATE`'s `WHERE` clause, or in a constraint. Never rely on a check made just before the write.
15. **Money is exact.** Store and compare whole cents, or use `Decimal`. Format amounts in one place per program.
16. **Types are written once.** In Python, no `Any` outside the code that turns JSON into typed objects. The API client returns typed models. The dashboard's types are generated from the backend's OpenAPI.
17. **No side effects on import.** Settings, files and `.env` are read when a function asks for them, not when a module is imported.
