"""Shared scene access and one Undo group per explicit tool operation."""
from contextlib import contextmanager
import uuid as uuid_module
from dataclasses import dataclass, field


@dataclass
class OperationResult:
    changed: list[str] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)


def commands():
    from maya import cmds
    return cmds


def resolve_nodes(nodes=None, descendants=False):
    cmds = commands()
    inputs = cmds.ls(selection=True, long=True, objectsOnly=True) if nodes is None else nodes
    if isinstance(inputs, str):
        inputs = [inputs]
    result = []
    for name in inputs or []:
        found = cmds.ls(name, long=True, objectsOnly=True) or []
        if len(found) != 1:
            raise ValueError(f'节点不存在或名字对应多个节点：{name}')
        node = found[0]
        result.append(node)
        if descendants:
            result.extend(cmds.listRelatives(node, allDescendents=True, fullPath=True) or [])
    if not result:
        raise ValueError('请先选择至少一个节点。')
    return list(dict.fromkeys(result))


def node_edit_reason(node, allow_locked=False, allow_referenced=False):
    cmds = commands()
    if not allow_referenced and cmds.referenceQuery(node, isNodeReferenced=True):
        return '节点来自引用文件。'
    if not allow_locked and any(cmds.lockNode(node, query=True, lock=True) or []):
        return '节点已锁定。'
    return None


def plug_edit_reason(plug,allow_referenced=False):
    cmds = commands()
    if not cmds.objExists(plug):
        return '属性不存在。'
    reason = node_edit_reason(plug.split('.', 1)[0],allow_referenced=allow_referenced)
    if reason:
        return reason
    if not cmds.getAttr(plug, settable=True):
        return '属性已锁定或存在输入连接。'
    return None


@contextmanager
def undo_group(name,restore_selection=True):
    cmds = commands()
    selection = cmds.ls(selection=True, long=True) or []
    identities = []
    for item in selection:
        node, separator, suffix = item.partition('.')
        uuids = cmds.ls(node, uuid=True) or []
        identities.append((item, uuids[0] if uuids else None, separator + suffix))
    if not cmds.undoInfo(query=True, state=True):
        raise RuntimeError('当前 Maya 的撤销功能已关闭。请先启用撤销。')
    cmds.undoInfo(openChunk=True, chunkName=name)
    try:
        yield
    finally:
        try:
            remaining = []
            for original, uuid, suffix in identities:
                original_uuids = cmds.ls(original.partition('.')[0], uuid=True) if cmds.objExists(original) else []
                if cmds.objExists(original) and (not uuid or uuid in original_uuids):
                    remaining.append(original)
                    continue
                renamed = cmds.ls(uuid, long=True) if uuid else []
                if renamed and cmds.objExists(renamed[0] + suffix):
                    remaining.append(renamed[0] + suffix)
            if restore_selection:
                cmds.select(remaining, replace=True) if remaining else cmds.select(clear=True)
        finally:
            cmds.undoInfo(closeChunk=True)


@contextmanager
def atomic_undo_group(name,restore_selection=True):
    """Undo only this invocation if a Maya write fails after preflight."""
    cmds = commands()
    unique_name = name + ' [' + uuid_module.uuid4().hex[:8] + ']'
    try:
        with undo_group(unique_name,restore_selection=restore_selection):
            yield
    except Exception:
        if not cmds.undoInfo(query=True, undoQueueEmpty=True) and cmds.undoInfo(query=True, undoName=True) == unique_name:
            cmds.undo()
        raise
