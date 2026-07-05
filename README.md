# claude-code-statusline

A minimalist, vendor-agnostic status line for [Claude Code](https://claude.ai/code). Works with any model provider — Anthropic, OpenAI, LiteLLM, Ollama, Gemini, and more.

一款简洁、供应商无关的 Claude Code 状态栏工具。支持任意模型提供商。

## Features / 特性

- **Model name display** — resolves friendly names via env vars, works with any provider
- **Context usage bar** — visual bar shows used/total tokens with color-coded levels
- **Per-request latency** — tracks the last API request duration automatically
- **Session duration** — shows how long the current session has been running
- **Vendor-agnostic** — parses multiple field name conventions across different providers
- **Zero dependencies** — pure Python 3, no pip install needed

## Installation / 安装

### 1. Save the script / 保存脚本

```bash
mkdir -p ~/.claude
curl -sSL https://raw.githubusercontent.com/qingcheng66/claude-code-statusline/main/statusline.py -o ~/.claude/statusline.py
```

### 2. Configure in settings.json / 加入设置

Edit `~/.claude/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 ~/.claude/statusline.py"
  }
}
```

Restart Claude Code to see the status line.

## Custom Display Names / 自定义模型名称

Set environment variables matching your model ID (uppercased):

```bash
export CLAUDE_CODE_STATUSLINE_DEEPSEEK-V4-FLASH=DeepSeek-V4
export CLAUDE_CODE_STATUSLINE_GPT-4O=My-GPT4
```

Legacy `ANTHROPIC_DEFAULT_*_MODEL_NAME` vars also work.

## How it looks / 效果预览

```
 DeepSeek-V4  12K/200K  ████░░░░░░  6%  req:3s  5m12s
```

- **Model**: cyan bold
- **Context bar**: green (<30%) / yellow (<60%) / orange (<80%) / red (>=80%)
- **Last request**: auto-detected from cumulative API duration, fades after 20s
- **Session time**: dimmed

## Requirements / 依赖

- Python 3.6+
- Claude Code (status line JSON piped via stdin)

## License / 许可

MIT
