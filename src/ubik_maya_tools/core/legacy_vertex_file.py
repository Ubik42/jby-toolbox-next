"""Decode skinMagic data opcodes without importing or invoking pickle globals."""
from dataclasses import dataclass
import math
import pickletools
import re

MAX_BYTES=64*1024*1024
MAX_ITEMS=2_000_000

@dataclass(frozen=True)
class _Global:
    name: str

def _text(value):
    if isinstance(value,bytes):
        try:return value.decode('utf-8')
        except UnicodeDecodeError:return value.decode('gb18030')
    if type(value) is not str:raise ValueError('旧文件的节点名称必须是文字。')
    return value

def decode_vertex_pickle(raw):
    """Allow primitive containers and symbolic PyNode(name) only; never unpickle."""
    if len(raw)>MAX_BYTES:raise ValueError('旧权重文件超过 64 MB。')
    stack=[];memo={};mark=object();count=0;stopped=False
    def take_mark():
        i=len(stack)-1
        while i>=0 and stack[i] is not mark:i-=1
        if i<0:raise ValueError('旧文件的数据分组无效。')
        values=stack[i+1:];del stack[i:];return values
    def put_pairs(target,values):
        if type(target) is not dict or len(values)%2:raise ValueError('旧文件的字典无效。')
        for key,value in zip(values[::2],values[1::2]):
            if type(key) not in (str,bytes,int):raise ValueError('旧文件的字典索引无效。')
            if key in target:raise ValueError('旧文件含有重复顶点记录。')
            target[key]=value
    try:
        for op,arg,pos in pickletools.genops(raw):
            count+=1
            if count>MAX_ITEMS or len(stack)>MAX_ITEMS:raise ValueError('旧文件的数据量过大。')
            name=op.name
            if name=='STOP':
                if len(stack)!=1 or pos!=len(raw)-1:raise ValueError('旧文件包含额外数据。')
                stopped=True;break
            if name=='PROTO':
                if arg>5:raise ValueError('旧文件的协议版本不受支持。')
            elif name=='FRAME':pass
            elif name=='MARK':stack.append(mark)
            elif name in ('EMPTY_DICT','EMPTY_LIST','EMPTY_TUPLE'):stack.append({'EMPTY_DICT':dict,'EMPTY_LIST':list,'EMPTY_TUPLE':tuple}[name]())
            elif name in ('INT','BININT','BININT1','BININT2','LONG','LONG1','LONG4','FLOAT','BINFLOAT','UNICODE','BINUNICODE','SHORT_BINUNICODE','BINUNICODE8','BINBYTES','SHORT_BINBYTES','BINBYTES8'):stack.append(arg)
            elif name in ('STRING','BINSTRING','SHORT_BINSTRING'):stack.append(arg.encode('latin1') if type(arg) is str else arg)
            elif name=='NONE':stack.append(None)
            elif name in ('NEWTRUE','NEWFALSE'):stack.append(name=='NEWTRUE')
            elif name in ('LIST','TUPLE','DICT'):
                values=take_mark()
                if name=='DICT':target={};put_pairs(target,values);stack.append(target)
                else:stack.append(values if name=='LIST' else tuple(values))
            elif name in ('TUPLE1','TUPLE2','TUPLE3'):
                n=int(name[-1]);values=stack[-n:];del stack[-n:];stack.append(tuple(values))
            elif name=='APPEND':
                value=stack.pop()
                if type(stack[-1]) is not list:raise ValueError('旧文件的列表无效。')
                stack[-1].append(value)
            elif name=='APPENDS':
                values=take_mark()
                if type(stack[-1]) is not list:raise ValueError('旧文件的列表无效。')
                stack[-1].extend(values)
            elif name=='SETITEM':value=stack.pop();key=stack.pop();put_pairs(stack[-1],[key,value])
            elif name=='SETITEMS':values=take_mark();put_pairs(stack[-1],values)
            elif name in ('PUT','BINPUT','LONG_BINPUT','MEMOIZE'):
                key=len(memo) if name=='MEMOIZE' else int(arg)
                if key<0 or key>MAX_ITEMS or key in memo:raise ValueError('旧文件的数据引用无效。')
                memo[key]=stack[-1]
            elif name in ('GET','BINGET','LONG_BINGET'):stack.append(memo[int(arg)])
            elif name in ('GLOBAL','STACK_GLOBAL'):
                if name=='STACK_GLOBAL':symbol=stack.pop();module=stack.pop()
                else:module,symbol=arg.split(' ',1)
                if module not in ('pymel.core.general','pymel.core') or symbol!='PyNode':raise ValueError('旧文件包含不受支持的类型或函数。')
                stack.append(_Global('PyNode'))
            elif name=='REDUCE':
                args=stack.pop();symbol=stack.pop()
                if symbol!=_Global('PyNode') or type(args) is not tuple or len(args)!=1:raise ValueError('旧文件的节点记录无效。')
                stack.append(_text(args[0]))
            else:raise ValueError('旧文件包含不受支持的数据操作：'+name)
        if not stopped:raise ValueError('旧文件没有完整结束。')
        return stack[0]
    except (IndexError,KeyError,TypeError,UnicodeError,OverflowError) as error:raise ValueError('旧文件的数据结构无效。') from error

def legacy_meshes(raw):
    data=decode_vertex_pickle(raw)
    if type(data) is not dict or not data:raise ValueError('旧文件没有顶点权重记录。')
    groups={};cells=0
    for component,pairs in data.items():
        component=_text(component);match=re.fullmatch(r'(.+)\.vtx\[(\d+)\]',component)
        if not match or type(pairs) not in (list,tuple):raise ValueError('旧文件的顶点记录无效。')
        path,vertex=match[1],int(match[2]);group=groups.setdefault(path,{});row={}
        if vertex in group:raise ValueError('旧文件含有重复顶点编号。')
        for pair in pairs:
            cells+=1
            if cells>MAX_ITEMS or type(pair) not in (list,tuple) or len(pair)!=2:raise ValueError('旧文件的骨骼权重记录无效。')
            joint,value=_text(pair[0]),pair[1]
            if not joint or not re.fullmatch(r'\|?:?[\w:]+(?:\|[\w:]+)*',joint) or joint in row or type(value) not in (float,int) or not math.isfinite(value) or not 0<=value<=1e10:raise ValueError('旧文件的骨骼名称或数值无效。')
            row[joint]=float(value)
        group[vertex]=row
    meshes=[];dense_cells=0
    for path,rows in groups.items():
        joints=list(dict.fromkeys(j for row in rows.values() for j in row))
        dense_cells+=len(joints)*len(rows)
        if dense_cells>MAX_ITEMS:raise ValueError('旧文件转换后的权重表过大。')
        meshes.append(dict(path=path,uuid='',influences=[dict(uuid='legacy:'+j,path=j) for j in joints],rows=[dict(vertex=v,weights=[row.get(j,0.) for j in joints]) for v,row in rows.items()]))
    return meshes
