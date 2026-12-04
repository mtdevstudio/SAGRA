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
#  IL GARZONE - personaggio giocabile della Sagra
#  Cuoco di bottega medievale: paffuto, grembiule macchiato,
#  cuffia rossa con la punta che cade, cucchiaio di legno alla cintura.
#  Altezza ~1.85 m, piedi a Z = 0, guarda verso -Y. Braccia in "A-pose"
#  (posa comoda se un domani vorrai aggiungere lo scheletro per le animazioni).
# =====================================================================
make_material("stivali",   (0.22, 0.13, 0.08))
make_material("pantaloni", (0.36, 0.30, 0.18))
make_material("tunica",    (0.13, 0.38, 0.40))
make_material("camicia",   (0.86, 0.80, 0.66))
make_material("grembiule", (0.93, 0.88, 0.76))
make_material("salsa",     (0.78, 0.14, 0.08))
make_material("cintura",   (0.28, 0.16, 0.09))
make_material("legno",     (0.80, 0.60, 0.36))
make_material("pelle",     (0.94, 0.71, 0.56))
make_material("naso",      (0.93, 0.58, 0.48))
make_material("guance",    (0.96, 0.55, 0.52))
make_material("nero",      (0.04, 0.03, 0.03))
make_material("bianco",    (1.00, 1.00, 1.00))
make_material("bocca",     (0.45, 0.10, 0.08))
make_material("capelli",   (0.34, 0.19, 0.08))
make_material("cuffia",    (0.80, 0.16, 0.12))
make_material("bordo",     (0.62, 0.10, 0.08))

# --- Gambe e stivali ---
for side, s in (("Dx", 1), ("Sx", -1)):
    box("Stivale_" + side, (s * 0.15, -0.04, 0.08), (0.21, 0.34, 0.16), "stivali", bevel=0.04)
    cyl("Stivale_alto_" + side, (s * 0.15, 0.0, 0.2), 0.11, 0.12, "stivali", verts=8)
    cyl("Gamba_" + side, (s * 0.15, 0.0, 0.4), 0.095, 0.32, "pantaloni", verts=8)

# --- Corpo paffuto ---
cyl("Busto", (0, 0, 0.86), 0.36, 0.62, "tunica", verts=10, r_top=0.29)
ball("Pancia", (0, -0.1, 0.8), 0.3, "tunica", scale=(1.0, 0.75, 0.85), detail=2)
cyl("Cintura", (0, 0.0, 0.6), 0.37, 0.07, "cintura", verts=10)

# Grembiule con pettorina e macchia di sugo
box("Grembiule", (0, -0.34, 0.7), (0.32, 0.035, 0.52), "grembiule", bevel=0.012)
for side, s in (("Dx", 1), ("Sx", -1)):
    box("Grembiule_lato_" + side, (s * 0.205, -0.3, 0.7), (0.14, 0.035, 0.5), "grembiule",
        rot=(0, 0, -s * 0.55), bevel=0.01)
    stick("Laccio_" + side, (s * 0.26, -0.26, 0.93), (s * 0.34, 0.0, 0.62), 0.012, "grembiule", verts=4)
box("Pettorina", (0, -0.3, 1.0), (0.32, 0.035, 0.24), "grembiule", rot=(-0.18, 0, 0), bevel=0.01)
ball("Macchia_1", (0.11, -0.355, 0.62), 0.055, "salsa", scale=(1.0, 0.25, 0.8))
ball("Macchia_2", (0.03, -0.355, 0.56), 0.03, "salsa", scale=(1.0, 0.25, 1.0))
ball("Macchia_3", (-0.12, -0.32, 1.02), 0.025, "salsa", scale=(1.0, 0.25, 1.0))

# Cucchiaio di legno infilato nella cintura
stick("Cucchiaio_manico", (0.33, -0.12, 0.45), (0.43, -0.1, 0.98), 0.02, "legno")
ball("Cucchiaio_testa", (0.445, -0.1, 1.04), 0.06, "legno", scale=(1.0, 0.45, 1.35))

