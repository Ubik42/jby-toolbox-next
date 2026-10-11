"""Read legacy archives as data. Never import or execute archive contents."""
from __future__ import annotations

import argparse
import ast
import collections
import csv
import hashlib
import io
import json
import re
import struct
import sys
import warnings
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
TEXT_EXT = {'.py', '.mel', '.txt', '.md', '.json', '.cpp', '.h', '.ini'}
BINARY_EXT = {'.mll', '.pyd', '.dll', '.exe', '.so', '.bundle', '.dylib'}
PATTERNS = {
    'python2_names': r'\b(execfile|unicode|basestring|xrange|long|raw_input|reload|ConfigParser|cPickle)\b',
    'old_qt': r'\b(PySide2|PySide|PyQt4|PyQt5|shiboken2|shiboken)\b',
    'pymel': r'\bpymel\b',
    'api1': r'\b(maya\.OpenMaya\w*|from maya import OpenMaya\w*)\b',
    'api2': r'\bmaya\.api\b',
    'plugin_load': r'\bloadPlugin\b',
    'dynamic_execution': r'\b(execfile|eval|exec)\s*\(',
    'startup_or_path': r'(sys\.path|putenv|MAYA_SCRIPT_PATH|MAYA_PLUG_IN_PATH|XBMLANGPATH|userSetup)',
    'external_process': r'\b(subprocess|os\.system|os\.startfile|Popen|shell=True)\b',
    'file_delete': r'\b(os\.remove|os\.unlink|shutil\.rmtree|deleteFile)\b',
    'scene_jobs': r'\b(scriptJob|scriptNode|addCallback|addEventCallback)\b',
    'hardcoded_path': r'[A-Za-z]:[/\\]',
}


def decoded_name(info):
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode('cp437')
    try:
        return raw.decode('gbk')
    except UnicodeDecodeError:
        return info.filename


def decode_text(data):
    for enc in ('utf-8-sig', 'gb18030'):
        try:
            return data.decode(enc).replace('\r\r\n', '\n').replace('\r\n', '\n'), enc
        except UnicodeDecodeError:
            pass
    return data.decode('utf-8', errors='replace'), 'utf-8-replacement'


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def scan_source(name, data):
    text, encoding = decode_text(data)
    findings = {}
    lines = text.splitlines()
    for tag, pattern in PATTERNS.items():
        matches = [{'line': i + 1, 'text': line.strip()[:260]}
                   for i, line in enumerate(lines) if re.search(pattern, line)]
        if matches:
            findings[tag] = matches
    result = {'path': name, 'encoding': encoding, 'lines': len(lines), 'findings': findings}
    if name.endswith('.py'):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', SyntaxWarning)
                tree = ast.parse(text.lstrip('\ufeff'), filename=name)
            imports, functions = [], []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(a.name for a in node.names)
                elif isinstance(node, ast.ImportFrom):
                    imports.append('.' * node.level + (node.module or ''))
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    functions.append({'name': node.name, 'line': node.lineno, 'kind': type(node).__name__})
            result.update(python3_parse='pass', imports=sorted(set(imports)), symbols=functions)
        except (SyntaxError, ValueError) as exc:
            result.update(python3_parse='fail', parse_error=str(exc),
                          imports=sorted(set(re.findall(r'^\s*(?:from|import)\s+([\w.]+)', text, re.M))))
    else:
        result['symbols'] = [{'name': m.group(1), 'line': text[:m.start()].count('\n') + 1}
                             for m in re.finditer(r'(?:global\s+)?proc\s+(?:\w+(?:\[\])?\s+)?(\w+)\s*\(', text)]
        result['source_calls'] = re.findall(r'\bsource\s+["\']?([\w.]+)', text)
    result['license_header_candidates'] = [line.strip()[:240] for line in lines[:160]
                                           if re.search(r'copyright|license|author|版权|作者', line, re.I)]
    return result


