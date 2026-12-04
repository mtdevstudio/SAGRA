# =====================================================================
#  SAGRA - Livello 1: "La Sagra del Borgo" (Medioevo)
#  Costruisce la piazza della prima sagra con il Medieval Village
#  MegaKit di Quaternius (CC0) e la esporta in FBX per Unity.
#
#  USO (Blender 4.x / 5.x):
#   1. Scompatta il kit dove vuoi e metti il percorso in KIT_DIR.
#   2. Scheda Scripting -> Open -> questo file -> Run Script.
#   3. Trovi Sagra_Medievale.fbx in OUT_DIR (texture incluse).
#
#  Tutto e' modulare: case, bancarelle, tavolate e festoni sono
#  funzioni. Cambia i numeri in LAYOUT e rilancia.
# =====================================================================
import bpy, os, math, random
from math import radians
from mathutils import Vector, Matrix

HOME = os.path.expanduser("~")
KIT_DIR = os.environ.get("SAGRA_KIT") or os.path.join(HOME, "SAGRA", "Kits", "Medieval Village MegaKit[Standard]", "glTF")
OUT_DIR = os.environ.get("SAGRA_OUT") or os.path.join(HOME, "SAGRA", "BlenderSources")
PENTOLONE_FBX = os.path.join(OUT_DIR, "Pentolone_KK.fbx")   # opzionale
EXPORT_FBX = True
random.seed(7)

# ---------------------------------------------------------------------
# libreria pezzi: ogni .gltf viene importato UNA volta, poi si istanzia
# (le copie condividono la mesh: leggero in Blender e in Unity)
# ---------------------------------------------------------------------
_LIB = {}
def _lib_coll():
    c = bpy.data.collections.get("_KIT")
    if not c:
        c = bpy.data.collections.new("_KIT")
        bpy.context.scene.collection.children.link(c)
        c.hide_render = True
        c.hide_viewport = True
    return c

def piece(name):
    if name in _LIB:
        return _LIB[name]
    path = os.path.join(KIT_DIR, name + ".gltf")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    mesh_obj = [o for o in new if o.type == 'MESH'][0]
    mesh_obj.matrix_world = Matrix.Identity(4)
    lib = _lib_coll()
    for o in new:
        for c in o.users_collection:
            c.objects.unlink(o)
        if o is mesh_obj:
            lib.objects.link(o)
        else:
            bpy.data.objects.remove(o)
    mesh_obj.parent = None
    _LIB[name] = mesh_obj
    return mesh_obj

def coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in [x.name for x in (parent or bpy.context.scene.collection).children]:
        (parent or bpy.context.scene.collection).children.link(c)
    return c

def empty(name, loc=(0, 0, 0), rot_deg=0, collection=None):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    e.rotation_euler = (0, 0, radians(rot_deg))
    (collection or bpy.context.scene.collection).objects.link(e)
    return e

def put(name, loc, rot_deg=0, parent=None, scale=(1, 1, 1), collection=None):
    src = piece(name)
    o = bpy.data.objects.new(name, src.data)
    o.location = loc
    o.rotation_euler = (0, 0, radians(rot_deg))
    o.scale = scale
    (collection or bpy.context.scene.collection).objects.link(o)
    if parent:
        o.parent = parent
    return o

# materiali semplici (stoffe dei festoni, terreno, legno dei tavoli)
def flat(name, rgb, rough=0.8):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1)
    b.inputs["Roughness"].default_value = rough
    return m

def box(name, loc, size, mat, parent=None, collection=None):
    me = bpy.data.meshes.new(name)
    sx, sy, sz = [s / 2 for s in size]
    v = [(-sx,-sy,-sz),(sx,-sy,-sz),(sx,sy,-sz),(-sx,sy,-sz),(-sx,-sy,sz),(sx,-sy,sz),(sx,sy,sz),(-sx,sy,sz)]
    f = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = loc
    (collection or bpy.context.scene.collection).objects.link(o)
    if parent:
        o.parent = parent
    return o

# ---------------------------------------------------------------------
# CASA MODULARE
#  griglia del kit: moduli 2 m, piani alti 3 m.
#  sistema locale: angolo anteriore-sinistro nell'origine,
#  facciata verso -Y (la piazza), la casa cresce verso +X e +Y.
# ---------------------------------------------------------------------
WALL = {
    "pietra":  dict(base="Wall_UnevenBrick_Straight", door="Wall_UnevenBrick_Door_Round",
                    win="Wall_UnevenBrick_Window_Wide_Round", win2="Wall_UnevenBrick_Window_Thin_Round"),
    "intonaco": dict(base="Wall_Plaster_Straight", door="Wall_Plaster_Door_Round",
                    win="Wall_Plaster_Window_Wide_Round", win2="Wall_Plaster_Window_Thin_Round"),
    "graticcio": dict(base="Wall_Plaster_WoodGrid", door="Wall_Plaster_Door_Flat",
                    win="Wall_Plaster_Window_Wide_Flat", win2="Wall_Plaster_Window_Wide_Flat",
                    plain="Wall_Plaster_Straight"),
}

