# =====================================================================
#  SAGRA - IL CONTADINO (cliente della Sagra, epoca Medioevo)
#  Stesso metodo degli altri: si parte da un personaggio KayKit
#  Adventurers (qui il Ranger) e lo si "veste da sagra". Scheletro
#  Rig_Medium originale: le animazioni KayKit funzionano direttamente.
#
#  Cosa fa lo script:
#   - importa Ranger.glb e toglie mantello e faretra
#   - tunica verde oliva, fazzoletto terracotta al collo,
#     capelli castano scuro (niente baffi), mani abbronzate
#   - cappello di paglia a tesa larga in stile KayKit, con fascia
#     terracotta (segue la testa)
#   - mani libere
#   - salva med_cl_contadino_01.blend ed esporta med_cl_contadino_01.fbx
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
    / "Characters" / "gltf" / "Ranger.glb"))
TEXTURE = CARTELLA_SAGRA / "AssetsArtTexturesPersonaggi" / "contadino_texture.png"
NOME = "med_cl_contadino_01"

SALVA_BLEND = True       # salva il .blend in SAGRA/ArtSource
ESPORTA_FBX = True       # esporta l'FBX in SAGRA/ArtSource

# Caselle della texture (colonna, riga) -> la texture e' una griglia 8 x 4
PAGLIA = (4, 1)
FASCIA = (0, 1)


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
    raise FileNotFoundError(f"Non trovo il Ranger di KayKit qui: {KAYKIT_GLB}")
if not TEXTURE.exists():
    raise FileNotFoundError(f"Non trovo la texture del contadino qui: {TEXTURE}")

bpy.ops.import_scene.gltf(filepath=str(KAYKIT_GLB))

armatura = next(o for o in bpy.data.objects if o.type == "ARMATURE")
armatura.name = "Rig_Medium"

# Via mantello e faretra
for via in ("Ranger_Cape", "Ranger_Quiver"):
    o = bpy.data.objects.get(via)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)

# Rinomina i pezzi: Ranger_Body -> Contadino_Body, ecc.
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name.startswith("Ranger_"):
        o.name = o.name.replace("Ranger_", "Contadino_")
        o.data.name = o.name


# =====================================================================
#  TEXTURE: stessa griglia del Ranger, colori da contadino
# =====================================================================
img = bpy.data.images.load(str(TEXTURE), check_existing=True)
img.name = "contadino_texture"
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
    materiale.name = "M_Contadino"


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


corpo = bpy.data.objects["Contadino_Body"]

# via baffi e pizzetto: sono le facce "capelli" davanti, sotto gli occhi
CAPELLI = (1, 0)
_testa = bpy.data.objects["Contadino_Head"]
_vt = [_testa.matrix_world @ v.co for v in _testa.data.vertices]
_cy = (min(v.y for v in _vt) + max(v.y for v in _vt)) / 2
_mw = _testa.matrix_world
_me = _testa.data
_uv = _me.uv_layers.active.data
_bm = bmesh.new()
_bm.from_mesh(_me)
_bm.faces.ensure_lookup_table()
_via = []
for p in _me.polygons:
    c = _mw @ p.center
    if casella_faccia(_uv, p) == CAPELLI and c.z < 1.56 and c.y < _cy - 0.15 and abs(c.x) < 0.30:
        _via.append(_bm.faces[p.index])
bmesh.ops.delete(_bm, geom=_via, context="FACES")
bmesh.ops.delete(_bm, geom=[v for v in _bm.verts if not v.link_faces], context="VERTS")
_bm.to_mesh(_me)
_bm.free()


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
#  CAPPELLO DI PAGLIA a tesa larga, in stile KayKit (poche facce nette).
#  La cupola segue il contorno dei capelli, quindi non li attraversa.
# =====================================================================
testa = bpy.data.objects["Contadino_Head"]
vt = [testa.matrix_world @ v.co for v in testa.data.vertices]
top_testa = max(v.z for v in vt)
cx = (min(v.x for v in vt) + max(v.x for v in vt)) / 2
cy = (min(v.y for v in vt) + max(v.y for v in vt)) / 2

LATI = 14                     # facce attorno: poche, come KayKit
Z_BASE = top_testa - 0.30     # dove il cappello appoggia sulla testa
TESA = 0.33                   # quanto sporge la tesa
SPESSORE_TESA = 0.04
ALTEZZA_FASCIA = 0.07
MARGINE = 0.035


