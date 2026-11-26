"""
Neon Drift – Blender car body generator.

Builds a low-poly JDM-style drift coupe body (no wheels – the game adds
spinning wheels itself) and exports it as ../car.glb next to index.html.

Run from a terminal:
    blender --background --python blender/make_car.py
or paste into Blender's Scripting tab and press Run.

Conventions the game relies on:
  * Front of the car points to Blender -Y  (becomes +Z in three.js).
  * Any material whose name contains "Body" gets the player's colour.
  * Size doesn't matter - the game rescales the model to 4.4 m long.
Edit the shapes, add a livery, kits, etc. - just keep the material name.
"""
import bpy, bmesh, os

# ---------- clean scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, rgb, metal=0.0, rough=0.5, emit=None, strength=4.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        key = "Emission Color" if "Emission Color" in b.inputs else "Emission"
        b.inputs[key].default_value = (*emit, 1)
        if "Emission Strength" in b.inputs:
            b.inputs["Emission Strength"].default_value = strength
    return m

BODY  = mat("Body",  (0.9, 0.1, 0.4), metal=0.6, rough=0.25)
GLASS = mat("Glass", (0.02, 0.02, 0.05), metal=0.4, rough=0.08)
TRIM  = mat("Trim",  (0.03, 0.03, 0.04), rough=0.6)
HEAD  = mat("Headlight", (1, 1, 0.9), emit=(1, 1, 0.9))
TAIL  = mat("Taillight", (1, 0.05, 0.1), emit=(1, 0.05, 0.1))

def box(name, size, loc, material, bevel=0.04, taper=None):
    """Box (size = full x,y,z). taper=(dx,dy) shrinks the top face."""
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
        if taper and v.co.z > 0:
            v.co.x *= taper[0]; v.co.y *= taper[1]
    bm.to_mesh(me); bm.free()
    ob.location = loc
    me.materials.append(material)
    if bevel:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel; mod.segments = 2; mod.limit_method = "ANGLE"
    for p in me.polygons:
        p.use_smooth = False
    return ob

parts = []
# lower body (front = -Y)
parts.append(box("Chassis",  (1.90, 4.40, 0.50), (0, 0, 0.55), BODY, 0.06))
parts.append(box("Hood",     (1.84, 1.50, 0.16), (0, -1.40, 0.86), BODY, 0.05, taper=(1, 0.96)))
parts.append(box("Deck",     (1.84, 1.00, 0.18), (0, 1.65, 0.88), BODY, 0.05))
# cabin + glass
parts.append(box("Cabin",    (1.60, 2.10, 0.52), (0, 0.25, 1.10), GLASS, 0.06, taper=(0.9, 0.72)))
parts.append(box("Roof",     (1.40, 1.30, 0.06), (0, 0.30, 1.38), BODY, 0.03))
# fender flares (wide-body look)
for x in (-1, 1):
    for y in (-1.35, 1.35):
        parts.append(box("Flare", (0.18, 1.05, 0.30), (x * 0.98, y, 0.72), BODY, 0.06))
# skirts, splitter, diffuser
for x in (-1, 1):
    parts.append(box("Skirt", (0.08, 1.6, 0.14), (x * 0.97, 0, 0.30), TRIM, 0.02))
parts.append(box("Splitter", (1.95, 0.25, 0.05), (0, -2.25, 0.28), TRIM, 0.01))
parts.append(box("Diffuser", (1.60, 0.25, 0.12), (0, 2.22, 0.33), TRIM, 0.01))
# GT wing
parts.append(box("Wing",     (1.98, 0.38, 0.06), (0, 2.05, 1.28), BODY, 0.02))
for x in (-0.7, 0.7):
    parts.append(box("Stay", (0.06, 0.12, 0.36), (x, 2.05, 1.07), TRIM, 0))
# lights
for x in (-0.65, 0.65):
    parts.append(box("Head", (0.46, 0.04, 0.14), (x, -2.21, 0.70), HEAD, 0))
    parts.append(box("Tail", (0.50, 0.04, 0.12), (x, 2.21, 0.74), TAIL, 0))

# join into one object so the GLB has a single tidy node
bpy.ops.object.select_all(action="DESELECT")
for p in parts:
    p.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
for p in parts:
    bpy.context.view_layer.objects.active = p
    for m in list(p.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
car = bpy.context.active_object
car.name = "DriftCar"

# ---------- export ----------
here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else bpy.path.abspath("//")
out = os.path.normpath(os.path.join(here, "..", "car.glb"))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_apply=True)
print("Exported", out)