WINDOW_FOR = {
    "Wall_UnevenBrick_Window_Wide_Round": "Window_Wide_Round1",
    "Wall_Plaster_Window_Wide_Round": "Window_Wide_Round1",
    "Wall_UnevenBrick_Window_Thin_Round": "Window_Thin_Round1",
    "Wall_Plaster_Window_Thin_Round": "Window_Thin_Round1",
    "Wall_Plaster_Window_Wide_Flat": "Window_Wide_Flat1",
}

OCC = []   # rettangoli occupati (case, strade): servono per non piantare alberi dentro il borgo
def occupy(x0, y0, x1, y1, m=0.0):
    OCC.append((min(x0, x1) - m, min(y0, y1) - m, max(x0, x1) + m, max(y0, y1) + m))
def is_free(x, y, m=0.0):
    return not any(a - m < x < c + m and b - m < y < d + m for a, b, c, d in OCC)

HOUSES = []
def house(name, origin, rot_deg, W, D, floors, styles, collection, chimney=True, vines=True, tower=False):
    root = empty(name, origin, rot_deg, collection)
    HOUSES.append(root)
    rm = Matrix.Rotation(radians(rot_deg), 4, 'Z')
    pts = [Vector(origin) + rm @ Vector((x, y, 0)) for x in (0, 2 * W) for y in (0, 2 * D)]
    occupy(min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts))
    H = 3.0
    for f in range(floors):
        st = WALL[styles[min(f, len(styles) - 1)]]
        z = f * H
        def side(n, pos_fn, rot):
            # finestre soprattutto in facciata: retro e fianchi quasi pieni
            # (i vetri del kit sono i pezzi piu' pesanti: cosi' si dimezzano i poligoni)
            for i in range(n):
                if rot == 0:
                    if f == 0 and i == n // 2:
                        kind = st["door"]
                    elif f == 0:
                        kind = st["base"] if i % 2 else st["win2"]
                    else:
                        kind = st["win"] if i % 2 == 0 else st["base"]
                elif rot != 180 and f > 0 and i == n // 2 and random.random() < 0.5:
                    kind = st["win"]
                else:
                    kind = st.get("plain", st["base"])
                put(kind, pos_fn(i), rot, root, collection=collection)
                if kind == st["door"]:
                    x, y, zz = pos_fn(i)
                    rnd = "Round" in kind
                    put("DoorFrame_Round_WoodDark" if rnd else "DoorFrame_Flat_WoodDark", (x, y, zz), 0, root, collection=collection)
                    put("Door_1_Round" if rnd else "Door_1_Flat", (x - 0.535, y + 0.1, zz), 0, root, collection=collection)
                glass = WINDOW_FOR.get(kind)
                if glass:
                    put(glass, pos_fn(i), rot, root, collection=collection)
                    if kind.endswith("Wide_Round") and random.random() < 0.5:
                        put("WindowShutters_Wide_Round_Open", pos_fn(i), rot, root, collection=collection)
        side(W, lambda i: (2 * i + 1, 0, z), 0)            # facciata
        side(W, lambda i: (2 * i + 1, 2 * D, z), 180)      # retro
        side(D, lambda i: (0, 2 * i + 1, z), -90)          # sinistra
        side(D, lambda i: (2 * W, 2 * i + 1, z), 90)       # destra
        for cx, cy in [(0, 0), (2 * W, 0), (0, 2 * D), (2 * W, 2 * D)]:
            put("Corner_Exterior_Wood", (cx, cy, z), 0, root, collection=collection)
        if f > 0:
            for i in range(W):
                put("Wall_BottomCover", (2 * i + 1, 0, z), 0, root, collection=collection)
                put("Wall_BottomCover", (2 * i + 1, 2 * D, z), 180, root, collection=collection)
    top = floors * H
    if tower:
        put("Roof_Tower_RoundTiles", (W, D, top), 0, root, collection=collection)
        return root
    rname = f"Roof_RoundTiles_{2*W}x{2*D}"
    bb = [Vector(c) for c in piece(rname).bound_box]       # alcuni tetti non sono centrati
    cx = (min(v.x for v in bb) + max(v.x for v in bb)) / 2
    cy = (min(v.y for v in bb) + max(v.y for v in bb)) / 2
    put(rname, (W - cx, D - cy, top), 0, root, collection=collection)
    put(f"Roof_Front_Brick{2*W}", (W, 0, top), 0, root, collection=collection)
    put(f"Roof_Front_Brick{2*W}", (W, 2 * D, top), 180, root, collection=collection)
    if chimney and random.random() < 0.5:
        put("Prop_Chimney", (W + 1.3, D + 0.8, top + 0.6), 0, root, collection=collection)
    if vines:
        put(random.choice(["Prop_Vine1", "Prop_Vine2", "Prop_Vine4"]), (2 * W - 0.6, -0.12, H * floors - 0.2), 0, root, collection=collection)
    return root

