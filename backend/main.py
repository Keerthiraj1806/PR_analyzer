import os
import sys
import asyncio
import json
import requests  # 🚀 Added to fetch real patch files from GitHub
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

AGENT_DIR = os.path.abspath("../my-git-agent")
sys.path.append(AGENT_DIR)
import run_agent 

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
    async def event_generator():
        last_hash = None
        while True:
            if await request.is_disconnected(): 
                break
            
            current_data = run_agent.compile_current_state()
            c_hash = hash(json.dumps(current_data, sort_keys=True))
            if c_hash != last_hash:
                last_hash = c_hash
                yield {"event": "update", "id": str(c_hash), "retry": 5000, "data": json.dumps(current_data)}
            await asyncio.sleep(1)
            
    return EventSourceResponse(event_generator())

@app.post("/webhook")
async def process_github_webhook(request: Request):
    """Intercepts repository alerts and extracts real git patches before running the agent"""
    event_type = request.headers.get("X-GitHub-Event", "ping")
    if event_type == "ping": 
        return {"status": "ping_acknowledged"}
    
    try: 
        payload = await request.json()
    except Exception: 
        raise HTTPException(status_code=400, detail="Invalid JSON format payload.")

    action = payload.get("action")
    # Handle both real GitHub PR actions and generic mock simulator events
    if action not in ["opened", "synchronize", "reopened", None]:
        return {"status": "ignored", "action": action}

    pull_request = payload.get("pull_request", {})
    repo_data = payload.get("repository", {})
    
    repo_name = repo_data.get("name", "default-repo")
    pr_number = str(payload.get("number", "101"))
    pr_title = payload.get("title", pull_request.get("title", "Feature Code Update Migration"))
    pr_author = payload.get("author", pull_request.get("user", {}).get("login", "keerthiraj"))
    timestamp = payload.get("timestamp", pull_request.get("updated_at", "Just now"))
    
    # 🚀 DYNAMIC DIFF TRACKING EXTRACTION:
    patch_diff = ""
    diff_url = pull_request.get("diff_url")

    if diff_url:
        # Scenario A: Real GitHub Webhook Event detected. Fetch text via cloud proxy URL
        try:
            # We pass a standard user-agent header string to prevent GitHub from throttling the request
            res = requests.get(diff_url, headers={"User-Agent": "GitAgent-Runtime-Engine"}, timeout=10)
            if res.status_code == 200:
                patch_diff = res.text[:8000] # Cap length to ensure it comfortably fits the LLM window context
            else:
                print(f"GitHub Patch Proxy error status {res.status_code}: {res.text}")
        except Exception as e:
            print(f"Exception trying to fetch cloud git patch: {str(e)}")
            
    if not patch_diff or patch_diff.strip() == "":
        # Scenario B: Manual local curl test payload backup extraction
        patch_diff = payload.get("diff", "No explicit changes tracked.")

    # Pass the fully verified diff payload straight to the agent
    agent_execution_report = run_agent.execute_agent_workflow(
        repo_name=repo_name,
        pr_number=pr_number,
        pr_title=pr_title,
        pr_author=pr_author,
        timestamp=timestamp,
        patch_diff=patch_diff
    )
    
    return {"status": "routed_to_agent", "response": agent_execution_report}