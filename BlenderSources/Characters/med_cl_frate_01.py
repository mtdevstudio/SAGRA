# =====================================================================
#  SAGRA - IL FRATE GOLOSO (cliente della Sagra, epoca Medioevo)
#  Stesso metodo dei personaggi giocabili: si parte da un personaggio
#  KayKit Adventurers (qui il Rogue col cappuccio) e lo si "veste da
#  sagra". Scheletro Rig_Medium originale: le animazioni KayKit
#  funzionano direttamente.
#
#  Cosa fa lo script:
#   - importa Rogue_Hooded.glb e toglie mantello e maschera
#   - saio marrone col cappuccio, cingolo di corda bianca,
#     capelli grigi, mani paffute
#   - pancione bello tondo (e' goloso!)
#   - croce di legno al collo (segue il corpo)
#   - salva med_cl_frate_01.blend ed esporta med_cl_frate_01.fbx
#
#  Come si usa: Blender > Scripting > Open > questo file > Run Script
# =====================================================================
import math
import os
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

# =====================================================================
#  OPZIONI
# =====================================================================
CARTELLA_SAGRA = Path(os.environ.get("SAGRA_DIR", Path.home() / "Downloads" / "SAGRA"))
KAYKIT_GLB = Path(os.environ.get(
    "KAYKIT_GLB",
    Path.home() / "Downloads" / "KayKit_Adventurers_2.0_FREE" / "KayKit_Adventurers_2.0_FREE"
    / "Characters" / "gltf" / "Rogue_Hooded.glb"))
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "frate_texture.png"
NOME = "med_cl_frate_01"

PANCIONE = 1.0           # quanto e' grosso il pancione (0 = niente, 1.5 = enorme)
SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Caselle della texture (colonna, riga) -> la texture e' una griglia 8 x 4
SAIO = (0, 1)
CUOIO_SPALLE = (5, 0)
METALLO = (3, 0)
LEGNO = (3, 0)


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
    raise FileNotFoundError(f"Non trovo il Rogue_Hooded di KayKit qui: {KAYKIT_GLB}")
