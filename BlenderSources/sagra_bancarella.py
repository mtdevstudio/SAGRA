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
#  LA BANCARELLA - lo stand della Sagra
#  Struttura di legno, tendone a strisce rosse e crema con le bandierine,
#  insegna "SAGRA", cesto di patate, forma di formaggio, brocca,
#  peperoncini appesi, lanterna, botte e sacchi.
#  Larga ~3.4 m (con botte e sacchi), alta ~2.5 m, base a Z = 0, fronte verso -Y.
# =====================================================================
make_material("legno_scuro",  (0.40, 0.25, 0.13))
make_material("legno",        (0.66, 0.46, 0.26))
make_material("legno_chiaro", (0.78, 0.58, 0.35))
make_material("rosso",        (0.78, 0.12, 0.11))
make_material("crema",        (0.96, 0.90, 0.76))
make_material("insegna",      (0.93, 0.84, 0.62))
make_material("scritta",      (0.30, 0.13, 0.06))
make_material("vimini",       (0.76, 0.58, 0.30))
make_material("patata",       (0.74, 0.54, 0.29))
make_material("formaggio",    (0.96, 0.80, 0.33))
make_material("crosta",       (0.80, 0.55, 0.20))
make_material("terracotta",   (0.76, 0.38, 0.20))
make_material("peperoncino",  (0.86, 0.07, 0.04))
make_material("spago",        (0.80, 0.70, 0.50))
make_material("ferro",        (0.18, 0.18, 0.20), rough=0.5, metal=0.7)
make_material("luce",         (1.00, 0.80, 0.35), emit=5.0)
make_material("sacco",        (0.82, 0.72, 0.52))

W = 2.4          # larghezza del bancone
FRONT_H = 2.1    # altezza del tendone davanti
BACK_H = 2.45    # altezza del tendone dietro

# --- Pali ---
for side, s in (("Dx", 1), ("Sx", -1)):
    cyl("Palo_davanti_" + side, (s * 1.15, -0.45, FRONT_H / 2), 0.05, FRONT_H, "legno_scuro", verts=6)
    cyl("Palo_dietro_" + side, (s * 1.15, 0.45, BACK_H / 2), 0.05, BACK_H, "legno_scuro", verts=6)

# --- Bancone: piano, assi davanti, fianchi ---
box("Piano", (0, -0.12, 0.95), (W, 0.75, 0.08), "legno_chiaro", bevel=0.015)
for i, z in enumerate((0.2, 0.42, 0.64, 0.86)):
    box("Asse_%d" % (i + 1), (0, -0.48, z), (W - 0.1, 0.04, 0.2), "legno" if i % 2 else "legno_scuro", bevel=0.01)
for side, s in (("Dx", 1), ("Sx", -1)):
    box("Fianco_" + side, (s * 1.18, -0.12, 0.47), (0.04, 0.7, 0.86), "legno", bevel=0.01)

# --- Tendone a strisce (inclinato verso il davanti) ---
dy = 1.05
dz = BACK_H - FRONT_H
length = math.hypot(dy, dz) + 0.1
angle = math.atan2(dz, dy)
stripes = 8
sw = W / stripes
for i in range(stripes):
    x = -W / 2 + sw * (i + 0.5)
    box("Striscia_%d" % (i + 1), (x, -0.025, (FRONT_H + BACK_H) / 2 + 0.03), (sw + 0.002, length, 0.03),
        "rosso" if i % 2 == 0 else "crema", rot=(angle, 0, 0), bevel=0.0)

# Bandierine sul bordo davanti
for i in range(stripes):
    x = -W / 2 + sw * (i + 0.5)
    cyl("Bandierina_%d" % (i + 1), (x, -0.57, FRONT_H - 0.07), sw / 2, 0.17,
        "crema" if i % 2 == 0 else "rosso", rot=(math.pi, 0, 0), verts=4, r_top=0.0, scale=(1, 0.15, 1))

# --- Insegna SAGRA sopra il tendone ---
box("Insegna", (0, -0.45, 2.3), (1.2, 0.05, 0.3), "insegna", bevel=0.02)
box("Insegna_cornice", (0, -0.43, 2.3), (1.28, 0.04, 0.38), "legno_scuro", bevel=0.015)
text3d("Scritta", "SAGRA", (0, -0.48, 2.3), 0.22, 0.012, "scritta", rot=(math.pi / 2, 0, 0))

