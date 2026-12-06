// Assets/Editor/SagraAssetVeri.cs
// Menu  SAGRA > Usa assets veri   (con la scena Borgo aperta)  -- si puo' rilanciare
// Sostituisce le forme semplici (palline e cubi) con i modelli CC0 in Assets/Models/Cibo:
//  - KayKit Restaurant Bits (Kay Lousberg, CC0): verdure intere e tagliate, coscia cruda/cotta/bruciata,
//    zuppe, piatto, tagliere, coltello, casse piene
//  - Kenney Food Kit (CC0): la botte del cestino
// I prefab restano gli stessi (stesso id, stessa rete): cambia solo il figlio "Modello".
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public class SagraImportCibo : AssetPostprocessor
{
    void OnPreprocessModel()
    {
        if (!assetPath.Replace('\\', '/').StartsWith("Assets/Models/Cibo/")) return;
        var mi = (ModelImporter)assetImporter;
        mi.materialImportMode = ModelImporterMaterialImportMode.None;   // il materiale lo mette SAGRA > Usa assets veri
        mi.importAnimation = false;
        mi.importCameras = false;
        mi.importLights = false;
        mi.animationType = ModelImporterAnimationType.None;
    }
}

public static class SagraAssetVeri
{
    const string KK = "Assets/Models/Cibo/KayKit/";
    const string KN = "Assets/Models/Cibo/Kenney/";
    const string QT = "Assets/Models/Props/Quaternius/";   // pozzo e secchio (Quaternius, CC0): tengono i loro materiali
    const string Pref = "Assets/Prefabs/Cucina/";
    const string Vis = "Assets/Prefabs/Cucina/Visual/";

    static Material matKK, matKN, matSbobba;