if not TEXTURE.exists():
    raise FileNotFoundError(f"Non trovo la texture del frate qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via mantello e maschera da ladro
for via in ("RogueHooded_Cape", "RogueHooded_Mask"):
    o = bpy.data.objects.get(via)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# Rinomina i pezzi: RogueHooded_Body -> Frate_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("RogueHooded_"):
        o.name = o.name.replace("RogueHooded_", "Frate_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Rogue, colori da frate
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "frate_texture"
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
    materiale.name = "M_Frate"


def casella_di(uv):
    """In quale casella della griglia 8x4 cade questa coordinata UV."""
    col = min(int(uv.x * 8), 7)
    riga = min(int((1.0 - uv.y) * 4), 3)
    return col, riga


def casella_faccia(uv, poly):
    media = Vector((0.0, 0.0))
    for li in poly.loop_indices:
        media += uv[li].uv
    return casella_di(media / len(poly.loop_indices))


def sposta_casella(oggetto, da, a, filtro=None):
    """Sposta le facce che usano la casella 'da' sulla casella 'a'.
    filtro(centro_faccia) -> True/False per scegliere solo alcune facce."""
    me = oggetto.data
    uv = me.uv_layers.active.data
    du = (a[0] - da[0]) / 8.0
    dv = -(a[1] - da[1]) / 4.0
    mw = oggetto.matrix_world
    for poly in me.polygons:
        if casella_faccia(uv, poly) != da:
            continue
        if filtro and not filtro(mw @ poly.center):
            continue
        for li in poly.loop_indices:
            uv[li].uv = (uv[li].uv.x + du, uv[li].uv.y + dv)


def togli_caselle(oggetto, caselle):
    """Cancella le facce che usano certe caselle (es. il libro appeso)."""
    me = oggetto.data
    uv = me.uv_layers.active.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    via = [bm.faces[p.index] for p in me.polygons if casella_faccia(uv, p) in caselle]
    bmesh.ops.delete(bm, geom=via, context="FACES")
    bm.to_mesh(me)
    bm.free()


corpo = bpy.data.objects["Frate_Body"]
for lato in ("Frate_ArmLeft", "Frate_ArmRight"):
    braccio = bpy.data.objects[lato]
    sposta_casella(braccio, CUOIO_SPALLE, SAIO)   # via gli spallacci di cuoio
    sposta_casella(braccio, METALLO, SAIO)        # via le borchie


# =====================================================================
#  PANCIONE: gonfia la pancia (busto, cintura e tutto quello che c'e' sopra)
# =====================================================================
if PANCIONE > 0:
    vc0 = [corpo.matrix_world @ v.co for v in corpo.data.vertices]
    cyc = (min(v.y for v in vc0) + max(v.y for v in vc0)) / 2
    inv = corpo.matrix_world.inverted()
    for v, p in zip(corpo.data.vertices, vc0):
        f = math.exp(-((p.z - 0.72) / 0.24) ** 2) * PANCIONE   # massimo all'altezza della pancia
        avanti = max(0.0, (cyc - p.y) / 0.35)                  # solo davanti e sui fianchi
        q = p.copy()
        q.y -= 0.24 * f * min(avanti, 1.0) ** 0.7
        q.x *= 1.0 + 0.16 * f
        v.co = inv @ q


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
            uv[li].uv = ((col + u_rel) / 8.0, 1.0 - (riga + t) / 4.0)


def nuovo_oggetto(nome, bm, liscio=False):
    me = bpy.data.meshes.new(nome)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nome, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = liscio
    me.materials.append(materiale)
    return ob


def lega_allo_scheletro(ob, osso_unico=None, copia_da=None, z_minimo=None):
    """Fa seguire all'oggetto le animazioni: tutto su un osso,
    oppure copiando i pesi dal punto piu' vicino di un altro pezzo."""
    if osso_unico:
        g = ob.vertex_groups.new(name=osso_unico)
        g.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    else:
        vc = [copia_da.matrix_world @ v.co for v in copia_da.data.vertices]
        albero = KDTree(len(vc))
        for i, v in enumerate(vc):
            albero.insert(v, i)
        albero.balance()
        gruppi = {vg.index: ob.vertex_groups.new(name=vg.name) for vg in copia_da.vertex_groups}
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co
            if z_minimo is not None:
                p.z = max(p.z, z_minimo)
            _, idx, _ = albero.find(p)
            for g in copia_da.data.vertices[idx].groups:
                gruppi[g.group].add([v.index], g.weight, "REPLACE")
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = armatura
    ob.parent = armatura
    ob.matrix_parent_inverse = armatura.matrix_world.inverted()


# =====================================================================
#  CROCE DI LEGNO appesa al collo (tau francescano), segue il busto
# =====================================================================
vc = [corpo.matrix_world @ v.co for v in corpo.data.vertices]


def fronte_corpo(x, z):
    """Quanto sporge in avanti (verso -Y) il corpo in quel punto."""
    vicini = [v.y for v in vc if abs(v.x - x) < 0.07 and abs(v.z - z) < 0.07]
    return min(vicini) if vicini else None


z_croce = 0.98
y_croce = (fronte_corpo(0.0, z_croce) or -0.4) - 0.04
bm = bmesh.new()
for sx, sy, sz, ox, oz in ((0.05, 0.03, 0.20, 0, 0), (0.18, 0.03, 0.05, 0, 0.08)):
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((ox, y_croce, z_croce + oz))
                          @ Matrix.Diagonal((sx, sy, sz, 1)))
# cordino che sale verso il collo
for lato in (-1, 1):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.012, radius2=0.012, depth=0.26,
                          matrix=Matrix.Translation((lato * 0.07, y_croce + 0.03, z_croce + 0.2))
                          @ Matrix.Rotation(lato * -0.45, 4, "Y"))
croce = nuovo_oggetto("Frate_Croce", bm)
uv_in_casella(croce.data, LEGNO, z_croce - 0.12, z_croce + 0.35)
lega_allo_scheletro(croce, copia_da=corpo)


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

print("Frate pronto!")
