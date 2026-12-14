"""Build and validate native armature frames without relaxing fidelity gates."""
import math
import bpy
from mathutils import Vector, Matrix
from .mmb24 import require


def set_edit_frame(bone, matrix):
    # Set representable endpoints before solving roll; bone length is display
    # geometry, not a source transform or a skinning parameter.
    target=matrix.to_3x3()
    bone.head=matrix.translation
    bone.tail=bone.head+target@Vector((0,.05,0))
    bone.roll=0.
    zero=bone.matrix.to_3x3();z=target.col[2]
    bone.roll=math.atan2(z.dot(zero.col[0]),z.dot(zero.col[2]))


def create_edit_bones(rig, names, matrices, parents):
    """Create or replace a not-yet-published rig's edit bones."""
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bones=rig.data.edit_bones
        for bone in list(bones):bones.remove(bone)
        edits=[]
        for name,m in zip(names,matrices):
            e=bones.new(name);edits.append(e)
            require(e.name==name,'bone name collision')
            set_edit_frame(e,m)
        for i,p in enumerate(parents):
            if p>=0:edits[i].parent=edits[p]
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def initialize_affine_pose(context, rig, nodes, matrices, basis, expected):
    """Validate evaluated poses and rest matrices against the same 1e-4 gate."""
    arm=rig.data;inverse=basis.inverted()
    for n in nodes:
        bone=arm.bones[n.name]
        bone.use_deform=n.deform
        bone.inherit_scale='NONE' if n.compensate_scale else 'FULL'
        bone.use_inherit_rotation=True;bone.use_local_location=True
        pb=rig.pose.bones[n.name];pb.rotation_mode='QUATERNION'
        pb.matrix_basis=basis@Matrix(n.basis.tolist())@inverse
    context.view_layer.update()
    evaluated=rig.evaluated_get(context.evaluated_depsgraph_get())
    errors=[]
    for n,m,e in zip(nodes,matrices,expected):
        actual=evaluated.pose.bones[n.name].matrix
        target=basis@Matrix(e.tolist())@inverse
        rest=arm.bones[n.name].matrix_local
        error=max(abs(actual[i][j]-target[i][j]) for i in range(4) for j in range(4))
        rest_error=max(abs(rest[i][j]-m[i][j]) for i in range(4) for j in range(4))
        errors.append((error,rest_error,n.name))
    error,rest_error,name=max(errors,key=lambda item:max(item[:2]))
    require(all(max(e,r)<1e-4 for e,r,_ in errors),
            f'affine pose validation failed: {name} (pose error {error:.6g}, rest error {rest_error:.6g})')
    return {'max_pose_error':max(e for e,_,_ in errors),
            'max_rest_error':max(r for _,r,_ in errors)}
