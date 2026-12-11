#!/usr/bin/env python3
"""Tokenomics audit for Claude Code.

Reads your local session transcripts (~/.claude/projects/*/*.jsonl) and
~/.claude/settings.json, and reports where your tokens go. Read-only.
Standard library only. Nothing leaves your machine.

Usage: python3 audit.py [--days 7] [--top 8] [--json]
"""
import argparse
import glob
import json
import os
import time

HOME = os.path.expanduser("~")
CLAUDE = os.path.join(HOME, ".claude")


def usage_rows(path):
    """Yield the usage dict of every assistant API call in one transcript."""
    seen = set()
    with open(path, errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            msg = d.get("message")
            if not isinstance(msg, dict):
                continue
            u = msg.get("usage")
            if not u:
                continue
            # One API response can be split over several lines; count it once.
            key = msg.get("id") or d.get("requestId") or d.get("uuid")
            if key in seen:
                continue
            seen.add(key)
            model = msg.get("model", "?")
            if model == "<synthetic>":
                continue
            yield u, model


def ctx(u):
    return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0)
            + u.get("cache_creation_input_tokens", 0))


def audit(days, top):
    cutoff = time.time() - days * 86400
    files = [p for p in glob.glob(os.path.join(CLAUDE, "projects", "*", "*.jsonl"))
             if os.path.getmtime(p) >= cutoff]
    tot = {"calls": 0, "input": 0, "cache_read": 0, "cache_write": 0, "output": 0}
    models, sessions, firsts = {}, [], []
    for p in files:
        s = {"calls": 0, "cache_read": 0, "output": 0, "peak_ctx": 0}
        first = None
        for u, model in usage_rows(p):
            c = ctx(u)
            if first is None:
                first = c
            s["calls"] += 1
            s["cache_read"] += u.get("cache_read_input_tokens", 0)
            s["output"] += u.get("output_tokens", 0)
            s["peak_ctx"] = max(s["peak_ctx"], c)
            tot["calls"] += 1
            tot["input"] += u.get("input_tokens", 0)
            tot["cache_read"] += u.get("cache_read_input_tokens", 0)
            tot["cache_write"] += u.get("cache_creation_input_tokens", 0)
            tot["output"] += u.get("output_tokens", 0)
            m = models.setdefault(model, {"calls": 0, "context": 0, "output": 0})
            m["calls"] += 1
            m["context"] += c
            m["output"] += u.get("output_tokens", 0)
        if s["calls"]:
            proj = os.path.basename(os.path.dirname(p))
            s["session"] = proj + "/" + os.path.basename(p)[:8]
            sessions.append(s)
            if first:
                firsts.append(first)
    sessions.sort(key=lambda s: s["cache_read"], reverse=True)
    read_total = tot["input"] + tot["cache_read"] + tot["cache_write"]
    return {
        "days": days,
        "sessions": len(sessions),
        "totals": tot,
        "context_share": round(read_total / max(1, read_total + tot["output"]), 4),
        "avg_context_per_call": read_total // max(1, tot["calls"]),
        "median_startup_context": sorted(firsts)[len(firsts) // 2] if firsts else None,
        "models": models,
        "top_sessions": sessions[:top],
        "settings": settings_flags(),
    }


def settings_flags():
    out = {}
    path = os.path.join(CLAUDE, "settings.json")
    try:
        d = json.load(open(path))
    except (OSError, ValueError):
        return {"error": "no readable ~/.claude/settings.json"}
    out["model"] = d.get("model", "(default)")
    out["effortLevel"] = d.get("effortLevel", "(default)")
    out["autoCompactWindow"] = {k: v["autoCompactWindow"]
                                for k, v in d.get("modelSettings", {}).items()
                                if isinstance(v, dict) and "autoCompactWindow" in v}
    out["env"] = {k: v for k, v in d.get("env", {}).items()
                  if k in ("ENABLE_CLAUDEAI_MCP_SERVERS", "MAX_THINKING_TOKENS",
                           "CLAUDE_CODE_MAX_OUTPUT_TOKENS", "ENABLE_TOOL_SEARCH")}
    out["enabledPlugins"] = [k for k, v in d.get("enabledPlugins", {}).items() if v]
    out["disableClaudeAiConnectors"] = d.get("disableClaudeAiConnectors", "(default)")
    out["syncClaudeAiSkills"] = d.get("syncClaudeAiSkills", "(default)")
    out["claude_md_bytes"] = sum(
        os.path.getsize(p) for p in glob.glob(os.path.join(CLAUDE, "*.md")))
    return out


def fmt(n):
    for unit, size in (("B", 1e9), ("M", 1e6), ("k", 1e3)):
        if n >= size:
            return f"{n / size:.1f}{unit}"
    return str(n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--top", type=int, default=8)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = audit(a.days, a.top)
    if a.json:
        print(json.dumps(r, indent=2))
        return
    t = r["totals"]
    print(f"Last {r['days']} days: {r['sessions']} sessions, {t['calls']} API calls")
    print(f"  context re-read (cache read): {fmt(t['cache_read'])}")
    print(f"  context written (cache write): {fmt(t['cache_write'])}")
    print(f"  output (replies + thinking):   {fmt(t['output'])}")
    print(f"  context share of all tokens:   {r['context_share'] * 100:.1f}%")
    print(f"  avg context per call:          {fmt(r['avg_context_per_call'])}")
    print(f"  median startup context:        {fmt(r['median_startup_context'] or 0)}")
    print("\nBy model (calls / context / output):")
    for m, v in sorted(r["models"].items(), key=lambda x: -x[1]["context"]):
        print(f"  {m}: {v['calls']} / {fmt(v['context'])} / {fmt(v['output'])}")
    print("\nHeaviest sessions (cache read, peak context, calls):")
    for s in r["top_sessions"]:
        print(f"  {fmt(s['cache_read']):>7}  peak {fmt(s['peak_ctx']):>6}  "
              f"{s['calls']:>5} calls  {s['session']}")
    print("\nSettings:")
    for k, v in r["settings"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
