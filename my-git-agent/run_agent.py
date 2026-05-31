import os
import json
import yaml
import requests
import importlib.util
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(BASE_DIR, ".env"))

def load_manifest():
    with open(os.path.join(BASE_DIR, "agent.yaml"), "r") as f:
        return yaml.safe_load(f)

def read_asset(filename):
    path = os.path.join(BASE_DIR, filename)
    return open(path, "r").read() if os.path.exists(path) else ""

def trigger_internal_skill(skill_name, patch_diff):
    manifest = load_manifest()
    skills = manifest.get("skills", [])
    matched = next((s for s in skills if s["name"] == skill_name), None)
    if not matched: return ""
    
    script_path = os.path.join(BASE_DIR, manifest.get("assets", {}).get("skills_dir", "skills"), matched["script"])
    if not os.path.exists(script_path): return ""
    
    spec = importlib.util.spec_from_file_location(skill_name, script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.execute_skill(patch_diff) if hasattr(module, "execute_skill") else ""

def execute_agent_workflow(repo_name: str, pr_number: str, pr_title: str, pr_author: str, timestamp: str, patch_diff: str):
    """
    The True Agentic Loop: Self-contained context parsing, LLM execution, 
    and memory ledger persistence.
    """
    manifest = load_manifest()
    assets = manifest.get("assets", {})
    
    # 1. Self-parse persona guidelines and boundaries
    soul_context = read_asset(assets.get("persona", "SOUL.md"))
    rules_context = read_asset(assets.get("guardrails", "RULES.md"))
    
    # 2. Execute local deterministic tools
    metrics_summary = trigger_internal_skill("generate_summary", patch_diff)
    
    # 3. Assemble global system prompt instructions
    system_prompt = (
        f"{soul_context}\n\n### MANDATORY RULES:\n{rules_context}\n\n"
        f"### OUTPUT FORMAT:\nStart response with [STATUS: APPROVED] or [STATUS: FAILED]\n"
        f"Then provide your engineering breakdown below it."
    )
    user_instruction = f"PR #{pr_number}: {pr_title} in '{repo_name}' by @{pr_author}.\nDiff:\n```diff\n{patch_diff}\n```"
    
    # 4. Invoke the engine specified in the manifest
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        verdict = "[STATUS: FAILED]\nError: Agent environment configuration missing GROQ_API_KEY."
    else:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": manifest.get("model", "llama-3.3-70b-versatile"),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_instruction}
            ],
            "temperature": manifest.get("temperature", 0.2)
        }
        try:
            res = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=20)
            verdict = res.json()["choices"][0]["message"]["content"] if res.status_code == 200 else f"[STATUS: FAILED]\nLLM Node Error: {res.text}"
        except Exception as e:
            verdict = f"[STATUS: FAILED]\nNetwork timeout during inference: {str(e)}"
            
    # 5. Persist the final combined results directly into its own memory bank
    final_output = f"{verdict}\n\n{metrics_summary}"
    memory_dir = os.path.join(BASE_DIR, assets.get("memory_dir", "memory"))
    os.makedirs(memory_dir, exist_ok=True)
    
    log_entry = {
        "number": pr_number,
        "title": pr_title,
        "author": pr_author,
        "timestamp": timestamp,
        "verdict": final_output
    }
    
    with open(os.path.join(memory_dir, f"{repo_name}.jsonl"), "a") as h:
        h.write(json.dumps(log_entry) + "\n")
        
    return {"status": "completed", "model_allocated": manifest.get("model")}