# ---------------------------------------------------------------------
# BANCARELLA: 4 pali, tettoia in legno, bancone di casse
# facciata (lato clienti) verso -Y locale
# ---------------------------------------------------------------------
def stall(name, loc, rot_deg, collection, cloth=(0.75, 0.15, 0.12), goods="casse"):
    root = empty(name, loc, rot_deg, collection)
    wood = flat("Legno_Banco", (0.42, 0.27, 0.16))
    tela = flat(f"Tela_{name}", cloth, 0.9)
    for x in (-2.15, 2.15):
        for y in (-0.15, 1.75):
            put("Corner_Exterior_Wood", (x, y, 0), 0, root, scale=(1, 1, 0.8 if y < 0 else 0.93), collection=collection)
    # tettoia: due falde del kit + telo colorato sopra (leggibile da lontano)
    for x in (-1.12, 1.12):
        put("Roof_Wooden_2x1", (x, 1.55, 2.62), 0, root, collection=collection)
    t = box("Telo", (0, 0.8, 2.84), (4.6, 1.9, 0.04), tela, root, collection)
    t.rotation_euler = (radians(-17), 0, 0)
    # frangia a strisce sul davanti
    for k in range(8):
        c = tela if k % 2 == 0 else flat("Tela_Bianca", (0.93, 0.9, 0.82), 0.9)
        box("Frangia", (-2.0 + k * 0.57, -0.12, 2.44), (0.55, 0.03, 0.3), c, root, collection)
    # bancone: casse + piano in legno
    for x in (-1.6, -0.55, 0.55, 1.6):
        put("Prop_Crate", (x, 0.3, 0), 0, root, scale=(0.98, 0.9, 0.85), collection=collection)
    box("Piano", (0, 0.3, 0.93), (4.4, 1.05, 0.08), wood, root, collection)
    # merce
    if goods == "casse":
        put("Prop_Crate", (1.6, 1.4, 0), 12, root, scale=(0.7, 0.7, 0.7), collection=collection)
        put("Prop_Crate", (1.5, 1.4, 0.74), -8, root, scale=(0.55, 0.55, 0.55), collection=collection)
    return root

# ---------------------------------------------------------------------
# TAVOLATA: tavolo lungo + 2 panche
# ---------------------------------------------------------------------
def tavolata(name, loc, rot_deg, collection, length=4.0):
    root = empty(name, loc, rot_deg, collection)
    wood = flat("Legno_Tavolo", (0.48, 0.31, 0.18))
    dark = flat("Legno_Scuro", (0.3, 0.19, 0.11))
    box("Piano", (0, 0, 0.78), (length, 0.95, 0.08), wood, root, collection)
    for x in (-length / 2 + 0.25, length / 2 - 0.25):
        box("Gamba", (x, 0, 0.38), (0.12, 0.8, 0.74), dark, root, collection)
        for y in (-0.85, 0.85):
            box("GambaPanca", (x, y, 0.22), (0.1, 0.3, 0.42), dark, root, collection)
    box("Traverso", (0, 0, 0.25), (length - 0.5, 0.1, 0.1), dark, root, collection)
    for y in (-0.85, 0.85):
        box("Panca", (0, y, 0.46), (length, 0.34, 0.06), wood, root, collection)
    return root

# ---------------------------------------------------------------------
# FESTONI: bandierine triangolari appese tra due punti (catenaria)
# ---------------------------------------------------------------------
FLAG_COLORS = [(0.80, 0.16, 0.12), (0.95, 0.75, 0.15), (0.20, 0.45, 0.75), (0.25, 0.60, 0.25), (0.95, 0.92, 0.85)]
def festone(name, a, b, collection, sag=1.2, spacing=0.55):
    a, b = Vector(a), Vector(b)
    L = (b - a).length
    n = max(2, int(L / spacing))
    mats = [flat(f"Bandierina_{i}", c, 0.9) for i, c in enumerate(FLAG_COLORS)]
    corda = flat("Corda", (0.55, 0.45, 0.3))
    me = bpy.data.meshes.new(name)
    verts, faces, mat_idx = [], [], []
    d = (b - a).normalized()
    side = Vector((-d.y, d.x, 0)).normalized() * 0.006
    def p(t):
        q = a.lerp(b, t)
        q.z -= sag * 4 * t * (1 - t)
        return q
    for i in range(n):
        t0, t1 = i / n, (i + 0.8) / n
        p0, p1 = p(t0), p(t1)
        tip = (p0 + p1) / 2 + Vector((0, 0, -0.38))
        base = len(verts)
        verts += [p0, p1, tip]
        faces.append((base, base + 1, base + 2))
        mat_idx.append(i % len(mats))
    # corda (striscia sottile)
    segs = 24
    cbase = len(verts)
    for i in range(segs + 1):
        q = p(i / segs)
        verts += [q + Vector((0, 0, 0.012)), q - Vector((0, 0, 0.012))]
    for i in range(segs):
        k = cbase + i * 2
        faces.append((k, k + 2, k + 3, k + 1))
        mat_idx.append(len(mats))
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for m in mats:
        me.materials.append(m)
    me.materials.append(corda)
    for poly, mi in zip(me.polygons, mat_idx):
        poly.material_index = mi
    o = bpy.data.objects.new(name, me)
    collection.objects.link(o)
    # bandierine visibili da entrambi i lati
    mod = o.modifiers.new("spessore", "SOLIDIFY")
    mod.thickness = 0.01
    return o

