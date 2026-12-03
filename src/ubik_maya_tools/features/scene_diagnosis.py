"""Scene diagnosis and namespace flattening from MST_DATA/scripts/ZCheck_JBY.py (劲爆羊场景诊断工具).

Checks follow CheckTheScene 202-616: checkTexture 350-466, checkMeshSkinTransform 468-486, checkOutline 488-499,
checkRefRenLayer 501-508, checkRefDisLayer 510-517, checkFaceMaterial 519-531, checkSameNameJBY 533-540,
checkColonTwo 542-549, checkUnknownJBY 551-557, checkSubRef 559-568, checkProjectName 570-577,
checkUserName 579-587, checkPersp 589-599, checkHis 601-608. The star score is not reproduced.
ClearScene.discusRef 168-183 imports references and merges namespaces into root. Reading texture paths inside
.ass and Redshift proxy files (350-413) is not migrated; only the proxy file paths are checked.
"""
import os

from ..host.scene import atomic_undo_group, commands
from .render_tools import RenderResult
from .texture_paths import PATH_ATTR, _existing_files, _norm


def _non_ascii(text):
    return any(ord(c) > 127 for c in text or '')


def diagnose_scene(nodes=None):
    """Read-only scene check. details: [{'check', 'item', 'message'}]."""
    cmds = commands()
    issues = []

    def add(check, item, message):
        issues.append({'check': check, 'item': item, 'message': message})

    types = set(cmds.allNodeTypes() or [])
    for kind, attr in PATH_ATTR.items():
        if kind not in types:
            continue
        for node in cmds.ls(type=kind) or []:
            path = _norm(cmds.getAttr(node + '.' + attr))
            if path and not _existing_files(path):
                add('丢失贴图', node, path)
            if _non_ascii(path):
                add('中文贴图路径', node, path)
    for kind, attr in (('aiStandIn', 'dso'), ('gpuCache', 'cacheFileName')):
        for node in cmds.ls(type=kind) or [] if kind in types else []:
            path = _norm(cmds.getAttr(node + '.' + attr))
            if path and not _existing_files(path):
                add('丢失代理文件', node, path)
            if _non_ascii(path):
                add('中文代理路径', node, path)
    for skin in cmds.ls(type='skinCluster') or []:
        for shape in cmds.skinCluster(skin, query=True, geometry=True) or []:
            parent = cmds.listRelatives(shape, parent=True, fullPath=True)
            if parent and (any(abs(v) > 1e-6 for v in cmds.getAttr(parent[0] + '.translate')[0] + cmds.getAttr(parent[0] + '.rotate')[0])
                           or any(abs(v - 1) > 1e-6 for v in cmds.getAttr(parent[0] + '.scale')[0])):
                add('未冻结变换的蒙皮模型', parent[0], '平移、旋转或缩放不是默认值。')
    defaults = set(cmds.ls(defaultNodes=True) or [])
    top = [t for t in cmds.ls(assemblies=True, long=True) or []
           if not (cmds.listRelatives(t, shapes=True, type='camera') and cmds.camera(t, query=True, startupCamera=True))]
    if len(top) > 10:
        add('大纲顶层过多', '', f'顶层节点有 {len(top)} 个，超过 10 个。')
    for layer in cmds.ls(type='renderLayer') or []:
        if cmds.referenceQuery(layer, isNodeReferenced=True) and not layer.split(':')[-1].endswith('defaultRenderLayer'):
            add('引用中的渲染层', layer, '引用文件带入了非默认渲染层。')
    for layer in cmds.ls(type='displayLayer') or []:
        if cmds.referenceQuery(layer, isNodeReferenced=True) and layer.split(':')[-1] != 'defaultLayer':
            add('引用中的显示层', layer, '引用文件带入了非默认显示层。')
    for group in cmds.ls(type='shadingEngine') or []:
        members = cmds.sets(group, query=True) or []
        for obj in sorted({m.split('.')[0] for m in members if '.f[' in m}):
            add('按面指定材质', obj, group)
    for node in cmds.ls() or []:
        if '|' in node:
            add('重名节点', node, '短名称不唯一。')
        if node.count(':') > 1:
            add('多层命名空间', node, '名称含有多个冒号。')
    for node in cmds.ls(type='unknown') or []:
        add('未知节点', node, '可用“删除场景未知节点”工具清理。')
    for ref in cmds.ls(type='reference') or []:
        if ref in defaults or 'sharedReferenceNode' in ref:
            continue
        try:
            if cmds.referenceQuery(ref, referenceNode=True, parent=True):
                add('嵌套引用', ref, '引用节点位于另一个引用中。')
        except RuntimeError:
            pass
    project = cmds.workspace(query=True, rootDirectory=True)
    if _non_ascii(project):
        add('中文工程目录', project, '工程路径含非 ASCII 字符。')
    user = os.path.basename(os.path.expanduser('~'))
    if _non_ascii(user):
        add('中文用户名', user, '用户目录名含非 ASCII 字符。')
    persp = [c for c in cmds.listCameras(perspective=True) or [] if 'persp' in c]
    if len(persp) > 1:
        add('多余 persp 相机', ', '.join(persp), '场景中有多个名称含 persp 的透视相机。')
    for node in cmds.ls(type='transform') or []:
        short = node.split('|')[-1].split(':')[-1]
        if short.startswith(('transform', 'null')):
            add('疑似临时节点', node, '名称以 transform 或 null 开头。')
    result = RenderResult(details=issues)
    kinds = {}
    for issue in issues:
        kinds[issue['check']] = kinds.get(issue['check'], 0) + 1
    result.message = ('场景没有发现问题。' if not issues else
                      f'场景有 {len(issues)} 个问题：' + '；'.join(f'{k} {v}' for k, v in kinds.items()))
    return result


def merge_namespaces(import_references=True, nodes=None):
    """Optionally import references, then merge every namespace into root (discusRef 168-183)."""
    cmds = commands()
    result = RenderResult()
    if import_references:
        for _ in range(5):  # nested references appear after their parents are imported (deleteNameSpace 159-161)
            files = cmds.file(query=True, reference=True) or []
            if not files:
                break
            for path in files:
                if cmds.referenceQuery(path, isLoaded=True):
                    cmds.file(path, importReference=True)
                    result.details.append({'imported': path})
    remaining = []
    spaces = sorted((n for n in cmds.namespaceInfo(':', listOnlyNamespaces=True, recurse=True) or []
                     if n not in ('UI', 'shared')), key=lambda n: -n.count(':'))
    if not spaces and not result.details:
        raise ValueError('场景中没有命名空间。')
    with atomic_undo_group('合并命名空间'):
        for space in spaces:
            try:
                cmds.namespace(mergeNamespaceWithRoot=True, removeNamespace=space)
                result.changed.append(space)
            except RuntimeError as error:
                result.skipped[space] = str(error).strip()
                remaining.append(space)
    result.message = (f'工具导入了 {len(result.details)} 个引用，合并了 {len(result.changed)} 个命名空间，'
                      f'{len(remaining)} 个无法合并（通常属于未导入的引用）。')
    return result
