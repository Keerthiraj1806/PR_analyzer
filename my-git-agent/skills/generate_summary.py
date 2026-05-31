import re

def execute_skill(patch_diff: str) -> str:
    """
    Analyzes the raw code diff lines natively to extract 
    deterministic software engineering operational metrics.
    """
    added_lines = len(re.findall(r"^\+", patch_diff, re.MULTILINE))
    removed_lines = len(re.findall(r"^\-", patch_diff, re.MULTILINE))
    
    # Simple regex trace to catch common hardcoded credentials markers
    has_possible_secret = any(
        marker in patch_diff.lower() 
        for marker in ["secret", "token", "password", "gsk_", "apikey"]
    )
    
    metrics_block = (
        f"\n### 📊 Automated Skill Execution Metrics\n"
        f"- **Structural Additions**: +{added_lines} lines\n"
        f"- **Structural Deletions**: -{removed_lines} lines\n"
        f"- **Regex Static Audit Flag**: {'🚨 Warning: Suspicious Key Markers Detected' if has_possible_secret else '✅ No Explicit Key Substrings Flagged'}\n"
    )
    return metrics_block