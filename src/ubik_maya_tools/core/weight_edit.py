"""Independent weight arithmetic; locked values remain exact."""
import math


def number(value, minimum=0., maximum=1.):
    value=float(value)
    if not math.isfinite(value) or not minimum<=value<=maximum:
        raise ValueError(f'数值必须在 {minimum} 到 {maximum} 之间。')
    return value


def normalize(row, locked):
    row=list(row)
    if any(not math.isfinite(v) or v<0 for v in row):
        raise ValueError('权重含有负数或无效数值。')
    mass=sum(row[i] for i in locked)
    if mass>1.+1e-10: raise ValueError('锁定骨骼的权重总和超过 1，用户需要先解除权重锁定。')
    free=[i for i in range(len(row)) if i not in locked]
    total=sum(row[i] for i in free); remaining=max(0.,1.-mass)
    if remaining>1e-10 and total<=1e-15:
        raise ValueError('可编辑骨骼的权重全部为零，工具无法分配剩余权重。')
    for i in free: row[i]=row[i]*remaining/total if total else 0.
    return row