def binary_info(name, data):
    row = {'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    row['first_16_bytes_hex'] = data[:16].hex()
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            row['container'] = 'zip'
            row['container_entries'] = [{'path': decoded_name(i), 'size': i.file_size,
                                        'encrypted': bool(i.flag_bits & 1)} for i in archive.infolist()]
    if data[:2] == b'MZ' and len(data) >= 64:
        offset = struct.unpack_from('<I', data, 0x3c)[0]
        if offset + 6 <= len(data) and data[offset:offset+4] == b'PE\0\0':
            machine = struct.unpack_from('<H', data, offset + 4)[0]
            row['machine'] = {0x8664: 'x64', 0x14c: 'x86', 0xaa64: 'arm64'}.get(machine, hex(machine))
        # String observations are clues, not a parsed dependency table.
        row['dll_string_candidates'] = sorted(set(x.decode('ascii') for x in
            re.findall(rb'(?i)[A-Za-z][A-Za-z0-9_.-]{1,80}\.dll', data)))
    return row


def nested_inventory(data, prefix, depth=0):
    rows = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(i.file_size for i in archive.infolist()) > 1024**3:
            raise ValueError('Nested archive exceeds 1 GiB audit limit')
        for info in archive.infolist():
            name = decoded_name(info)
            full = prefix + '!/' + name
            row = {'path': full, 'size': info.file_size, 'directory': info.is_dir()}
            if PurePosixPath(name).suffix.lower() in {'.txt', '.bat', '.mod'}:
                row['text'], row['encoding'] = decode_text(archive.read(info))
            rows.append(row)
            if name.lower().endswith('.zip') and depth < 3:
                rows.extend(nested_inventory(archive.read(info), full, depth+1))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path, nargs='?')
    parser.add_argument('--reference', type=Path, required=True)
    args = parser.parse_args()
    if args.archive is None:
        config = json.loads((ROOT / 'config/project.json').read_text(encoding='utf-8'))
        args.archive = Path(config['source_archive'])
    reports = ROOT / 'reports' / 'source-audit'
    reports.mkdir(parents=True, exist_ok=True)
    reference = args.reference.resolve()
    reference.mkdir(parents=True, exist_ok=True)
    inventory, sources, binaries, entries, nested = [], [], [], [], []
    collisions = set()
    with zipfile.ZipFile(args.archive) as archive:
        # Validate every destination before extracting any file.
        destinations = []
        for info in archive.infolist():
            name = decoded_name(info)
            parts = PurePosixPath(name).parts
            if '\\' in name or any(p in ('..', '/') or ':' in p for p in parts):
                raise ValueError('Unsafe archive path: ' + name)
            target = reference.joinpath(*parts).resolve()
            if not target.is_relative_to(reference):
                raise ValueError('Archive path outside reference: ' + name)
            key = str(target).casefold()
            if key in collisions:
                raise ValueError('Archive path collision: ' + name)
            collisions.add(key)
            destinations.append((info, name, target))
        for info, name, target in destinations:
            ext = PurePosixPath(name).suffix.lower()
            row = {'path': name, 'size': info.file_size, 'compressed_size': info.compress_size,
                   'extension': ext, 'directory': info.is_dir(), 'crc32': f'{info.CRC:08x}'}
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                inventory.append(row)
                continue
            data = archive.read(info)  # Also verifies member CRC.
            row['sha256'] = hashlib.sha256(data).hexdigest()
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != row['sha256']:
                raise ValueError('Existing reference differs: ' + name)
            if not target.exists():
                target.write_bytes(data)
            inventory.append(row)
            if ext in {'.py', '.mel'}:
                sources.append(scan_source(name, data))
            if ext in BINARY_EXT:
                binaries.append(binary_info(name, data))
            if ext == '.zip':
                nested.extend(nested_inventory(data, name))
            parts = PurePosixPath(name).parts
            # All direct category files are candidates; runtime menu order is in opaque core.
            if len(parts) == 6 and parts[1:3] == ('resource', 'tools') and parts[4] != 'MST_DATA':
                if ext in {'.py', '.mel', '.mst5', '.rs7', '.exe'}:
                    entry = {'id': hashlib.sha256(name.encode()).hexdigest()[:12],
                             'group': parts[3], 'category': parts[4], 'name': PurePosixPath(name).stem,
                             'path': name, 'extension': ext, 'sha256': row['sha256'],
                             'status': '待迁移', 'logic_read': False, 'maya_validated': False,
                             'license_status': '待核对', 'migration_route':
                             {'.py': 'Python逻辑分离与重写', '.mel': 'MEL逻辑转Python',
                              '.mst5': '专有格式待分析／按行为重建', '.rs7': '专有格式待分析／按行为重建',
                              '.exe': '外部程序，评估是否属于Maya工具范围'}[ext]}
                    if ext in {'.mst5', '.rs7'}:
                        entry['first_16_bytes_hex'] = data[:16].hex()
                        entry['container_observation'] = binary_info(name, data)
                    entries.append(entry)
    source_map = {s['path']: s for s in sources}
    module_candidates = collections.defaultdict(list)
    for source in sources:
        if source['path'].endswith('.py'):
            path = PurePosixPath(source['path'])
            module_candidates[path.stem if path.stem != '__init__' else path.parent.name].append(source['path'])
    for entry in entries:
        s = source_map.get(entry['path'], {})
        entry['imports'] = s.get('imports', [])
        entry['source_calls'] = s.get('source_calls', [])
        entry['risk_tags'] = sorted(s.get('findings', {}))
        entry['python3_parse'] = s.get('python3_parse', 'n/a')
        entry['source_lines'] = s.get('lines', 0)
        entry['license_header_candidates'] = s.get('license_header_candidates', [])
        entry['dependency_source_candidates'] = {
            imp: sorted(set(module_candidates.get(imp.split('.')[0], []) +
                            module_candidates.get(imp.split('.')[-1], [])))
            for imp in entry['imports']}
    extensions = collections.Counter(r['extension'] for r in inventory if not r['directory'])
    duplicates = collections.defaultdict(list)
    for row in inventory:
        if row.get('sha256') and row['size']:
            duplicates[row['sha256']].append(row['path'])
    duplicate_groups = [{'sha256': sha, 'paths': paths} for sha, paths in duplicates.items() if len(paths)>1]
    summary = {'archive_path': str(args.archive.resolve()),
               'archive_sha256': hashlib.sha256(args.archive.read_bytes()).hexdigest(),
               'archive_bytes': args.archive.stat().st_size, 'reference_path': str(reference),
               'scanner_python': sys.version, 'scanner_executable': sys.executable,
               'entries': len(inventory), 'files': sum(not r['directory'] for r in inventory),
               'expanded_bytes': sum(r['size'] for r in inventory), 'extensions': dict(extensions),
               'tool_candidates': len(entries), 'categories': dict(collections.Counter(e['category'] for e in entries)),
               'python3_parse_failures': sum(s.get('python3_parse')=='fail' for s in sources),
               'risk_file_counts': dict(collections.Counter(tag for s in sources for tag in s['findings'])),
               'binary_files': len(binaries), 'nested_entries': len(nested), 'duplicate_groups': len(duplicate_groups),
               'scope': 'Whole outer archive inventory and regex/AST scan; nested archives inventory only. No legacy code executed. No tool logic completion or Maya compatibility claimed.'}
    for filename, value in [('summary.json', summary), ('inventory.json', inventory),
                            ('source-scan.json', sources), ('binary-scan.json', binaries),
                            ('tool-catalog.json', entries), ('nested-inventory.json', nested),
                            ('duplicate-groups.json', duplicate_groups)]:
        dump(reports / filename, value)
    with (reports / 'tool-catalog.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        fields = ['id', 'group', 'category', 'name', 'extension', 'migration_route', 'python3_parse', 'source_lines', 'path']
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(entries)
    md = ['# 原包工具候选清单', '', '扫描器根据分类目录中的文件生成此表。主程序中的实际菜单顺序尚未恢复。', '',
          '| 类别 | 工具 | 原格式 | 迁移方式 | Python 3 语法 |', '| --- | --- | --- | --- | --- |']
    md.extend(f"| {e['category']} | {e['name'].replace('|', '/')} | {e['extension']} | {e['migration_route']} | {e['python3_parse']} |" for e in entries)
    (reports / 'tool-catalog.md').write_text('\n'.join(md)+'\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