def raggio_contorno(angolo, z_basso, z_alto):
    """Distanza massima di testa+capelli dal centro, in una direzione."""
    migliore = 0.0
    for v in vt:
        if z_basso <= v.z <= z_alto:
            a = math.atan2(v.y - cy, v.x - cx)
            diff = abs((a - angolo + math.pi) % (2 * math.pi) - math.pi)
            if diff < math.pi / LATI * 1.8:
                migliore = max(migliore, math.hypot(v.x - cx, v.y - cy))
    return migliore


angoli = [2 * math.pi * (i + 0.5) / LATI for i in range(LATI)]
# raggio della cupola: deve contenere i capelli da Z_BASE in su
r_cupola = [max(raggio_contorno(a, Z_BASE - 0.03, top_testa), 0.1) + MARGINE for a in angoli]


def anello(raggi, z, piega=0.0):
    out = []
    for a, r in zip(angoli, raggi):
        # piega: davanti la tesa resta su (si vede la faccia), dietro e ai lati cala
        zz = z - piega * (0.35 + 0.65 * max(math.sin(a), 0.0)) - piega * 0.5 * abs(math.cos(a))
        out.append(bm.verts.new((cx + math.cos(a) * r, cy + math.sin(a) * r, zz)))
    return out


def unisci(a1, a2):
    for i in range(LATI):
        j = (i + 1) % LATI
        bm.faces.new((a1[i], a1[j], a2[j], a2[i]))


bm = bmesh.new()
# tesa: sopra e sotto, unite sul bordo esterno
# la tesa scende un po' verso il bordo (cappello di paglia medievale, non da cowboy)
# bordo della tesa leggermente ondulato, come la paglia intrecciata
r_tesa = [r + TESA + (0.018 if i % 2 else -0.018) for i, r in enumerate(r_cupola)]
fuori_sopra = anello(r_tesa, Z_BASE - 0.02, piega=0.09)
fuori_sotto = anello(r_tesa, Z_BASE - 0.02 - SPESSORE_TESA, piega=0.09)
dentro_sotto = anello([r - 0.02 for r in r_cupola], Z_BASE - SPESSORE_TESA)
base = anello(r_cupola, Z_BASE)
unisci(base, fuori_sopra)
unisci(fuori_sopra, fuori_sotto)
unisci(fuori_sotto, dentro_sotto)
# cupola tonda: fascia, poi si arrotonda verso la cima
fascia = anello([r * 0.99 for r in r_cupola], Z_BASE + ALTEZZA_FASCIA)
meta = anello([r * 0.98 for r in r_cupola], top_testa - 0.04)
spalla = anello([r * 0.80 for r in r_cupola], top_testa + 0.11)
cima = anello([r * 0.45 for r in r_cupola], top_testa + 0.18)
unisci(base, fascia)
unisci(fascia, meta)
unisci(meta, spalla)
unisci(spalla, cima)
centro_cima = bm.verts.new((cx, cy, top_testa + 0.20))   # cupola tonda
for i in range(LATI):
    j = (i + 1) % LATI
    bm.faces.new((cima[i], cima[j], centro_cima))
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

cappello = nuovo_oggetto("Contadino_Cappello", bm)
uv_in_casella(cappello.data, PAGLIA, Z_BASE - 0.15, top_testa + 0.20)
# la fascia colorata alla base della cupola
uvc = cappello.data.uv_layers.active.data
for p in cappello.data.polygons:
    c = p.center
    dist = math.hypot(c.x - cx, c.y - cy)
    if Z_BASE + 0.005 < c.z < Z_BASE + ALTEZZA_FASCIA and dist < max(r_cupola) + 0.02:
        for li in p.loop_indices:
            z = cappello.data.vertices[cappello.data.loops[li].vertex_index].co.z
            t = 0.3 if z > c.z else 0.7
            uvc[li].uv = ((FASCIA[0] + 0.5) / 8.0, 1.0 - (FASCIA[1] + t) / 4.0)
# trama della paglia: le facce della cupola si alternano chiare e scure
for p in cappello.data.polygons:
    c = p.center
    if c.z > Z_BASE + ALTEZZA_FASCIA:
        a = math.atan2(c.y - cy, c.x - cx)
        spicchio = int(((a % (2 * math.pi)) / (2 * math.pi)) * LATI)
        if spicchio % 2:
            for li in p.loop_indices:
                u, v = uvc[li].uv
                uvc[li].uv = (u, v - 0.03)
lega_allo_scheletro(cappello, osso_unico="head")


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

print("Contadino pronto!")
