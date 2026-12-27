# Architecture
```mermaid
graph LR
UI[Web chat] --> API[FastAPI] --> Agent --> MCP[/mcp]
Claude[MCP clients] --> MCP --> Core[core.py rules] --> DB[(SQLite)]
API --> Core
```
Data: users, rest, dish, cart, confirm, orders.

Trade-offs: one service (easy deploy); SQLite (data lost if host disk resets); time-based order simulator; chat history in memory; dish descriptions never reach the LLM; confirmation id is single-use, 5 min, bound to cart contents.
