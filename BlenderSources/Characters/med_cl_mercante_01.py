# =====================================================================
#  SAGRA - IL MERCANTE (cliente della Sagra, epoca Medioevo)
#  Stesso metodo degli altri: si parte da un personaggio KayKit
#  Adventurers (qui il Mage) e lo si "veste da sagra". Scheletro
#  Rig_Medium originale: le animazioni KayKit funzionano direttamente.
#
#  Cosa fa lo script:
#   - importa Mage.glb e toglie il cappello da mago e il libro
#   - veste di velluto bordeaux con finiture e bottoni d'oro,
#     mantello verde scuro, capelli castano scuro
#   - berretto di velluto viola a sbuffo con fascia d'oro, un po' inclinato
#   - borsa dei soldi appesa alla cintura (segue il corpo)
#   - mani libere
#   - salva med_cl_mercante_01.blend ed esporta med_cl_mercante_01.fbx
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
    / "Characters" / "gltf" / "Mage.glb"))
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "mercante_texture.png"
NOME = "med_cl_mercante_01"

SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Caselle della texture (colonna, riga) -> la texture e' una griglia 8 x 4
PELLE = (0, 0)
VESTE = (0, 1)
POLSINO = (4, 0)
LIBRO = (2, 2)
PAGINE = (0, 2)
BERRETTO = (4, 1)
BORSA = (6, 1)
ORO = (3, 0)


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
    raise FileNotFoundError(f"Non trovo il Mage di KayKit qui: {KAYKIT_GLB}")
