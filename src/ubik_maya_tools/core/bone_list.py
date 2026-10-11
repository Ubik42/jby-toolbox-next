"""Read legacy plain string dictionaries without running pickle instructions."""
import pickletools


def read_legacy_bone_list(payload):
    if len(payload)>1048576:raise ValueError('骨骼映射文件超过 1 MiB。')
    stack=[];memo={};mark=object();result=None
    try:
        for op,arg,position in pickletools.genops(payload):
            name=op.name
            if name in {'PROTO','FRAME'}:continue
            if name=='MARK':stack.append(mark)
            elif name in {'STRING','UNICODE','BINUNICODE','SHORT_BINUNICODE','BINUNICODE8','BINSTRING','SHORT_BINSTRING'}:
                if isinstance(arg,bytes):arg=arg.decode('utf-8')
                if not isinstance(arg,str) or len(arg)>4096:raise ValueError('骨骼名称无效。')
                stack.append(arg)
            elif name=='EMPTY_DICT':stack.append({})
            elif name in {'PUT','BINPUT','LONG_BINPUT','MEMOIZE'}:memo[len(memo) if name=='MEMOIZE' else int(arg)]=stack[-1]
            elif name in {'GET','BINGET','LONG_BINGET'}:stack.append(memo[int(arg)])
            elif name in {'DICT','SETITEMS'}:
                start=len(stack)-1-stack[::-1].index(mark);items=stack[start+1:];del stack[start:]
                target={} if name=='DICT' else stack[-1]
                if not isinstance(target,dict) or len(items)%2:raise ValueError('骨骼映射字典格式无效。')
                for i in range(0,len(items),2):
                    key,value=items[i:i+2]
                    if not isinstance(key,str) or not isinstance(value,str) or key in target:raise ValueError('骨骼映射包含无效或重复名称。')
                    target[key]=value
                if name=='DICT':stack.append(target)
            elif name=='SETITEM':
                value=stack.pop();key=stack.pop();target=stack[-1]
                if not isinstance(target,dict) or not isinstance(key,str) or not isinstance(value,str) or key in target:raise ValueError('骨骼映射字典格式无效。')
                target[key]=value
            elif name=='STOP':
                if len(stack)!=1 or not isinstance(stack[0],dict) or position+1!=len(payload):raise ValueError('骨骼映射文件格式无效。')
                result=stack[0]
            else:raise ValueError('旧骨骼文件包含非字典操作，工具已拒绝读取。')
            if len(stack)>4096 or len(memo)>4096:raise ValueError('骨骼映射文件过大。')
    except (KeyError,IndexError,UnicodeError) as error:raise ValueError('旧骨骼映射文件格式无效。') from error
    if not result or len(result)>512:raise ValueError('骨骼映射需要包含 1 到 512 项。')
    return result
