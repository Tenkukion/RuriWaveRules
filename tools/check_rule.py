"""单条规则离线检查。与发布工具共用读取器和字段约束。"""
import argparse
import json
from pathlib import Path
import sys

from build_release import read, validate_rule


def check_file(path):
    if not path.is_file() or path.stat().st_size > 512 * 1024:
        raise ValueError('请提供不超过 512 KiB 的普通 JSON 文件')
    rule = read(path)
    if not isinstance(rule, dict):
        raise ValueError('每份文件只放一个 JSON 对象')
    for field in ('search', 'catalog'):
        if not isinstance(rule.get(field), dict):
            raise ValueError(f'{field} 缺失或不是对象')
    validate_rule(rule)
    return rule


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='单个规则 JSON 文件')
    args = parser.parse_args()
    try:
        rule = check_file(args.file)
    except json.JSONDecodeError as exc:
        error = f'第 {exc.lineno} 行、第 {exc.colno} 列的 JSON 语法有误'
    except OSError:
        error = '无法读取文件，请核对路径和读取权限'
    except UnicodeError:
        error = '请使用有效的 UTF-8 编码'
    except (TypeError, KeyError, RecursionError, AttributeError):
        error = '请检查嵌套结构和字段类型'
    except ValueError as exc:
        error = str(exc)
        if error.startswith('search.parameters:'):
            error = 'search.parameters 中须有一个完整的 {query} 值，参数最多 32 个，固定值不能带花括号'
    else:
        print(f"格式通过  {rule['id']}  版本 {rule['version']}  schema {rule['schema']}")
        return 0
    print('未通过  ' + error, file=sys.stderr)
    return 1


if __name__ == '__main__':
    # Keep Chinese diagnostics readable when redirected or piped on Windows.
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
    sys.exit(main())
