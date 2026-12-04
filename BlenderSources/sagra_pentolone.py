import math
import random
import bpy

# =====================================================================
#  OPZIONI
# =====================================================================
CLEAR_SCENE = True     # True = cancella tutto quello che c'e' nella scena
ADD_PREVIEW = True     # True = aggiunge camera, luce e sfondo per vederlo bene
JOIN_PARTS  = True     # True = unisce tutti i pezzi in un solo oggetto (meglio per Unity)

random.seed(7)         # stessi "dettagli casuali" ogni volta che lanci lo script


# =====================================================================
#  PREPARAZIONE SCENA
# =====================================================================
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

if CLEAR_SCENE:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()

PARTS = []


# =====================================================================
#  MATERIALI
# =====================================================================
MATS = {}


def make_material(key, rgb, rough=0.85, metal=0.0, emit=0.0):
    """Crea (o riusa) un materiale a tinta unita."""
    name = "M_" + key
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (rgb[0], rgb[1], rgb[2], 1.0)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        if emit > 0:
            for key_name in ("Emission Color", "Emission"):
                if key_name in bsdf.inputs:
                    bsdf.inputs[key_name].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
                    break
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emit
    MATS[key] = mat
    return mat


# =====================================================================
#  FUNZIONI PER COSTRUIRE (tutto low poly e a facce piatte)
# =====================================================================
def _finish(obj, name, mat_key, scale=(1, 1, 1), bevel=0.0):
    obj.name = name
    obj.scale = scale
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for poly in obj.data.polygons:
        poly.use_smooth = False          # facce piatte = look low poly
    obj.data.materials.append(MATS[mat_key])
    if bevel > 0:
        mod = obj.modifiers.new("Smusso", "BEVEL")
        mod.width = bevel
        mod.segments = 1                 # un solo smusso: spigoli "morbidi" ma pochi poligoni
        mod.limit_method = "ANGLE"
    obj.select_set(False)
    PARTS.append(obj)
    return obj


def box(name, loc, size, mat_key, rot=(0, 0, 0), bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat_key, size, bevel)


def cyl(name, loc, r, depth, mat_key, rot=(0, 0, 0), verts=8, r_top=None, scale=(1, 1, 1), bevel=0.0):
    """Cilindro (o tronco di cono se r_top e' diverso da r)."""
    if r_top is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r_top, depth=depth, location=loc,
                                        rotation=rot, vertices=verts)
    return _finish(bpy.context.active_object, name, mat_key, scale, bevel)


def ball(name, loc, r, mat_key, scale=(1, 1, 1), rot=(0, 0, 0), detail=1):
    """Sfera a facce piatte (icosfera). detail 1 = molto low poly, 2 = un po' piu' tonda."""
    bpy.ops.mesh.primitive_ico_sphere_add(radius=r, subdivisions=detail, location=loc, rotation=rot)
    return _finish(bpy.context.active_object, name, mat_key, scale, 0.0)


def ring(name, loc, r, thickness, mat_key, rot=(0, 0, 0), segments=10):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=thickness, location=loc,
                                     rotation=rot, major_segments=segments, minor_segments=4)
    return _finish(bpy.context.active_object, name, mat_key, (1, 1, 1), 0.0)


def text3d(name, body, loc, size, depth, mat_key, rot=(0, 0, 0)):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.data.body = body
    obj.data.size = size
    obj.data.extrude = depth
    obj.data.align_x = "CENTER"
    obj.data.align_y = "CENTER"
    obj.data.resolution_u = 2            # lettere a pochi poligoni
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    return _finish(bpy.context.active_object, name, mat_key, (1, 1, 1), 0.0)