    [MenuItem("SAGRA/Usa assets veri")]
    static void Applica()
    {
        var scene = SceneManager.GetActiveScene();
        if (scene.name != "Borgo") { EditorUtility.DisplayDialog("SAGRA", "Apri prima la scena Borgo.", "OK"); return; }
        if (AssetDatabase.LoadAssetAtPath<GameObject>(KK + "food_ingredient_carrot.fbx") == null)
        {
            EditorUtility.DisplayDialog("SAGRA", "Non trovo i modelli in " + KK, "OK");
            return;
        }
        // reimporta con le impostazioni giuste (senza materiali)
        foreach (var g in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Models/Cibo" }))
            AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(g), ImportAssetOptions.ForceUpdate);
        System.IO.Directory.CreateDirectory(Vis);
        AssetDatabase.Refresh();

        matKK = Materiale("Cibo_KayKit", KK + "restaurantbits_texture.png", Color.white);
        matKN = Materiale("Cibo_Kenney", KN + "kenney_colormap.png", Color.white);
        matSbobba = Materiale("Cibo_Sbobba", KK + "restaurantbits_texture.png", new Color(0.62f, 0.72f, 0.42f));

        // ---------------- INGREDIENTI ----------------
        Rifai("Ingr_Patata", 0.13f, t => Pezzo(t, KK + "food_ingredient_potato.fbx", 1f));
        Rifai("Ingr_Carota", 0.2f, t => Pezzo(t, KK + "food_ingredient_carrot.fbx", 1f, new Vector3(0, 0, 90)));
        Rifai("Ingr_Cipolla", 0.13f, t => Pezzo(t, KK + "food_ingredient_onion.fbx", 1f));
        Rifai("Ingr_CarotaTagliata", 0.2f, t => Pezzo(t, KK + "food_ingredient_carrot_chopped.fbx", 1f));
        Rifai("Ingr_CipollaTagliata", 0.18f, t => Pezzo(t, KK + "food_ingredient_onion_chopped.fbx", 1f));
        Rifai("Ingr_PatataTagliata", 0.18f, t => Pezzo(t, KK + "food_ingredient_potato_chopped.fbx", 1f));
        Rifai("Ingr_Carne", 0.32f, t => Pezzo(t, KK + "food_ingredient_ham.fbx", 1f));
        // ---------------- PIATTI ----------------
        Rifai("Piatto_Zuppa", 0.26f, t => Pezzo(t, KK + "food_stew.fbx", 1f));
        Rifai("Piatto_ZuppaCipolle", 0.26f, t =>
        {
            var z = Pezzo(t, KK + "food_stew.fbx", 1f);
            float top = z != null ? SagraMontaCucina.Limiti(z).max.y : 0.3f;
            Pezzo(t, KK + "food_ingredient_onion_rings.fbx", 0.45f, new Vector3(0, 30, 0), new Vector3(0.05f, top, 0f));
        });
        Rifai("Piatto_Sbobba", 0.26f, t => Pezzo(t, KK + "food_stew.fbx", 1f, default, default, matSbobba));
        Rifai("Piatto_Bruciato", 0.22f, t => Pezzo(t, KK + "food_ingredient_ham_trash.fbx", 1f));
        Rifai("Piatto_Arrosto", 0.3f, t =>
        {
            var p = Pezzo(t, KK + "plate.fbx", 1f);
            float top = p != null ? SagraMontaCucina.Limiti(p).max.y : 0.1f;
            Pezzo(t, KK + "food_ingredient_ham_cooked.fbx", 0.8f, new Vector3(0, 25, 0), new Vector3(0f, top + 0.15f, 0f));
        });

        // secchio d'acqua (Quaternius) con l'acqua dentro
        if (AssetDatabase.LoadAssetAtPath<GameObject>(QT + "Bucket.fbx") != null)
            Rifai("Utensile_Secchio", 0.32f, t =>
            {
                var bk = Pezzo(t, QT + "Bucket.fbx", 1f, default, default, null, false, false, true);
                if (bk == null) return;
                var b = SagraMontaCucina.Limiti(bk);
                float d = Mathf.Min(b.size.x, b.size.z) * 0.8f;
                SagraMontaCucina.Prim(t, PrimitiveType.Cylinder, new Vector3(b.center.x, b.min.y + b.size.y * 0.58f, b.center.z),
                                      new Vector3(d, 0.01f, d), new Color(0.3f, 0.55f, 0.8f), "Acqua");
            });

        // ---------------- MODELLI SOLO GRAFICI (spiedo, coltello) ----------------
        var vCruda = PrefabVisivo("Vis_CarneCruda", KK + "food_ingredient_ham.fbx", 0.38f, Asse.X);
        var vCotta = PrefabVisivo("Vis_CarneCotta", KK + "food_ingredient_ham_cooked.fbx", 0.38f, Asse.X);
        var vBruc = PrefabVisivo("Vis_CarneBruciata", KK + "food_ingredient_ham_trash.fbx", 0.38f, Asse.X);
        var vColt = PrefabVisivo("Vis_Coltello", KK + "knife.fbx", 0.28f, Asse.Z);

        // ---------------- SCENA ----------------
        Cassa("Cassa_Patate", KK + "crate_potatoes.fbx");
        Cassa("Cassa_Carote", KK + "crate_carrots.fbx");
        Cassa("Cassa_Cipolle", KK + "crate_onions.fbx");
        Cassa("Cassa_Carne", KK + "crate_ham.fbx");

        var tag = GameObject.Find("Tagliere");
        if (tag != null)
        {
            TogliFigli(tag.transform, n => n == "LegnoTagliere" || n == "Tagliere_KayKit");
            var tb = Pezzo(tag.transform, KK + "cuttingboard.fbx", 0.55f, default, new Vector3(0f, 0.83f, 0f), null, true);
            if (tb != null) tb.name = "Tagliere_KayKit";
            var tg = tag.GetComponent<Tagliere>();
            if (tg != null)
            {
                if (tb != null) tg.punto = new Vector3(0f, tag.transform.InverseTransformPoint(SagraMontaCucina.Limiti(tb).max).y, 0f);
                foreach (var t in tg.tagli)
                {
                    if (t.da == "carota") t.intero = Carica("Ingr_Carota");
                    if (t.da == "cipolla") t.intero = Carica("Ingr_Cipolla");
                    if (t.da == "patata") t.intero = Carica("Ingr_Patata");
                }
                tg.modelloColtello = vColt;
                EditorUtility.SetDirty(tg);
            }
        }

        var ces = GameObject.Find("Cestino");
        if (ces != null)
        {
            TogliFigli(ces.transform, n => n == "Botte" || n == "Botte_Kenney");
            var b = Pezzo(ces.transform, KN + "barrel.fbx", 0.75f, default, Vector3.zero, matKN, true, true);
            if (b != null) b.name = "Botte_Kenney";
            Collider(ces);
        }

        var poz = GameObject.Find("Pozzo");
        if (poz != null && AssetDatabase.LoadAssetAtPath<GameObject>(QT + "Well.fbx") != null)
        {
            // se hai spostato solo il modello del pozzo, sposto tutto il pozzo (collider, secchio, acqua) li'
            var vecchio = poz.transform.Find("Pozzo_Quaternius");
            if (vecchio != null)
            {
                var off = vecchio.localPosition; off.y = 0f;
                if (off.magnitude > 0.5f)
                {
                    var dove = vecchio.position;
                    poz.transform.position = new Vector3(dove.x, poz.transform.position.y, dove.z);
                    Debug.Log("[SAGRA] Pozzo spostato dove avevi messo il modello: " + poz.transform.position);
                }
            }
            TogliFigli(poz.transform, n => n.StartsWith("PietraPozzo") || n.StartsWith("AcquaPozzo") || n.StartsWith("LegnoPozzo")
                                          || n.StartsWith("TettoPozzo") || n == "LegnoSecchio" || n == "Pozzo_Quaternius" || n == "Secchio_Deco");
            var w = Pezzo(poz.transform, QT + "Well.fbx", 2.2f, default, Vector3.zero, null, true, false, true);
            if (w != null)
            {
                w.name = "Pozzo_Quaternius";
                // un pelo piu' largo (non piu' alto): il secchio non passa piu' attraverso le assi
                var su = w.transform.InverseTransformDirection(Vector3.up);
                var k = new Vector3(Mathf.Abs(su.x) > 0.7f ? 1f : 1.22f, Mathf.Abs(su.y) > 0.7f ? 1f : 1.22f, Mathf.Abs(su.z) > 0.7f ? 1f : 1.22f);
                // prima misuro (corda e secchio restano ESATTAMENTE dove sono), poi allargo il modello
                // attorno alla corda: si allargano solo le assi e il bordo, il secchio non si sposta
                MisuraPozzo(poz, w);
                var pz0 = poz.GetComponent<Pozzo>();
                var perno = pz0 != null ? poz.transform.TransformPoint(pz0.ancora) : w.transform.position;
                w.transform.localScale = Vector3.Scale(w.transform.localScale, k);
                var rel = w.transform.position - perno;
                w.transform.position = perno + new Vector3(rel.x * 1.22f, rel.y, rel.z * 1.22f);
                if (pz0 != null) { pz0.raggioAcqua *= 1.22f; EditorUtility.SetDirty(pz0); }   // l'acqua riempie il bordo piu' largo
            }
            var sd = Pezzo(poz.transform, QT + "Bucket.fbx", 0.32f, new Vector3(0, 40, 0), new Vector3(0.75f, 0f, 0.45f), null, true, false, true);
            if (sd != null) sd.name = "Secchio_Deco";
            Collider(poz);
        }

        var spi = GameObject.Find("Spiedo");
        if (spi != null)
        {
            var sp = spi.GetComponent<Spiedo>();
            sp.visCruda = vCruda; sp.visCotta = vCotta; sp.visBruciata = vBruc;
            EditorUtility.SetDirty(sp);
        }

        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        AssetDatabase.SaveAssets();
        Debug.Log("[SAGRA] Assets veri applicati: ingredienti, piatti, casse, tagliere, coltello, botte, carne dello spiedo.");
        EditorUtility.DisplayDialog("SAGRA", "Fatto! Cibo, casse, tagliere, coltello, botte, pozzo e secchio ora usano modelli veri (KayKit, Kenney, Quaternius).\n\nLo spiedo resta semplice: lo fa Daniele.", "Top");
    }

