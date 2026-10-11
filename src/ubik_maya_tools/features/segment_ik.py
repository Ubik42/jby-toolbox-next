"""Selective axial stretch with fixed mechanical bone segments."""
from .ikfk import create_ikfk_rig


def create_segment_ik(segments=2,stretch_segments='1',radius=1.0,create_fk=True,hand_mode=False,master='',nodes=None):
    if isinstance(stretch_segments,str):
        try: chosen=[int(value) for value in stretch_segments.replace(',',' ').split()]
        except ValueError: raise ValueError('可拉伸段应输入整数编号，例如 1 3。') from None
    else: chosen=list(stretch_segments or [])
    if isinstance(segments,bool) or not isinstance(segments,int) or not 1<=segments<=10:
        raise ValueError('IK 段数应为 1 到 10。')
    if not chosen or any(isinstance(i,bool) or not isinstance(i,int) or not 1<=i<=segments for i in chosen):
        raise ValueError('可拉伸段编号应位于 1 与骨骼段数之间。')
    return create_ikfk_rig(segments=segments,radius=radius,create_fk=create_fk,hand_mode=hand_mode,master=master,nodes=nodes,_stretch_segments=sorted({i-1 for i in chosen}))
