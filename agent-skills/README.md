# Agent skills for Kakao Compose

Skills that teach coding agents to write Compose UI tests with Kakao Compose the way this project recommends:
nodes are found by test tag, screens are small and reusable, and missing tags are added to the UI.

| Skill | Use it to |
|---|---|
| `write-kakao-compose-ui-tests` | Write tests and screens for a feature |
| `add-compose-test-tags` | Add or clean up test tags in the UI layer |
| `review-kakao-compose-ui-tests` | Audit, stabilise or refactor existing tests |

They use the open [Agent Skills](https://agentskills.io) format, so one copy serves every agent.

## Install

**Claude Code**

```
/plugin install kakao-compose --marketplace KakaoCup/Multiplatform
```

**Codex**

```bash
codex plugin marketplace add KakaoCup/Multiplatform
codex plugin add kakao-compose@kakaocup
```

**Antigravity**

```bash
agy plugin install https://github.com/KakaoCup/Multiplatform/tree/master/agent-skills
```

**Amp, or any agent, for a whole team:** copy the three folders from `agent-skills/skills/` into `.agents/skills/` in
your project and commit them. Codex, Antigravity and Amp read that folder. Claude Code reads `.claude/skills/`, so also
copy or symlink them there if your team uses it.

## Use

Describe the task ("write UI tests for the checkout screen") or name the skill: `/write-kakao-compose-ui-tests` in
Antigravity, `/kakao-compose:write-kakao-compose-ui-tests` in Claude Code with the plugin, `$write-kakao-compose-ui-tests`
in Codex. Recent Codex versions show the model only skill names, so naming the skill is the most reliable there.

## Develop

`skills/` is the only copy. `.agents/skills` and `.claude/skills` in this repository are symlinks to it, so agents
working here use the skills too. On Windows, clone with `git config core.symlinks true`.

```bash
python3 -m unittest discover agent-skills/tests   # audit script tests
claude plugin validate ./agent-skills
agy plugin validate ./agent-skills
```

The Kotlin in `write-kakao-compose-ui-tests/references/example.md` is meant to compile and pass as it stands. If you
change it or the library API, paste it into `sample-kmp` and run it.