    // ------------------------------------------------------------------
    enum Asse { X, Y, Z }

    static Material Materiale(string nome, string tex, Color tinta)
    {
        string path = "Assets/Models/Cibo/" + nome + ".mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        bool nuovo = m == null;
        if (nuovo) m = new Material(Shader.Find("Universal Render Pipeline/Lit"));
        var t = AssetDatabase.LoadAssetAtPath<Texture2D>(tex);
        m.SetTexture("_BaseMap", t);
        m.SetColor("_BaseColor", tinta);
        m.SetFloat("_Smoothness", 0.12f);
        if (nuovo) AssetDatabase.CreateAsset(m, path); else EditorUtility.SetDirty(m);
        return m;
    }

    static GameObject Carica(string nome) => AssetDatabase.LoadAssetAtPath<GameObject>(Pref + nome + ".prefab");

    // mette un modello dentro "parent": grande "dim" (lato piu' lungo), centrato in "pos" (o appoggiato con il fondo)
    static GameObject Pezzo(Transform parent, string fbx, float dim, Vector3 euler = default, Vector3 pos = default,
                            Material mat = null, bool appoggia = false, bool raddrizza = false, bool tieniMateriali = false)
    {
        var src = AssetDatabase.LoadAssetAtPath<GameObject>(fbx);
        if (src == null) { Debug.LogWarning("[SAGRA] manca " + fbx); return null; }
        var g = (GameObject)PrefabUtility.InstantiatePrefab(src);
        g.transform.SetParent(parent, false);
        g.transform.localPosition = Vector3.zero;
        // tiene la rotazione con cui Unity importa il modello (correzione degli assi di Blender), se no si sdraia
        g.transform.localRotation = Quaternion.Euler(euler) * src.transform.localRotation;
        foreach (var c in g.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
        var m = mat != null ? mat : matKK;
        if (!tieniMateriali)
            foreach (var r in g.GetComponentsInChildren<Renderer>(true))
                r.sharedMaterials = Enumerable.Repeat(m, Mathf.Max(1, r.sharedMaterials.Length)).ToArray();
        var b = SagraMontaCucina.Limiti(g);
        if (raddrizza)   // il lato piu' lungo in verticale (es. la botte e' sdraiata)
        {
            if (b.size.x > b.size.y && b.size.x >= b.size.z) g.transform.Rotate(0, 0, 90, Space.World);
            else if (b.size.z > b.size.y && b.size.z > b.size.x) g.transform.Rotate(90, 0, 0, Space.World);
            b = SagraMontaCucina.Limiti(g);
        }
        float max = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z));
        float scalaMondo = parent.lossyScale.x;
        if (max > 0.0001f) g.transform.localScale *= dim * scalaMondo / max;
        b = SagraMontaCucina.Limiti(g);
        var bersaglio = parent.TransformPoint(pos);
        var ancora = appoggia ? new Vector3(b.center.x, b.min.y, b.center.z) : b.center;
        g.transform.position += bersaglio - ancora;
        return g;
    }

    // rifa' il figlio "Modello" di un prefab ingrediente (stesso prefab, stesso id di rete)
    static void Rifai(string nome, float dim, System.Action<Transform> visuale)
    {
        string path = Pref + nome + ".prefab";
        if (AssetDatabase.LoadAssetAtPath<GameObject>(path) == null) { Debug.LogWarning("[SAGRA] manca il prefab " + nome + " (lancia prima Monta cucina / Monta postazioni)"); return; }
        var root = PrefabUtility.LoadPrefabContents(path);
        var mod = root.transform.Find("Modello");
        if (mod == null) { mod = new GameObject("Modello").transform; mod.SetParent(root.transform, false); }
        for (int i = mod.childCount - 1; i >= 0; i--) Object.DestroyImmediate(mod.GetChild(i).gameObject);
        mod.localPosition = Vector3.zero; mod.localRotation = Quaternion.identity; mod.localScale = Vector3.one;
        visuale(mod);
        var b = SagraMontaCucina.Limiti(root);
        float max = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z));
        if (max > 0.0001f) mod.localScale *= dim / max;
        b = SagraMontaCucina.Limiti(root);
        mod.localPosition -= b.center;
        b = SagraMontaCucina.Limiti(root);
        var bc = root.GetComponent<BoxCollider>();
        if (bc == null) bc = root.AddComponent<BoxCollider>();
        bc.center = b.center;
        bc.size = Vector3.Max(b.size, Vector3.one * 0.04f);
        PrefabUtility.SaveAsPrefabAsset(root, path);
        PrefabUtility.UnloadPrefabContents(root);
    }

    // prefab solo grafico, centrato, col lato lungo sull'asse scelto
    static GameObject PrefabVisivo(string nome, string fbx, float dim, Asse lungo)
    {
        var root = new GameObject(nome);
        var g = Pezzo(root.transform, fbx, 1f);
        if (g != null)
        {
            var b = SagraMontaCucina.Limiti(g);
            Vector3 s = b.size;
            // porta il lato piu' lungo sull'asse voluto
            if (lungo == Asse.X) { if (s.z > s.x && s.z >= s.y) g.transform.Rotate(0, 90, 0, Space.World); else if (s.y > s.x && s.y > s.z) g.transform.Rotate(0, 0, 90, Space.World); }
            if (lungo == Asse.Z) { if (s.y > s.z && s.y >= s.x) g.transform.Rotate(90, 0, 0, Space.World); else if (s.x > s.z && s.x > s.y) g.transform.Rotate(0, 90, 0, Space.World); }
            b = SagraMontaCucina.Limiti(g);
            float max = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z));
            g.transform.localScale *= dim / max;
            b = SagraMontaCucina.Limiti(g);
            g.transform.position -= b.center;
        }
        var pf = PrefabUtility.SaveAsPrefabAsset(root, Vis + nome + ".prefab");
        Object.DestroyImmediate(root);
        return pf;
    }

    // dal modello del pozzo ricava dove sta l'argano, il bordo di pietra e quindi l'acqua
    static void MisuraPozzo(GameObject poz, GameObject well)
    {
        var pz = poz.GetComponent<Pozzo>();
        if (pz == null) return;
        Bounds? pietra = null, corda = null;
        foreach (var r in well.GetComponentsInChildren<MeshRenderer>(true))
        {
            var mf = r.GetComponent<MeshFilter>();
            if (mf == null || mf.sharedMesh == null) continue;
            var mesh = mf.sharedMesh;
            var mats = r.sharedMaterials;
            for (int i = 0; i < mesh.subMeshCount && i < mats.Length; i++)
            {
                if (mats[i] == null) continue;
                var bl = mesh.GetSubMesh(i).bounds;
                var bw = new Bounds(r.transform.TransformPoint(bl.center), Vector3.zero);
                foreach (var sx in new[] { -1f, 1f }) foreach (var sy in new[] { -1f, 1f }) foreach (var sz in new[] { -1f, 1f })
                    bw.Encapsulate(r.transform.TransformPoint(bl.center + Vector3.Scale(bl.extents, new Vector3(sx, sy, sz))));
                string n = mats[i].name.ToLower();
                if (n.Contains("stone")) { if (pietra == null) pietra = bw; else { var t = pietra.Value; t.Encapsulate(bw); pietra = t; } }
                if (n.Contains("bag")) corda = bw;
            }
        }
        var tutto = SagraMontaCucina.Limiti(well);
        var p = pietra ?? new Bounds(tutto.center, new Vector3(tutto.size.x, tutto.size.y * 0.3f, tutto.size.z));
        var centro = new Vector3(p.center.x, p.max.y - 0.22f, p.center.z);
        pz.acqua = poz.transform.InverseTransformPoint(centro);
        pz.raggioAcqua = Mathf.Min(p.size.x, p.size.z) * 0.5f * 0.72f;
        var anc = corda.HasValue ? new Vector3(corda.Value.center.x, corda.Value.max.y - 0.04f, corda.Value.center.z)
                                 : new Vector3(p.center.x, p.max.y + 0.5f, p.center.z);
        pz.ancora = poz.transform.InverseTransformPoint(anc);
        pz.riposoSottoAncora = Mathf.Clamp((anc.y - p.max.y) * 0.6f, 0.25f, 0.8f);
        EditorUtility.SetDirty(pz);
        Debug.Log($"[SAGRA] Pozzo misurato: acqua {pz.acqua}, raggio {pz.raggioAcqua:0.00}, argano {pz.ancora}");
    }

    static void TogliFigli(Transform t, System.Func<string, bool> quali)
    {
        for (int i = t.childCount - 1; i >= 0; i--)
            if (quali(t.GetChild(i).name)) Object.DestroyImmediate(t.GetChild(i).gameObject);
    }

    static void Cassa(string nome, string fbx)
    {
        var c = GameObject.Find(nome);
        if (c == null) return;
        TogliFigli(c.transform, n => n == "LegnoCassa" || n.StartsWith("Mostra_") || n == "Cassa_KayKit");
        var g = Pezzo(c.transform, fbx, 0.72f, default, Vector3.zero, null, true);
        if (g != null) g.name = "Cassa_KayKit";
        Collider(c);
    }

    static void Collider(GameObject go)
    {
        var bc = go.GetComponent<BoxCollider>();
        if (bc == null) bc = go.AddComponent<BoxCollider>();
        var b = SagraMontaCucina.Limiti(go);
        bc.center = go.transform.InverseTransformPoint(b.center);
        var ls = go.transform.lossyScale;
        bc.size = new Vector3(b.size.x / ls.x, b.size.y / ls.y, b.size.z / ls.z);
        EditorUtility.SetDirty(go);
    }
}
