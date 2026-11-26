"""
Neon Drift – realistic JDM-style car generator for Blender (4.x / 5.x).

Builds two original Japanese-sports-car-style models from lofted body
cross-sections (smooth subdivided panels, cut wheel arches, glass greenhouse,
lights, mirrors, skirts, spoiler, exhaust) plus detailed wheels (tyre,
multi-spoke rim, brake disc) and exports them to ../cars/<id>.glb.

    blender --background --python blender/make_car.py
    (or paste into Blender's Scripting tab and press Run)

Game conventions:
  * Front of the car points to Blender -Y (three.js +Z).
  * Material "Body" is tinted with each player's colour.
  * Objects named Wheel_FL / Wheel_FR / Wheel_RL / Wheel_RR are spun and
    steered by the game; their origin must be the wheel centre, axle along X.
Tweak the MODELS dictionaries to design your own cars.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

# ----------------------------------------------------------------- models
MODELS = {
    # long-hood 90s GT coupe with fastback and tall wing
    "kaze": dict(L=4.60, W=0.90, axle_f=-1.38, axle_r=1.32, R=0.33, tyre_w=0.26,
                 nose_z=0.60, cowl_z=0.88, deck_z=0.95, tail_z=0.90,
                 y_ws=-0.40, y_rf=0.20, y_re=0.70, y_bs=1.62, roof_z=1.33, roof_w=0.64,
                 ride=0.17, wing="gt", spokes=5, lamp="slim", corner=0.5),
    # light 80s hatch-coupe, boxy, upright glass, ducktail
    "tora": dict(L=4.25, W=0.84, axle_f=-1.20, axle_r=1.20, R=0.31, tyre_w=0.22,
                 nose_z=0.64, cowl_z=0.84, deck_z=0.93, tail_z=0.90,
                 y_ws=-0.50, y_rf=-0.08, y_re=0.95, y_bs=1.88, roof_z=1.31, roof_w=0.62,
                 ride=0.16, wing="duck", spokes=8, lamp="block", corner=0.32),
}

# ----------------------------------------------------------------- helpers
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def smooth(a, b, x):
    t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t)

def wipe():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes): bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)

def mat(name, rgb, metal=0.0, rough=0.5, emit=None, strength=6.0, coat=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = m.node_tree.nodes.get("Principled BSDF")
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try: setattr(m, attr, val)
            except Exception: pass
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if coat and "Coat Weight" in b.inputs: b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m

def link(me, name):
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); return ob

def box(name, size, loc, material, bevel=0.015, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bm.to_mesh(me); bm.free()
    ob = link(me, name); ob.location = loc; ob.rotation_euler = rot
    me.materials.append(material)
    if bevel:
        md = ob.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 3
    return ob

def cyl(name, r, depth, loc, material, verts=32, axis="X", bevel=0.0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    bm.to_mesh(me); bm.free()
    ob = link(me, name); ob.location = loc
    if axis == "X": ob.rotation_euler = (0, math.pi / 2, 0)
    elif axis == "Y": ob.rotation_euler = (math.pi / 2, 0, 0)
    me.materials.append(material)
    if bevel:
        md = ob.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 4
    for p in me.polygons: p.use_smooth = True
    return ob

def apply_all(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

def join(objs, name):
    for o in objs: apply_all(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); ob = bpy.context.active_object; ob.name = name
    return ob

# ----------------------------------------------------------------- body
def body_profile(P, y):
    """Body dimensions at length station y (front = -L/2)."""
    front, rear = -P["L"] / 2, P["L"] / 2
    d = min(y - front, rear - y)
    r = P.get("corner", 0.5)
    k = math.sqrt(1 - (clamp((r - d) / r)) ** 2)
    w = P["W"] * (0.62 + 0.38 * k)
    # flared fenders over the wheels
    for ax in (P["axle_f"], P["axle_r"]):
        w += 0.035 * math.exp(-((y - ax) / 0.45) ** 2)
    zb = P["ride"] + 0.10 * (1 - smooth(0, 0.45, d))
    if y < P["y_ws"]:
        t = clamp((y - front) / (P["y_ws"] - front)); zs = P["nose_z"] + (P["cowl_z"] - P["nose_z"]) * (1 - (1 - t) ** 2.2)
    elif y < P["y_bs"]:
        zs = lerp(P["cowl_z"], P["deck_z"], smooth(P["y_ws"], P["y_bs"], y))
    else:
        zs = lerp(P["deck_z"], P["tail_z"], smooth(P["y_bs"], rear, y))
    zs -= 0.05 * (1 - smooth(0, 0.25, d))
    # greenhouse shape 0..1
    if y < P["y_ws"] or y > P["y_bs"]: sh = 0.0
    elif y < P["y_rf"]: sh = math.sin(clamp((y - P["y_ws"]) / (P["y_rf"] - P["y_ws"])) * math.pi / 2)
    elif y < P["y_re"]: sh = 1.0
    else: sh = math.cos(clamp((y - P["y_re"]) / (P["y_bs"] - P["y_re"])) * math.pi / 2)
    zr = P["roof_z"]
    return w, zb, zs, sh, zr

def ring(P, y):
    w, zb, zs, sh, zr = body_profile(P, y)
    wr = P["roof_w"]
    half = [
        (0, zb), (w - 0.12, zb), (w - 0.02, zb + 0.09),
        (w, (zb + zs) * 0.5 + 0.04), (w - 0.02, zs - 0.07), (w - 0.07, zs),
        (w * 0.84, zs + 0.012),
        (lerp(w * 0.62, wr, sh), zs + 0.03 + (zr - zs - 0.08) * sh),
        (lerp(w * 0.36, wr * 0.74, sh), zs + 0.045 + (zr - zs - 0.035) * sh),
        (0, zs + 0.055 + (zr - zs - 0.045) * sh),
    ]
    pts = [(x, y, z) for x, z in half] + [(-x, y, z) for x, z in reversed(half[1:-1])]
    return pts, sh

def build_shell(P, BODY, GLASS, TRIM):
    n = 96
    front, rear = -P["L"] / 2, P["L"] / 2
    ys = [front + P["L"] * (0.5 - 0.5 * math.cos(math.pi * i / (n - 1))) for i in range(n)]
    me = bpy.data.meshes.new("Shell"); bm = bmesh.new()
    rings, shs = [], []
    for y in ys:
        pts, sh = ring(P, y); rings.append([bm.verts.new(p) for p in pts]); shs.append(sh)
    M = len(rings[0])
    try:
        cl = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    except Exception:
        cl = None
    if cl is not None:
        for i in range(n - 1):
            for p, val in ((5, 0.75), (6, 0.6), (2, 0.45)):
                for j in (p, M - p):
                    e = bm.edges.get((rings[i][j], rings[i + 1][j]))
                    if e: e[cl] = val
    for i in range(n - 1):
        ym = (ys[i] + ys[i + 1]) / 2; sh = (shs[i] + shs[i + 1]) / 2
        for j in range(M):
            a, b = rings[i][j], rings[i][(j + 1) % M]
            c, d = rings[i + 1][(j + 1) % M], rings[i + 1][j]
            f = bm.faces.new((a, d, c, b))
            seg = j if j < 9 else (M - 1 - j)  # segment index from bottom on each side (0..8)
            slope = (P["y_ws"] + 0.02 < ym < P["y_rf"] - 0.02) or (P["y_re"] + 0.05 < ym < P["y_bs"] - 0.06)
            pillar = abs(ym - (P["y_rf"] + P["y_re"]) / 2 - 0.25) < 0.05
            side_glass = P["y_ws"] + 0.12 < ym < P["y_bs"] - 0.22 and seg == 6 and sh > 0.35
            if side_glass and pillar: f.material_index = 2
            elif side_glass or (slope and seg >= 7): f.material_index = 1
            elif seg == 0: f.material_index = 2
    # end caps
    for rr, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(rr)) if flip else rr); f.material_index = 0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = link(me, "Shell")
    for m in (BODY, GLASS, TRIM): me.materials.append(m)
    for p in me.polygons: p.use_smooth = True
    sub = ob.modifiers.new("sub", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
    # wheel arches
    cutters = []
    for ax in (P["axle_f"], P["axle_r"]):
        for sx in (-1, 1):
            c = cyl("cut", P["R"] + 0.06, 0.55, (sx * (P["W"] + 0.02), ax, P["R"] + 0.02), TRIM, verts=48)
            cutters.append(c)
    for c in cutters:
        bo = ob.modifiers.new("arch", "BOOLEAN"); bo.object = c; bo.operation = "DIFFERENCE"; bo.solver = "EXACT"
        try: bo.material_mode = "TRANSFER"
        except Exception: pass
    apply_all(ob)
    for c in cutters: bpy.data.objects.remove(c, do_unlink=True)
    return ob

# ----------------------------------------------------------------- details
def half_pts(P, y):
    pts, _ = ring(P, y); return [(p[0], p[2]) for p in pts[:10]]

def surf_top(P, y, x):
    """Approximate z of the upper body surface at (x, y)."""
    h = half_pts(P, y)[5:]; x = abs(x)
    if x >= h[0][0]: return h[0][1]
    for (x0, z0), (x1, z1) in zip(h, h[1:]):
        if x1 <= x <= x0: return lerp(z0, z1, (x0 - x) / (x0 - x1 + 1e-9))
    return h[-1][1]

def side_at(P, y, k):
    x, z = half_pts(P, y)[k]; return x, z

def rod(name, a, b, th, material, bevel=0.003):
    a, b = Vector(a), Vector(b); d = b - a
    ob = box(name, (th[0], d.length, th[1]), (a + b) / 2, material, bevel)
    ob.rotation_mode = "QUATERNION"; ob.rotation_quaternion = d.to_track_quat("Y", "Z")
    return ob

def on_top(name, size, x, y, material, lift=-0.012, bevel=0.01):
    """Box lying flush on the hood/deck surface, following its slope."""
    z = surf_top(P_, y, x)
    dzdy = (surf_top(P_, y + 0.05, x) - surf_top(P_, y - 0.05, x)) / 0.1
    dzdx = (surf_top(P_, y, x + 0.05) - surf_top(P_, y, x - 0.05)) / 0.1 * (1 if x >= 0 else -1)
    rx, ry = math.atan(dzdy), -math.atan(dzdx) * (1 if x >= 0 else -1)
    return box(name, size, (x, y, z + lift), material, bevel, rot=(rx, ry, 0))

def details(P, M):
    global P_; P_ = P
    front, rear, W, ride = -P["L"] / 2, P["L"] / 2, P["W"], P["ride"]
    parts = []; add = parts.append
    mid_cabin = (P["y_rf"] + P["y_re"]) / 2

    # ---- headlights: metal housing, two projector lamps, LED strip
    for sx in (-1, 1):
        if P["lamp"] == "slim":
            yl = front + 0.30; hw = body_profile(P, yl)[0]; xl = sx * (hw - 0.30)
            add(on_top("HeadHousing", (0.40, 0.30, 0.03), xl, yl, M["HOUSING"], -0.010, 0.012))
            for dx in (-0.09, 0.08):
                add(on_top("Projector", (0.085, 0.085, 0.03), xl + sx * dx, yl - 0.02, M["HEAD"], -0.004, 0.04))
            add(on_top("DRL", (0.36, 0.025, 0.03), xl, yl - 0.13, M["HEAD"], -0.003, 0.006))
        else:
            zl = body_profile(P, front + 0.04)[2] - 0.11; hw = body_profile(P, front + 0.06)[0]
            add(box("HeadHousing", (0.36, 0.10, 0.13), (sx * (hw - 0.30), front + 0.06, zl), M["HOUSING"], 0.012))
            for dx in (-0.08, 0.08):
                add(cyl("Projector", 0.045, 0.03, (sx * (hw - 0.30) + dx, front + 0.005, zl), M["HEAD"], 20, "Y", 0.006))
            add(box("DRL", (0.34, 0.02, 0.02), (sx * (hw - 0.30), front + 0.012, zl - 0.055), M["HEAD"], 0.004))
        # bumper fogs + corner markers
        add(cyl("Fog", 0.045, 0.03, (sx * (W - 0.34), front + 0.075, ride + 0.17), M["AMBER"], 20, "Y", 0.006))
        yl = front + 0.32; x, z = side_at(P, yl, 3)
        add(box("Marker", (0.012, 0.10, 0.035), (sx * (x - 0.004), yl, z + 0.02), M["AMBER"], 0.004))

    # ---- front fascia: grille with slats, carbon lip, canards, offset plate, tow hook
    gz = ride + 0.21
    add(box("Grille", (0.95, 0.06, 0.17), (0, front + 0.03, gz), M["TRIM"], 0.02))
    for k in range(4):
        add(rod("Slat", (-0.44, front + 0.003, gz - 0.06 + k * 0.04), (0.44, front + 0.003, gz - 0.06 + k * 0.04), (0.012, 0.012), M["HOUSING"]))
    add(box("Lip", (W * 2 - 0.40, 0.16, 0.025), (0, front + 0.15, ride + 0.03), M["CF"], 0.008))
    for sx in (-1, 1):
        for k, dz in enumerate((0.0, 0.07)):
            add(box("Canard", (0.20, 0.10, 0.012), (sx * (W - 0.18), front + 0.22, ride + 0.10 + dz), M["CF"], 0.004, rot=(0, sx * 0.25, sx * -0.5)))
    add(box("PlateF", (0.33, 0.012, 0.11), (-0.42, front + 0.02, ride + 0.34), M["PLATE"], 0.006))
    add(rod("TowHookF", (0.40, front + 0.05, ride + 0.12), (0.40, front - 0.06, ride + 0.12), (0.04, 0.012), M["CALIPER"]))

    # ---- hood vents (carbon with slats)
    for sx in (-1, 1):
        yv = front + 0.85; xv = sx * 0.26
        add(on_top("HoodVent", (0.24, 0.18, 0.02), xv, yv, M["CF"], -0.006, 0.01))
        for k in range(4):
            add(on_top("VentSlat", (0.22, 0.012, 0.02), xv, yv - 0.06 + k * 0.04, M["TRIM"], 0.002, 0.003))

    # ---- wipers
    yw = P["y_ws"] - 0.03
    for x0 in (-0.6, -0.02):
        a = (x0, yw, surf_top(P, yw, x0) + 0.015); b = (x0 + 0.5, yw + 0.10, surf_top(P, yw + 0.1, x0 + 0.5) + 0.03)
        add(rod("Wiper", a, b, (0.014, 0.014), M["TRIM"]))

    # ---- sides: door shut lines, handles, mirrors, chrome belt trim, skirts, fuel flap
    door_f, door_r = P["y_ws"] + 0.02, mid_cabin + 0.25
    for sx in (-1, 1):
        for yd in (door_f, door_r):
            pts = [side_at(P, yd, k) for k in (2, 3, 4, 5)]
            for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
                add(rod("Shut", (sx * (x0 - 0.006), yd, z0), (sx * (x1 - 0.006), yd, z1), (0.006, 0.006), M["TRIM"], 0))
        x, z = side_at(P, door_r - 0.14, 4)
        add(box("Handle", (0.02, 0.13, 0.03), (sx * (x - 0.002), door_r - 0.14, z - 0.02), M["HOUSING"], 0.008))
        ym = P["y_ws"] + 0.22; x, z = side_at(P, ym, 6)
        add(rod("MirrorStalk", (sx * (x - 0.02), ym, z), (sx * (x + 0.10), ym + 0.03, z + 0.05), (0.03, 0.02), M["TRIM"]))
        add(box("Mirror", (0.18, 0.09, 0.10), (sx * (x + 0.13), ym + 0.04, z + 0.07), M["BODY"], 0.03))
        add(box("MirrorGlass", (0.15, 0.005, 0.075), (sx * (x + 0.13), ym + 0.087, z + 0.07), M["CHROME"], 0.002))
        ys = [P["y_ws"] + 0.14 + i * (P["y_bs"] - 0.38 - P["y_ws"]) / 6 for i in range(7)]
        for y0, y1 in zip(ys, ys[1:]):
            (x0, z0), (x1, z1) = side_at(P, y0, 6), side_at(P, y1, 6)
            add(rod("BeltChrome", (sx * x0, y0, z0 - 0.004), (sx * x1, y1, z1 - 0.004), (0.012, 0.010), M["CHROME"], 0.002))
        y0, y1 = P["axle_f"] + P["R"] + 0.12, P["axle_r"] - P["R"] - 0.12
        add(box("Skirt", (0.08, y1 - y0, 0.10), (sx * (W - 0.03), (y0 + y1) / 2, ride + 0.05), M["CF"], 0.025))
        for ax in (P["axle_f"], P["axle_r"]):
            wx = W - P["tyre_w"] / 2 - 0.02
            add(box("Caliper", (0.04, 0.15, 0.10), (sx * (wx + P["tyre_w"] * 0.20), ax + P["R"] * 0.30, P["R"] + P["R"] * 0.33), M["CALIPER"], 0.012, rot=(0.6, 0, 0)))
    yf = P["axle_r"] - 0.55; x, z = side_at(P, yf, 4)
    add(cyl("FuelFlap", 0.07, 0.01, (x - 0.008, yf, z - 0.06), M["BODY"], 28, "X", 0.003))

    # ---- roof antenna
    ya = P["y_re"] - 0.05; za = surf_top(P, ya, 0)
    add(rod("Antenna", (0, ya, za - 0.01), (0, ya + 0.30, za + 0.12), (0.008, 0.008), M["TRIM"], 0))

    # ---- rear: lamp bars in housings, garnish, plate, diffuser fins, dual tips, fog, hook
    zs_r = body_profile(P, rear - 0.05)[2]
    for sx in (-1, 1):
        add(box("TailHousing", (W - 0.30, 0.04, 0.13), (sx * (W / 2 + 0.06), rear - 0.005, zs_r - 0.14), M["HOUSING"], 0.012))
        for dz in (-0.03, 0.03):
            add(box("Tail", (W - 0.36, 0.03, 0.035), (sx * (W / 2 + 0.06), rear + 0.008, zs_r - 0.14 + dz), M["TAIL"], 0.006))
    add(box("Garnish", (0.36, 0.045, 0.13), (0, rear + 0.002, zs_r - 0.14), M["TRIM"], 0.012))
    add(box("PlateR", (0.33, 0.012, 0.16), (0, rear + 0.012, ride + 0.30), M["PLATE"], 0.006))
    add(box("Diffuser", (1.30, 0.30, 0.06), (0, rear - 0.18, ride + 0.03), M["CF"], 0.01))
    for k in range(5):
        add(box("Fin", (0.012, 0.28, 0.10), (-0.4 + k * 0.2, rear - 0.17, ride + 0.08), M["CF"], 0.003))
    add(box("RearFog", (0.08, 0.02, 0.04), (0, rear - 0.02, ride + 0.12), M["TAIL"], 0.006))
    for sx in (-0.45, -0.31, 0.31, 0.45):
        add(cyl("Tip", 0.048, 0.22, (sx, rear - 0.04, ride + 0.11), M["CHROME"], 24, "Y", 0.006))
        add(cyl("TipIn", 0.036, 0.23, (sx, rear - 0.04, ride + 0.11), M["TRIM"], 24, "Y"))
    add(rod("TowHookR", (-0.55, rear - 0.05, ride + 0.18), (-0.55, rear + 0.07, ride + 0.18), (0.04, 0.012), M["CALIPER"]))

    # ---- spoiler + third brake light
    zs_t = body_profile(P, rear - 0.25)[2]
    if P["wing"] == "gt":
        add(box("Wing", (W * 2 - 0.05, 0.30, 0.03), (0, rear - 0.22, zs_t + 0.26), M["CF"], 0.012, rot=(0.08, 0, 0)))
        add(box("Gurney", (W * 2 - 0.08, 0.012, 0.035), (0, rear - 0.07, zs_t + 0.285), M["CF"], 0.004))
        add(box("Brake3", (0.40, 0.02, 0.025), (0, rear - 0.068, zs_t + 0.31), M["TAIL"], 0.004))
        for sx in (-1, 1):
            add(box("Endplate", (0.015, 0.38, 0.15), (sx * (W - 0.03), rear - 0.22, zs_t + 0.24), M["CF"], 0.006))
            add(box("Stay", (0.03, 0.10, 0.24), (sx * 0.55, rear - 0.24, zs_t + 0.13), M["HOUSING"], 0.008))
    else:
        add(box("Ducktail", (W * 2 - 0.2, 0.22, 0.05), (0, rear - 0.10, zs_t + 0.04), M["BODY"], 0.02, rot=(0.25, 0, 0)))
        yb = P["y_bs"] - 0.05
        add(box("Brake3", (0.40, 0.03, 0.03), (0, yb, surf_top(P, yb, 0) + 0.01), M["TAIL"], 0.006))

    # ---- interior (seen through tinted glass); right-hand drive
    zf = ride + 0.20
    for sx in (-1, 1):
        ys = mid_cabin + 0.05
        add(box("SeatBase", (0.44, 0.48, 0.12), (sx * 0.36, ys, zf + 0.10), M["SEAT"], 0.04))
        add(box("SeatBack", (0.46, 0.12, 0.62), (sx * 0.36, ys + 0.26, zf + 0.42), M["SEAT"], 0.05, rot=(-0.18, 0, 0)))
        add(box("Bolster", (0.08, 0.10, 0.40), (sx * 0.36 + 0.21, ys + 0.24, zf + 0.40), M["INTERIOR"], 0.03, rot=(-0.18, 0, 0)))
        add(box("Bolster", (0.08, 0.10, 0.40), (sx * 0.36 - 0.21, ys + 0.24, zf + 0.40), M["INTERIOR"], 0.03, rot=(-0.18, 0, 0)))
    yd = P["y_ws"] + 0.30
    add(box("Dash", (1.50, 0.40, 0.22), (0, yd, body_profile(P, yd)[2] - 0.08), M["INTERIOR"], 0.05))
    add(box("Console", (0.22, 0.70, 0.22), (0, mid_cabin - 0.25, zf + 0.12), M["INTERIOR"], 0.03))
    zsw = body_profile(P, yd + 0.30)[2] + 0.02
    sw = revolve("SteeringWheel", [(0.15 + 0.016 * math.cos(a), 0.016 * math.sin(a)) for a in [i * math.pi / 4 for i in range(9)]], M["INTERIOR"], 24)
    sw.rotation_euler = (0, 0, math.pi / 2); apply_all(sw)
    sw.rotation_euler = (-0.35, 0, 0); sw.location = (-0.36, yd + 0.33, zsw); parts.append(sw)
    add(rod("Column", (-0.36, yd + 0.10, zsw - 0.10), (-0.36, yd + 0.33, zsw), (0.04, 0.04), M["INTERIOR"]))
    yc = mid_cabin + 0.45; zt = P["roof_z"] - 0.08
    for sx in (-1, 1):
        add(rod("Cage", (sx * 0.55, yc, zf), (sx * 0.50, yc, zt), (0.035, 0.035), M["SEAT"]))
        add(rod("Cage", (sx * 0.50, yc, zt), (sx * 0.52, P["y_ws"] + 0.45, zs_t - 0.05 if False else zt - 0.25), (0.03, 0.03), M["SEAT"]))
    add(rod("Cage", (-0.50, yc, zt), (0.50, yc, zt), (0.035, 0.035), M["SEAT"]))
    add(rod("Cage", (-0.50, yc, zt), (0.53, yc + 0.6, zf + 0.1), (0.03, 0.03), M["SEAT"]))
    return parts

# ----------------------------------------------------------------- wheels
def revolve(name, prof, material, steps=48):
    """Spin a (radius, axial) profile around the X axis."""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    vs = [bm.verts.new((a, 0, r)) for r, a in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(1, 0, 0), angle=2 * math.pi, steps=steps, use_merge=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = link(me, name); me.materials.append(material)
    for p in me.polygons: p.use_smooth = True
    return ob

def wheel(P, M, name, x, y):
    R, tw = P["R"], P["tyre_w"]
    tyre = revolve(name, [(R * 0.70, -tw / 2 + 0.012), (R - 0.04, -tw / 2), (R - 0.008, -tw / 2 + 0.022), (R, -tw / 2 + 0.05),
                         (R, tw / 2 - 0.05), (R - 0.008, tw / 2 - 0.022), (R - 0.04, tw / 2), (R * 0.70, tw / 2 - 0.012)], M["RUBBER"])
    barrel = cyl("barrel", R * 0.70, tw * 0.6, (-tw * 0.17, 0, 0), M["RIMDARK"], verts=40)
    lip = revolve("lip", [(R * 0.60, tw * 0.40), (R * 0.70, tw * 0.44), (R * 0.71, tw * 0.40)], M["RIM"])
    hub = cyl("hub", R * 0.15, 0.06, (tw * 0.36, 0, 0), M["RIM"], verts=20)
    disc = cyl("disc", R * 0.56, 0.025, (tw * 0.16, 0, 0), M["DISC"], verts=32)
    parts = [tyre, barrel, lip, hub, disc]
    n = P["spokes"]
    for i in range(n):
        a = 2 * math.pi * i / n
        for off in ((-0.07, 0.07) if n <= 5 else (0,)):
            aa = a + off
            sp = box("spoke", (0.03, 0.040 if n <= 5 else 0.05, R * 0.52), (0, 0, 0), M["RIM"], 0.008)
            sp.rotation_euler = (aa, 0, 0)
            sp.location = (tw * 0.33, -math.sin(aa) * R * 0.36, math.cos(aa) * R * 0.36)
            parts.append(sp)
    w = join(parts, name)
    if x < 0: w.rotation_euler = (0, 0, math.pi); apply_all(w)
    w.location = (x, y, R)
    return w

# ----------------------------------------------------------------- build
def build(id_, P):
    wipe()
    M = dict(
        BODY=mat("Body", (0.85, 0.08, 0.32), metal=0.55, rough=0.22, coat=1.0),
        GLASS=mat("Glass", (0.02, 0.025, 0.035), metal=0.2, rough=0.02, alpha=0.6),
        TRIM=mat("Trim", (0.02, 0.02, 0.025), rough=0.55),
        HEAD=mat("Headlight", (0.9, 0.95, 1.0), metal=0.3, rough=0.1, emit=(1, 0.97, 0.9), strength=5),
        AMBER=mat("Fog", (1, 0.6, 0.1), emit=(1, 0.55, 0.1), strength=3),
        TAIL=mat("Taillight", (0.6, 0.0, 0.02), rough=0.15, emit=(1, 0.03, 0.06), strength=5),
        CHROME=mat("Chrome", (0.9, 0.9, 0.92), metal=1, rough=0.12),
        RUBBER=mat("Rubber", (0.025, 0.025, 0.025), rough=0.85),
        RIM=mat("Rim", (0.75, 0.76, 0.8), metal=1, rough=0.22),
        RIMDARK=mat("RimDark", (0.05, 0.05, 0.06), metal=0.8, rough=0.4),
        DISC=mat("Disc", (0.45, 0.45, 0.47), metal=1, rough=0.35),
        CALIPER=mat("Caliper", (0.9, 0.12, 0.05), rough=0.35),
        HOUSING=mat("LampHousing", (0.25, 0.26, 0.28), metal=1, rough=0.15),
        INTERIOR=mat("Interior", (0.06, 0.06, 0.065), rough=0.8),
        SEAT=mat("Seat", (0.35, 0.03, 0.04), rough=0.7),
        PLATE=mat("Plate", (0.92, 0.92, 0.88), rough=0.5),
        CF=mat("CarbonFibre", (0.03, 0.03, 0.035), metal=0.3, rough=0.25, coat=1.0),
    )
    shell = build_shell(P, M["BODY"], M["GLASS"], M["TRIM"])
    body = join([shell] + details(P, M), "Body_" + id_)
    W, tw = P["W"], P["tyre_w"]
    wx = W - tw / 2 - 0.02
    wheels = [wheel(P, M, "Wheel_FL", -wx, P["axle_f"]), wheel(P, M, "Wheel_FR", wx, P["axle_f"]),
              wheel(P, M, "Wheel_RL", -wx, P["axle_r"]), wheel(P, M, "Wheel_RR", wx, P["axle_r"])]
    for o in [body] + wheels:
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        try:
            bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
        except Exception:
            for p in o.data.polygons: p.use_smooth = True
    tris = sum(len(p.vertices) - 2 for o in [body] + wheels for p in o.data.polygons)
    print(id_, "triangles:", tris)
    return body, wheels

def export(id_, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, id_ + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True)
    print("Exported", path)
    return path

def write_js(out_dir):
    """Embed every cars/*.glb into cars/cars.js so the game also works when
    index.html is opened straight from disk (file://), where fetch() is blocked."""
    import base64, glob
    parts = []
    for f in sorted(glob.glob(os.path.join(out_dir, "*.glb"))):
        key = os.path.splitext(os.path.basename(f))[0]
        parts.append('"%s":"%s"' % (key, base64.b64encode(open(f, "rb").read()).decode()))
    with open(os.path.join(out_dir, "cars.js"), "w") as fh:
        fh.write("window.NEON_CARS={" + ",".join(parts) + "};\n")
    print("Wrote", os.path.join(out_dir, "cars.js"))

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else bpy.path.abspath("//")
    out = os.path.normpath(os.path.join(here, "..", "cars"))
    only = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else list(MODELS)
    for k in only:
        build(k, MODELS[k]); export(k, out)
    write_js(out)
