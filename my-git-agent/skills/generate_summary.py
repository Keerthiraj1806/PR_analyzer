import re

def execute_skill(patch_diff: str) -> str:
    """
    Analyzes raw git code diffs natively to extract accurate metrics 
    by targeting ONLY the explicitly added lines of code (+).
    """
    # 1. Calculate structural metrics cleanly
    added_lines = len(re.findall(r"^\+", patch_diff, re.MULTILINE))
    removed_lines = len(re.findall(r"^\-", patch_diff, re.MULTILINE))
    
    # Adjust count to discount git patch header lines (+++ b/path/to/file)
    header_additions = len(re.findall(r"^\+\+\+", patch_diff, re.MULTILINE))
    clean_added_lines = max(0, added_lines - header_additions)
    
    header_deletions = len(re.findall(r"^\-\-\-", patch_diff, re.MULTILINE))
    clean_removed_lines = max(0, removed_lines - header_deletions)

    # 2. Extract ONLY lines that are explicitly being added to the codebase
    # This filters out existing context lines containing words like 'secret' or 'token'
    added_content_lines = [
        line for line in patch_diff.split("\n") 
        if line.startswith("+") and not line.startswith("+++")
    ]
    added_content_text = "\n".join(added_content_lines).lower()

    # 3. Scan ONLY the newly added text block for vulnerable marker indicators
    # We ignore process.env checks since pulling from environments is safe practice
    suspicious_markers = ["password", "gsk_", "apikey", "secret_key"]
    has_possible_secret = any(marker in added_content_text for marker in suspicious_markers)

    # Secondary check: if they add a string containing "secret" or "token" but NOT as an env variable assignment
    if "secret" in added_content_text or "token" in added_content_text:
        # If the added lines contain an assignment to a raw string instead of a process.env mapping
        if '="' in added_content_text or ':"' in added_content_text:
            if "process.env" not in added_content_text:
                has_possible_secret = True

    metrics_block = (
        f"\n### 📊 Automated Skill Execution Metrics\n"
        f"- **Structural Additions**: +{clean_added_lines} lines\n"
        f"- **Structural Deletions**: -{clean_removed_lines} lines\n"
        f"- **Regex Static Audit Flag**: {'🚨 Warning: Suspicious Key Markers Detected' if has_possible_secret else '✅ No Explicit Key Substrings Flagged'}\n"
    )
    return metrics_block