# --- Merce sul bancone ---
# Cesto di patate
cyl("Cesto", (-0.75, -0.15, 1.07), 0.22, 0.16, "vimini", verts=10, r_top=0.26, bevel=0.01)
ring("Cesto_bordo", (-0.75, -0.15, 1.15), 0.255, 0.02, "vimini", segments=10)
for i in range(8):
    a = random.uniform(0, 2 * math.pi)
    d = random.uniform(0.0, 0.16)
    ball("Patata_%d" % (i + 1), (-0.75 + d * math.cos(a), -0.15 + d * math.sin(a), random.uniform(1.15, 1.21)),
         0.07, "patata", scale=(1.25, 1.0, 0.85), rot=(0, 0, random.uniform(0, 3)))

# Forma di formaggio con lo spicchio tagliato
cyl("Forma", (0.1, -0.15, 1.06), 0.21, 0.14, "crosta", verts=12)
cyl("Forma_sopra", (0.1, -0.15, 1.132), 0.195, 0.01, "formaggio", verts=12)
cyl("Spicchio", (0.42, -0.3, 1.03), 0.12, 0.08, "formaggio", verts=3, rot=(0, 0, 0.4))

# Brocca di terracotta e tagliere
cyl("Brocca", (0.78, -0.02, 1.08), 0.09, 0.18, "terracotta", verts=8, r_top=0.12)
cyl("Brocca_collo", (0.78, -0.02, 1.21), 0.11, 0.08, "terracotta", verts=8, r_top=0.07)
ring("Brocca_ansa", (0.88, -0.02, 1.13), 0.05, 0.014, "terracotta", rot=(math.pi / 2, 0, 0), segments=8)
box("Tagliere", (0.65, -0.33, 1.0), (0.4, 0.22, 0.03), "legno", rot=(0, 0, -0.15), bevel=0.01)

# Peperoncini appesi al tendone
stick("Spago", (-0.45, -0.5, FRONT_H - 0.02), (-0.45, -0.5, 1.6), 0.006, "spago", verts=4)
for i in range(6):
    z = FRONT_H - 0.1 - i * 0.075
    s = 1 if i % 2 else -1
    cyl("Peperoncino_%d" % (i + 1), (-0.45 + s * 0.03, -0.5, z), 0.025, 0.11, "peperoncino",
        rot=(0, s * 0.5 + math.pi, 0), verts=6, r_top=0.0)

# Lanterna appesa al palo davanti a destra
cyl("Lanterna_gancio", (1.06, -0.45, 1.98), 0.008, 0.12, "ferro", verts=4)
box("Lanterna_tetto", (1.06, -0.45, 1.9), (0.15, 0.15, 0.04), "ferro", bevel=0.01)
box("Lanterna_luce", (1.06, -0.45, 1.79), (0.1, 0.1, 0.17), "luce", bevel=0.0)
for dx, dy2 in ((-0.055, -0.055), (0.055, -0.055), (-0.055, 0.055), (0.055, 0.055)):
    box("Lanterna_asta", (1.06 + dx, -0.45 + dy2, 1.79), (0.015, 0.015, 0.19), "ferro", bevel=0.0)
box("Lanterna_base", (1.06, -0.45, 1.69), (0.14, 0.14, 0.03), "ferro", bevel=0.008)

# --- A terra: botte e sacchi ---
cyl("Botte_sotto", (1.5, -0.1, 0.15), 0.2, 0.3, "legno", verts=10, r_top=0.245)
cyl("Botte_sopra", (1.5, -0.1, 0.45), 0.245, 0.3, "legno", verts=10, r_top=0.2)
for i, (z, r) in enumerate(((0.06, 0.21), (0.3, 0.25), (0.54, 0.21))):
    cyl("Botte_cerchio_%d" % (i + 1), (1.5, -0.1, z), r, 0.04, "ferro", verts=10)
cyl("Botte_coperchio", (1.5, -0.1, 0.6), 0.19, 0.01, "legno_chiaro", verts=10)

for i, (x, y, sz) in enumerate(((-1.5, 0.1, 1.0), (-1.55, -0.3, 0.85))):
    ball("Sacco_%d" % (i + 1), (x, y, 0.27 * sz), 0.25 * sz, "sacco", scale=(0.9, 0.85, 1.1), detail=2)
    cyl("Sacco_legatura_%d" % (i + 1), (x, y, 0.55 * sz), 0.06 * sz, 0.05, "spago", verts=8)
    cyl("Sacco_ciuffo_%d" % (i + 1), (x, y, 0.62 * sz), 0.03 * sz, 0.1, "sacco", verts=6, r_top=0.08 * sz)

finalize("Bancarella", cam_distance=7.5, cam_height=1.6, look_height=1.1)