# =====================================================================
#  CHIUSURA: unisce i pezzi, mette l'origine a terra, aggiunge l'anteprima
# =====================================================================
def finalize(final_name, cam_distance=6.0, cam_height=1.2, look_height=0.9):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in PARTS:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)

    if JOIN_PARTS and PARTS:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in PARTS:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = PARTS[0]
        bpy.ops.object.join()
        final = bpy.context.active_object
        final.name = final_name
        final.data.name = final_name
        bpy.context.scene.cursor.location = (0, 0, 0)
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")   # origine ai piedi, al centro
        tris = sum(len(p.vertices) - 2 for p in final.data.polygons)
        print("%s pronto! Circa %d triangoli." % (final_name, tris))

    if ADD_PREVIEW:
        floor_mat = make_material("Pavimento", (0.80, 0.78, 0.74), 1.0)
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
        floor = bpy.context.active_object
        floor.name = "Pavimento_anteprima"
        floor.data.materials.append(floor_mat)

        cam_data = bpy.data.cameras.new("Camera_anteprima")
        cam = bpy.data.objects.new("Camera_anteprima", cam_data)
        bpy.context.scene.collection.objects.link(cam)
        angle = math.radians(-30)
        cam.location = (cam_distance * math.sin(-angle), -cam_distance * math.cos(angle), cam_height + 0.6)
        target = (0, 0, look_height)
        direction = (target[0] - cam.location[0], target[1] - cam.location[1], target[2] - cam.location[2])
        from mathutils import Vector
        cam.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.camera = cam

        sun_data = bpy.data.lights.new("Sole_anteprima", type="SUN")
        sun_data.energy = 3.0
        sun = bpy.data.objects.new("Sole_anteprima", sun_data)
        bpy.context.scene.collection.objects.link(sun)
        sun.rotation_euler = (math.radians(50), 0, math.radians(35))

        world = bpy.context.scene.world or bpy.data.worlds.new("Sfondo")
        bpy.context.scene.world = world
        try:
            world.use_nodes = True
        except Exception:
            pass
        bg = world.node_tree.nodes.get("Background") if world.node_tree else None
        if bg is not None:
            bg.inputs["Color"].default_value = (0.78, 0.86, 0.95, 1.0)
            bg.inputs["Strength"].default_value = 1.0

    bpy.ops.object.select_all(action="DESELECT")
    print("Fatto! In alto a destra nella vista 3D scegli 'Material Preview' per vedere i colori.")


def stick(name, p1, p2, r, mat_key, verts=6, bevel=0.0):
    """Bastone/cilindro che va dal punto p1 al punto p2."""
    from mathutils import Vector
    a, b = Vector(p1), Vector(p2)
    direction = b - a
    rot = direction.to_track_quat("Z", "Y").to_euler()
    mid = (a + b) / 2
    return cyl(name, tuple(mid), r, direction.length, mat_key, rot=tuple(rot), verts=verts, bevel=bevel)


# =====================================================================
#  IL PENTOLONE SUL FUOCO - stazione di cottura della Sagra medievale
#  Calderone di ferro appeso a un treppiede di rami, catena, minestra
#  che bolle, fuoco vivo tra le pietre e una scorta di legna.
#  Altezza ~1.75 m, base a Z = 0.
# =====================================================================
make_material("ferro",      (0.11, 0.11, 0.12), rough=0.5, metal=0.6)
make_material("catena",     (0.30, 0.30, 0.32), rough=0.4, metal=0.8)
make_material("ramo",       (0.40, 0.26, 0.14))
make_material("ramo_chiaro", (0.62, 0.45, 0.27))
make_material("corda",      (0.82, 0.70, 0.48))
make_material("pietra",     (0.52, 0.52, 0.50))
make_material("pietra_2",   (0.42, 0.42, 0.42))
make_material("cenere",     (0.16, 0.15, 0.14))
make_material("brace",      (1.00, 0.30, 0.04), emit=4.0)
make_material("fiamma",     (1.00, 0.45, 0.05), emit=5.0)
make_material("fiamma_core", (1.00, 0.86, 0.25), emit=6.0)
make_material("minestra",   (0.88, 0.56, 0.16))
make_material("bolle",      (0.97, 0.75, 0.35))
make_material("carota",     (0.95, 0.45, 0.08))
make_material("erbe",       (0.25, 0.55, 0.15))
make_material("legno",      (0.72, 0.52, 0.30))

# --- Focolare: cenere, cerchio di pietre, ciocchi, braci e fiamme ---
cyl("Cenere", (0, 0, 0.01), 0.5, 0.02, "cenere", verts=12)
for i in range(10):
    a = i * 2 * math.pi / 10 + random.uniform(-0.1, 0.1)
    r = random.uniform(0.09, 0.13)
    ball("Pietra_%d" % (i + 1), (0.56 * math.cos(a), 0.56 * math.sin(a), r * 0.55), r,
         "pietra" if i % 2 else "pietra_2",
         scale=(random.uniform(1.0, 1.4), random.uniform(0.9, 1.2), 0.7), rot=(0, 0, a))

for i, (a, z) in enumerate(((0.3, 0.07), (1.9, 0.07), (1.1, 0.15), (2.7, 0.15))):
    cyl("Ciocco_%d" % (i + 1), (0, 0, z), 0.065, 0.72, "ramo", rot=(math.pi / 2, 0, a), verts=7)