if not TEXTURE.exists():
    raise FileNotFoundError(f"Non trovo la texture del mercante qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via il cappello da mago (il mantello lo teniamo: e' ricco!)
for via in ("Mage_Hat",):
    o = bpy.data.objects.get(via)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# Rinomina i pezzi: Mage_Body -> Mercante_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Mage_"):
        o.name = o.name.replace("Mage_", "Mercante_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Mage, colori da mercante
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "mercante_texture"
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
    materiale.name = "M_Mercante"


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


corpo = bpy.data.objects["Mercante_Body"]
togli_caselle(corpo, {LIBRO, PAGINE})            # via il libro dalla cintura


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
#  BERRETTO DI VELLUTO A SBUFFO, un po' inclinato da un lato.
#  Segue il contorno dei capelli, quindi non li attraversa.
# =====================================================================
testa = bpy.data.objects["Mercante_Head"]
vt = [testa.matrix_world @ v.co for v in testa.data.vertices]
top_testa = max(v.z for v in vt)
cx = (min(v.x for v in vt) + max(v.x for v in vt)) / 2
cy = (min(v.y for v in vt) + max(v.y for v in vt)) / 2

Z_BORDO = top_testa - 0.36           # bordo davanti, sopra le sopracciglia
CALATA_DIETRO = 0.08                 # dietro il bordo scende un po'
SPICCHI = 14
MARGINE = 0.035


def raggio_contorno(angolo, z_basso, z_alto):
    """Distanza massima di testa+capelli dal centro, in una direzione."""
    migliore = 0.0
    for v in vt:
        if z_basso <= v.z <= z_alto:
            a = math.atan2(v.y - cy, v.x - cx)
            diff = abs((a - angolo + math.pi) % (2 * math.pi) - math.pi)
            if diff < math.pi / SPICCHI * 1.8:
                migliore = max(migliore, math.hypot(v.x - cx, v.y - cy))
    return migliore


def dietro(ang):
    """0 davanti, 1 dietro (in Blender il dietro e' +Y)."""
    return (math.sin(ang) + 1) / 2


bm = bmesh.new()
angoli = [2 * math.pi * i / SPICCHI for i in range(SPICCHI)]

# anelli dal bordo fino in cima. In stile KayKit: poche facce, forme nette,
# una fascia d'oro alla base (come la fascia del cappello del Mage)
ALTEZZA_FASCIA = 0.07
SBUFFO = 0.22                               # quanto si gonfia il velluto
# (altezza relativa 0..1, e' fascia?)
LIVELLI = [(0.0, True), (None, True), (0.40, False), (0.72, False), (1.0, False)]
anelli = []
for t, fascia in LIVELLI:
    anello = []
    for ang in angoli:
        z_b = Z_BORDO - CALATA_DIETRO * dietro(ang)
        if t is None:                       # bordo alto della fascia
            z = z_b + ALTEZZA_FASCIA
            tt = 0.0
        else:
            z = z_b + (top_testa - 0.03 - z_b) * t
            tt = t
        r = raggio_contorno(ang, z - 0.06, z + 0.06)
        r = max(r, 0.05) + MARGINE + 0.03
        if not fascia:
            # lo sbuffo: si gonfia e cade un po' sul lato destro
            gonfio = SBUFFO * math.sin(math.pi * min(tt * 1.1, 1.0)) * (1.0 + 0.3 * math.cos(ang))
            r += 0.04 + gonfio * (0.4 + 0.6 * tt)
            z += 0.10 * tt - 0.08 * tt * math.cos(ang)
        anello.append(bm.verts.new((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z)))
    anelli.append(anello)
for k in range(len(anelli) - 1):
    for i in range(SPICCHI):
        j = (i + 1) % SPICCHI
        bm.faces.new((anelli[k][i], anelli[k][j], anelli[k + 1][j], anelli[k + 1][i]))
# chiusura in cima, piatta come nei cappelli KayKit
cima = bm.verts.new((cx + 0.05, cy + 0.02, top_testa + MARGINE + 0.10))
for i in range(SPICCHI):
    j = (i + 1) % SPICCHI
    bm.faces.new((anelli[-1][i], anelli[-1][j], cima))

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# spessore della stoffa (verso l'interno)
centro = Vector((cx, cy, top_testa - 0.5))
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co += (centro - v.co).normalized() * 0.022
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
berretto = nuovo_oggetto("Mercante_Berretto", bm)
uv_in_casella(berretto.data, BERRETTO, Z_BORDO - 0.1, top_testa + 0.2)
# la fascia d'oro alla base
uvb = berretto.data.uv_layers.active.data
for p in berretto.data.polygons:
    c = p.center
    ang = math.atan2(c.y - cy, c.x - cx)
    if c.z < Z_BORDO - CALATA_DIETRO * dietro(ang) + ALTEZZA_FASCIA + 0.005:
        for li in p.loop_indices:
            z = berretto.data.vertices[berretto.data.loops[li].vertex_index].co.z
            t = 0.3 if z > c.z else 0.7
            uvb[li].uv = ((ORO[0] + 0.5) / 8.0, 1.0 - (ORO[1] + t) / 4.0)
lega_allo_scheletro(berretto, osso_unico="head")


# =====================================================================
#  BORSA DEI SOLDI appesa alla cintura, sul fianco destro (segue il corpo)
# =====================================================================
vc = [corpo.matrix_world @ v.co for v in corpo.data.vertices]


def fronte_corpo(x, z):
    """Quanto sporge in avanti (verso -Y) il corpo in quel punto."""
    vicini = [v.y for v in vc if abs(v.x - x) < 0.07 and abs(v.z - z) < 0.07]
    return min(vicini) if vicini else None


X_BORSA, Z_BORSA = -0.27, 0.55
y_borsa = (fronte_corpo(X_BORSA, Z_BORSA) or -0.33) - 0.06
bm = bmesh.new()
# il sacchetto: tondo in basso, stretto in alto
sacco = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.11)
for v in sacco["verts"]:
    x, y, z = v.co
    stringi = 1.0 - 0.45 * max(z / 0.11, 0.0)
    v.co = Vector((x * stringi + X_BORSA, y * stringi * 0.8 + y_borsa, z * 1.1 + Z_BORSA))
# il laccio arricciato in cima
bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.035, radius2=0.06, depth=0.07,
                      matrix=Matrix.Translation((X_BORSA, y_borsa, Z_BORSA + 0.14)))
# il cordino che la lega alla cintura
bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.012, radius2=0.012, depth=0.12,
                      matrix=Matrix.Translation((X_BORSA, y_borsa + 0.02, Z_BORSA + 0.22)))
n_sacco = len(sacco["verts"])
borsa = nuovo_oggetto("Mercante_Borsa", bm)
uv_in_casella(borsa.data, BORSA, Z_BORSA - 0.12, Z_BORSA + 0.28)
# il laccio d'oro
uvb = borsa.data.uv_layers.active.data
for poly in borsa.data.polygons:
    if all(i >= n_sacco for i in poly.vertices):
        for li in poly.loop_indices:
            uvb[li].uv = ((ORO[0] + 0.5) / 8.0, 1.0 - (ORO[1] + 0.4) / 4.0)
lega_allo_scheletro(borsa, copia_da=corpo, z_minimo=0.5)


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

print("Mercante pronto!")
