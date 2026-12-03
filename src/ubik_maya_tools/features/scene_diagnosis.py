"""Scene diagnosis and namespace flattening from MST_DATA/scripts/ZCheck_JBY.py (劲爆羊场景诊断工具).

Checks follow CheckTheScene 202-616: checkTexture 350-466, checkMeshSkinTransform 468-486, checkOutline 488-499,
checkRefRenLayer 501-508, checkRefDisLayer 510-517, checkFaceMaterial 519-531, checkSameNameJBY 533-540,
checkColonTwo 542-549, checkUnknownJBY 551-557, checkSubRef 559-568, checkProjectName 570-577,
checkUserName 579-587, checkPersp 589-599, checkHis 601-608. The toxicity score and star rating follow
theValueUP 344-347 and the thresholds 324-338. Texture paths inside .ass and Redshift proxy files (350-413)
are read by features.proxy_textures. ClearScene.discusRef 168-183 imports references and merges namespaces.
"""
import os
import re
from dataclasses import dataclass

from ..host.scene import atomic_undo_group, commands
from .proxy_textures import ass_texture_paths, rs_texture_paths
from .render_tools import RenderResult
from .texture_paths import PATH_ATTR, TOKEN, _existing_files, _norm

# CheckTheScene 216-305: check order, (multiplier, addend) per issue in theValueUP(MUL, ADD).
SCORE = (('丢失贴图', 1, 2), ('中文贴图路径', 1, 87), ('代理内丢失贴图', 1, 2), ('代理内中文贴图路径', 1, 66),
         ('丢失代理文件', 1, 2), ('中文代理路径', 1, 66),
         ('重名节点', 1, 2), ('未知节点', 1, 6), ('嵌套引用', 1, 15), ('多层命名空间', 1, 13),
         ('中文工程目录', 3, 359), ('中文用户名', 2, 475), ('引用中的渲染层', 1, 425), ('引用中的显示层', 1, 75),
         ('疑似临时节点', 1, 5), ('按面指定材质', 1, 29), ('未冻结变换的蒙皮模型', 1, 23),
         ('多余 persp 相机', 1, 43), ('大纲顶层过多', 1, 10))
# 207-213, 324-338: upper bound (exclusive) of the score for each rating, 6 stars down to 0.
LEVELS = ((2, 6, '神话'), (20, 5, '优秀'), (150, 4, '良好'), (300, 3, '勉强'), (2000, 2, '略差'), (60000, 1, '较差'))


@dataclass
class DiagnosisResult(RenderResult):
    score: int = 0
    stars: int = 6
    rating: str = ''


def rate_issues(issues):
    """Toxicity score and (stars, label) for diagnose_scene details."""
    score = 0
    for check, multiplier, addend in SCORE:
        for issue in issues:
            if issue['check'] == check:
                score = score*multiplier+addend
    stars, label = next(((s, l) for bound, s, l in LEVELS if score < bound), (0, '毒瘤'))
    return score, stars, label


def _missing(path):
    """True only when a concrete or tile-pattern path has no file; unknown <tokens> are not judged."""
    if re.search(r'<[^>]+>', TOKEN.sub('', path)):
        return False
    return not _existing_files(path)


def _proxy_textures(cmds, types, add, use_arnold_api):
    """checkTexture 354-411: texture paths inside aiStandIn .ass and RedshiftProxyMesh .rs files."""
    seen = set()
    sources = []
    if 'aiStandIn' in types:
        sources += [(n, _norm(cmds.getAttr(n + '.dso')), 'ass') for n in cmds.ls(type='aiStandIn') or []]
    if 'RedshiftProxyMesh' in types:
        sources += [(n, _norm(cmds.getAttr(n + '.fileName')), 'rs') for n in cmds.ls(type='RedshiftProxyMesh') or []]
    files = {}
    for node, path, kind in sources:
        existing = _existing_files(path) if path else []
        # Sequences are read from their first file only.
        if existing and existing[0] not in files and (kind == 'rs' or existing[0].lower().endswith(('.ass', '.ass.gz'))):
            files[existing[0]] = (node, kind)
    for proxy, (node, kind) in files.items():
        try:
            paths = [p for _, p in ass_texture_paths(proxy, use_arnold_api)[0]] if kind == 'ass' else rs_texture_paths(proxy)
        except (OSError, ValueError) as error:
            add('代理读取失败', node, f'{proxy}：{error}')
            continue
        base = os.path.dirname(proxy)
        for path in paths:
            path = _norm(path)
            if path in seen:
                continue
            seen.add(path)
            local = path if os.path.isabs(path) or path.startswith('//') else _norm(os.path.join(base, path))
            if not path.startswith('//') and _missing(local) and _missing(path):
                add('代理内丢失贴图', node, f'{proxy} 内：{path}')
            if _non_ascii(path):
                add('代理内中文贴图路径', node, f'{proxy} 内：{path}')


def _non_ascii(text):
    return any(ord(c) > 127 for c in text or '')


def diagnose_scene(read_proxy_textures=True, use_arnold_api=False, nodes=None):
    """Read-only scene check. details: [{'check', 'item', 'message'}]; score, stars and rating after 324-338."""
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
    for kind, attr in (('aiStandIn', 'dso'), ('gpuCache', 'cacheFileName'), ('RedshiftProxyMesh', 'fileName')):
        for node in cmds.ls(type=kind) or [] if kind in types else []:
            path = _norm(cmds.getAttr(node + '.' + attr))
            if path and not _existing_files(path):
                add('丢失代理文件', node, path)
            if _non_ascii(path):
                add('中文代理路径', node, path)
    if read_proxy_textures:
        _proxy_textures(cmds, types, add, use_arnold_api)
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
    score, stars, label = rate_issues(issues)
    result = DiagnosisResult(details=issues, score=score, stars=stars, rating=label)
    kinds = {}
    for issue in issues:
        kinds[issue['check']] = kinds.get(issue['check'], 0) + 1
    result.message = ('场景没有发现问题。' if not issues else
                      f'场景有 {len(issues)} 个问题：' + '；'.join(f'{k} {v}' for k, v in kinds.items()) + '。')
    result.message += f'毒性指数 {score}，综合评价 {stars} 星（{label}）。'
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
