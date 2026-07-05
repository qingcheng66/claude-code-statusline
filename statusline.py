#!/usr/bin/env python3
"""Claude Code statusline — vendor-agnostic model + context + per-request latency + session time.

Supports any model supplier (Anthropic, OpenAI, LiteLLM, Ollama, Gemini, etc.)
Custom display names are configured via environment variables:
  CLAUDE_CODE_STATUSLINE_<UPPERCASE_MODEL_ID>=<display_name>

Example:
  CLAUDE_CODE_STATUSLINE_gpt-4o=My-GPT4
  CLAUDE_CODE_STATUSLINE_gemini-2.0-pro=Gemini-Pro
  ANTHROPIC_DEFAULT_SONNET_MODEL_NAME=agnes-2.0-flash  (legacy, still works)
"""
import sys
import json
import os
import time
import re

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STATE_FILE = os.path.expanduser("~/.claude/.statusline_state.json")

RESET = "\033[0m"
BOLD  = "\033[1m"
DIM   = "\033[2m"
GREEN = "\033[32m"
YELLOW= "\033[33m"
RED   = "\033[31m"
ORANGE="\033[38;5;208m"
CYAN  = "\033[36m"

BAR_WIDTH = 12


def load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(s):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w") as f:
            json.dump(s, f)
    except Exception:
        pass


def fmt_tokens(n):
    if not n:
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)


def fmt_duration(ms):
    if not ms:
        return "0s"
    s = ms / 1000
    if s < 1:
        return f"{ms:.0f}ms"
    if s < 60:
        return f"{s:.0f}s"
    m, sec = divmod(int(s), 60)
    return f"{m}m{sec}s"


def bar(pct):
    pct = pct or 0
    if pct < 30:
        color = GREEN
    elif pct < 60:
        color = YELLOW
    elif pct < 80:
        color = ORANGE
    else:
        color = RED
    filled = max(1, int(pct / 100 * BAR_WIDTH))
    return f"{color}{'█' * filled}{DIM}{'░' * (BAR_WIDTH - filled)}{RESET}"


def resolve_display_name(model_data):
    """Resolve a friendly display name for the model, vendor-agnostic.

    Resolution order:
    1. CLAUDE_CODE_STATUSLINE_<MODEL_ID> env var (exact match)
    2. Legacy ANTHROPIC_DEFAULT_*_MODEL_NAME env vars
    3. model.display_name from Claude Code
    4. model.id stripped of [1M] suffix
    5. "?"
    """
    model_id = model_data.get("id") or ""
    display_name = model_data.get("display_name") or ""

    # Clean [1M] suffix for comparison
    clean_id = model_id.replace("[1M]", "").strip()

    # Strategy 1: CLAUDE_CODE_STATUSLINE_<UPPERCASE_MODEL_ID> env var
    env_key = f"CLAUDE_CODE_STATUSLINE_{clean_id.upper()}"
    custom = os.environ.get(env_key)
    if custom:
        return custom

    # Strategy 2: Legacy ANTHROPIC_DEFAULT_*_MODEL_NAME mapping
    for _key, _val in os.environ.items():
        if _key.startswith("ANTHROPIC_DEFAULT_") and _key.endswith("_MODEL") and _val:
            if _val.replace("[1M]", "").strip() == clean_id:
                _name_key = _key + "_NAME"
                _custom = os.environ.get(_name_key)
                if _custom:
                    return _custom

    # Strategy 3: Use display_name from Claude Code if available
    if display_name:
        return display_name.replace("[1M]", "").strip()

    # Strategy 4: Fall back to raw model id cleaned up
    if model_id:
        return clean_id

    return "?"


def resolve_context_used(data):
    """Get used token count from various possible field names."""
    ctx = data.get("context_window") or {}

    # Try multiple possible field names across different suppliers
    for key in ("total_input_tokens", "input_tokens", "prompt_tokens",
                 "total_tokens", "tokens_used", "used_tokens"):
        val = ctx.get(key)
        if val:
            return val

    return 0


def resolve_context_total(data):
    """Get context window size from various possible field names."""
    ctx = data.get("context_window") or {}

    for key in ("context_window_size", "max_tokens", "total_context",
                 "window_size", "max_context_tokens"):
        val = ctx.get(key)
        if val:
            return val

    return 200_000  # default fallback


def resolve_context_pct(data):
    """Get used percentage, computing from raw tokens if not provided."""
    ctx = data.get("context_window") or {}

    # Direct percentage field
    pct = ctx.get("used_percentage")
    if pct is not None:
        return pct

    # Compute from raw tokens
    used = resolve_context_used(data)
    total = resolve_context_total(data)
    if total > 0:
        return round(used / total * 100, 1)

    return None


def resolve_api_duration_ms(data):
    """Get cumulative API duration in ms."""
    cost = data.get("cost") or {}
    for key in ("total_api_duration_ms", "api_duration_ms", "response_time_ms",
                 "total_latency_ms", "api_latency_ms"):
        val = cost.get(key)
        if val:
            return val
    return 0


def resolve_session_duration_ms(data):
    """Get total session duration in ms."""
    cost = data.get("cost") or {}
    for key in ("total_duration_ms", "session_duration_ms", "total_latency_ms",
                 "elapsed_ms"):
        val = cost.get(key)
        if val:
            return val
    return 0


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        return

    state = load_state()
    now = time.time()

    model = data.get("model") or {}
    cost = data.get("cost") or {}

    name   = resolve_display_name(model)
    used   = resolve_context_used(data)
    total  = resolve_context_total(data)
    pct    = resolve_context_pct(data)
    api_ms = resolve_api_duration_ms(data)
    sess_ms= resolve_session_duration_ms(data)

    # --- per-request tracking via cumulative api_ms delta ---
    prev_api = state.get("prev_api_cum_ms")
    last_req = state.get("last_req_str")
    last_at  = state.get("last_req_seen_at", 0)

    # prev_api is None only on very first invocation; skip detection then
    if prev_api is not None and api_ms > prev_api:
        last_req = fmt_duration(api_ms - prev_api)
        last_at  = now
        state["last_req_str"]       = last_req
        state["last_req_seen_at"]   = last_at

    # fade old request time after 20s
    if last_req and now - last_at > 20:
        last_req = None

    state["prev_api_cum_ms"] = api_ms
    save_state(state)

    pct_str = f"{pct:.0f}%" if pct is not None else "--"
    req_str = f"{DIM}req:{RESET}{last_req}" if last_req else f"{DIM}req:{RESET}--"

    line = (
        f" {BOLD}{CYAN}{name}{RESET}"
        f"  {fmt_tokens(used)}/{fmt_tokens(total)}"
        f"  {bar(pct)}"
        f"  {pct_str}"
        f"  {req_str}"
        f"  {DIM}{fmt_duration(sess_ms)}{RESET}"
    )
    print(line)


if __name__ == "__main__":
    main()
