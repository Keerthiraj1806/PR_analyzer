import os
import json
import requests
import glob
import asyncio
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse
from dotenv import load_dotenv

AGENT_DIR = os.path.abspath("../my-git-agent")
MEMORY_DIR = os.path.join(AGENT_DIR, "memory")
load_dotenv(dotenv_path=os.path.join(AGENT_DIR, ".env"))

app = FastAPI(title="Production SSE PR Oracle Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def execute_groq_agent_layer(system_prompt: str, user_instruction: str) -> str:
    """Directly invokes your configured Groq API key to feed text layers through Llama 3.3"""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "Execution Error: GROQ_API_KEY is missing from your .env file."
        
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_instruction}
        ],
        "temperature": 0.2
    }
    try:
        res = requests.post(url, headers=headers, json=payload, timeout=20)
        if res.status_code == 200:
            return res.json()["choices"][0]["message"]["content"]
        return f"LLM Processing Failure (Status {res.status_code}): {res.text}"
    except Exception as e:
        return f"Network layer timeout trying to hit Groq engine: {str(e)}"

def safe_read_file(filepath: str, fallback: str) -> str:
    """Safely reads a file with try/except to avoid crashes on locked/missing files."""
    try:
        if os.path.exists(filepath):
            with open(filepath, "r") as f:
                return f.read()
        return fallback
    except Exception as e:
        return f"Error reading file {filepath}: {str(e)}"

def compile_current_state():
    """Helper to gather the complete filesystem data snapshot"""
    soul_content = safe_read_file(os.path.join(AGENT_DIR, "SOUL.md"), "No SOUL.md found.")
    rules_content = safe_read_file(os.path.join(AGENT_DIR, "RULES.md"), "No RULES.md found.")
    
    repositories_data = {}
    if os.path.exists(MEMORY_DIR):
        for file_path in glob.glob(os.path.join(MEMORY_DIR, "*.jsonl")):
            filename = os.path.basename(file_path)
            repo_name = filename.replace(".jsonl", "")
            
            pr_logs = []
            with open(file_path, "r") as f:
                for line in f:
                    if line.strip():
                        try:
                            pr_logs.append(json.loads(line.strip()))
                        except Exception:
                            continue
            repositories_data[repo_name] = list(reversed(pr_logs))
            
    return {
        "soul": soul_content,
        "rules": rules_content,
        "repositories": repositories_data
    }

@app.get("/agent/stream")
async def stream_agent_state(request: Request):
    """
    Production-grade SSE Endpoint. Establishes a persistent out-bound stream 
    that pushes new file snapshots to the UI only when file states update.
    """
    async def event_generator():
        last_state_hash = None
        
        while True:
            # If the client closes the dashboard, sever the server loop instantly
            if await request.is_disconnected():
                break

            current_data = compile_current_state()
            # Serialize data to generate a simple change comparison tracker
            current_hash = hash(json.dumps(current_data, sort_keys=True))

            # Only push down the wire if a brand new webhook action has updated the filesystem
            if current_hash != last_state_hash:
                last_state_hash = current_hash
                yield {
                    "event": "update",
                    "id": str(current_hash),
                    "retry": 5000, # Reconnect automatically in 5s if network drops
                    "data": json.dumps(current_data)
                }
            
            # Non-blocking async sleep to keep CPU idle low
            await asyncio.sleep(1)

    return EventSourceResponse(event_generator())

