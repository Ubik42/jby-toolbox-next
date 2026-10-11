"""Statically read literal curve data from a verified local mz source file.

The original module is never compiled, imported or executed. Geometry tables
remain in the user's local source file and are not bundled with this package.
"""
import ast
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import re

SOURCE_SHA256 = '58f5f2fbc7aa23dc2dfc3073530767b2a34a00f8efb816452e0cd1bf6b83f974'
SOURCE_RELATIVE = 'MST5_2022_07_29_11_03_06/resource/tools/MSTools/绑定/mz控制器工具.py'


@dataclass(frozen=True)
class CurvePart:
    role: str
    degree: int
    points: tuple
    knots: tuple


def source_path(source_file=None):
    specified = source_file or os.environ.get('UBIK_MAYA_MZ_SOURCE')
    if specified:
        return Path(specified).expanduser().resolve()
    config = Path(__file__).resolve().parents[3] / 'config/project.json'
    if config.is_file():
        settings = json.loads(config.read_text(encoding='utf-8'))
        if settings.get('reference_root'):
            return Path(settings['reference_root']) / SOURCE_RELATIVE
    raise ValueError('请填写本机 mz_ctrlCreator 1.0.0 原始数据文件路径。')


def _literal(node):
    allowed = (ast.List, ast.Tuple, ast.Constant, ast.UnaryOp, ast.USub, ast.UAdd, ast.Load)
    if any(not isinstance(n, allowed) for n in ast.walk(node)):
        raise ValueError('mz 曲线数据必须是数字列表。')
    return ast.literal_eval(node)


@lru_cache(maxsize=2)
def _parse(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError('mz 数据文件与已核对的 4.3.18 来源指纹不同。请使用原始文件。')
    tree = ast.parse(raw.decode('utf-8-sig'))
    shapes = {}
    for function in tree.body:
        if not isinstance(function, ast.FunctionDef):
            continue
        match = re.fullmatch(r'mz_ccButton(\d{2})', function.name)
        if not match:
            continue
        parts = []
        parents = []
        for statement in function.body:
            expression = statement.value if isinstance(statement, (ast.Expr, ast.Assign)) else None
            if not isinstance(expression, ast.Call) or not isinstance(expression.func, ast.Attribute):
                continue
            if not isinstance(expression.func.value, ast.Name) or expression.func.value.id != 'cmds':
                continue
            if expression.func.attr == 'curve':
                if expression.args or {k.arg for k in expression.keywords} != {'degree', 'point', 'knot'}:
                    raise ValueError('mz 曲线包含未支持的数据参数。')
                values = {k.arg: _literal(k.value) for k in expression.keywords}
                degree = values['degree']; points = values['point']; knots = values['knot']
                if type(degree) is not int or degree not in (1, 2, 3) or len(points) < degree + 1 or len(knots) != len(points) + degree - 1:
                    raise ValueError('mz 曲线次数、控制点数或节点参数数量不正确。')
                if any(len(p) != 3 for p in points):
                    raise ValueError('mz 控制点需要三个坐标。')
                numbers = list(knots) + [v for p in points for v in p]
                if any(type(v) not in (int, float) or not math.isfinite(v) for v in numbers) or any(b < a for a, b in zip(knots, knots[1:])):
                    raise ValueError('mz 曲线需要有限数字和递增节点参数。')
                role = statement.targets[0].id if isinstance(statement, ast.Assign) else 'control'
                parts.append(CurvePart(role, degree, tuple(tuple(p) for p in points), tuple(knots)))
            elif expression.func.attr == 'parent':
                if len(expression.args) != 2 or any(not isinstance(a, ast.Name) for a in expression.args):
                    raise ValueError('mz 子控制器层级数据不正确。')
                parents.append(tuple(a.id for a in expression.args))
        if not parts or parents != [(p.role, parts[0].role) for p in parts[1:]]:
            raise ValueError('mz 子控制器应挂在预设根控制器下面。')
        shapes[int(match.group(1))] = tuple(parts)
    if set(shapes) != set(range(1, 46)):
        raise ValueError('mz 数据文件应包含完整的 45 种预设。')
    return shapes


def read_shapes(source_file=None):
    path = source_path(source_file)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ValueError('无法读取本机 mz 数据文件：' + str(path)) from error
    return dict(_parse(raw)), str(path)
