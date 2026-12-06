# =====================================================================
#  SAGRA - IL FORNAIO (personaggio giocabile, epoca Medioevo)
#  Stesso metodo di Oste e Garzone: si parte da un personaggio
#  KayKit Adventurers (qui il Barbarian, bello largo) e lo si "veste
#  da sagra". Scheletro Rig_Medium originale: le animazioni KayKit
#  funzionano direttamente.
#
#  Cosa fa lo script:
#   - importa Barbarian.glb e toglie il cappello da orso
#   - camicia di lino a maniche corte, fazzoletto rosso al collo,
#     cintura di cuoio, mani infarinate, barba castana
#   - grembiule bianco lungo con pettorina (segue il corpo)
#   - berretto bianco a sbuffo (legato all'osso della testa)
#   - salva med_pg_fornaio_01.blend ed esporta med_pg_fornaio_01.fbx
#
#  Come si usa: Blender > Scripting > Open > questo file > Run Script
# =====================================================================
import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

# =====================================================================
#  OPZIONI
# =====================================================================
CARTELLA_SAGRA = Path(os.environ.get("SAGRA_DIR", Path.home() / "Downloads" / "SAGRA"))
KAYKIT_GLB = Path(os.environ.get(
    "KAYKIT_GLB",
    Path.home() / "Downloads" / "KayKit_Adventurers_2.0_FREE" / "KayKit_Adventurers_2.0_FREE"
    / "Characters" / "gltf" / "Barbarian.glb"))
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "fornaio_texture.png"
NOME = "med_pg_fornaio_01"

SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Casella della texture (colonna, riga) -> la texture e' una griglia 8 x 4
CAMICIA = (4, 0)
FAZZOLETTO = (7, 0)
CAPPELLO = (0, 2)
PELLE = (0, 0)
FRANGE = (1, 3)


# =====================================================================
#  PREPARAZIONE
# =====================================================================
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
# svuota la scena (cosi' puoi rilanciare lo script quante volte vuoi)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for raccolta in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images):
    for d in list(raccolta):
        if d.users == 0:
            raccolta.remove(d)

if not KAYKIT_GLB.exists():
    raise FileNotFoundError(f"Non trovo il Barbarian di KayKit qui: {KAYKIT_GLB}")
