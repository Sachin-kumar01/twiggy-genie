# Twiggy Genie
Live: https://twiggy-genie-igah.onrender.com
Test login: demo@twiggy.test / demo12345 (first load can be slow on the free tier)

## Setup
1. pip install -r requirements.txt python-dotenv
2. Copy .env.example to .env and fill it
3. python -m uvicorn app.main:app --env-file .env

## MCP
Endpoint: /mcp with header "Authorization: Bearer <token>".
Get a token: POST /api/eval/token with {"diet":"veg","allergens":[],"city":"Bengaluru","budget":500}

## Feature status
- Done: auth, search, cart, order flow, MCP tools, web chat with tool trace, diet/allergen/confirmation checks
- Partial: ETA uses a default 3 km distance when the user has no lat/lng (the signup form does not collect it); eval success is a proxy
- Not done: preference memory, live tracking push, bonus features
- Data resets when the free instance restarts

## Eval results
Partial run: 14 of the required 25+ intents completed on the live app before the run was stopped.
- Proxy success: 13/14 (not a full check of expected outcomes)
- Violations found: 0 (allergens in cart and max total only)
- Avg tool calls: 4.2, avg latency: 16.7 s, avg tokens: 10374
- Cost: not computed
- Known failures: a 10-item office order did not finish; for "Spice House 7" the agent used a different restaurant although the proxy counted it as success. A no-substitution prompt rule was added after this run and was not re-evaluated.

## AI usage log
Code generated with Claude. I set it up, fixed configuration, deployed it and tested the order flow.

