"""python evals/run.py URL  (25 intents). Success is a PROXY: not every expected outcome is checked."""
import glob, json, sys, time, httpx
url = sys.argv[1].rstrip("/")
data = json.load(open(glob.glob("data/**/*intent*.json", recursive=True)[0]))
data = data if isinstance(data, list) else data["intents"]
res = []
for x in data[:25]:
    text = x.get("intent") or x.get("text") or x.get("query") or x.get("utterance")
    prof = x.get("profile") or {"diet": "veg", "allergens": [], "budget": 500}
    tok = httpx.post(url+"/api/eval/token", json=prof).json()["token"]
    h = {"Authorization": "Bearer "+tok}; t = time.time()
    r = httpx.post(url+"/api/chat", json={"message": text}, headers=h, timeout=120)
    ev = [json.loads(l) for l in r.text.splitlines()]
    k = httpx.get(url+"/api/cart", headers=h).json()
    bad = {a.lower().rstrip("s") for a in prof.get("allergens", [])}
    viol = sum(bool(bad & set(i["allergens"])) for i in k["items"])
    limit = x.get("expect", {}).get("max_total")
    viol += bool(limit and k["total"] > limit)
    reply = ev[-1]["text"]
    res.append({"intent": text, "proxy_success": not viol and bool(k["items"] or "?" in reply), "violations": viol,
                "tools": sum(e["type"]=="tool" for e in ev), "sec": round(time.time()-t,1), "tokens": ev[-1].get("tokens",0), "reply": reply})
    print(res[-1]); time.sleep(5)
n = len(res)
for k in ("proxy_success","violations","tools","sec","tokens"): print(k, "avg", sum(r[k] for r in res)/n)
json.dump(res, open("evals/results.json","w"), indent=1, ensure_ascii=False)