if not TEXTURE.exists():
    raise FileNotFoundError(f"Non trovo la texture del fornaio qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via il cappello da orso
cappello_orso = bpy.data.objects.get("Barbarian_BearHat")
if cappello_orso:
    bpy.data.objects.remove(cappello_orso, do_unlink=True)

# Rinomina i pezzi: Barbarian_Body -> Fornaio_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Barbarian_"):
        o.name = o.name.replace("Barbarian_", "Fornaio_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Barbarian, colori da fornaio
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "fornaio_texture"
materiale = None
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    for slot in o.material_slots:
        if slot.material:
            materiale = slot.material
            for n in slot.material.node_tree.nodes:
                if n.type == "TEX_IMAGE":
                    n.image = img
if materiale:
    materiale.name = "M_Fornaio"


def casella_di(uv):
    """In quale casella della griglia 8x4 cade questa coordinata UV."""
    col = min(int(uv.x * 8), 7)
    riga = min(int((1.0 - uv.y) * 4), 3)
    return col, riga


def sposta_casella(oggetto, da, a, filtro=None):
    """Sposta le facce che usano la casella 'da' sulla casella 'a'.
    filtro(centro_faccia) -> True/False per scegliere solo alcune facce."""
    me = oggetto.data
    uv = me.uv_layers.active.data
    du = (a[0] - da[0]) / 8.0
    dv = -(a[1] - da[1]) / 4.0
    mw = oggetto.matrix_world
    for poly in me.polygons:
        media = Vector((0.0, 0.0))
        for li in poly.loop_indices:
            media += uv[li].uv
        media /= len(poly.loop_indices)
        if casella_di(media) != da:
            continue
        if filtro and not filtro(mw @ poly.center):
            continue
        for li in poly.loop_indices:
            uv[li].uv = (uv[li].uv.x + du, uv[li].uv.y + dv)


corpo = bpy.data.objects["Fornaio_Body"]
sposta_casella(corpo, PELLE, CAMICIA)          # busto: camicia invece della pelle
sposta_casella(corpo, FRANGE, FAZZOLETTO)      # i denti d'orso diventano frange rosse
sposta_casella(corpo, (2, 1), CAMICIA)         # bordi di pelliccia -> orlo della camicia
sposta_casella(corpo, (3, 0), CAMICIA)         # via la borchia di metallo
sposta_casella(corpo, (6, 0), (6, 1))          # cinturone -> semplice cintura di cuoio
for lato in ("Fornaio_ArmLeft", "Fornaio_ArmRight"):
    # maniche corte: la parte di braccio vicina alla spalla diventa camicia
    sposta_casella(bpy.data.objects[lato], PELLE, CAMICIA, lambda p: abs(p.x) < 0.30)


# =====================================================================
#  UTILITA' per i pezzi nuovi
# =====================================================================
def uv_in_casella(me, casella, altezza_min, altezza_max, u_rel=0.5):
    """UV di tutto l'oggetto dentro una casella, sfumatura dall'alto al basso."""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active.data
    col, riga = casella
    span = max(altezza_max - altezza_min, 1e-6)
    for poly in me.polygons:
        for li in poly.loop_indices:
            z = me.vertices[me.loops[li].vertex_index].co.z
            t = (altezza_max - z) / span                 # 0 in alto, 1 in basso
            t = min(max(t, 0.06), 0.94)
            u = (col + u_rel) / 8.0
            v = 1.0 - (riga + t) / 4.0
            uv[li].uv = (u, v)


def nuovo_oggetto(nome, bm):
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = False
    me.materials.append(materiale)
    return ob


# =====================================================================
#  BERRETTO A SBUFFO (fascia + stoffa morbida), legato all'osso "head"
# =====================================================================
testa = bpy.data.objects["Fornaio_Head"]
vt = [testa.matrix_world @ v.co for v in testa.data.vertices]
top_testa = max(v.z for v in vt)
base_cappello = top_testa - 0.22
sopra = [v for v in vt if v.z > base_cappello - 0.02]
cx = (min(v.x for v in sopra) + max(v.x for v in sopra)) / 2
cy = (min(v.y for v in sopra) + max(v.y for v in sopra)) / 2
raggio = max(math.hypot(v.x - cx, v.y - cy) for v in sopra) + 0.035
altezza_fascia = 0.13

bm = bmesh.new()
# fascia bassa che stringe la testa
bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=raggio, radius2=raggio * 1.05,
                      depth=altezza_fascia, matrix=Matrix.Translation((0, 0, altezza_fascia / 2)))
# sbuffo morbido, largo, che cade di lato e un po' all'indietro
sb = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=raggio * 1.32)
for i, v in enumerate(sb["verts"]):
    v.co.z = v.co.z * 0.42 + altezza_fascia + raggio * 0.18
    v.co.x += 0.07
    v.co.y += 0.05
    v.co.z -= max(v.co.x, 0.0) * 0.30          # si affloscia sul lato
    if v.co.z > altezza_fascia:                 # pieghe irregolari della stoffa
        v.co.x *= 1.0 + 0.06 * math.sin(i * 1.7)
        v.co.y *= 1.0 + 0.06 * math.cos(i * 2.3)
cappello = nuovo_oggetto("Fornaio_Cappello", bm)
uv_in_casella(cappello.data, CAPPELLO, -0.05, altezza_fascia + raggio * 0.75)
cappello.location = (cx, cy, base_cappello)

# skin sull'osso della testa: segue tutte le animazioni
bpy.context.view_layer.update()
bpy.ops.object.select_all(action="DESELECT")
cappello.select_set(True)
bpy.context.view_layer.objects.active = cappello
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
gruppo = cappello.vertex_groups.new(name="head")
gruppo.add(list(range(len(cappello.data.vertices))), 1.0, "REPLACE")
mod = cappello.modifiers.new("Armature", "ARMATURE")
mod.object = armatura
cappello.parent = armatura
cappello.matrix_parent_inverse = armatura.matrix_world.inverted()


