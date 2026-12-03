"""Scene-wide name cleanup: duplicate DAG names and namespaces.

Sources (MSTools/杂项):
- 搞定重名的物体和未知节点.mel (zj_v14): rejiggerName_pro L95-207 renames every node whose
  `ls` name contains '|' (non-unique short name), deepest first (sortName_pro L74-92),
  to <name without trailing digits>#; shapes use <parent base>Shape# (L135-141).
  deleteUknownNodes L256-262 is covered by scene.remove_unknown.
- 一键去掉空间名字.mel: jgRemoveAllNamespaces L3-17 renames every node to the last
  ':' token; failures are caught. Here namespaces are merged with the root instead.
"""
import re

from ..host.scene import commands, resolve_nodes, node_edit_reason, atomic_undo_group
from .misc_utilities import ToolResult


def _uuid(node):
    return commands().ls(node, uuid=True)[0]


def _long(uuid):
    found = commands().ls(uuid, long=True) or []
    return found[0] if found else None


def _duplicates(scope, nodes):
    cmds = commands()
    if scope == 'scene':
        paths = cmds.ls(dag=True, long=True) or []
    elif scope == 'hierarchy':
        paths = resolve_nodes(nodes, descendants=True)
    else:
        raise ValueError('范围应为整个场景或所选层级。')
    by_uuid = {}
    for path in paths:
        by_uuid.setdefault(_uuid(path), path)  # Instances share one node and one name.
    counts = {}
    for path in by_uuid.values():
        counts[path.rsplit('|', 1)[-1]] = counts.get(path.rsplit('|', 1)[-1], 0) + 1
    if scope != 'scene':
        # A selected node is a duplicate when any node in the scene shares its short name.
        counts = {leaf: len(cmds.ls(leaf, long=True) or []) for leaf in counts}
    found = [p for p in by_uuid.values() if counts[p.rsplit('|', 1)[-1]] > 1]
    return sorted(found, key=lambda p: -p.count('|'))  # Deepest first, as sortName_pro.


def _free_name(namespace, base, used):
    cmds = commands()
    number = 1
    while True:
        candidate = f'{namespace}{base}{number}'
        if candidate not in used and not cmds.objExists(candidate):
            used.add(candidate)
            return candidate
        number += 1


def fix_duplicate_names(scope='scene', nodes=None):
    """Give every DAG node with a non-unique short name a scene-unique name."""
    cmds = commands()
    targets = _duplicates(scope, nodes)
    result = ToolResult()
    plan = []
    for path in targets:
        reason = node_edit_reason(path)
        if reason:
            result.skipped[path] = reason
            continue
        plan.append(_uuid(path))
    used = set()
    with atomic_undo_group('修复重名节点'):
        for uuid in plan:
            path = _long(uuid)
            leaf = path.rsplit('|', 1)[-1]
            namespace = leaf.rpartition(':')[0] + ':' if ':' in leaf else ''
            if cmds.objectType(path, isAType='shape'):
                parent = path.rsplit('|', 2)[-2].rpartition(':')[2]
                base = re.sub(r'\d+$', '', parent) + 'Shape'  # L137-140
            else:
                base = re.sub(r'\d+$', '', leaf.rpartition(':')[2]) or 'node'  # L144-146
            new = cmds.rename(path, _free_name(namespace, base, used), ignoreShape=True)
            result.changed.append(_long(uuid))
            result.details[_long(uuid)] = {'old': leaf, 'new': new.rsplit('|', 1)[-1]}
    left = _duplicates('scene', None) if scope == 'scene' else []
    result.message = (f'工具已为 {len(result.changed)} 个重名节点改名，跳过 {len(result.skipped)} 个引用或锁定节点。'
                      + (f'场景中仍有 {len(left)} 个重名节点。' if left else ''))
    return result


def remove_namespaces(nodes=None):
    """Merge every non-reference namespace into the root namespace, deepest first."""
    cmds = commands()
    cmds.namespace(setNamespace=':')
    spaces = [n for n in cmds.namespaceInfo(':', listOnlyNamespaces=True, recurse=True, absoluteName=True) or []
              if n not in (':UI', ':shared')]
    spaces.sort(key=lambda n: -n.count(':'))
    result = ToolResult()
    plan = []
    for space in spaces:
        members = cmds.namespaceInfo(space, listOnlyDependencyNodes=True, absoluteName=True, dagPath=True) or []
        reasons = {node_edit_reason(m) for m in members} - {None}
        if reasons:
            result.skipped[space] = '命名空间包含' + '、'.join(sorted(reasons)).replace('。', '')
            continue
        plan.append((space, len(members)))
    if not plan and not result.skipped:
        raise ValueError('场景中没有自定义命名空间。')
    skipped_parents = set(result.skipped)
    with atomic_undo_group('移除命名空间'):
        for space, count in plan:
            if any(s.startswith(space + ':') for s in skipped_parents):
                result.skipped[space] = '子命名空间无法移除，因此保留父命名空间。'
                continue
            cmds.namespace(removeNamespace=space, mergeNamespaceWithRoot=True)
            result.changed.append(space)
            result.details[space] = count
    result.message = f'工具已移除 {len(result.changed)} 个命名空间，保留 {len(result.skipped)} 个引用或锁定的命名空间。'
    return result