# ---------------------------------------------------------------------
# FUOCO + PENTOLONE (riusa il Pentolone_KK.fbx se esiste)
# ---------------------------------------------------------------------
def focolare(name, loc, collection):
    root = empty(name, loc, 0, collection)
    if os.path.exists(PENTOLONE_FBX):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=PENTOLONE_FBX)
        for o in set(bpy.data.objects) - before:
            for c in o.users_collection:
                c.objects.unlink(o)
            collection.objects.link(o)
            if o.parent is None:
                o.parent = root
                o.location = (0, 0, 0)
    else:
        for i in range(8):
            a = i / 8 * math.tau
            put("Prop_Brick1", (math.cos(a) * 0.6, math.sin(a) * 0.6, 0.1), math.degrees(a), root, collection=collection)
    return root

# ---------------------------------------------------------------------
# ALBERI semplici (il kit free non ne ha): solo per chiudere lo sfondo,
# da sostituire con alberi veri (es. Quaternius Stylized Nature, CC0)
# ---------------------------------------------------------------------
import bmesh as _bm
_PRIM = {}
def prim_mesh(kind, mat):
    """mesh base creata una sola volta (bpy.ops e' lentissimo con migliaia di oggetti in scena)"""
    key = (kind, mat.name)
    if key in _PRIM:
        return _PRIM[key]
    bm = _bm.new()
    if kind == "ico":
        _bm.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    else:  # cilindro esagonale alto 1, base a z=0
        _bm.ops.create_cone(bm, cap_ends=True, segments=6, radius1=1.0, radius2=1.0, depth=1.0)
        _bm.ops.translate(bm, vec=(0, 0, 0.5), verts=bm.verts)
    me = bpy.data.meshes.new(f"{kind}_{mat.name}")
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    _PRIM[key] = me
    return me

def prim(name, kind, mat, loc, scale, collection, parent=None, unique=False):
    me = prim_mesh(kind, mat)
    if unique:
        me = me.copy()
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.scale = scale
    collection.objects.link(o)
    if parent:
        o.parent = parent
    return o

def albero(name, loc, collection, s=1.0):
    tronco = flat("Tronco", (0.36, 0.24, 0.15))
    chioma = [flat("Chioma_A", (0.24, 0.48, 0.18), 1.0), flat("Chioma_B", (0.32, 0.56, 0.2), 1.0)]
    root = empty(name, loc, random.uniform(0, 360), collection)
    prim("Tronco", "cyl", tronco, (0, 0, 0), (0.22 * s, 0.22 * s, 2.4 * s), collection, root)
    for k, (x, y, z, r) in enumerate([(0, 0, 3.0, 1.5), (0.6, 0.3, 3.9, 1.1), (-0.5, -0.4, 3.7, 1.0)]):
        prim("Chioma", "ico", chioma[k % 2], (x * s, y * s, z * s), (r * s,) * 3, collection, root)
    return root


# ---------------------------------------------------------------------
# AMBIENTE: terreno con colline, montagne innevate, lago, rocce, cespugli
# il borgo resta piatto (r < 36 m); le montagne chiudono l'orizzonte
# ---------------------------------------------------------------------
from mathutils import noise as _noise
LAGO = Vector((-88, 82, 0))
def _smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)

def terrain_h(x, y):
    r = math.hypot(x, y * 1.1)
    p = Vector((x * 0.025, y * 0.025, 0.3))
    colline = _smooth(78, 118, r) * (3.0 + 5.0 * _noise.noise(p))
    m = Vector((x * 0.009, y * 0.009, 1.7))
    picchi = max(0.0, _noise.fractal(m, 0.8, 2.0, 4) + 0.55)          # 0..~1.5, con valichi bassi
    montagne = _smooth(150, 260, r) * (14 + 52 * picchi)
    d = (Vector((x, y, 0)) - LAGO).length
    lago = -4.0 * (1 - _smooth(10, 24, d))
    return max(-3.5, colline + montagne + lago) if r > 72 else 0.0

