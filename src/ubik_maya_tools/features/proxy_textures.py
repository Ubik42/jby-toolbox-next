"""Texture paths stored inside render proxy files, after ZCheck_JBY.py checkTexture 350-413.

The original reads .ass files through the Arnold API (AiASSLoad, MayaFile nodes, 360-380) and scans
Redshift .rs proxies for NUL-delimited drive-letter paths (386-411; readFileCode2 is not defined in the
original file, so that branch failed at run time). Here .ass / .ass.gz is read as text; the Arnold API
is an option. .rs files are scanned as bytes with the same pattern; the binary format is not parsed.
"""
import gzip
import mmap
import os
import re

# Arnold image nodes that carry a texture "filename" (mtoa writes `image`; old mtoa wrote `MayaFile`).
IMAGE_NODES = {'image', 'MayaFile', 'MayaPsdFile'}
_IDENT = re.compile(r'^([A-Za-z_][\w.]*)\s*(\{)?\s*$')
_FILENAME = re.compile(r'^\s*filename\s+"((?:[^"\\]|\\.)*)"')
_NAME = re.compile(r'^\s*name\s+("(?:[^"\\]|\\.)*"|\S+)')


def _open_text(path):
    if path.lower().endswith('.gz'):
        return gzip.open(path, 'rt', encoding='utf-8', errors='replace')
    with open(path, 'rb') as handle:
        if handle.read(2) == b'\x1f\x8b':
            return gzip.open(path, 'rt', encoding='utf-8', errors='replace')
    return open(path, 'r', encoding='utf-8', errors='replace')


def _ass_text_paths(path):
    """[(node_name, filename)] for image nodes in an ASCII .ass file."""
    found = []
    kind = pending = None
    name = filename = ''
    with _open_text(path) as handle:
        for line in handle:
            text = line.split('#', 1)[0] if '"' not in line else line
            stripped = text.strip()
            if kind is None:
                match = _IDENT.match(stripped)
                if match:
                    pending = match.group(1)
                    if match.group(2):
                        kind, pending, name, filename = pending, None, '', ''
                elif stripped.startswith('{') and pending:
                    kind, pending, name, filename = pending, None, '', ''
                elif stripped:
                    pending = None
                continue
            if stripped.startswith('}'):
                if kind in IMAGE_NODES and filename:
                    found.append((name, filename))
                kind = None
                continue
            if kind in IMAGE_NODES:
                match = _FILENAME.match(text)
                if match:
                    filename = match.group(1).replace('\\\\', '\\')
                    continue
                match = _NAME.match(text)
                if match:
                    name = match.group(1).strip('"')
    return found


def _ass_api_paths(path):
    """Arnold 7 universe API; raises when arnold is missing or the API differs."""
    import arnold as ai
    started = not ai.AiArnoldIsActive()
    if started:
        ai.AiBegin()
    universe = ai.AiUniverse()
    try:
        if ai.AiASSLoad(universe, path, ai.AI_NODE_ALL) != 0:  # AI_SUCCESS is a c_long(0) in the bindings
            raise RuntimeError('AiASSLoad failed')
        found = []
        iterator = ai.AiUniverseGetNodeIterator(universe, ai.AI_NODE_ALL)
        while not ai.AiNodeIteratorFinished(iterator):
            node = ai.AiNodeIteratorGetNext(iterator)
            if any(ai.AiNodeIs(node, kind) for kind in IMAGE_NODES):
                value = ai.AiNodeGetStr(node, 'filename')
                if value:
                    found.append((ai.AiNodeGetName(node), str(value)))
        ai.AiNodeIteratorDestroy(iterator)
        return found
    finally:
        ai.AiUniverseDestroy(universe)
        if started:
            ai.AiEnd()


def ass_texture_paths(path, use_arnold_api=False):
    """Texture paths of image nodes in an .ass or .ass.gz file. Returns (pairs, reader)."""
    if use_arnold_api:
        try:
            return _ass_api_paths(path), 'arnold'
        except Exception:  # API absent or incompatible: fall back to the text reader
            pass
    return _ass_text_paths(path), 'text'


# checkTexture 391-392: drive-letter paths and //<ip> network paths between NUL bytes.
_RS_DRIVE = re.compile(rb'\x00\x00\x00([A-Za-z]:/[^\x00-\x1f]*?)\x00')
_RS_NETWORK = re.compile(rb'\x00\x00\x00(//[0-9][^\x00-\x1f]*?)\x00')


def rs_texture_paths(path):
    """Texture-like paths found in a Redshift proxy by byte scan (checkTexture 398-411)."""
    found = []
    if not os.path.getsize(path):
        return found
    with open(path, 'rb') as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for pattern in (_RS_DRIVE, _RS_NETWORK):
            for match in pattern.finditer(data):
                raw = match.group(1)
                try:
                    text = raw.decode('utf-8')
                except UnicodeDecodeError:
                    text = raw.decode('gbk', errors='replace')
                # 399: the original skips backslash paths and Redshift's _map_auto cache files.
                if '\\' in text or '_map_auto' in text or text in found:
                    continue
                found.append(text)
    return found