@app.post("/webhook")
async def process_github_webhook(request: Request):
    """
    Catches raw production-grade GitHub Pull Request Webhook events,
    fetches the live patch diff sequence from the cloud, and triggers the agent core.
    """
    # 1. Parse signature and intercept payload headers
    event_type = request.headers.get("X-GitHub-Event", "ping")
    
    # If GitHub is just testing the connection on creation, return success early
    if event_type == "ping":
        return {"status": "ping_acknowledged"}
        
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON Payload format.")

    # 2. Extract standard internal GitHub schema structures
    action = payload.get("action") # e.g., "opened", "synchronize"
    
    # We only care about actionable code modifications
    if action not in ["opened", "synchronize", "reopened"]:
        return {"status": "ignored_action", "action": action}

    pull_request_data = payload.get("pull_request", {})
    repo_data = payload.get("repository", {})

    repo_name = repo_data.get("name", "unknown-repository")
    pr_number = str(payload.get("number", "0"))
    pr_title = pull_request_data.get("title", "No Title Specified")
    pr_author = pull_request_data.get("user", {}).get("login", "unknown-author")
    
    # Extract structural timestamps natively
    timestamp = pull_request_data.get("updated_at", "Just now")

    # 3. Natively pull the raw .diff text payload directly from GitHub's proxy
    diff_url = pull_request_data.get("diff_url")
    patch_diff = "No explicit git patch variations detected."
    
    if diff_url:
        try:
            # GitHub public structural diff endpoints can be pulled securely via HTTP GET
            # We add a generic agent user-header to avoid throttling blocks
            diff_res = requests.get(diff_url, headers={"User-Agent": "PR-Oracle-Engine"}, timeout=10)
            if diff_res.status_code == 200:
                patch_diff = diff_res.text[:8000] # Cap long files slightly to fit LLM window sizes cleanly
        except Exception as e:
            print(f"Failed to fetch live diff stream data from GitHub: {str(e)}")

    # 4. Pull localized prompt rules context mappings
    soul_base = safe_read_file(os.path.join(AGENT_DIR, "SOUL.md"), "You are an elite automated auditor.")
    rules_base = safe_read_file(os.path.join(AGENT_DIR, "RULES.md"), "Enforce logical code parameters.")

    system_runtime_prompt = (
        f"{soul_base}\n\n### CRITICAL OPERATIONAL RULES TO FOLLOW:\n{rules_base}\n\n"
        f"### OUTPUT FORMAT INSTRUCTIONS:\nYou must start your response with exactly one of these status tokens:\n"
        f"[STATUS: APPROVED] or [STATUS: FAILED]\nThen provide your brief architectural audit summary below the token."
    )
    
    execution_instruction = (
        f"A pull request has been opened by user @{pr_author} in repository '{repo_name}'.\n"
        f"PR #{pr_number}: {pr_title}\n\n"
        f"Analyze the following code modification patch format for logical compliance mistakes:\n"
        f"```diff\n{patch_diff}\n```"
    )

    # 5. Execute AI evaluation workflow layer
    agent_evaluation_verdict = execute_groq_agent_layer(system_runtime_prompt, execution_instruction)

    # 6. Append state modification straight to structured .jsonl ledger
    os.makedirs(MEMORY_DIR, exist_ok=True)
    repo_log_file = os.path.join(MEMORY_DIR, f"{repo_name}.jsonl")
    
    log_entry = {
        "number": pr_number,
        "title": pr_title,
        "author": pr_author,
        "timestamp": timestamp,
        "verdict": agent_evaluation_verdict
    }
    
    try:
        with open(repo_log_file, "a") as h:
            h.write(json.dumps(log_entry) + "\n")
    except Exception as e:
        return {"status": "error", "message": f"Could not write to repository ledger: {str(e)}"}
        
    return {"status": "completed", "repository": repo_name, "pr": pr_number}
    """Catches GitHub PR context, processes structural rules, and saves metadata logs."""
    try: payload = await request.json()
    except Exception: payload = {}

    repo_name = payload.get("repository", {}).get("name", "default-repo")
    pr_title = payload.get("title", "Unnamed Feature Update")
    pr_number = payload.get("number", "101")
    patch_diff = payload.get("diff", "No explicit git patch variations detected.")
    pr_author = payload.get("author", "anonymous-developer")
    timestamp = payload.get("timestamp", "Just now")

    soul_base = safe_read_file(os.path.join(AGENT_DIR, "SOUL.md"), "You are a helpful assistant.")
    rules_base = safe_read_file(os.path.join(AGENT_DIR, "RULES.md"), "No rules specified.")

    system_runtime_prompt = (
        f"{soul_base}\n\n### CRITICAL OPERATIONAL RULES TO FOLLOW:\n{rules_base}\n\n"
        f"### OUTPUT FORMAT INSTRUCTIONS:\nYou must start your response with exactly one of these status tokens:\n"
        f"[STATUS: APPROVED] or [STATUS: FAILED]\nThen provide your brief summary below the token."
    )
    execution_instruction = f"PR #{pr_number}: {pr_title} by @{pr_author} in '{repo_name}'.\nDiff:\n```diff\n{patch_diff}\n```"

    agent_evaluation_verdict = execute_groq_agent_layer(system_runtime_prompt, execution_instruction)

    os.makedirs(MEMORY_DIR, exist_ok=True)
    repo_log_file = os.path.join(MEMORY_DIR, f"{repo_name}.jsonl")
    
    log_entry = {
        "number": pr_number, "title": pr_title, "author": pr_author, "timestamp": timestamp, "verdict": agent_evaluation_verdict
    }
    
    with open(repo_log_file, "a") as h:
        h.write(json.dumps(log_entry) + "\n")
        
    return {"status": "completed", "repository": repo_name}