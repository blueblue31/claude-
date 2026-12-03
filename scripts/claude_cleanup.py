#!/usr/bin/env python3
"""Windows Claude Code local audit and selective cleanup. Python 3.10+."""
import argparse, datetime, hashlib, json, os, pathlib, shutil, subprocess, sys

HOME = pathlib.Path.home()
CLAUDE = HOME / '.claude'
CONFIG = HOME / '.claude.json'
CREDENTIAL = CLAUDE / '.credentials.json'
CACHE_NAMES = ('cache', 'stats-cache.json', 'telemetry', 'usage-data', 'usage.jsonl', 'usage.with-fix.jsonl')

def reject_links(path):
    for p in (path, *path.parents):
        if p.exists() and (p.is_symlink() or bool(p.lstat().st_file_attributes & 0x400)):
            raise RuntimeError(f'路径包含链接或重解析点：{p}')

def check_tree(root):
    reject_links(root)
    if root.is_dir():
        for current, dirs, files in os.walk(root, followlinks=False):
            for name in dirs + files:
                reject_links(pathlib.Path(current) / name)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()

def manifest(root):
    result = {}
    if not root.exists(): return result
    for p in [root, *root.rglob('*')]:
        reject_links(p)
        rel = str(p.relative_to(root))
        result[rel] = {'type': 'dir'} if p.is_dir() else {'type': 'file', 'sha256': digest(p)}
    return result

def processes():
    result = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode: raise RuntimeError('无法检查进程，已停止')
    import csv, io
    return [r[0] for r in csv.reader(io.StringIO(result.stdout)) if r and r[0].lower() in ('claude.exe', 'claude-code.exe')]

def main():
    p = argparse.ArgumentParser(description='Windows Claude Code 本机清理')
    p.add_argument('--audit', action='store_true', help='只读审计')
    a = p.parse_args()
    if sys.platform != 'win32': raise RuntimeError('仅支持 Windows')
    targets = [CLAUDE / n for n in CACHE_NAMES if (CLAUDE / n).exists()]
    print('默认配置目录:', CLAUDE, '\n配置文件存在:', CONFIG.is_file(), '\n凭据文件存在:', CREDENTIAL.is_file())
    print('可选缓存:', *[str(x) for x in targets], sep='\n  ')
    running = processes()
    print('Claude 进程:', ', '.join(running) if running else '未检测到')
    print('自定义 CLAUDE_CONFIG_DIR:', '已设置' if os.environ.get('CLAUDE_CONFIG_DIR') else '未设置')
    if a.audit: return
    if not sys.stdin.isatty(): raise RuntimeError('需要在交互式终端运行')
    if os.environ.get('CLAUDE_CONFIG_DIR'): raise RuntimeError('检测到自定义配置目录，请先人工检查')
    if running: raise RuntimeError('请先正常退出全部 Claude 程序后重试')
    cache = input('清理上述缓存？[y/N] ').lower().strip() == 'y'
    login = input('清除 Claude Code 登录凭据及 oauthAccount？[y/N] ').lower().strip() == 'y'
    if not cache and not login: print('未选择操作。'); return
    selected = (targets if cache else []) + ([CREDENTIAL] if login and CREDENTIAL.exists() else [])
    for path in [CLAUDE, CONFIG, HOME / 'ClaudeBackups', *selected]:
        check_tree(path)
    if not CLAUDE.is_dir(): raise RuntimeError('缺少 .claude，无法完成备份')
    config_data = None
    if login and CONFIG.exists():
        config_data = json.loads(CONFIG.read_text(encoding='utf-8-sig'))
        if not isinstance(config_data, dict): raise RuntimeError('配置不是 JSON 对象')
    print('将备份整个 .claude 和 .claude.json；移动：', *map(str, selected), sep='\n  ')
    print('账号字段:', '移除 oauthAccount' if login and config_data is not None else '不修改')
    if input('输入 CONFIRM 执行，其他输入取消：').strip() != 'CONFIRM': print('已取消。'); return
    if processes(): raise RuntimeError('检测到 Claude 运行，未执行')
    for path in [CLAUDE, CONFIG, HOME / 'ClaudeBackups', *selected]: check_tree(path)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup = HOME / 'ClaudeBackups' / ('windows-cleanup-' + stamp)
    before = manifest(CLAUDE)
    backup.mkdir(parents=True)
    print('备份位置:', backup, flush=True)
    shutil.copytree(CLAUDE, backup / 'dot-claude')
    if before != manifest(CLAUDE) or before != manifest(backup / 'dot-claude'): raise RuntimeError('备份校验失败；未清理原文件')
    if CONFIG.is_file():
        shutil.copy2(CONFIG, backup / 'claude.json')
        if digest(CONFIG) != digest(backup / 'claude.json'): raise RuntimeError('配置备份校验失败')
    (backup / 'manifest.json').write_text(json.dumps(before, ensure_ascii=False, indent=2), encoding='utf-8')
    if processes(): raise RuntimeError('备份期间 Claude 已启动；未清理原文件')
    quarantine = backup / 'removed'
    quarantine.mkdir()
    for i, path in enumerate(selected):
        check_tree(path)
        if path.exists():
            dest = quarantine / (str(i) + '-' + path.name)
            shutil.move(str(path), str(dest))
            print('已移入备份:', path, '->', dest, flush=True)
    if login and config_data is not None and 'oauthAccount' in config_data:
        del config_data['oauthAccount']
        temp = CONFIG.with_name('.claude.json.cleanup.tmp')
        if temp.exists(): raise RuntimeError('临时文件已存在，停止')
        with temp.open('x', encoding='utf-8') as f:
            json.dump(config_data, f, ensure_ascii=False, indent=2); f.write('\n')
        os.replace(temp, CONFIG)
        print('已移除 oauthAccount')
    print('完成。备份含敏感资料，请妥善保管。')

if __name__ == '__main__':
    try: main()
    except (OSError, ValueError, RuntimeError) as e:
        print('停止：', e, '；请查看上方记录，可能已部分完成。', file=sys.stderr); sys.exit(2)
