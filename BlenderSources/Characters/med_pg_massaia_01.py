# =====================================================================
#  SAGRA - LA MASSAIA (personaggio giocabile, epoca Medioevo)
#  Stesso metodo di Oste, Garzone e Fornaio: si parte da un personaggio
#  KayKit Adventurers (qui il Mage, che ha gia' la veste lunga) e lo si
#  "veste da sagra". Scheletro Rig_Medium originale: le animazioni
#  KayKit funzionano direttamente.
#
#  Cosa fa lo script:
#   - importa Mage.glb e toglie cappello da mago, mantello e libro
#   - veste azzurra con maniche rimboccate, cintura di cuoio,
#     orlo di lino, capelli castano ramati
#   - grembiule di tela lungo, legato in vita (segue il corpo)
#   - fazzoletto giallo che copre la testa e ricade sulla nuca (segue la testa)
#   - salva med_pg_massaia_01.blend ed esporta med_pg_massaia_01.fbx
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
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "massaia_texture.png"
NOME = "med_pg_massaia_01"

SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Caselle della texture (colonna, riga) -> la texture e' una griglia 8 x 4
PELLE = (0, 0)
VESTE = (0, 1)
POLSINO = (4, 0)
LIBRO = (2, 2)
PAGINE = (0, 2)
GREMBIULE = (6, 1)
FAZZOLETTO = (4, 1)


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
    raise FileNotFoundError(f"Non trovo la texture della massaia qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via cappello da mago e mantello
for via in ("Mage_Hat", "Mage_Cape"):
    o = bpy.data.objects.get(via)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# Rinomina i pezzi: Mage_Body -> Massaia_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Mage_"):
        o.name = o.name.replace("Mage_", "Massaia_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Mage, colori da massaia
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "massaia_texture"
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
    materiale.name = "M_Massaia"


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


corpo = bpy.data.objects["Massaia_Body"]
togli_caselle(corpo, {LIBRO, PAGINE})            # via il libro dalla cintura
for lato in ("Massaia_ArmLeft", "Massaia_ArmRight"):
    braccio = bpy.data.objects[lato]
    # maniche rimboccate: dal gomito in giu' si vede la pelle
    sposta_casella(braccio, VESTE, PELLE, lambda p: abs(p.x) > 0.44)
    sposta_casella(braccio, POLSINO, PELLE)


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
#  FAZZOLETTO IN TESTA: copre la parte alta della testa e ricade dietro
#  sulla nuca. Segue il contorno dei capelli, quindi non li attraversa.
# =====================================================================
testa = bpy.data.objects["Massaia_Head"]
vt = [testa.matrix_world @ v.co for v in testa.data.vertices]
top_testa = max(v.z for v in vt)
cx = (min(v.x for v in vt) + max(v.x for v in vt)) / 2
cy = (min(v.y for v in vt) + max(v.y for v in vt)) / 2

Z_BORDO = top_testa - 0.40           # bordo davanti, sopra le sopracciglia
CALATA_DIETRO = 0.12                 # dietro il bordo scende un po'
LEMBO = 0.30                         # quanto ricade il telo sulla nuca
SPICCHI = 24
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

# anelli dal bordo fino in cima
LIVELLI = 6
anelli = []
for k in range(LIVELLI):
    t = k / (LIVELLI - 1)                      # 0 bordo, 1 vicino alla cima
    anello = []
    for ang in angoli:
        z_b = Z_BORDO - CALATA_DIETRO * dietro(ang)
        z = z_b + (top_testa - 0.03 - z_b) * t
        r = raggio_contorno(ang, z - 0.06, z + 0.06)
        r = max(r, 0.05) + MARGINE + 0.02 * (1 - t)
        anello.append(bm.verts.new((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z)))
    anelli.append(anello)
for k in range(LIVELLI - 1):
    for i in range(SPICCHI):
        j = (i + 1) % SPICCHI
        bm.faces.new((anelli[k][i], anelli[k][j], anelli[k + 1][j], anelli[k + 1][i]))
# chiusura in cima
cima = bm.verts.new((cx, cy + 0.03, top_testa + MARGINE + 0.02))
for i in range(SPICCHI):
    j = (i + 1) % SPICCHI
    bm.faces.new((anelli[-1][i], anelli[-1][j], cima))

# il telo che ricade sulla nuca (solo la meta' dietro)
dietro_idx = [i for i, a in enumerate(angoli) if math.sin(a) > 0.15]
dietro_idx.sort(key=lambda i: math.cos(angoli[i]))
righe = [[anelli[0][i] for i in dietro_idx]]
PASSI = 3
for p in range(1, PASSI + 1):
    riga = []
    for n, i in enumerate(dietro_idx):
        ang = angoli[i]
        z0 = Z_BORDO - CALATA_DIETRO * dietro(ang)
        # al centro scende di piu', ai lati meno: punta arrotondata
        lati = abs(n - (len(dietro_idx) - 1) / 2) / ((len(dietro_idx) - 1) / 2)
        z = z0 - LEMBO * (p / PASSI) * (1 - 0.6 * lati ** 2)
        r = raggio_contorno(ang, z - 0.06, z + 0.06)
        r = max(r, raggio_contorno(ang, z0 - 0.06, z0 + 0.06) * 0.85) + MARGINE + 0.02
        riga.append(bm.verts.new((cx + math.cos(ang) * r, cy + math.sin(ang) * r, z)))
    righe.append(riga)
for p in range(PASSI):
    for n in range(len(dietro_idx) - 1):
        bm.faces.new((righe[p][n], righe[p][n + 1], righe[p + 1][n + 1], righe[p + 1][n]))

bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
# spessore della stoffa (verso l'interno)
centro = Vector((cx, cy, top_testa - 0.5))
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co += (centro - v.co).normalized() * 0.022
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
fazzoletto = nuovo_oggetto("Massaia_Fazzoletto", bm)
uv_in_casella(fazzoletto.data, FAZZOLETTO, Z_BORDO - LEMBO - 0.1, top_testa + 0.05)
for p in fazzoletto.data.polygons:
    p.use_smooth = True          # stoffa morbida
lega_allo_scheletro(fazzoletto, osso_unico="head")


# =====================================================================
#  GREMBIULE legato in vita, segue il corpo
# =====================================================================
vc = [corpo.matrix_world @ v.co for v in corpo.data.vertices]


def fronte_corpo(x, z):
    """Quanto sporge in avanti (verso -Y) il corpo in quel punto."""
    vicini = [v.y for v in vc if abs(v.x - x) < 0.07 and abs(v.z - z) < 0.07]
    return min(vicini) if vicini else None


Z_ALTO, Z_BASSO = 0.80, 0.33          # dalla cintura fin quasi all'orlo della veste
righe = [Z_ALTO, 0.72, 0.64, 0.56, 0.48, 0.40, Z_BASSO]
colonne = 9
griglia = []
ultimo_y = {}
for z in righe:
    larg = 0.36 + (Z_ALTO - z) * 0.22         # piu' largo in basso
    riga = []
    for c in range(colonne):
        x = -larg + 2 * larg * c / (colonne - 1)
        yf = fronte_corpo(x, max(z, 0.40))
        if yf is None:
            yf = ultimo_y.get(c, -0.38)
        yf = min(yf, ultimo_y.get(c, yf) + 0.0)  # non rientra sotto la pancia
        ultimo_y[c] = yf
        riga.append(Vector((x, yf - 0.03, z)))
    griglia.append(riga)

bm = bmesh.new()
vv = [[bm.verts.new(p) for p in riga] for riga in griglia]
for r in range(len(vv) - 1):
    for c in range(colonne - 1):
        bm.faces.new((vv[r][c], vv[r + 1][c], vv[r + 1][c + 1], vv[r][c + 1]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
if bm.faces[0].normal.y > 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
ext = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
for v in [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]:
    v.co.y += 0.022
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
grembiule = nuovo_oggetto("Massaia_Grembiule", bm, liscio=True)
uv_in_casella(grembiule.data, GREMBIULE, Z_BASSO, Z_ALTO)
lega_allo_scheletro(grembiule, copia_da=corpo)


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

print("Massaia pronta!")
