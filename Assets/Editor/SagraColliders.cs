// Assets/Editor/SagraColliders.cs
// Ogni volta che Unity importa (o reimporta) Sagra_Medievale.fbx:
//  1. usa indici a 32 bit (terreno e alberi hanno piu' di 65.535 vertici:
//     a 16 bit si rompono e compaiono strisce/triangoli giganti nel cielo)
//  2. mette le collisioni:
//     - COL_*  -> solo collider invisibile (confini della mappa)
//     - festoni, decorazioni delle case (_Decor: vetri, scuri, rampicanti),
//       chiome, acqua, teli -> nessun collider (i cespugli invece sono solidi)
//     - tutto il resto -> MeshCollider statico
// In piu' c'e' il menu  SAGRA > Sistema vetri e rampicanti
// (da usare DOPO "Extract Materials").
// Nell'Inspector dell'FBX lascia "Generate Colliders" SPENTO.
using UnityEditor;
using UnityEngine;

public class SagraColliders : AssetPostprocessor
{
    static readonly string[] NoCollider = {
        "Festone", "Frangia", "Prop_Vine", "Window_", "WindowShutters",
        "Chioma", "Lago_Acqua", "Telo", "_Decor"
    };

    void OnPreprocessModel()
    {
        if (!assetPath.Contains("Sagra_Medievale")) return;
        var mi = (ModelImporter)assetImporter;
        mi.indexFormat = ModelImporterIndexFormat.UInt32;
        mi.addCollider = false;
    }

    void OnPostprocessModel(GameObject root)
    {
        if (!assetPath.Contains("Sagra_Medievale")) return;

        int added = 0, invisible = 0;
        foreach (var mf in root.GetComponentsInChildren<MeshFilter>(true))
        {
            var go = mf.gameObject;
            string n = go.name;

            GameObjectUtility.SetStaticEditorFlags(go,
                StaticEditorFlags.BatchingStatic | StaticEditorFlags.ContributeGI |
                StaticEditorFlags.OccluderStatic | StaticEditorFlags.OccludeeStatic);

            if (n.StartsWith("COL_"))
            {
                var b = mf.sharedMesh.bounds;
                var box = go.AddComponent<BoxCollider>();
                box.center = b.center;
                box.size = b.size;
                Object.DestroyImmediate(go.GetComponent<MeshRenderer>());
                Object.DestroyImmediate(mf);
                invisible++;
                continue;
            }

            bool skip = false;
            foreach (var s in NoCollider)
                if (n.Contains(s)) { skip = true; break; }
            if (skip) continue;

            var mc = go.AddComponent<MeshCollider>();
            mc.sharedMesh = mf.sharedMesh;
            added++;
        }
        Debug.Log($"[SAGRA] Collider aggiunti: {added} mesh + {invisible} confini invisibili (indici 32 bit)");
    }

    // ---------------------------------------------------------------
    // Vetri: opachi e scuri (cosi' non si vede l'interno vuoto delle case)
    // Rampicanti: texture delle foglie + Alpha Clipping (prima erano macchie bianche)
    // ---------------------------------------------------------------
    [MenuItem("SAGRA/Sistema vetri e rampicanti")]
    static void FixMaterials()
    {
        Texture2D leaf = null;
        foreach (var g in AssetDatabase.FindAssets("VineLeaf t:Texture2D"))
        {
            leaf = AssetDatabase.LoadAssetAtPath<Texture2D>(AssetDatabase.GUIDToAssetPath(g));
            if (leaf) break;
        }

        int glass = 0, vines = 0;
        foreach (var g in AssetDatabase.FindAssets("t:Material"))
        {
            var path = AssetDatabase.GUIDToAssetPath(g);
            var m = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (m == null || !m.HasProperty("_BaseColor")) continue;

            if (m.name.StartsWith("MI_WindowGlass"))
            {
                m.SetFloat("_Surface", 0);              // opaco
                m.SetFloat("_AlphaClip", 0);
                m.DisableKeyword("_SURFACE_TYPE_TRANSPARENT");
                m.DisableKeyword("_ALPHATEST_ON");
                m.renderQueue = -1;
                m.SetColor("_BaseColor", new Color(0.22f, 0.30f, 0.36f));
                if (m.HasProperty("_Smoothness")) m.SetFloat("_Smoothness", 0.85f);
                m.SetTexture("_BaseMap", null);
                EditorUtility.SetDirty(m);
                glass++;
            }
            else if (m.name.StartsWith("MI_Vine"))
            {
                if (leaf) m.SetTexture("_BaseMap", leaf);
                m.SetColor("_BaseColor", Color.white);
                m.SetFloat("_Surface", 0);
                m.SetFloat("_AlphaClip", 1);
                m.SetFloat("_Cutoff", 0.5f);
                m.EnableKeyword("_ALPHATEST_ON");
                if (m.HasProperty("_Cull")) m.SetFloat("_Cull", 0);   // foglie visibili da entrambi i lati
                m.renderQueue = 2450;
                EditorUtility.SetDirty(m);
                vines++;
            }
        }
        AssetDatabase.SaveAssets();
        Debug.Log($"[SAGRA] Vetri sistemati: {glass}  Rampicanti sistemati: {vines}" +
                  (leaf ? "" : "  (ATTENZIONE: texture T_VineLeaf non trovata, hai fatto Extract Textures?)"));
    }
}
