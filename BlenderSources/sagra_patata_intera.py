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
def finalize(final_name, cam_distance=6.0, cam_height=1.2, look_height=0.9, origin_center=False):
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
        if origin_center:
            bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")  # origine al centro (oggetti da lanciare)
        else:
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
#  PATATA INTERA (da tagliare) - oggetto da afferrare e lanciare
#  Bitorzoluta, con gli "occhi" scuri e un piccolo germoglio.
#  Lunga ~26 cm. Origine al centro (comoda per la fisica in Unity).
#  NOTA: il primo materiale e' la buccia: e' quello che lo script
#  CookableItem colora quando la patata cuoce.
# =====================================================================
make_material("buccia",    (0.72, 0.52, 0.28))
make_material("occhi",     (0.36, 0.23, 0.11))
make_material("germoglio", (0.55, 0.75, 0.30))

BASE_Z = 0.1  # la patata poggia a terra

# Corpo: icosfera schiacciata e "ammaccata" a caso
body = ball("Patata", (0, 0, BASE_Z), 0.1, "buccia", scale=(1.3, 1.0, 0.88), detail=2)
for v in body.data.vertices:
    v.co.x *= 1 + random.uniform(-0.07, 0.07)
    v.co.y *= 1 + random.uniform(-0.07, 0.07)
    v.co.z *= 1 + random.uniform(-0.07, 0.07)

# Occhi della patata: piccoli puntini scuri sulla superficie
verts = [v.co.copy() for v in body.data.vertices if v.co.z > -0.05]
random.shuffle(verts)
for i, co in enumerate(verts[:6]):
    p = co * 0.985
    ball("Occhio_%d" % (i + 1), (p.x, p.y, p.z + BASE_Z), 0.011, "occhi", scale=(1.0, 1.0, 0.6))

# Un germoglio che spunta da un occhio
top = max(verts, key=lambda c: c.z)
cyl("Germoglio", (top.x + 0.01, top.y, top.z + BASE_Z + 0.02), 0.01, 0.04, "germoglio",
    rot=(0.4, 0.3, 0), verts=5, r_top=0.003)

finalize("Patata_Intera", cam_distance=0.9, cam_height=0.1, look_height=0.1, origin_center=True)
