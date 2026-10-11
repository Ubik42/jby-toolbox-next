"""Live proxy-world to controller channels, preserving Maya transform conventions."""
from maya.api import OpenMaya as om

def maya_useNewAPI():pass

def translation(v):
    m=om.MTransformationMatrix();m.setTranslation(om.MVector(*v),om.MSpace.kTransform);return m.asMatrix()

def rotation(v):return om.MEulerRotation(*v).asMatrix()

class SpringControllerNode(om.MPxNode):
    TYPE='ubikSpringControllerChannels';ID=om.MTypeId(0x0007FF72)
    @staticmethod
    def initialize():
        cls=SpringControllerNode;cls.attrs={};cls.children={};inputs=[]
        for name,short in [('targetWorld','tw'),('parentInverse','pi'),('offsetParentMatrix','op')]:
            f=om.MFnMatrixAttribute();attr=f.create(name,short);cls.attrs[name]=attr;cls.addAttribute(attr);inputs.append(attr)
        for index,(name,kind,default) in enumerate([('rotateAxis','angle',0),('jointOrient','angle',0),('scale','number',1),('shear','number',0),('inverseScale','number',1),('rotatePivot','distance',0),('rotatePivotTranslate','distance',0),('scalePivot','distance',0),('scalePivotTranslate','distance',0),('outRotate','angle',0),('outTranslate','distance',0)]):
            c=om.MFnCompoundAttribute();parent=c.create(name,'v'+str(index));children=[]
            for axis in 'XYZ':
                f=om.MFnNumericAttribute() if kind=='number' else om.MFnUnitAttribute()
                attr=f.create(name+axis,'v'+str(index)+axis,om.MFnNumericData.kDouble if kind=='number' else (om.MFnUnitAttribute.kAngle if kind=='angle' else om.MFnUnitAttribute.kDistance),default)
                if name.startswith('out'):f.writable=False;f.storable=False
                c.addChild(attr);children.append(attr)
            if name.startswith('out'):c.writable=False;c.storable=False
            cls.attrs[name]=parent;cls.children[name]=children;cls.addAttribute(parent)
            if not name.startswith('out'):inputs.extend([parent]+children)
        for name,short,kind,default in [('rotateOrder','ro',om.MFnNumericData.kInt,0),('segmentScaleCompensate','ssc',om.MFnNumericData.kBoolean,False),('isJoint','ij',om.MFnNumericData.kBoolean,False),('inheritsTransform','it',om.MFnNumericData.kBoolean,True)]:
            f=om.MFnNumericAttribute();attr=f.create(name,short,kind,default);cls.attrs[name]=attr;cls.addAttribute(attr);inputs.append(attr)
        for a in inputs:
            for name in ('outRotate','outTranslate'):
                for b in [cls.attrs[name]]+cls.children[name]:cls.attributeAffects(a,b)
    def compute(self,plug,data):
        cls=type(self)
        if plug.attribute() not in [cls.attrs[n] for n in ('outRotate','outTranslate')]+cls.children['outRotate']+cls.children['outTranslate']:return om.kUnknownParameter
        def vec(name,kind='number'):
            h=data.inputValue(cls.attrs[name]);values=[]
            for attr in cls.children[name]:
                item=h.child(attr);values.append(item.asAngle().asRadians() if kind=='angle' else item.asDistance().asCentimeters() if kind=='distance' else item.asDouble())
            return values
        def matrix(name):return data.inputValue(cls.attrs[name]).asMatrix()
        local=matrix('targetWorld')*(matrix('parentInverse') if data.inputValue(cls.attrs['inheritsTransform']).asBool() else om.MMatrix())*matrix('offsetParentMatrix').inverse()
        joint=data.inputValue(cls.attrs['isJoint']).asBool();ssc=joint and data.inputValue(cls.attrs['segmentScaleCompensate']).asBool();invscale=vec('inverseScale')
        compensate=om.MTransformationMatrix()
        if ssc:compensate.setScale([1/v if abs(v)>1e-12 else 1. for v in invscale],om.MSpace.kTransform)
        orient=rotation(vec('jointOrient','angle')) if joint else om.MMatrix();axis=rotation(vec('rotateAxis','angle'))
        scale=om.MTransformationMatrix();scale.setScale(vec('scale'),om.MSpace.kTransform);scale.setShear(vec('shear'),om.MSpace.kTransform)
        total=om.MTransformationMatrix(scale.asMatrix().inverse()*local*compensate.asMatrix().inverse()).rotation(asQuaternion=True).asMatrix()
        cleaned=axis.inverse()*total*orient.inverse();order=data.inputValue(cls.attrs['rotateOrder']).asInt();euler=om.MTransformationMatrix(cleaned).rotation(asQuaternion=False);euler.reorderIt(order)
        rp=vec('rotatePivot','distance');sp=vec('scalePivot','distance')
        base=translation([-v for v in sp])*scale.asMatrix()*translation(sp)*translation(vec('scalePivotTranslate','distance'))*translation([-v for v in rp])*axis*euler.asMatrix()*orient*compensate.asMatrix()*translation(rp)*translation(vec('rotatePivotTranslate','distance'))
        position=[local[12+i]-base[12+i] for i in range(3)]
        for name,values,kind in [('outRotate',list(euler),'angle'),('outTranslate',position,'distance')]:
            handle=data.outputValue(cls.attrs[name])
            for attr,value in zip(cls.children[name],values):
                child=handle.child(attr)
                if kind=='angle':child.setMAngle(om.MAngle(value,om.MAngle.kRadians))
                else:child.setMDistance(om.MDistance(value,om.MDistance.kCentimeters))
            handle.setClean()
        data.setClean(plug)

def initializePlugin(obj):om.MFnPlugin(obj,'Ubik','1.0','Any').registerNode(SpringControllerNode.TYPE,SpringControllerNode.ID,SpringControllerNode,SpringControllerNode.initialize)
def uninitializePlugin(obj):om.MFnPlugin(obj).deregisterNode(SpringControllerNode.ID)