def terreno(collection, size=640, n=150):
    me = bpy.data.meshes.new("Terreno")
    verts, faces = [], []
    step = size / n
    for j in range(n + 1):
        for i in range(n + 1):
            x = -size / 2 + i * step + (0 if j % 2 == 0 else step / 2) * 0
            y = -size / 2 + j * step
            # piccolo jitter per l'effetto low-poly (non nel borgo)
            if 80 < math.hypot(x, y) < 140:
                x += _noise.noise(Vector((x, y, 5))) * step * 0.35
                y += _noise.noise(Vector((y, x, 9))) * step * 0.35
            verts.append((x, y, terrain_h(x, y) - 0.03))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2))
            faces.append((a, a + n + 2, a + n + 1))
    me.from_pydata(verts, [], faces)
    mats = [flat("Prato", (0.36, 0.55, 0.22), 1.0), flat("Prato_Scuro", (0.29, 0.47, 0.19), 1.0),
            flat("Roccia", (0.47, 0.45, 0.43), 1.0), flat("Neve", (0.93, 0.95, 0.98), 0.7),
            flat("Terra_Lago", (0.45, 0.38, 0.27), 1.0)]
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        c = p.center
        slope = 1 - abs(p.normal.z)
        if c.z > 50 + _noise.noise(Vector((c.x * .05, c.y * .05, 2))) * 6:
            p.material_index = 3
        elif c.z > 24 + _noise.noise(Vector((c.x * .06, c.y * .06, 4))) * 6 or slope > 0.62:
            p.material_index = 2
        elif c.z < -0.8:
            p.material_index = 4
        else:
            p.material_index = 1 if _noise.noise(Vector((c.x * .04, c.y * .04, 7))) > 0.15 else 0
    o = bpy.data.objects.new("Terreno", me)
    collection.objects.link(o)
    # acqua del lago
    acqua = flat("Acqua", (0.25, 0.5, 0.65), 0.08)
    w = box("Lago_Acqua", (LAGO.x, LAGO.y, -1.2), (52, 52, 0.05), acqua, collection=collection)
    return o

def roccia(name, loc, collection, s=1.0):
    o = prim(name, "ico", flat("Roccia", (0.47, 0.45, 0.43), 1.0), loc,
             (s * random.uniform(0.8, 1.4), s * random.uniform(0.7, 1.2), s * random.uniform(0.45, 0.8)),
             collection, unique=True)
    o.rotation_euler = (0, 0, random.uniform(0, 6.3))
    for v in o.data.vertices:
        v.co += Vector([random.uniform(-0.15, 0.15) for _ in range(3)])
    return o

def cespuglio(name, loc, collection, s=1.0):
    o = prim(name, "ico", flat("Chioma_B", (0.32, 0.56, 0.2), 1.0), (loc[0], loc[1], loc[2] + 0.35 * s),
             (0.84 * s, 0.7 * s, 0.52 * s), collection)
    return o

# confini invisibili: i COL_ in Unity diventano solo collider (vedi SagraColliders.cs)
def confini(collection, r=80, h=8, n=40):
    m = flat("COL_Invisibile", (1, 0, 1))
    for k in range(n):
        a = k / n * math.tau
        L = 2 * r * math.tan(math.pi / n) + 0.5
        b = box(f"COL_Confine_{k+1}", (math.cos(a) * r, math.sin(a) * r, h / 2), (0.5, L, h), m, collection=collection)
        b.rotation_euler = (0, 0, a)
        b.hide_render = True


# ---------------------------------------------------------------------
# VIE DEL BORGO: lastricato + file di case generate lungo i lati
# ---------------------------------------------------------------------
ROOFS = {2: [2, 3, 4], 3: [2, 3, 4, 5], 4: [4, 5]}          # larghezza -> profondita' con tetto nel kit
STYLE_SETS = [["pietra", "intonaco"], ["pietra", "graticcio"], ["intonaco"], ["graticcio"],
              ["pietra", "intonaco", "graticcio"], ["pietra"]]
_house_n = [0]

