---
name: tokenomics
description: Audit and cut Claude Code token usage. Measures where tokens go from local session transcripts and /context, ranks the fixes by impact, applies the settings changes the user approves, then measures again. Use when the user hits the 5-hour or weekly usage limit too fast, says Claude eats too many tokens, asks why a session is expensive, or wants their usage to last longer or cost less.
---

# Tokenomics

Most Claude Code usage is not the replies. It is the context: every API call re-reads the whole conversation so far, plus the startup context (system prompt, tool names, MCP server instructions, skill descriptions, CLAUDE.md). A session at 300k tokens of context pays about 300k tokens of reads on every tool call. Output is usually 1 to 5% of the total.

So the order of fixes is almost always:

1. Keep context per call small (compaction, fresh sessions).
2. Shrink the startup context every session pays.
3. Lower thinking and model cost.

Measure first. Don't guess.

## 1. Measure

Run both and keep the numbers. You compare against them in step 5.

```sh
python3 <skill-dir>/scripts/audit.py --days 7
claude -p "/context"
```

`audit.py` reads `~/.claude/projects/*/*.jsonl` and `~/.claude/settings.json` locally. It prints total context re-read against output, average context per call, median startup context, a per-model split, the heaviest sessions with their peak context, and the token-relevant settings. `claude -p "/context"` prints a fresh session's startup context by category (system prompt, tools, MCP tools, memory files, skills) without spending a model call. Run it from the folder the user usually works in, because project settings and MCP servers differ per folder.

Interactive sessions load a few servers that `-p` mode may skip (browser and computer-use tools, for example). Ask the user to run `/context` in a real session for the exact number.

## 2. Diagnose

Read the numbers against this table. Report only the rows that apply, biggest first, with the measured figure next to each.

| Sign | Cause | Fix |
|---|---|---|
| Average context per call above ~120k | Sessions run long before compacting | Remove any raised `autoCompactWindow` in `modelSettings`, or set it lower. Start a fresh session (`/clear`) per task |
| Peak context near the model's window, hundreds of calls in one session | One session used for many tasks | `/clear` between tasks; write what carries over into the repo's docs, not the chat |
| Startup context above ~25k | Connectors, MCP servers, plugins, skills, big CLAUDE.md | See step 3 |
| Output above ~5% of total, or high effort set everywhere | Thinking budget | `effortLevel: "medium"` as the default; raise per task with `/effort` |
| Nearly all calls on the largest model | Model choice | Default to a smaller model (`"model": "sonnet"`) and switch with `/model` for hard work |
| Many subagents per session | Each subagent starts its own context | Fewer, deeper subagents; give read-only search agents a smaller model |

Plans with usage limits count the larger models faster than the smaller ones, so the model fix matters more on a subscription than the raw token count suggests.

## 3. Startup context, part by part

Use the `/context` categories.

- **MCP tools and server instructions.** Even when tool schemas are deferred, every server's instructions and the full list of tool names load each session. claude.ai connectors (Gmail, Drive, Airtable and the rest) load into Claude Code too. `"disableClaudeAiConnectors": true` in user settings (or the env var `ENABLE_CLAUDEAI_MCP_SERVERS=false`) turns all of them off in Claude Code; they keep working on claude.ai. For local servers, remove the ones a project doesn't use with `claude mcp remove`, or scope them to the projects that need them (`claude mcp add --scope project`).
- **Skills.** Each skill's description loads every session. Remove skills nobody uses. `skillOverrides` with `"name-only"` moves the text around rather than removing it, so measure before counting it as a saving. `"syncClaudeAiSkills": false` removes skills synced from claude.ai, including pdf, docx, pptx and xlsx: ask first, many people use those.
- **Plugins.** A plugin's skills and agents can't be hidden one at a time. Keep it or disable it in `/plugin`.
- **Memory files.** CLAUDE.md files load in full. Over ~2k tokens, look for content the repo already records (structure, history), rules that duplicate defaults, and long examples. Move detail that only some tasks need into a skill, which loads only when used.
- **Hooks.** `SessionStart` and `UserPromptSubmit` hooks can inject text into every session or every prompt. Check `settings.json` hooks for any that print large blocks.

## 4. Apply

Settings changes are the user's call. For each one: say what it changes, the measured saving, and the trade-off, then wait for a yes.

- Back up first: `cp ~/.claude/settings.json ~/.claude/settings.json.bak-$(date +%Y%m%d-%H%M%S)`.
- Edit JSON with a parser (`python3 -c 'import json …'` or `jq`), never with `sed`.
- Change only the keys agreed on. Leave permissions, hooks and auto-mode rules alone.
- If the user has several machines, each has its own `~/.claude/settings.json`. Offer to repeat the change there.

Settings take effect in new sessions only.

## 5. Measure again

Run `claude -p "/context"` again and report before and after for each category that changed. If a change saved nothing, revert it and say so. Report the habit changes (fresh sessions per task) separately: their effect shows in `audit.py` after a few days of use, not right away.

## Rules

- Never delete session history to "save tokens". Transcripts on disk cost nothing at runtime.
- Never turn off a safety hook, permission rule or auto-mode rule to save tokens.
- Don't name a setting that you haven't seen in the official docs (code.claude.com/docs) or in the user's own settings. If unsure, check the docs first.
