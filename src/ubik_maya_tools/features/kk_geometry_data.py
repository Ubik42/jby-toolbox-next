"""Read only numeric KK curve data from the user's verified local source.

No MEL is evaluated, sourced, imported or added to the Maya script path.
Original geometry is not embedded in or redistributed with this package.
"""
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import math
import os
import re

SOURCE_SHA256 = '5977437014cba0d12f5b5dd4b2f40a84864110c210bdc50adfb86ad0e1b77fad'
SOURCE_RELATIVE = 'MST5_2022_07_29_11_03_06/resource/tools/MSTools/绑定/KK牌控制器创建工具.mel'
_NUMBER = r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
_TOKEN = re.compile(r'\s*(?:(-[dpk])|(' + _NUMBER + r'))')


@dataclass(frozen=True)
class CurveData:
    points: tuple
    knots: tuple


def source_path(source_file=None):
    specified = source_file or os.environ.get('UBIK_MAYA_KK_SOURCE')
    if specified:
        return Path(specified).expanduser().resolve()
    config = Path(__file__).resolve().parents[3] / 'config/project.json'
    if config.is_file():
        settings = json.loads(config.read_text(encoding='utf-8'))
        if settings.get('reference_root'):
            return Path(settings['reference_root']) / SOURCE_RELATIVE
    raise ValueError('请填写本机 KK 1.8 原始 MEL 数据文件路径，或选择独立重建几何。')


@lru_cache(maxsize=2)
def _parse(raw):
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError('KK 数据文件与已核对的 4.3.18 来源指纹不同。请使用原始文件，或选择独立重建几何。')
    text = raw.decode('gb18030')
    matches = re.findall(r'global\s+proc\s+shp(\d+)\s*\(\s*\)\s*\{\s*curve\s+(.*?);', text, re.S)
    result = {}
    for identifier, command in matches:
        number = int(identifier)
        if number in result:
            raise ValueError('KK 形状编号重复。')
        tokens = []; offset = 0
        while offset < len(command):
            match = _TOKEN.match(command, offset)
            if not match:
                if not command[offset:].strip():break
                raise ValueError('KK 曲线数据包含无法识别的标记。')
            tokens.append(match.group(1) or float(match.group(2))); offset = match.end()
        points = []; values = []; degree = None; index = 0
        while index < len(tokens):
            flag = tokens[index]; count = 3 if flag == '-p' else 1
            if flag not in ('-p','-k','-d') or index + count >= len(tokens):
                raise ValueError('KK 曲线数据的参数数量不正确。')
            args = tokens[index+1:index+1+count]
            if not all(isinstance(v,float) and math.isfinite(v) for v in args):
                raise ValueError('KK 曲线数据需要有限数字。')
            if flag == '-p':points.append(tuple(args))
            elif flag == '-k':values.append(args[0])
            elif degree is None:degree = args[0]
            else:raise ValueError('KK 曲线次数重复。')
            index += count + 1
        if degree != 1 or len(points) < 2 or len(values) != len(points) or any(b <= a for a,b in zip(values,values[1:])):
            raise ValueError('KK 曲线点数、次数或节点参数不正确。')
        result[number] = CurveData(tuple(points),tuple(values))
    if set(result) != set(range(1,29)):
        raise ValueError('KK 数据文件应包含完整的 28 种形状。')
    return result


def read_shapes(source_file=None):
    path = source_path(source_file)
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ValueError('无法读取本机 KK 数据文件：' + str(path)) from error
    return dict(_parse(raw)), str(path)