# --- Braccia in A-pose ---
for side, s in (("Dx", 1), ("Sx", -1)):
    shoulder = (s * 0.29, 0.0, 1.12)
    d = (s * 0.707, 0.0, -0.707)

    def along(t):
        return (shoulder[0] + d[0] * t, shoulder[1] + d[1] * t, shoulder[2] + d[2] * t)

    ball("Spalla_" + side, shoulder, 0.11, "camicia", detail=1)
    stick("Manica_" + side, shoulder, along(0.33), 0.095, "camicia", verts=8)
    stick("Risvolto_" + side, along(0.3), along(0.37), 0.105, "camicia", verts=8)
    stick("Avambraccio_" + side, along(0.35), along(0.58), 0.07, "pelle", verts=8)
    ball("Mano_" + side, along(0.64), 0.085, "pelle", scale=(1.0, 0.8, 1.0), detail=1)

# --- Collo e testa ---
cyl("Collo", (0, 0, 1.19), 0.1, 0.1, "pelle", verts=8)
ball("Testa", (0, 0, 1.5), 0.34, "pelle", scale=(1.0, 0.95, 0.95), detail=2)
for side, s in (("Dx", 1), ("Sx", -1)):
    ball("Orecchio_" + side, (s * 0.335, 0.0, 1.5), 0.07, "pelle", scale=(0.5, 0.8, 1.0))

# Faccia: naso a patata, occhi vispi, sopracciglia, guance rosse, sorriso
ball("Naso", (0, -0.33, 1.47), 0.085, "naso", scale=(1.0, 1.0, 1.1))
for side, s in (("Dx", 1), ("Sx", -1)):
    ball("Occhio_" + side, (s * 0.115, -0.3, 1.565), 0.042, "nero", scale=(1.0, 0.5, 1.3))
    ball("Luce_occhio_" + side, (s * 0.105, -0.322, 1.58), 0.012, "bianco")
    box("Sopracciglio_" + side, (s * 0.115, -0.305, 1.65), (0.11, 0.03, 0.03), "capelli",
        rot=(0, s * 0.18, 0), bevel=0.008)
    ball("Guancia_" + side, (s * 0.19, -0.265, 1.44), 0.05, "guance", scale=(1.0, 0.3, 0.7))
    box("Sorriso_" + side, (s * 0.045, -0.315, 1.365), (0.08, 0.02, 0.022), "bocca",
        rot=(0, -s * 0.35, 0), bevel=0.005)

# Capelli che spuntano da sotto la cuffia
for side, s in (("Dx", 1), ("Sx", -1)):
    ball("Basetta_" + side, (s * 0.3, -0.02, 1.62), 0.075, "capelli", scale=(0.55, 1.2, 1.0))
    ball("Ciocca_" + side, (s * 0.25, 0.17, 1.63), 0.08, "capelli", scale=(0.8, 0.9, 0.9))
ball("Capelli_dietro", (0, 0.24, 1.6), 0.17, "capelli", scale=(1.5, 0.6, 0.75))
ball("Ciuffo_fronte", (-0.08, -0.25, 1.71), 0.07, "capelli", scale=(1.3, 0.7, 0.6))

# Cuffia rossa con punta floscia che cade all'indietro
cyl("Cuffia_bordo", (0, 0.01, 1.69), 0.3, 0.07, "bordo", verts=12)
ball("Cuffia", (0, 0.03, 1.76), 0.3, "cuffia", scale=(1.05, 1.05, 0.62), detail=2)
cyl("Cuffia_punta", (0.05, 0.22, 1.86), 0.12, 0.28, "cuffia", rot=(-1.15, 0.25, 0), verts=8, r_top=0.035)
ball("Cuffia_pon_pon", (0.09, 0.36, 1.79), 0.05, "bordo")

finalize("Garzone", cam_distance=5.0, cam_height=1.0, look_height=0.95)
