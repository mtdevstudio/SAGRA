# =====================================================================
#  SAGRA - IL SOVRANO (personaggio della Sagra, epoca Medioevo)
#  Stesso metodo degli altri: si parte da un personaggio KayKit
#  Adventurers (qui il Knight senza elmo) e lo si "veste da sagra".
#  Scheletro Rig_Medium originale: le animazioni KayKit funzionano
#  direttamente.
#
#  Cosa fa lo script:
#   - importa Knight.glb e toglie elmo e visiera
#   - tunica di velluto blu reale con finiture d'oro, stivali di cuoio,
#     mantello rosso porpora
#   - polsini di ermellino bianco
#   - corona d'oro a punte con gemme rosse (segue la testa)
#   - capelli e barba bianchi (la barba segue la forma della mascella)
#   - mani libere
#   - salva med_np_sovrano_01.blend ed esporta med_np_sovrano_01.fbx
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
    / "Characters" / "gltf" / "Knight.glb"))
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "sovrano_texture.png"
NOME = "med_np_sovrano_01"

SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Caselle della texture (colonna, riga) -> la texture e' una griglia 8 x 4
VELLUTO = (3, 0)
FINITURE = (7, 0)
STIVALI = (5, 0)
ORO = (3, 1)
GEMME = (6, 1)
BARBA = (1, 0)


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
    raise FileNotFoundError(f"Non trovo il Knight di KayKit qui: {KAYKIT_GLB}")
if not TEXTURE.exists():
    raise FileNotFoundError(f"Non trovo la texture del sovrano qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via elmo e visiera (il mantello lo teniamo: e' il re!)
for via in ("Knight_Helmet", "Knight_HelmetVisor"):
    o = bpy.data.objects.get(via)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# Rinomina i pezzi: Knight_Body -> Sovrano_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Knight_"):
        o.name = o.name.replace("Knight_", "Sovrano_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Knight, colori da sovrano
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "sovrano_texture"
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
    materiale.name = "M_Sovrano"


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


corpo = bpy.data.objects["Sovrano_Body"]
for lato in ("Sovrano_LegLeft", "Sovrano_LegRight"):
    gamba = bpy.data.objects[lato]
    sposta_casella(gamba, VELLUTO, STIVALI)     # gambiere di metallo -> stivali di cuoio
    sposta_casella(gamba, FINITURE, STIVALI)    # ginocchiere -> stivali
for lato in ("Sovrano_ArmLeft", "Sovrano_ArmRight"):
    # i pugni di metallo diventano mani
    sposta_casella(bpy.data.objects[lato], VELLUTO, (0, 0), lambda p: abs(p.x) > 0.79)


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


def uv_casella_tutto(me, casella, t=0.5):
    """Tutte le facce su un punto di una casella (colore pieno)."""
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    for d in me.uv_layers.active.data:
        d.uv = ((casella[0] + 0.5) / 8.0, 1.0 - (casella[1] + t) / 4.0)


testa = bpy.data.objects["Sovrano_Head"]
vt = [testa.matrix_world @ v.co for v in testa.data.vertices]
top_testa = max(v.z for v in vt)
cx = (min(v.x for v in vt) + max(v.x for v in vt)) / 2
cy = (min(v.y for v in vt) + max(v.y for v in vt)) / 2
LATI = 10


def raggio_contorno(punti, angolo, z_basso, z_alto, ccx, ccy, larg=1.8):
    """Distanza massima dei punti dal centro, in una direzione."""
    migliore = 0.0
    for v in punti:
        if z_basso <= v.z <= z_alto:
            a = math.atan2(v.y - ccy, v.x - ccx)
            diff = abs((a - angolo + math.pi) % (2 * math.pi) - math.pi)
            if diff < math.pi / LATI * larg:
                migliore = max(migliore, math.hypot(v.x - ccx, v.y - ccy))
    return migliore


# =====================================================================
#  CORONA D'ORO a punte con gemme rosse, segue la testa
# =====================================================================
Z_CORONA = top_testa - 0.12           # base della corona, sopra i capelli
ALTEZZA = 0.13
PUNTA = 0.14
angoli = [2 * math.pi * (i + 0.5) / LATI for i in range(LATI)]
r_c = [max(raggio_contorno(vt, a, Z_CORONA - 0.02, Z_CORONA + ALTEZZA, cx, cy), 0.1) + 0.03 for a in angoli]
bm = bmesh.new()
giu = [bm.verts.new((cx + math.cos(a) * r, cy + math.sin(a) * r, Z_CORONA)) for a, r in zip(angoli, r_c)]
su = [bm.verts.new((cx + math.cos(a) * r * 1.06, cy + math.sin(a) * r * 1.06, Z_CORONA + ALTEZZA))
      for a, r in zip(angoli, r_c)]
for i in range(LATI):
    j = (i + 1) % LATI
    bm.faces.new((giu[i], giu[j], su[j], su[i]))
# le punte: un triangolo ogni due lati
for i in range(0, LATI, 2):
    j = (i + 1) % LATI
    a = (angoli[i] + angoli[j]) / 2 if j else angoli[i] + math.pi / LATI
    r = (r_c[i] + r_c[j]) / 2 * 1.09
    cima = bm.verts.new((cx + math.cos(a) * r, cy + math.sin(a) * r, Z_CORONA + ALTEZZA + PUNTA))
    bm.faces.new((su[i], su[j], cima))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    d = Vector((v.co.x - cx, v.co.y - cy, 0)).normalized()
    v.co -= d * 0.03
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
n_oro = len(bm.verts)
# pallina d'oro su ogni punta e gemme rosse sulla fascia
for i in range(0, LATI, 2):
    j = (i + 1) % LATI
    a = angoli[i] + math.pi / LATI
    r = (r_c[i] + r_c[j]) / 2 * 1.09
    p = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.035)
    for v in p["verts"]:
        v.co += Vector((cx + math.cos(a) * r, cy + math.sin(a) * r, Z_CORONA + ALTEZZA + PUNTA + 0.02))
n_palline = len(bm.verts)
for i in range(0, LATI, 2):
    j = (i + 1) % LATI
    a = angoli[i] + math.pi / LATI
    r = (r_c[i] + r_c[j]) / 2 * 1.03 + 0.008
    g = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.035)
    for v in g["verts"]:
        v.co = Vector((v.co.x, v.co.y, v.co.z * 1.2))
        v.co += Vector((cx + math.cos(a) * r, cy + math.sin(a) * r, Z_CORONA + ALTEZZA * 0.5))
