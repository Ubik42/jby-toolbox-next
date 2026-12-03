"""Detection and removal of the "普天同庆" Maya script virus.

Source: MSTools/杂项/普天同庆查杀工具.py (HolyPipe 红鲸影视, version 20200623.0; header claims
copyright, no open licence, so this is an independent implementation of the same rules).
- IsHaveKeyword L231-243: the eight signature strings below.
- DoScanFile L160-229: a `createNode script` block in a .ma file is infected when it contains a
  signature, or when fopen, fprint and fclose all appear in it (L170-195). The block ends at the next
  line starting with createNode, select or connectAttr (L178). Fixing writes a .putiantongqing backup
  and removes the blocks (L197-212).
The original only processes .ma files on disk. The scene scriptNode check and the user script folder
check apply the same signatures inside Maya; files are moved to a quarantine name only on request.
"""
import os
import shutil

from ..host.scene import commands, node_edit_reason, atomic_undo_group
from .misc_utilities import ToolResult

SIGNATURES = ('UI_Mel_Configuration_think', 'UI_Mel_Configuration_think_a', 'UI_Mel_Configuration_think_b',
              'autoUpdateAttrEd_SelectSystem', 'autoUpdatcAttrEd', 'autoUpdatoAttrEnd', 'fuck_All_U',
              '$PuTianTongQing')  # L232-239


def script_reasons(text, file_calls=True):
    """Return signature matches; with file_calls, also the fopen+fprint+fclose combination."""
    reasons = [s for s in SIGNATURES if s in text]
    if not reasons and file_calls and all(call in text for call in ('fopen', 'fprint', 'fclose')):
        reasons.append('fopen+fprint+fclose')
    return reasons


def scan_scene_scripts(remove=False, nodes=None):
    """Report infected scriptNodes in the open scene; delete them only when remove is True."""
    cmds = commands()
    result = ToolResult()
    for node in cmds.ls(type='script') or []:
        text = '\n'.join([node] + [cmds.getAttr(f'{node}.{a}') or '' for a in ('before', 'after')])
        reasons = script_reasons(text)
        if not reasons:
            continue
        reason = node_edit_reason(node, allow_locked=True)
        if reason:
            result.skipped[node] = reason + '请在引用源文件中清除。'
        else:
            result.changed.append(node)
        result.details[node] = reasons
    if remove and result.changed:
        with atomic_undo_group('清除场景恶意脚本节点'):
            for node in result.changed:
                cmds.lockNode(node, lock=False)  # Infected nodes are often locked.
                cmds.delete(node)
        result.message = f'工具已删除 {len(result.changed)} 个恶意脚本节点。保存场景后清除才会写入文件。'
    else:
        result.message = (f'工具找到 {len(result.changed)} 个恶意脚本节点' + (f'，{len(result.skipped)} 个来自引用' if result.skipped else '')
                          + ('。开启“删除”后再执行可清除。' if result.changed else '。'))
    return result


def _user_script_dirs():
    cmds = commands()
    dirs = [cmds.internalVar(userScriptDir=True), os.path.join(cmds.internalVar(userAppDir=True), 'scripts')]
    return list(dict.fromkeys(os.path.normpath(d) for d in dirs if d and os.path.isdir(d)))


def scan_user_scripts(directories=None, quarantine=False, nodes=None):
    """Check .mel/.py files in the user script folders for the signatures.

    Matching files stay untouched unless quarantine is True; then each file is renamed to
    <name>.ubik_quarantine so Maya no longer loads it. No file is deleted.
    """
    folders = [os.path.normpath(d) for d in directories] if directories else _user_script_dirs()
    missing = [d for d in folders if not os.path.isdir(d)]
    if missing:
        raise ValueError(f'目录不存在：{missing[0]}')
    result = ToolResult()
    for folder in folders:
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path) or os.path.splitext(name)[1].lower() not in ('.mel', '.py'):
                continue
            with open(path, 'rb') as handle:
                text = handle.read().decode('utf-8', 'replace')
            reasons = script_reasons(text, file_calls=False)  # File I/O alone is normal in user scripts.
            if reasons:
                result.changed.append(path)
                result.details[path] = reasons
    if quarantine:
        for path in result.changed:
            target = path + '.ubik_quarantine'
            number = 1
            while os.path.exists(target):
                target, number = f'{path}.ubik_quarantine{number}', number + 1
            os.replace(path, target)
            result.details[path] = result.details[path] + ['已隔离为 ' + os.path.basename(target)]
        result.message = f'工具已把 {len(result.changed)} 个感染文件改名隔离。重启 Maya 后生效。'
    else:
        result.message = f'工具检查了 {len(folders)} 个目录，找到 {len(result.changed)} 个感染文件。' + (
            '开启“隔离”后再执行可改名隔离。' if result.changed else '')
    return result


def _infected_blocks(lines):
    """Return line indices of infected script blocks (DoScanFile L169-195)."""
    remove = []
    for index, line in enumerate(lines):
        if 'createNode script -n "' not in line:
            continue
        block = [index]
        cursor = index + 1
        while cursor < len(lines) and not lines[cursor].startswith(('createNode ', 'select ', 'connectAttr ')):
            block.append(cursor)
            cursor += 1
        if script_reasons(''.join(lines[i] for i in block[1:])):
            remove += block
    return remove


def scan_ma_files(directory='', recursive=True, fix=False, nodes=None):
    """Scan .ma files on disk; with fix, back them up as .putiantongqing and strip infected blocks."""
    if not directory or not os.path.isdir(directory):
        raise ValueError('扫描目录不存在。')
    if recursive:
        files = [os.path.join(r, f) for r, _, names in os.walk(directory) for f in names if f.lower().endswith('.ma')]
    else:
        files = [os.path.join(directory, f) for f in os.listdir(directory) if f.lower().endswith('.ma')]
    result = ToolResult()
    for path in sorted(files):
        with open(path, 'rb') as handle:
            text = handle.read().decode('utf-8', 'surrogateescape')
        lines = text.splitlines(keepends=True)
        infected = _infected_blocks(lines)
        if not infected:
            continue
        result.changed.append(path)
        result.details[path] = len(infected)
        if fix:
            shutil.copy2(path, path + '.putiantongqing')  # L199-204
            drop = set(infected)
            with open(path, 'wb') as handle:
                handle.write(''.join(l for i, l in enumerate(lines) if i not in drop).encode('utf-8', 'surrogateescape'))
    result.message = f'工具扫描了 {len(files)} 个 .ma 文件，发现 {len(result.changed)} 个感染文件' + (
        '，已备份并清除。' if fix else '。开启“修复”后再执行可备份并清除。')
    return result
