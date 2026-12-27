# Twiggy Genie
## Setup
1. Dataset unzip into `data/`
2. `pip install -r requirements.txt`
3. `cp .env.example .env`, fill it, `set -a; source .env; set +a`
4. `uvicorn app.main:app`

## Test token / MCP
`curl -X POST $URL/api/eval/token -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":[],"city":"","budget":500}'`
MCP endpoint: `$URL/mcp` with `Authorization: Bearer <token>`.

## Test logins
TODO

## Feature status
M1-M5 implemented (verify), M6 success metric is a proxy, G1 tool trace. Not done: G2, G3, bonus.

## Eval results
TODO: paste real numbers

## AI usage log
Initial code generated with Claude. TODO: list what you changed and verified.
