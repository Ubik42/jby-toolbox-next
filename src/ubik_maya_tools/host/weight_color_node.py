"""Live, disposable weight visualization. Source geometry remains read-only."""
import math
from maya.api import OpenMaya as om,OpenMayaAnim as oma


def maya_useNewAPI():pass


def weight_color(value):
    if not math.isfinite(value):return (1.,1.,1.)
    value=max(0.,min(1.,round(value,2)))
    if value<=0:return (1.,1.,1.)
    value=math.ceil(value*20-1e-10)/20
    return (1.,max(0.,(0.75-value)*2),0.) if value>=.25 else (value*2,value*2,(.5-value)*2)


class WeightColorNode(om.MPxNode):
    TYPE='ubikWeightColorProxy';ID=om.MTypeId(0x0007FF71)

    @staticmethod
    def initialize():
        typed=om.MFnTypedAttribute();numeric=om.MFnNumericAttribute()
        WeightColorNode.input_mesh=typed.create('inputMesh','in',om.MFnData.kMesh);typed.storable=False
        WeightColorNode.output_mesh=typed.create('outputMesh','out',om.MFnData.kMesh);typed.writable=False;typed.storable=False
        WeightColorNode.offset=numeric.create('normalOffset','off',om.MFnNumericData.kDouble,-.03)
        message=om.MFnMessageAttribute()
        WeightColorNode.skin=message.create('sourceSkin','skin')
        WeightColorNode.influence=message.create('sourceInfluence','inf')
        for attr in (WeightColorNode.input_mesh,WeightColorNode.output_mesh,WeightColorNode.offset,WeightColorNode.skin,WeightColorNode.influence):WeightColorNode.addAttribute(attr)
        for attr in (WeightColorNode.input_mesh,WeightColorNode.offset,WeightColorNode.skin,WeightColorNode.influence):WeightColorNode.attributeAffects(attr,WeightColorNode.output_mesh)

    def compute(self,plug,data):
        if plug!=self.output_mesh:return om.kUnknownParameter
        source=data.inputValue(self.input_mesh).asMesh()
        if source.isNull():return
        mesh_data=om.MFnMeshData().create();copied=om.MFnMesh().copy(source,mesh_data);fn=om.MFnMesh(copied)
        distance=data.inputValue(self.offset).asDouble();points=fn.getPoints();normals=fn.getVertexNormals(True)
        if distance:
            for i in range(len(points)):points[i]+=om.MVector(normals[i])*distance
            fn.setPoints(points)
        own=om.MFnDependencyNode(self.thisMObject())
        skin=own.findPlug('sourceSkin',False).connectedTo(True,False)
        joint=own.findPlug('sourceInfluence',False).connectedTo(True,False)
        mesh=own.findPlug('inputMesh',False).connectedTo(True,False)
        values=[0.]*fn.numVertices
        if skin and joint and mesh:
            skin_fn=oma.MFnSkinCluster(skin[0].node());path=om.MFnDagNode(mesh[0].node()).getPath();joint_path=om.MFnDagNode(joint[0].node()).getPath()
            component_fn=om.MFnSingleIndexedComponent();component=component_fn.create(om.MFn.kMeshVertComponent);component_fn.addElements(range(fn.numVertices))
            names=[p.fullPathName() for p in skin_fn.influenceObjects()]
            if joint_path.fullPathName() in names:values=list(skin_fn.getWeights(path,component,names.index(joint_path.fullPathName())))
        colors=[om.MColor((*weight_color(v),1.)) for v in values]
        fn.setVertexColors(om.MColorArray(colors),om.MIntArray(range(fn.numVertices)))
        data.outputValue(self.output_mesh).setMObject(mesh_data);data.setClean(plug)


def initializePlugin(obj):om.MFnPlugin(obj,'Ubik','1.0','Any').registerNode(WeightColorNode.TYPE,WeightColorNode.ID,WeightColorNode,WeightColorNode.initialize)


def uninitializePlugin(obj):om.MFnPlugin(obj).deregisterNode(WeightColorNode.ID)
