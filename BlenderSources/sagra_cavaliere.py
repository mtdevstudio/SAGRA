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
#  IL CAVALIERE AFFAMATO - cliente della Sagra medievale
#  Armatura lucida, pancione d'acciaio, bavaglino gia' allacciato,
#  baffoni rossi che escono dalla fessura dell'elmo e forchettone in mano.
#  Altezza ~2 m con il pennacchio, piedi a Z = 0, guarda verso -Y.
# =====================================================================
make_material("metallo",      (0.66, 0.68, 0.72), rough=0.35, metal=0.85)
make_material("metallo_scuro", (0.32, 0.33, 0.37), rough=0.45, metal=0.8)
make_material("stoffa",       (0.15, 0.24, 0.58))
make_material("oro",          (0.92, 0.70, 0.18), rough=0.35, metal=0.9)
make_material("cuoio",        (0.36, 0.20, 0.10))
make_material("bavaglino",    (0.98, 0.97, 0.94))
make_material("bordo_rosso",  (0.82, 0.12, 0.12))
make_material("baffi",        (0.78, 0.36, 0.12))
make_material("pennacchio",   (0.85, 0.13, 0.13))
make_material("nero",         (0.03, 0.03, 0.03))
make_material("legno",        (0.55, 0.35, 0.18))

# --- Gambe corazzate ---
for side, s in (("Dx", 1), ("Sx", -1)):
    box("Scarpone_" + side, (s * 0.17, -0.05, 0.07), (0.22, 0.38, 0.14), "metallo_scuro", bevel=0.035)
    cyl("Gamba_" + side, (s * 0.17, 0.0, 0.34), 0.11, 0.42, "metallo", verts=8)
    ball("Ginocchiera_" + side, (s * 0.17, -0.1, 0.42), 0.08, "metallo_scuro", scale=(1.0, 0.6, 1.0))

# --- Il pancione d'acciaio ---
ball("Pancione", (0, -0.05, 0.95), 0.45, "metallo", scale=(1.0, 0.85, 0.95), detail=2)
cyl("Gonnellino", (0, 0.0, 0.6), 0.43, 0.3, "stoffa", verts=10, r_top=0.4)
cyl("Gonnellino_bordo", (0, 0.0, 0.46), 0.44, 0.04, "oro", verts=10)
cyl("Cinturone", (0, -0.01, 0.78), 0.44, 0.07, "cuoio", verts=10)
box("Fibbia", (0, -0.445, 0.78), (0.1, 0.03, 0.09), "oro", bevel=0.01)

# Bavaglino gia' allacciato: e' venuto per mangiare
box("Bavaglino_bordo", (0, -0.385, 1.15), (0.42, 0.025, 0.34), "bordo_rosso", rot=(-0.42, 0, 0), bevel=0.02)
box("Bavaglino", (0, -0.4, 1.155), (0.35, 0.025, 0.28), "bavaglino", rot=(-0.42, 0, 0), bevel=0.02)
ring("Bavaglino_laccio", (0, 0.0, 1.4), 0.22, 0.012, "bordo_rosso", segments=10)

# --- Spallacci e braccia in A-pose ---
for side, s in (("Dx", 1), ("Sx", -1)):
    shoulder = (s * 0.42, 0.0, 1.25)
    d = (s * 0.707, 0.0, -0.707)

    def along(t):
        return (shoulder[0] + d[0] * t, shoulder[1] + d[1] * t, shoulder[2] + d[2] * t)

    ball("Spallaccio_" + side, (s * 0.42, 0.0, 1.31), 0.17, "metallo_scuro", scale=(1.15, 1.0, 0.7))
    stick("Braccio_" + side, shoulder, along(0.3), 0.09, "metallo", verts=8)
    ball("Gomito_" + side, along(0.32), 0.085, "metallo_scuro")
    stick("Avambraccio_" + side, along(0.33), along(0.56), 0.085, "metallo", verts=8)
    ball("Guanto_" + side, along(0.65), 0.1, "metallo_scuro", scale=(1.0, 0.85, 1.1))

# Forchettone nella mano destra
hand_x = 0.42 + 0.707 * 0.65
hand_z = 1.25 - 0.707 * 0.65
stick("Forchettone_manico", (hand_x, -0.02, hand_z - 0.2), (hand_x, -0.02, hand_z + 0.75), 0.022, "legno")
box("Forchettone_attacco", (hand_x, -0.02, hand_z + 0.78), (0.15, 0.025, 0.045), "metallo", bevel=0.008)
for i, dx in enumerate((-0.06, -0.02, 0.02, 0.06)):
    box("Rebbio_%d" % (i + 1), (hand_x + dx, -0.02, hand_z + 0.88), (0.018, 0.018, 0.17), "metallo", bevel=0.004)

# Spada al fianco sinistro (dietro, per non intralciare)
box("Fodero", (-0.5, 0.18, 0.5), (0.065, 0.04, 0.6), "cuoio", rot=(0, -0.35, 0), bevel=0.01)
box("Elsa", (-0.603, 0.18, 0.782), (0.2, 0.045, 0.045), "oro", rot=(0, -0.35, 0), bevel=0.008)
stick("Impugnatura", (-0.61, 0.18, 0.8), (-0.655, 0.18, 0.92), 0.025, "cuoio")
ball("Pomolo", (-0.665, 0.18, 0.95), 0.04, "oro")

# --- Collo ed elmo ---
cyl("Gorgiera", (0, 0.0, 1.42), 0.21, 0.1, "metallo_scuro", verts=10)
cyl("Elmo", (0, 0.0, 1.66), 0.26, 0.42, "metallo", verts=10)
ball("Elmo_cupola", (0, 0.0, 1.87), 0.26, "metallo", scale=(1.0, 1.0, 0.45), detail=2)
box("Fessura", (0, -0.258, 1.7), (0.34, 0.04, 0.035), "nero", bevel=0.0)
box("Rinforzo", (0, -0.262, 1.56), (0.05, 0.03, 0.18), "metallo_scuro", bevel=0.008)
for i in range(3):
    ball("Fori_%d" % (i + 1), (0.09 + i * 0.045, -0.255, 1.58), 0.012, "nero")

# I baffoni che non entrano nell'elmo
for side, s in (("Dx", 1), ("Sx", -1)):
    ball("Baffo_" + side, (s * 0.12, -0.275, 1.655), 0.1, "baffi", scale=(1.3, 0.4, 0.42), rot=(0, -s * 0.25, 0))
    ball("Baffo_ricciolo_" + side, (s * 0.25, -0.265, 1.69), 0.06, "baffi", scale=(1.1, 0.5, 0.6), rot=(0, s * 0.6, 0))

# Pennacchio rosso
for i, (y, z, r) in enumerate(((-0.02, 2.0, 0.09), (0.07, 2.08, 0.11), (0.19, 2.1, 0.105),
                               (0.3, 2.04, 0.09), (0.37, 1.94, 0.07), (0.4, 1.83, 0.05))):
    ball("Pennacchio_%d" % (i + 1), (0, y, z), r, "pennacchio", scale=(0.8, 1.0, 1.0))

finalize("Cavaliere_Affamato", cam_distance=5.5, cam_height=1.0, look_height=1.0)
