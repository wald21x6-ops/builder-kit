# Installing Builder Kit (instructions for the AI agent)

You are an AI coding agent (Claude Code or similar). A user gave you this repository's link and wants Builder Kit installed.
Follow these steps in order. Speak to the user in plain words: they may not be technical.

**What this installs:** a Claude Code plugin (8 skills, 4 automatic hooks, 3 small tools) into the user's Claude
folder. The hooks run on this computer only: they load project notes at session start, check question boxes for jargon,
guard dangerous commands, deploys and paid API calls, and ask for proof before Claude says "done". Nothing is sent
anywhere, and there's no tracking. Tell the user this in one or two sentences before installing, and say it takes about 10 minutes
including setup.

## 1. Check the basics
Run `git --version` and `node --version`.
- **Git missing or Node older than 22:** tell the user what's missing and ask before installing.
  - Windows: `winget install -e --id Git.Git` and `winget install -e --id OpenJS.NodeJS.LTS`
  - Mac: `xcode-select --install` and `brew install node`
  - Linux: the distro's package manager, or nodejs.org for Node.

  After installing, open a new terminal or restart the agent so the new commands are found.

## 2. Install the plugin
Claude Code loads any plugin placed in its `skills` folder. The folder is `$CLAUDE_CONFIG_DIR` if that's set, otherwise
`~/.claude` (Windows: `%USERPROFILE%\.claude`).

```bash
git clone https://github.com/wald21x6-ops/builder-kit.git ~/.claude/skills/builder-kit
```
Windows PowerShell:
```powershell
git clone https://github.com/wald21x6-ops/builder-kit.git "$env:USERPROFILE\.claude\skills\builder-kit"
```
If the folder already exists, update it instead: `git -C ~/.claude/skills/builder-kit pull`.

(Alternative for people who use the plugin marketplace: `claude plugin marketplace add wald21x6-ops/builder-kit`, then
`claude plugin install builder-kit@builder-kit`. Use one method, not both.)

## 3. Check it works
```bash
node ~/.claude/skills/builder-kit/test/hooks.test.mjs
```
Every line should say PASS. If the `claude` command is available, `claude plugin list` should show
`builder-kit@skills-dir … ✔ loaded`.

## 4. Set it up (same session, no restart needed for this part)
Read `~/.claude/skills/builder-kit/skills/builder-setup/SKILL.md` and follow it now. It checks the computer, makes the
user's profile through a short interview, and sets up research scraping (a free local reader, their own scraper keys,
or both). Never ask for API keys in chat. The setup opens a local file where the user pastes keys themselves.

## 5. Finish
Tell the user:
1. **Start a new Claude Code session** (or run `/reload-plugins` in the terminal) so the skills and automatic checks load.
2. Then just describe what they want, in their own words: *"make me a website for my bakery"*, *"I need an app where
   customers can track their orders"*, *"build an AI that answers my shop's phone"*. The kit asks a few questions, does the
   research, shows a one-screen plan to approve, builds, and proves it works.

**Update later:** `git -C ~/.claude/skills/builder-kit pull` · **Remove:** delete the `~/.claude/skills/builder-kit` folder.
