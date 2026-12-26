"""Etapa do Blender: importa o GLB, salva .blend (e FBX, se pedido) e tira fotos de conferencia."""
import os
import sys

import bpy
from mathutils import Vector

out, fbx = sys.argv[sys.argv.index('--') + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(out, 'estadio.glb'))
scene = bpy.context.scene
objs = [o for o in scene.objects if o.type == 'MESH']
if not objs:
    raise SystemExit('o Blender nao encontrou malhas no GLB')
# aponta as imagens para os PNGs da pasta, em vez de copias embutidas
for im in bpy.data.images:
    f = os.path.join(out, 'texturas', im.name.split('.')[0] + '.png')
    if os.path.exists(f):
        if im.packed_file:
            im.unpack(method='REMOVE')
        im.source = 'FILE'
        im.filepath = f
        im.reload()


def direct_links():
    """O FBX so leva a textura se ela estiver ligada direto no material (sem o no da sombra no meio)."""
    old = []
    for mat in bpy.data.materials:
        nodes = mat.node_tree.nodes if mat.node_tree else ()
        bsdf = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
        img = next((n for n in nodes if n.type == 'TEX_IMAGE' and n.image), None)
        if not bsdf or not img:
            continue
        for sock, src in (('Base Color', 'Color'), ('Alpha', 'Alpha')):
            i = bsdf.inputs[sock]
            if i.is_linked:
                old.append((mat, i.links[0].from_socket, i))
                mat.node_tree.links.new(img.outputs[src], i)
    return old


if fbx == '1':
    old = direct_links()
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, 'estadio.fbx'), object_types={'MESH'}, path_mode='COPY', embed_textures=True,
                             apply_scale_options='FBX_SCALE_UNITS', colors_type='SRGB', add_leaf_bones=False, bake_anim=False)
    for mat, src, dst in old:
        mat.node_tree.links.new(src, dst)
pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
size = max(max(abs(p.x), abs(p.y)) for p in pts)
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.clip_end = size * 8
r = scene.render
r.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 8
r.resolution_x, r.resolution_y = 1280, 720
r.image_settings.file_format = 'PNG'
world = bpy.data.worlds.new('Ceu')
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (.75, .85, 1, 1)
bg.inputs[1].default_value = .75
sun = bpy.data.objects.new('Sol', bpy.data.lights.new('Sol', 'SUN'))
sun.data.energy = 1.6
sun.data.use_shadow = False
sun.rotation_euler = (.6, .3, 0)
scene.collection.objects.link(sun)
scene.view_settings.view_transform = 'Standard'
for name, loc, look, lens in (('foto_aerea', (size * .25, -size * 2.0, size * 1.7), (0, 0, 0), 38),
                              ('foto_campo', (0, -115, 40), (0, 160, 28), 20)):
    cam.location = loc
    cam.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.clip_start = size * .2 if name == 'foto_aerea' else 1
    r.filepath = os.path.join(out, name + '.png')
    bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, 'estadio.blend'), compress=True, relative_remap=True)
print('BLENDER_OK', len(objs), sum(len(o.data.polygons) for o in objs))