corona = nuovo_oggetto("Sovrano_Corona", bm)
uv_in_casella(corona.data, ORO, Z_CORONA - 0.02, Z_CORONA + ALTEZZA + PUNTA + 0.06)
uvc = corona.data.uv_layers.active.data
for poly in corona.data.polygons:
    if all(i >= n_palline for i in poly.vertices):
        for li in poly.loop_indices:
            uvc[li].uv = ((GEMME[0] + 0.5) / 8.0, 1.0 - (GEMME[1] + 0.4) / 4.0)
lega_allo_scheletro(corona, osso_unico="head")


# =====================================================================
#  BARBA BIANCA: la mandibola della testa diventa barba, cosi' segue
#  perfettamente la faccia (niente pezzi che galleggiano)
# =====================================================================
me = testa.data
uvh = me.uv_layers.active.data
mw = testa.matrix_world
PELLE_T = (0, 0)
Z_BOCCA = 1.40          # la barba parte sotto la bocca
for p in me.polygons:
    if casella_faccia(uvh, p) != PELLE_T:
        continue
    c = mw @ p.center
    davanti = c.y < cy + 0.05
    guance = abs(c.x) > 0.36 and c.y < cy + 0.12 and c.z < Z_BOCCA + 0.08   # basette
    if (davanti and c.z < Z_BOCCA) or guance:
        for li in p.loop_indices:
            u, v = uvh[li].uv
            col, riga = casella_di(uvh[li].uv)
            uvh[li].uv = (u + (BARBA[0] - col) / 8.0, v - (BARBA[1] - riga) / 4.0)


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

print("Sovrano pronto!")
