import os
import sys
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

# Dynamic import configuration to fetch the Agent Core module
AGENT_DIR = os.path.abspath("../my-git-agent")
sys.path.append(AGENT_DIR)
import run_agent # Imports your newly isolated core agent script natively!

app = FastAPI(title="Decoupled GitAgent Router")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/agent/stream")
async def stream_agent_state(request: Request):
    """Streams data straight from the agent's compiled state file parameters"""
    import asyncio, json
    async def event_generator():
        last_hash = None
        while True:
            if await request.is_disconnected(): break
            
            # Reads state directly using the agent's internal asset parsing handlers
            current_data = run_agent.compile_current_state() if hasattr(run_agent, 'compile_current_state') else {}
            # Fallback if helper is not extracted: use standard dictionary compilation snapshot
            if not current_data:
                current_data = {
                    "soul": run_agent.read_asset("SOUL.md"),
                    "rules": run_agent.read_asset("RULES.md"),
                    "repositories": {} # Captured via memory dir files globbing
                }
                # Gather files dynamically from memory path
                manifest = run_agent.load_manifest()
                mem_path = os.path.join(AGENT_DIR, manifest.get("assets", {}).get("memory_dir", "memory"))
                if os.path.exists(mem_path):
                    import glob
                    for file in glob.glob(os.path.join(mem_path, "*.jsonl")):
                        r_name = os.path.basename(file).replace(".jsonl", "")
                        logs = [json.loads(line.strip()) for line in open(file) if line.strip()]
                        current_data["repositories"][r_name] = list(reversed(logs))

            c_hash = hash(json.dumps(current_data, sort_keys=True))
            if c_hash != last_hash:
                last_hash = c_hash
                yield {"event": "update", "id": str(c_hash), "retry": 5000, "data": json.dumps(current_data)}
            await asyncio.sleep(1)
            
    return EventSourceResponse(event_generator())

@app.post("/webhook")
async def process_github_webhook(request: Request):
    """Intercepts raw repository alerts and safely routes execution directly to the Agent Core"""
    event_type = request.headers.get("X-GitHub-Event", "ping")
    if event_type == "ping": return {"status": "ping_acknowledged"}
    
    try: payload = await request.json()
    except Exception: raise HTTPException(status_code=400, detail="Invalid json format.")

    action = payload.get("action")
    if action not in ["opened", "synchronize", "reopened", None]:
        return {"status": "ignored", "action": action}

    pull_request = payload.get("pull_request", {})
    repo_name = payload.get("repository", {}).get("name", "default-repo")
    pr_number = str(payload.get("number", "101"))
    pr_title = payload.get("title", pull_request.get("title", "Feature Code Update Migration"))
    pr_author = payload.get("author", pull_request.get("user", {}).get("login", "keerthiraj"))
    timestamp = payload.get("timestamp", pull_request.get("updated_at", "Just now"))
    patch_diff = payload.get("diff", "No explicit changes tracked.")

    # 🚀 The Ultimate Fix: The backend hardcoding is dead!
    # It passes parameters directly to the agent's executable workflow shell module.
    agent_execution_report = run_agent.execute_agent_workflow(
        repo_name=repo_name,
        pr_number=pr_number,
        pr_title=pr_title,
        pr_author=pr_author,
        timestamp=timestamp,
        patch_diff=patch_diff
    )
    
    return {"status": "routed_to_agent", "response": agent_execution_report}