"""Preview and apply batch names through stable Maya node identities."""
from dataclasses import dataclass
import fnmatch
import re
import uuid as uuid_module

from ..host.scene import OperationResult, commands, node_edit_reason, resolve_nodes, atomic_undo_group


@dataclass(frozen=True)
class RenameItem:
    uuid: str
    original: str
    requested: str


@dataclass(frozen=True)
class RenamePlan:
    items: tuple[RenameItem, ...]


def _letters(number):
    result = ''
    while number:
        number, digit = divmod(number - 1, 26)
        result = chr(65 + digit) + result
    return result


def preview_rename(nodes=None, mode='number', text='control', replacement='', start=1,
                   padding=2, trim_start=0, trim_end=0, scope='selected', lettering=False,
                   step=1,letter_start='',uppercase=True,insert_at=1,case_sensitive=True,regex=False,search=''):
    """Return exact final names; namespaces and DAG parents are retained."""
    cmds = commands()
    if mode not in {'number', 'template','insert','prefix', 'suffix', 'replace', 'trim', 'remove_pasted'}:
        raise ValueError('请选择有效的重命名规则。')
    if scope not in {'selected', 'hierarchy', 'scene'}:
        raise ValueError('范围应为当前选择、子层级或整个场景。')
    for value in (start, padding, trim_start, trim_end,insert_at):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError('编号、位数与裁剪数量应为非负整数。')
    if padding > 32 or (lettering and start < 1):
        raise ValueError('编号位数最多为 32，字母编号应从 1 开始。')
    if mode == 'replace' and not text:
        raise ValueError('查找文字不能为空。')
    if type(step) is not int:raise ValueError('编号步长需要是整数。')
    if letter_start and not re.fullmatch('[A-Za-z]',letter_start):raise ValueError('开始字母需要是一个英文字母。')
    if mode=='template' and text.count('#')!=1:raise ValueError('名称模板需要包含恰好一个 # 编号位置。')
    pattern=search if mode in {'prefix','suffix','insert'} else text if mode=='replace' else ''
    substitute=None
    if pattern:
        try:compiled=re.compile(pattern if regex else re.escape(pattern),0 if case_sensitive else re.IGNORECASE)
        except re.error as error:raise ValueError('查找表达式无效：'+str(error)) from error
        substitute=lambda value:compiled.sub(replacement if regex else lambda match:replacement,value)
    if scope == 'scene':
        targets = cmds.ls(dag=True, long=True) or []
    else:
        roots=resolve_nodes(nodes);targets=[]
        for root in roots:
            targets.append(root)
            if scope=='hierarchy':targets.extend(reversed(cmds.listRelatives(root,allDescendents=True,fullPath=True) or []))
        targets=list(dict.fromkeys(targets))
    # Instanced DAG nodes have one name across all parent paths. Leave them explicit.
    if len({(cmds.ls(n, uuid=True) or [n])[0] for n in targets}) != len(targets):
        targets = list({(cmds.ls(n, uuid=True) or [n])[0]: n for n in targets}.values())
    items = []
    for index, node in enumerate(targets):
        if node_edit_reason(node):
            raise ValueError(f'节点无法重命名：{node}；{node_edit_reason(node)}')
        if cmds.objectType(node,isAType='dagNode'):
            from maya.api import OpenMaya as om
            selection=om.MSelectionList();selection.add(node)
            if len(om.MDagPath.getAllPathsTo(selection.getDependNode(0)))>1:
                raise ValueError(f'节点具有多个实例路径，请先处理实例：{node}')
        leaf = node.rsplit('|', 1)[-1]
        namespace, separator, base = leaf.rpartition(':')
        if not separator:
            base = leaf
        if substitute:base=substitute(base)
        if mode in {'number','template'}:
            number=start+index*step
            if lettering:
                first=ord(letter_start.upper())-ord('A')+1 if letter_start else start
                suffix=_letters(first+index);suffix=suffix if uppercase else suffix.lower()
            else:suffix=str(number).zfill(padding) if mode=='number' else str(number)
            new=text+'_'+suffix if mode=='number' else text.replace('#',suffix)
        elif mode == 'prefix':
            new = text + base
        elif mode == 'suffix':
            new = base + text
        elif mode == 'replace':
            new = base
        elif mode=='insert':
            new=base[:insert_at]+text+base[insert_at:]
        elif mode == 'trim':
            new = base[trim_start:len(base) - trim_end if trim_end else None]
        else:
            new = base.removeprefix('pasted__')
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', new):
            raise ValueError(f'生成的节点名无效：{node} → {new}')
        requested = namespace + ':' + new if separator else new
        if requested != leaf:
            items.append(RenameItem(cmds.ls(node, uuid=True)[0], node, requested))
    _validate_conflicts(items)
    return RenamePlan(tuple(items))


def _validate_conflicts(items):
    cmds = commands()
    identities = {item.uuid for item in items}
    final_names = set()
    for item in items:
        current = cmds.ls(item.uuid, long=True) or []
        if len(current) != 1 or current[0] != item.original:
            raise ValueError('场景已发生变化，请重新生成重命名预览。')
        node = current[0]
        if node_edit_reason(node):
            raise ValueError(f'节点当前无法重命名：{node}')
        if '|' in node:
            parent = node.rsplit('|', 1)[0]
            key = (parent, item.requested)
            candidates = cmds.ls(parent + '|' + item.requested, long=True) or []
        else:
            key = ('<DG>', item.requested)
            candidates = cmds.ls(item.requested, long=True) or []
        if key in final_names:
            raise ValueError(f'多个节点将得到相同名称：{item.requested}')
        final_names.add(key)
        if any(cmds.ls(existing, uuid=True)[0] not in identities for existing in candidates):
            raise ValueError(f'名称已被其他节点使用：{item.requested}')


def apply_rename(plan):
    if not isinstance(plan, RenamePlan):
        raise ValueError('请先生成有效的重命名预览。')
    cmds = commands()
    _validate_conflicts(plan.items)
    result = OperationResult()
    if not plan.items:
        return result
    with atomic_undo_group('批量重命名'):
        # UUID lookups survive parent changes and temporary names permit name swaps.
        for item in plan.items:
            path = cmds.ls(item.uuid, long=True)[0]
            leaf = path.rsplit('|', 1)[-1]
            namespace, separator, _ = leaf.rpartition(':')
            temp = '__ubikRename_' + uuid_module.uuid4().hex
            if separator:
                temp = namespace + ':' + temp
            cmds.rename(path, ':' + temp, ignoreShape=True)
        for item in sorted(plan.items, key=lambda x: x.original.count('|'), reverse=True):
            path = cmds.ls(item.uuid, long=True)[0]
            cmds.rename(path, ':' + item.requested, ignoreShape=True)
        result.changed = [cmds.ls(item.uuid, long=True)[0] for item in plan.items]
    return result


def rename_nodes(**kwargs):
    return apply_rename(preview_rename(**kwargs))


def select_by_name(pattern='*', scope='scene', nodes=None):
    if not pattern or scope not in {'scene', 'hierarchy', 'selected'}:
        raise ValueError('请提供名称规则与有效范围。')
    cmds = commands()
    candidates = (cmds.ls(dag=True, long=True) or []) if scope == 'scene' else resolve_nodes(nodes, descendants=scope=='hierarchy')
    targets = [n for n in candidates if fnmatch.fnmatchcase(n.rsplit('|', 1)[-1], pattern)]
    cmds.select(targets, replace=True) if targets else cmds.select(clear=True)
    return OperationResult(changed=targets)
