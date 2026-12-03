# Claude Cleanup for Windows

这是参照原 macOS 版制作的精简 Windows 版本，支持 Claude Code 默认目录的只读审计、可选缓存清理和本地登录信息清理。需要 Windows 和 Python 3.10+。

在 PowerShell 中进入本目录：

```powershell
python .\scripts\claude_cleanup.py --audit
python .\scripts\claude_cleanup.py
```

第二条命令交互选择操作，展示清单并要求输入 `CONFIRM`。请先退出 Claude。脚本不会终止进程；不支持自定义 CLAUDE_CONFIG_DIR、链接或重解析点。它先完整复制 `.claude`，按内容哈希校验并备份 `.claude.json`，再把选中项目移到备份的 `removed` 目录，而不是系统回收站。登录清理移除 `.credentials.json` 和 `.claude.json` 的 `oauthAccount`；Windows 凭据管理器和 Desktop 登录态不在范围内。不会改时区、遥测设置或轮换机器 ID。

项目、会话、历史、技能、插件和设置不会作为清理目标。备份位于 `%USERPROFILE%\ClaudeBackups`，可能包含凭据和个人资料。恢复前退出 Claude，先另行备份当前状态，再按需从备份恢复；不要直接覆盖正在使用的目录。中途出错请检查终端记录及备份，可能部分完成。此工具不能清除服务器记录，也不保证影响平台账号判断。

原项目：https://github.com/markjizhi/claude-anti-ban-stable-use/tree/main/skills/claude-cleanup