# =====================================================================
#  GREMBIULE LUNGO con pettorina, segue il corpo
# =====================================================================
from mathutils.kdtree import KDTree

GREMBIULE = (6, 0)
vc = [corpo.matrix_world @ v.co for v in corpo.data.vertices]
albero = KDTree(len(vc))
for i, v in enumerate(vc):
    albero.insert(v, i)
albero.balance()


def fronte_corpo(x, z):
    """Quanto sporge in avanti (verso -Y) il corpo in quel punto."""
    vicini = [v.y for v in vc if abs(v.x - x) < 0.07 and abs(v.z - z) < 0.07]
    return min(vicini) if vicini else None


Z_ALTO, Z_VITA, Z_BASSO = 0.98, 0.74, 0.30     # pettorina, vita, orlo (sopra gli stivali)
righe = [Z_ALTO, 0.90, 0.82, Z_VITA, 0.64, 0.54, 0.44, 0.37, Z_BASSO]
colonne = 9
griglia = []
ultimo_y = {}
for z in righe:
    if z >= Z_VITA:
        larg = 0.20 + (0.38 - 0.20) * (Z_ALTO - z) / (Z_ALTO - Z_VITA) * 0.25
    else:
        larg = 0.40 + (Z_VITA - z) * 0.10           # si allarga un po' in basso
    riga = []
    for c in range(colonne):
        t = c / (colonne - 1)
        x = -larg + 2 * larg * t
        yf = fronte_corpo(x, max(z, 0.42))
        if yf is None:
            yf = ultimo_y.get(c, -0.36)
        ultimo_y[c] = yf
        y = yf - 0.035
        if z < 0.42:                                   # sotto la pancia scende dritto
            y = ultimo_y[c] - 0.035 - (0.42 - z) * 0.15
        riga.append(Vector((x, y, z)))
    griglia.append(riga)

bm = bmesh.new()
vv = [[bm.verts.new(p) for p in riga] for riga in griglia]
for r in range(len(vv) - 1):
    for c in range(colonne - 1):
        bm.faces.new((vv[r][c], vv[r + 1][c], vv[r + 1][c + 1], vv[r][c + 1]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# normali verso l'esterno (avanti)
if bm.faces[0].normal.y > 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
# spessore della stoffa
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
spessore = 0.025
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co.y += spessore
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
grembiule = nuovo_oggetto("Fornaio_Grembiule", bm)
for p in grembiule.data.polygons:
    p.use_smooth = True          # stoffa morbida, niente "quadretti"
uv_in_casella(grembiule.data, GREMBIULE, Z_BASSO, Z_ALTO)

# pesi copiati dal punto del corpo piu' vicino: si muove con l'animazione
gruppi = {}
for vg in corpo.vertex_groups:
    gruppi[vg.index] = grembiule.vertex_groups.new(name=vg.name)
for v in grembiule.data.vertices:
    p = v.co.copy()
    p.z = max(p.z, 0.45)
    _, idx, _ = albero.find(p)
    for g in corpo.data.vertices[idx].groups:
        gruppi[g.group].add([v.index], g.weight, "REPLACE")
mod = grembiule.modifiers.new("Armature", "ARMATURE")
mod.object = armatura
grembiule.parent = armatura
grembiule.matrix_parent_inverse = armatura.matrix_world.inverted()


# =====================================================================
#  SALVATAGGIO ED ESPORTAZIONE
# =====================================================================
cartella_out = CARTELLA_SAGRA / "ArtSource"
cartella_out.mkdir(parents=True, exist_ok=True)

if SALVA_BLEND:
    bpy.ops.wm.save_as_mainfile(filepath=str(cartella_out / f"{NOME}.blend"))

if ESPORTA_FBX:
    bpy.ops.export_scene.fbx(
        filepath=str(cartella_out / f"{NOME}.fbx"),
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Z",
        axis_up="Y",
        path_mode="AUTO",
    )

print("Fornaio pronto!")
