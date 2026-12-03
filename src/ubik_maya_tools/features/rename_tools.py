"""Naming extensions next to name.rename: composed names, swap naming and attribute renaming.

Sources (read only):
- 重命名工具.mel = reNameIt 2.1.0 (Brian Escribano, meljunky.com, Highend3d 2007) L361-525:
  prefix + variable([a-z]/[A-Z]/[0-9]/none) + suffix used as replace, prefix or suffix; auto
  padding L396-404; two-letter variables above 25 nodes L459-463; Swap L605-618; attribute
  rename L225-252. Attribute reordering (L155-216) is covered by attribute.move_user.
- EL_CompactRenamer.py (Erik Lehmann, 2019) L72-191: prefix/name/suffix fields, name numbered
  from 1 with padding 1-3 (single node keeps the bare name), outliner reorder L86-92.
"""
import re
from dataclasses import dataclass, field

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .rename import RenameItem, RenamePlan, apply_rename

VALID = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
LETTERS = 'abcdefghijklmnopqrstuvwxyz'


@dataclass
class NameResult:
    changed: list = field(default_factory=list)
    details: list = field(default_factory=list)
    skipped: dict = field(default_factory=dict)
    message: str = ''


def _split(path):
    leaf = path.rsplit('|', 1)[-1]
    namespace, separator, base = leaf.rpartition(':')
    return (namespace + ':' if separator else ''), base


def _variable(index, count, variable, start, padding):
    if variable == 'none':
        return ''
    if variable == 'number':
        number = start + index
        width = padding or len(str(start + count))  # 原 L396-404 自动位数
        return str(number).zfill(width)
    value = start - 1 + index
    if count > 25:
        # 原 L459-463：超过 25 个节点时全部使用两位字母 aa–zz。
        text = LETTERS[value // 26] + LETTERS[value % 26]
    else:
        text = LETTERS[value]
    return text.upper() if variable == 'upper' else text


def compose_names(nodes=None, placement='replace', text='', variable='number', start=1, padding=0, suffix='',
                  single_plain=False, reorder=False):
    """Rename selected nodes in selection order to text + variable + suffix."""
    cmds = commands()
    if placement not in ('replace', 'prefix', 'suffix') or variable not in ('lower', 'upper', 'number', 'none'):
        raise ValueError('请选择有效的放置方式和变量类型。')
    for value in (start, padding):
        if type(value) is not int or value < 0:
            raise ValueError('开始值和位数应为非负整数。')
    targets = resolve_nodes(nodes)
    count = len(targets)
    if variable in ('lower', 'upper') and (start < 1 or start - 1 + count > (676 if count > 25 else 26)):
        raise ValueError('字母变量从 1 开始，最多支持 676 个节点。')
    if placement == 'replace' and variable == 'none' and count > 1 and not (text or suffix):
        raise ValueError('请填写名称。')
    items = []
    for index, node in enumerate(targets):
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
        namespace, base = _split(node)
        middle = '' if single_plain and count == 1 else _variable(index, count, variable, start, padding)
        part = text + middle + suffix
        new = {'replace': part, 'prefix': part + base, 'suffix': base + part}[placement]
        if not VALID.fullmatch(new):
            raise ValueError(f'生成的节点名无效：{node} → {new}')
        if new != base:
            items.append(RenameItem(cmds.ls(node, uuid=True)[0], node, namespace + new))
    if not items:
        raise ValueError('名称没有变化。')
    result = apply_rename(RenamePlan(tuple(items)))
    if reorder:
        # EL_CompactRenamer L86-92：按新名称顺序移到同级最前。
        with atomic_undo_group('调整大纲顺序'):
            for item in reversed(items):
                path = cmds.ls(item.uuid, long=True)[0]
                if '|' in path.lstrip('|'):
                    cmds.reorder(path, front=True)
    return NameResult(changed=[cmds.ls(i.uuid, long=True)[0] for i in items],
                      details=[{'node': cmds.ls(i.uuid, long=True)[0], 'old': i.original.rsplit('|', 1)[-1]} for i in items],
                      message=f'已重命名 {len(items)} 个节点。')


def rename_from_reference(nodes=None, search='', replacement=''):
    """reNameIt Swap: the second node takes the first node's name with search replaced once."""
    cmds = commands()
    targets = resolve_nodes(nodes)
    if len(targets) != 2 or not search:
        raise ValueError('请只选择两个节点，并填写查找文字。')
    reference, target = targets
    namespace, base = _split(reference)
    if search not in base:
        raise ValueError(f'第一个节点的名称中没有“{search}”。')
    new = base.replace(search, replacement, 1)
    if not VALID.fullmatch(new):
        raise ValueError('生成的节点名无效：' + new)
    reason = node_edit_reason(target)
    if reason:
        raise ValueError(f'{target}：{reason}')
    target_namespace, _ = _split(target)
    item = RenameItem(cmds.ls(target, uuid=True)[0], target, target_namespace + new)
    apply_rename(RenamePlan((item,)))
    path = cmds.ls(item.uuid, long=True)[0]
    return NameResult(changed=[path], details=[{'node': path, 'old': target.rsplit('|', 1)[-1]}],
                      message=f'已将第二个节点命名为 {new}。')


def rename_attribute(nodes=None, attribute='', new_name=''):
    """Rename one user-defined attribute on each selected node (reNameIt beRnRenameAttr)."""
    cmds = commands()
    if not attribute or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*', new_name or ''):
        raise ValueError('请填写属性名，新名称需以字母开头且只含字母、数字和下划线。')
    targets = resolve_nodes(nodes)
    for node in targets:
        reason = node_edit_reason(node)
        if reason:
            raise ValueError(f'{node}：{reason}')
        if attribute not in (cmds.listAttr(node, userDefined=True) or []):
            raise ValueError(f'{node} 没有自定义属性 {attribute}。')
        if cmds.attributeQuery(new_name, node=node, exists=True):
            raise ValueError(f'{node} 已有属性 {new_name}。')
    result = NameResult()
    with atomic_undo_group('重命名属性'):
        for node in targets:
            cmds.renameAttr(f'{node}.{attribute}', new_name)
            result.changed.append(node)
            result.details.append({'node': node, 'attribute': new_name})
    result.message = f'已在 {len(targets)} 个节点上把 {attribute} 改名为 {new_name}。'
    return result
