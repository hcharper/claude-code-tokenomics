# tokenomics: make your Claude Code usage limit last longer

A Claude Code skill for when Claude eats through your tokens and you hit the 5-hour limit or the weekly limit too fast. It measures where your usage actually goes, then cuts the waste. Works on Claude Pro and Max plans and on API billing.

I kept hitting my 5-hour limit and assumed Claude was writing too much. It wasn't. Over one week my sessions produced 7M tokens of output and re-read 2.2B tokens of context. Every tool call re-reads the whole conversation so far, and my sessions were running up to 566k tokens before they compacted. A fresh session also started at 52k tokens before I typed anything, mostly claude.ai connectors I never use in code.

After the changes this skill walks you through, a new session starts at 17k.

## What it does

1. Runs `scripts/audit.py`, which reads your local transcripts in `~/.claude/projects` and prints context re-read against output, average context per call, startup context, a per-model split and your heaviest sessions.
2. Runs `claude -p "/context"` to break the startup context down by category.
3. Ranks the fixes by measured impact: compaction window, fresh sessions per task, connectors and MCP servers, skills, CLAUDE.md size, effort level, default model.
4. Proposes each settings change with its saving and its trade-off, and changes nothing until you say yes. It backs up `settings.json` first.
5. Measures again and reverts anything that saved nothing.

The audit script uses only the Python standard library, and nothing leaves your machine.

## Install

```sh
git clone https://github.com/hcharper/claude-code-tokenomics.git
cp -r claude-code-tokenomics/tokenomics ~/.claude/skills/
```

Then, in Claude Code, ask "why am I hitting my limit so fast?" or type `/tokenomics`.

You can also run the audit on its own:

```sh
python3 ~/.claude/skills/tokenomics/scripts/audit.py --days 7
```

## FAQ

### Why does Claude Code use so many tokens?

Every message and every tool call sends the whole conversation back to the model. A session sitting at 300k tokens of context costs about 300k tokens each time Claude reads a file or runs a command. In my week of use, the replies were 0.3% of the total.

### Why do I hit the 5-hour limit so fast?

Usually one of three things: sessions that run for hours without a `/clear`, a large startup context from connectors, MCP servers and skills, or doing everything on the biggest model at high effort. The audit tells you which one it is for you.

### How do I make my Claude usage last longer?

Start a fresh session for each task, keep the compaction window at its default, turn off connectors and MCP servers you don't use in code, set effort to medium, and use a smaller model for routine work. The skill measures each of these before and after so you can see what each one saved.

### Does it help with the weekly limit?

The same tokens count toward both limits, so anything that lowers your usage per session stretches the weekly limit too.

## What it won't do

It won't delete session history, turn off safety hooks or permission rules, or touch a setting you didn't approve.

## License

MIT
