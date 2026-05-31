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

def resolve_llm_infrastructure(model_name: str):
    if model_name.startswith("gpt") or "openai" in model_name:
        return {
            "url": "https://api.openai.com/v1/chat/completions",
            "key": os.getenv("OPENAI_API_KEY")
        }
    return {
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "key": os.getenv("GROQ_API_KEY")
    }

def compile_current_state():
    manifest = load_manifest()
    assets = manifest.get("assets", {})
    
    soul_content = read_asset(assets.get("persona", "SOUL.md"))
    rules_content = read_asset(assets.get("guardrails", "RULES.md"))
    
    repositories_data = {}
    memory_path = os.path.join(BASE_DIR, assets.get("memory_dir", "memory"))
    
    if os.path.exists(memory_path):
        import glob
        for file_path in glob.glob(os.path.join(memory_path, "*.jsonl")):
            repo_name = os.path.basename(file_path).replace(".jsonl", "")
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

def execute_agent_workflow(repo_name: str, pr_number: str, pr_title: str, pr_author: str, timestamp: str, patch_diff: str):
    manifest = load_manifest()
    assets = manifest.get("assets", {})
    
    # 1. Gather asset specifications
    soul_context = read_asset(assets.get("persona", "SOUL.md"))
    rules_context = read_asset(assets.get("guardrails", "RULES.md"))
    
    # 2. Compute software skill tools
    metrics_summary = trigger_internal_skill("generate_summary", patch_diff)
    
    # 3. Compile prompt layers
    system_prompt = (
        f"{soul_context}\n\n### MANDATORY RULES:\n{rules_context}\n\n"
        f"### OUTPUT FORMAT:\nStart response with [STATUS: APPROVED] or [STATUS: FAILED]\n"
        f"Then provide your engineering breakdown below it."
    )
    user_instruction = f"PR #{pr_number}: {pr_title} in '{repo_name}' by @{pr_author}.\nDiff:\n```diff\n{patch_diff}\n```"
    
    # 4. Invoke LLM Provider
    target_model = manifest.get("model", "llama-3.3-70b-versatile")
    provider = resolve_llm_infrastructure(target_model)
    
    if not provider["key"]:
        verdict = f"[STATUS: FAILED]\nError: API token credentials missing for provider framework."
    else:
        headers = {"Authorization": f"Bearer {provider['key']}", "Content-Type": "application/json"}
        payload = {
            "model": target_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_instruction}
            ],
            "temperature": manifest.get("temperature", 0.2)
        }
        try:
            res = requests.post(provider["url"], headers=headers, json=payload, timeout=20)
            verdict = res.json()["choices"][0]["message"]["content"] if res.status_code == 200 else f"[STATUS: FAILED]\nError: {res.text}"
        except Exception as e:
            verdict = f"[STATUS: FAILED]\nInference layer timeout: {str(e)}"
            
    # 5. ATOMIC FILE SYSTEM PERSISTENCE (Synced Variable Assignment)
    final_output = f"{verdict}\n\n{metrics_summary}"
    memory_dir = os.path.join(BASE_DIR, assets.get("memory_dir", "memory"))
    os.makedirs(memory_dir, exist_ok=True)
    
    log_entry = {
        "number": pr_number,
        "title": pr_title,
        "author": pr_author,
        "timestamp": timestamp,
        "verdict": final_output,
        "diff": patch_diff  
    }
    
    with open(os.path.join(memory_dir, f"{repo_name}.jsonl"), "a") as h:
        h.write(json.dumps(log_entry) + "\n")
        
    return {"status": "completed", "model_allocated": target_model}