for i in range(7):
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0.05, 0.3)
    ball("Brace_%d" % (i + 1), (d * math.cos(a), d * math.sin(a), 0.05), random.uniform(0.03, 0.05), "brace")

for i, (x, y, r, h) in enumerate(((0.0, 0.0, 0.14, 0.42), (0.13, 0.06, 0.09, 0.3),
                                  (-0.12, 0.05, 0.1, 0.32), (0.02, -0.13, 0.08, 0.26))):
    cyl("Fiamma_%d" % (i + 1), (x, y, 0.18 + h / 2), r, h, "fiamma", verts=6, r_top=0.0,
        rot=(random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0, 1)))
    cyl("Fiamma_cuore_%d" % (i + 1), (x, y - 0.01, 0.16 + h * 0.35), r * 0.55, h * 0.6, "fiamma_core",
        verts=6, r_top=0.0)

# --- Calderone ---
cyl("Calderone_fondo", (0, 0, 0.52), 0.22, 0.28, "ferro", verts=12, r_top=0.42)
cyl("Calderone_pancia", (0, 0, 0.76), 0.42, 0.2, "ferro", verts=12, r_top=0.36)
ring("Calderone_bordo", (0, 0, 0.86), 0.37, 0.035, "ferro", segments=12)
for side, s in (("Dx", 1), ("Sx", -1)):
    ring("Orecchia_" + side, (s * 0.41, 0, 0.8), 0.055, 0.016, "ferro", rot=(math.pi / 2, 0, 0), segments=8)
ring("Manico", (0, 0, 0.86), 0.43, 0.015, "catena", rot=(math.pi / 2, 0, 0), segments=16)

# Minestra che bolle, con pezzi di carota ed erbe
cyl("Minestra", (0, 0, 0.845), 0.35, 0.02, "minestra", verts=12)
for i in range(6):
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0.0, 0.26)
    ball("Bolla_%d" % (i + 1), (d * math.cos(a), d * math.sin(a), 0.858), random.uniform(0.025, 0.05), "bolle",
         scale=(1, 1, 0.6))
for i in range(4):
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0.08, 0.27)
    box("Carota_%d" % (i + 1), (d * math.cos(a), d * math.sin(a), 0.86), (0.05, 0.05, 0.025), "carota",
        rot=(0, 0, a), bevel=0.006)
for i in range(4):
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0.05, 0.25)
    box("Erba_%d" % (i + 1), (d * math.cos(a), d * math.sin(a), 0.858), (0.06, 0.025, 0.01), "erbe",
        rot=(0, 0, a), bevel=0.0)

# Mestolo appoggiato dentro
stick("Mestolo", (0.08, -0.08, 0.82), (0.36, -0.36, 1.2), 0.022, "legno")
ball("Mestolo_testa", (0.06, -0.06, 0.84), 0.07, "legno", scale=(1, 1, 0.45))

# --- Treppiede di rami legati con la corda ---
apex = (0, 0, 1.72)
for i in range(3):
    a = math.radians(90 + i * 120)
    foot = (0.85 * math.cos(a), 0.85 * math.sin(a), 0.0)
    top = (-0.12 * math.cos(a), -0.12 * math.sin(a), 1.8)
    stick("Ramo_%d" % (i + 1), foot, top, 0.04, "ramo", verts=6)
cyl("Legatura", apex, 0.07, 0.1, "corda", verts=8)

# Catena che scende dal treppiede al manico
z = 1.66
i = 0
while z > 1.31:
    rot = (math.pi / 2, 0, 0) if i % 2 == 0 else (math.pi / 2, 0, math.pi / 2)
    ring("Anello_%d" % (i + 1), (0, 0, z), 0.035, 0.009, "catena", rot=rot, segments=8)
    z -= 0.055
    i += 1
cyl("Gancio", (0, 0, 1.29), 0.012, 0.06, "catena", verts=6)

# --- Scorta di legna li' accanto ---
for i, (x, y, z) in enumerate(((0.95, 0.35, 0.06), (0.95, 0.47, 0.06), (0.95, 0.41, 0.16))):
    cyl("Scorta_%d" % (i + 1), (x, y, z), 0.06, 0.5, "ramo_chiaro", rot=(0, math.pi / 2, 0), verts=7)

finalize("Pentolone", cam_distance=4.6, cam_height=1.0, look_height=0.8)