_TILES = set()
def street_tiles(x0, x1, y0, y1, collection, piece_name="Floor_Brick"):
    """lastrica il rettangolo (coordinate PARI, moduli da 2 m)"""
    for i in range(int(x0 // 2), int(x1 // 2)):
        for j in range(int(y0 // 2), int(y1 // 2)):
            if (i, j) in _TILES:
                continue
            _TILES.add((i, j))
            put(piece_name, (2 * i + 1, 2 * j + 1, 0), 0, collection=collection)
    occupy(x0, y0, x1, y1)

def rect_free(origin, rot_deg, W, D, shrink=0.05):
    rm = Matrix.Rotation(radians(rot_deg), 4, 'Z')
    pts = [Vector(origin) + rm @ Vector((x, y, 0)) for x in (0, 2 * W) for y in (0, 2 * D)]
    x0, x1 = min(p.x for p in pts) + shrink, max(p.x for p in pts) - shrink
    y0, y1 = min(p.y for p in pts) + shrink, max(p.y for p in pts) - shrink
    return not any(x0 < c and a < x1 and y0 < d and b < y1 for a, b, c, d in OCC)

def house_row(axis, c, half, a0, a1, side, collection, setback=0.0):
    """case lungo una via.
    axis='y': via verticale con asse x=c ; axis='x': via orizzontale con asse y=c
    side=+1/-1: lato della via. a0..a1: tratto (in metri) da riempire."""
    s = a0 + random.uniform(0, 1.5)
    edge = half + setback
    while True:
        W = random.choice([2, 2, 3, 3, 3, 4])
        D = random.choice(ROOFS[W])
        w = 2 * W
        if s + w > a1:
            break
        floors = random.choice([1, 2, 2, 2, 3]) if W < 4 else 2
        styles = random.choice(STYLE_SETS)
        if axis == 'y':
            o, r = ((c + edge, s + w, 0), -90) if side > 0 else ((c - edge, s, 0), 90)
        else:
            o, r = ((s, c + edge, 0), 0) if side > 0 else ((s + w, c - edge, 0), 180)
        if not rect_free(o, r, W, D):      # c'e' gia' una via o una casa: salta avanti
            s += 2
            continue
        _house_n[0] += 1
        house(f"Casa_{_house_n[0]:02d}", o, r, W, D, floors, styles, collection)
        s += w + random.choice([0, 0, 0.5, 1.5, 3.0])

# =====================================================================
#  LAYOUT DELLA PIAZZA
#  piazza 28 x 24 m centrata nell'origine, ingresso da sud (-Y)
# =====================================================================
def build():
    # pulizia scena (solo se lanciato in un file vuoto)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)

    C_GROUND = coll("Terreno")
    C_HOUSES = coll("Case")
    C_STALLS = coll("Bancarelle")
    C_PROPS = coll("Arredo")
    C_FEST = coll("Festoni")

    # --- terreno
    C_ENV = coll("Ambiente")
    terreno(C_ENV)
    confini(C_ENV)

    # --- piazza grande (la sagra) 32 x 26 m
    street_tiles(-16, 16, -12, 14, C_GROUND, "Floor_UnevenBrick")
    for i in list(range(-7, -1)) + list(range(1, 7)):
        put("Prop_ExteriorBorder_Straight1", (2 * i + 1, -12, 0), 180, collection=C_GROUND)

    # --- le quattro vie principali
    street_tiles(-4, 4, 14, 62, C_GROUND)       # via nord  -> piazzetta della torre
    street_tiles(16, 70, -2, 6, C_GROUND)       # via est
    street_tiles(-70, -16, -2, 2, C_GROUND)     # via ovest
    street_tiles(-2, 2, -66, -12, C_GROUND)     # via sud   -> ingresso del borgo
    street_tiles(-12, 12, 62, 78, C_GROUND, "Floor_UnevenBrick")   # piazzetta nord
    # vicoli trasversali che riempiono i quattro quartieri
    street_tiles(4, 58, 32, 36, C_GROUND)       # vicolo nord-est
    street_tiles(-58, -4, 32, 36, C_GROUND)     # vicolo nord-ovest
    street_tiles(2, 58, -32, -28, C_GROUND)     # vicolo sud-est
    street_tiles(-58, -2, -32, -28, C_GROUND)   # vicolo sud-ovest

    # --- case attorno alla piazza (facciata verso il centro)
    house("Casa_Locanda", (-11, 14, 0), 0, 4, 4, 2, ["pietra", "graticcio"], C_HOUSES)
    house("Casa_Torre", (3, 14, 0), 0, 2, 2, 3, ["pietra", "intonaco", "graticcio"], C_HOUSES)
    house("Casa_Fornaio", (8.5, 14, 0), 0, 3, 3, 2, ["pietra", "intonaco"], C_HOUSES)
    house("Casa_Fabbro", (-16, -8, 0), 90, 3, 3, 2, ["pietra", "graticcio"], C_HOUSES)
    house("Casa_Ovest", (-16, 2, 0), 90, 3, 2, 2, ["intonaco"], C_HOUSES)
    house("Casa_Mercante", (16, 12, 0), -90, 3, 3, 2, ["pietra", "intonaco"], C_HOUSES)
    house("Casa_Est", (16, -3, 0), -90, 2, 3, 2, ["graticcio"], C_HOUSES)

    # --- file di case lungo le vie
    house_row('y', 0, 4, 24, 60, -1, C_HOUSES)      # via nord, lato ovest
    house_row('y', 0, 4, 22, 60, +1, C_HOUSES)      # via nord, lato est
    house_row('x', 2, 4, 24, 68, +1, C_HOUSES)      # via est, lato nord
    house_row('x', 2, 4, 24, 68, -1, C_HOUSES)      # via est, lato sud
    house_row('x', 0, 2, -68, -24, +1, C_HOUSES)    # via ovest, lato nord
    house_row('x', 0, 2, -68, -24, -1, C_HOUSES)    # via ovest, lato sud
    house_row('y', 0, 2, -64, -16, -1, C_HOUSES)    # via sud, lato ovest
    house_row('y', 0, 2, -64, -16, +1, C_HOUSES)    # via sud, lato est

    for cy, a0, a1 in [(34, 6, 58), (34, -58, -6), (-30, 4, 58), (-30, -58, -4)]:
        house_row('x', cy, 2, a0, a1, +1, C_HOUSES)  # vicoli, lato nord
        house_row('x', cy, 2, a0, a1, -1, C_HOUSES)  # vicoli, lato sud

    # --- piazzetta nord con la torre campanaria
    house("Torre_Campanaria", (-2, 72, 0), 0, 2, 2, 5, ["pietra", "pietra", "intonaco", "intonaco", "graticcio"],
          C_HOUSES, chimney=False, tower=True)
    house("Casa_Piazzetta_O", (-12.6, 64, 0), 90, 3, 3, 2, ["pietra", "graticcio"], C_HOUSES)
    house("Casa_Piazzetta_E", (12.6, 70, 0), -90, 3, 3, 2, ["pietra", "intonaco"], C_HOUSES)

    # --- dettagli lungo le vie: casse, carri, staccionate negli orti
    for k in range(18):
        ax = random.choice(["n", "e", "o", "s"])
        t = random.uniform(24, 58)
        if ax == "n":   p = (random.choice([-2.6, 2.6]), t, 0)
        elif ax == "e": p = (t, random.choice([-1.6, 5.6]), 0)
        elif ax == "o": p = (-t, random.choice([-1.6, 1.6]), 0)
        else:           p = (random.choice([-1.6, 1.6]), -t, 0)
        put("Prop_Crate", p, random.uniform(0, 90), scale=(0.8, 0.8, 0.8), collection=C_PROPS)
    put("Prop_Wagon", (6, 66, 0), -60, collection=C_PROPS)
    put("Prop_Wagon", (40, 5, 0), 95, collection=C_PROPS)

    # --- bancarelle (le stazioni di gioco)
    stall("Banco_Zuppa",   (-6, 6, 0), 0, C_STALLS, cloth=(0.78, 0.16, 0.12))
    stall("Banco_Arrosto", (6, 6, 0), 0, C_STALLS, cloth=(0.20, 0.42, 0.72))
    stall("Banco_Pane",    (-9, -3, 0), 90, C_STALLS, cloth=(0.92, 0.72, 0.15))
    stall("Banco_Vino",    (9, -3, 0), -90, C_STALLS, cloth=(0.30, 0.58, 0.26))

    # --- focolare con il pentolone vicino al banco zuppa
    focolare("Focolare", (-6, 9.3, 0), C_PROPS)   # dietro il banco: il cuoco lavora tra fuoco e bancone

    # --- tavolate al centro
    for k, (x, y) in enumerate([(-2.6, -1.5), (2.6, -1.5), (-2.6, -5.5), (2.6, -5.5)]):
        tavolata(f"Tavolata_{k+1}", (x, y, 0), 0, C_PROPS)

    # --- arredo
    put("Prop_Wagon", (-4.5, -10, 0), 20, collection=C_PROPS)
    for p, r in [((10.8, -9.5, 0), 0), ((11.5, -8.2, 0), 25), ((11.0, -8.8, 1.06), 10),
                 ((-12.5, 9.5, 0), 0), ((-11.4, 9.7, 0), 15)]:
        put("Prop_Crate", p, r, collection=C_PROPS)
    for i in range(4):
        put("Prop_WoodenFence_Single", (-3 - i * 2.05, -13.2, 0), 0, collection=C_PROPS)
        put("Prop_WoodenFence_Single", (3 + i * 2.05, -13.2, 0), 0, collection=C_PROPS)

    # --- alberi attorno al borgo
    C_TREES = coll("Alberi")
    k = 0
    for x in range(-150, 152, 6):
        for y in range(-150, 152, 6):
            x2, y2 = x + random.uniform(-2.5, 2.5), y + random.uniform(-2.5, 2.5)
            inside = not is_free(x2, y2, 3.5)
            r = math.hypot(x2, y2)
            z = terrain_h(x2, y2)
            near_lake = (Vector((x2, y2, 0)) - LAGO).length < 27
            dens = 0.2 if r < 60 else (0.5 if r < 120 else 0.15)
            if inside or near_lake or z > 14 or random.random() > dens:
                continue
            k += 1
            albero(f"Albero_{k}", (x2, y2, z - 0.1), C_TREES, random.uniform(0.8, 1.4))
    C_ROCKS = coll("Rocce")
    for k in range(110):
        a, r = random.uniform(0, 6.3), random.uniform(75, 170)
        x, y = math.cos(a) * r, math.sin(a) * r
        roccia(f"Roccia_{k+1}", (x, y, terrain_h(x, y)), C_ROCKS, random.uniform(0.6, 2.8))
    for k, (x, y) in enumerate([(-17, 10), (-18.5, -10), (17.5, -3), (18, 14), (-14, 23), (11, 21),
                                (-3, -14.5), (4, -15), (-19, 4), (19.5, 8)]):
        cespuglio(f"Cespuglio_{k+1}", (x, y, 0), C_ROCKS, random.uniform(0.8, 1.3))

    # --- festoni tra le case, sopra la piazza
    fest = [((-10, 13.6, 5.8), (-15.6, -6, 5.6)), ((-4, 13.6, 5.8), (-15.6, 0, 5.6)),
            ((5, 13.6, 7.5), (15.6, 8, 5.6)), ((11, 13.6, 5.8), (15.6, 10, 5.6)),
            ((-15.6, -2, 5.6), (15.6, -4, 5.6)), ((-3.4, 13.6, 5.8), (3.4, 13.6, 5.8))]
    for y in (28, 40, 52):
        fest.append(((-3.4, y, 5.4), (3.4, y, 5.4)))
    for x in (30, 44, 58):
        fest.append(((x, -2.4, 5.4), (x, 6.4, 5.4)))
        fest.append(((-x, -2.4, 5.4), (-x, 2.4, 5.4)))
    for y in (-28, -42):
        fest.append(((-2.4, y, 5.4), (2.4, y, 5.4)))
    fest.append(((-11, 64, 5.6), (-2, 72, 9.0)))
    fest.append(((11, 64, 5.6), (2, 72, 9.0)))
    for k, (a, b) in enumerate(fest):
        festone(f"Festone_{k+1}", a, b, C_FEST, sag=(1.4 if k < 5 else 0.5) if (b[0]-a[0])**2+(b[1]-a[1])**2 > 60 else 0.4)

build()

# ---------------------------------------------------------------------
# OTTIMIZZAZIONE: unisce i pezzi ripetuti in poche mesh
# (centinaia di alberi = 2 oggetti invece di 1.400 -> Unity ringrazia)
# ---------------------------------------------------------------------
import bmesh
def merge_objs(objs, new_name, collection):
    """unisce gli oggetti in UNA mesh (veloce, con bmesh) e cancella gli originali"""
    objs = [o for o in objs if o.type == 'MESH']
    if not objs:
        return None
    bm = bmesh.new()
    mats = []
    tmp = bpy.data.meshes.new("_tmp")
    for o in objs:
        b2 = bmesh.new()
        b2.from_mesh(o.data)
        bmesh.ops.transform(b2, matrix=o.matrix_world, verts=b2.verts)
        remap = []
        for m in o.data.materials:
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        for f in b2.faces:
            if remap:
                f.material_index = remap[min(f.material_index, len(remap) - 1)]
        b2.to_mesh(tmp)
        b2.free()
        bm.from_mesh(tmp)
    me = bpy.data.meshes.new(new_name)
    bm.to_mesh(me)
    bm.free()
    bpy.data.meshes.remove(tmp)
    for m in mats:
        me.materials.append(m)
    for o in objs:
        bpy.data.objects.remove(o)
    ob = bpy.data.objects.new(new_name, me)
    collection.objects.link(ob)
    return ob

def merge(prefixes, new_name, collection):
    objs = [o for o in bpy.context.scene.objects if o.type == 'MESH'
            and any(o.name.split(".")[0] == p for p in prefixes)]
    return merge_objs(objs, new_name, collection)

bpy.context.view_layer.update()
DECOR = ("Window_", "WindowShutters", "Prop_Vine")
C_CASE = coll("Case")
for root in HOUSES:
    name = root.name
    root.name = name + "_tmp"
    kids = list(root.children)
    deco = [o for o in kids if o.name.startswith(DECOR)]
    solid = [o for o in kids if o not in deco]
    merge_objs(solid, name, C_CASE)
    merge_objs(deco, name + "_Decor", C_CASE)
    bpy.data.objects.remove(root)

C_OPT = coll("Ambiente")
merge(["Tronco"], "Alberi_Tronchi", C_OPT)
merge(["Chioma"], "Alberi_Chiome", C_OPT)
merge(["Roccia_" + str(i) for i in range(1, 200)], "Rocce", C_OPT)
merge(["Floor_UnevenBrick", "Floor_Brick"], "Piazza_Lastricato", C_OPT)
for e in [o for o in bpy.data.objects if o.type == 'EMPTY' and (o.name.startswith("Albero_"))]:
    bpy.data.objects.remove(e)

# =====================================================================
#  EXPORT FBX PER UNITY
#  In Unity: seleziona l'FBX -> Model: "Generate Colliders" ON
#            Materials: "Extract Textures" e "Extract Materials"
# =====================================================================
if EXPORT_FBX:
    os.makedirs(OUT_DIR, exist_ok=True)
    for o in bpy.context.scene.objects:
        o.select_set(o.visible_get())
    bpy.ops.export_scene.fbx(
        filepath=os.path.join(OUT_DIR, "Sagra_Medievale.fbx"),
        use_selection=True, apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=True, object_types={'EMPTY', 'MESH'},
        use_mesh_modifiers=True, path_mode='COPY', embed_textures=True,
        mesh_smooth_type='FACE')
    print("SAGRA: esportato", os.path.join(OUT_DIR, "Sagra_Medievale.fbx"))
