"""按目录和 Git 历史更新 README 中的来源表，其余正文保持原样。"""
import argparse
from datetime import date
import html
import re
import subprocess
import sys
from urllib.parse import quote

from build_release import ROOT, load

START = '<!-- sources:start -->'
END = '<!-- sources:end -->'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, encoding='utf-8').strip()


def changed_on(path):
    stamp = git('log', '-1', '--format=%cs', '--', ':(literal)' + path)
    if not stamp:
        raise ValueError(f'{path} 尚无提交记录，请先提交规则文件')
    return date.fromisoformat(stamp).isoformat()


def table(config, entries, last_change):
    rows = ['| 来源 | 规则版本 | 文件更新日期 |', '| --- | --- | --- |']
    for item, rule in zip(config['rules'], entries, strict=True):
        # Only text belongs in the label, even when a name has Markdown characters.
        label = html.escape(' '.join(rule['name'].split()))
        label = re.sub(r'([\\|*_\[\]`~])', r'\\\1', label)
        path = item['file']
        rows.append(f"| [{label}]({quote(path)}) | {rule['version']} | {last_change(path)} |")
    return '\n'.join(rows)


def replace_table(text, body):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError('README 中的来源表标记缺失、重复或顺序错误')
    return text.split(START)[0] + START + '\n' + body + '\n' + END + text.split(END)[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='只检查差异，不写入文件')
    args = parser.parse_args()
    try:
        config, _, entries = load()
        if git('rev-parse', '--is-shallow-repository') != 'false':
            raise ValueError('请使用完整 Git 历史，以免把浅克隆日期误写为文件日期')
        if git('status', '--porcelain', '--', 'rules', 'catalog.json'):
            raise ValueError('请先提交规则及目录改动，再生成更新日期')
        readme = ROOT / 'README.md'
        original = readme.read_bytes()
        newline = '\r\n' if b'\r\n' in original else '\n'
        body = table(config, entries, changed_on)
        updated = replace_table(original.decode('utf-8').replace('\r\n', '\n'), body)
        data = updated.replace('\n', newline).encode('utf-8')
        if data == original:
            print('来源表已是最新')
        elif args.check:
            parser.exit(1, '来源表需要更新，请运行 python -B tools/update_readme.py\n')
        else:
            readme.write_bytes(data)
            print(f'已更新 {len(entries)} 条来源')
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    main()
