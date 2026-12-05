// Assets/Editor/SagraMontaCucina.cs
// Menu  SAGRA > Monta cucina   (con la scena Borgo aperta)
// Fa in un colpo tutto il montaggio del nuovo sistema cucina:
//  - Player: aggiunge ManiGiocatore e spegne il vecchio PlayerInteraction
//  - crea i prefab: Patata, Carota, Cipolla, Zuppa, Sbobba, Bruciato
//    (e li registra nei Network Prefabs, altrimenti online non compaiono)
//  - crea le ricette in Assets/Ricette
//  - trasforma il Pentolone in un Calderone
//  - 3 casse di ingredienti, un cestino, e il cubo di consegna collegato al cliente
//  - toglie la friggitrice (nel Medioevo non c'era)
//  - spegne le vecchie patate e la vecchia ZonaOlio
// Si puo' rilanciare: quello che esiste gia' non viene duplicato.
using System.Collections.Generic;
using System.IO;
using Unity.Netcode;
using Unity.Netcode.Components;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class SagraMontaCucina
{
    const string Dir = "Assets/Prefabs/Cucina";
    const string MatDir = "Assets/Prefabs/Cucina/Materiali";
    const string RicDir = "Assets/Ricette";
    const string PlayerPath = "Assets/Prefabs/Player.prefab";

    [MenuItem("SAGRA/Monta cucina")]
    static void Monta()
    {
        var scene = SceneManager.GetActiveScene();
        if (scene.name != "Borgo")
        {
            EditorUtility.DisplayDialog("SAGRA", "Apri prima la scena Borgo.", "OK");
            return;
        }
        Directory.CreateDirectory(MatDir);
        Directory.CreateDirectory(RicDir);
        AssetDatabase.Refresh();

        // ---------------- PREFAB ----------------
        var patata = Ingr("Ingr_Patata", "patata", "Patata", false, 0.13f,
            t => Modello(t, "Assets/Models/Sagra/Patata_Intera.fbx", () =>
                Prim(t, PrimitiveType.Sphere, Vector3.zero, new Vector3(0.13f, 0.09f, 0.09f), new Color(0.78f, 0.6f, 0.32f), "Patata")));
        var carota = Ingr("Ingr_Carota", "carota", "Carota", false, 0.2f, t =>
        {
            Prim(t, PrimitiveType.Capsule, Vector3.zero, new Vector3(0.05f, 0.08f, 0.05f), new Color(0.95f, 0.45f, 0.1f), "Carota", new Vector3(0, 0, 90));
            Prim(t, PrimitiveType.Sphere, new Vector3(-0.09f, 0, 0), new Vector3(0.05f, 0.04f, 0.04f), new Color(0.25f, 0.6f, 0.2f), "Foglia");
        });
        var cipolla = Ingr("Ingr_Cipolla", "cipolla", "Cipolla", false, 0.13f, t =>
        {
            Prim(t, PrimitiveType.Sphere, Vector3.zero, new Vector3(0.11f, 0.1f, 0.11f), new Color(0.82f, 0.62f, 0.78f), "Cipolla");
            Prim(t, PrimitiveType.Capsule, new Vector3(0, 0.06f, 0), new Vector3(0.02f, 0.025f, 0.02f), new Color(0.6f, 0.75f, 0.4f), "Gambo");
        });
        var zuppa = Ingr("Piatto_Zuppa", "zuppa", "Zuppa del Borgo", true, 0.22f, t => Ciotola(t, new Color(0.9f, 0.5f, 0.15f), "Zuppa"));
        var zuppaCip = Ingr("Piatto_ZuppaCipolle", "zuppa_cipolle", "Zuppa di Cipolle", true, 0.22f, t => Ciotola(t, new Color(0.85f, 0.72f, 0.45f), "ZuppaCipolle"));
        var sbobba = Ingr("Piatto_Sbobba", "sbobba", "Sbobba", true, 0.22f, t => Ciotola(t, new Color(0.45f, 0.45f, 0.3f), "Sbobba"));
        var bruciato = Ingr("Piatto_Bruciato", "bruciato", "Roba bruciata", true, 0.15f, t =>
        {
            var nero = new Color(0.08f, 0.07f, 0.06f);
            Prim(t, PrimitiveType.Sphere, Vector3.zero, new Vector3(0.13f, 0.09f, 0.11f), nero, "Carbone");
            Prim(t, PrimitiveType.Sphere, new Vector3(0.05f, 0.03f, 0.02f), Vector3.one * 0.06f, nero, "Carbone");
        });

        // ---------------- RICETTE ----------------
        var rZuppa = Ric("ZuppaDelBorgo", "Zuppa del Borgo", new[] { "carota", "cipolla", "patata" }, 14f, 10f, zuppa, new Color(0.9f, 0.5f, 0.15f));
        var rCipolle = Ric("ZuppaDiCipolle", "Zuppa di Cipolle", new[] { "cipolla", "cipolla" }, 10f, 10f, zuppaCip, new Color(0.85f, 0.72f, 0.45f));

        // ---------------- PLAYER ----------------
        var proot = PrefabUtility.LoadPrefabContents(PlayerPath);
        if (proot.GetComponent<ManiGiocatore>() == null) proot.AddComponent<ManiGiocatore>();
        var pi = proot.GetComponent<PlayerInteraction>();
        if (pi != null) pi.enabled = false;
        PrefabUtility.SaveAsPrefabAsset(proot, PlayerPath);
        PrefabUtility.UnloadPrefabContents(proot);

        // ---------------- SCENA ----------------
        // spegni il vecchio sistema (patate fisiche e zona olio)
        foreach (var go in scene.GetRootGameObjects())
        {
            if (go.name.StartsWith("Patata") && go.GetComponentInChildren<Grabbable>(true) != null) go.SetActive(false);
            if (go.name == "ZonaOlio") go.SetActive(false);
        }

        var pent = GameObject.Find("Pentolone");
        Vector3 basePos = pent != null ? pent.transform.position : Vector3.zero;

        // CALDERONE sul pentolone esistente
        if (pent != null)
        {
            if (pent.GetComponent<NetworkObject>() == null) pent.AddComponent<NetworkObject>();
            var b = Limiti(pent);
            if (pent.GetComponent<Collider>() == null)
            {
                var bc = pent.AddComponent<BoxCollider>();
                bc.center = pent.transform.InverseTransformPoint(b.center);
                bc.size = Div(b.size, pent.transform.lossyScale);
            }
            var cal = pent.GetComponent<Calderone>();
            if (cal == null) cal = pent.AddComponent<Calderone>();
            // misure del calderone di ferro dentro Pentolone.fbx (il treppiede non conta)
            cal.centro = Vector3.zero;
            cal.raggio = 0.33f;
            cal.altezzaVuoto = 0.5f;
            cal.altezzaPieno = 0.84f;
            cal.ricette = new List<Ricetta> { rZuppa, rCipolle };
            cal.risultatoGenerico = sbobba;
            EditorUtility.SetDirty(cal);
        }

        Vector3 dx = Vector3.right;
        // la friggitrice nel Medioevo non c'era: se esiste (vecchia versione dello strumento) la tolgo
        var vecchiaFr = GameObject.Find("Friggitrice");
        if (vecchiaFr != null) Object.DestroyImmediate(vecchiaFr);

        // CUBO DI CONSEGNA: E con il piatto in mano lo dai al cliente
        var cubo = GameObject.Find("Piatto_Provv");
        if (cubo != null)
        {
            if (cubo.GetComponent<NetworkObject>() == null) cubo.AddComponent<NetworkObject>();
            var col = cubo.GetComponent<Collider>();
            if (col == null) col = cubo.AddComponent<BoxCollider>();
            col.isTrigger = false;
            var cons = cubo.GetComponent<ConsegnaAlCliente>();
            if (cons == null) cons = cubo.AddComponent<ConsegnaAlCliente>();
            cons.cliente = Object.FindAnyObjectByType<Customer>();
            EditorUtility.SetDirty(cubo);
        }

        // CASSE di ingredienti, a sinistra del pentolone
        Cassa("Cassa_Patate", patata, "Patata", basePos - dx * 1.5f, new Color(0.78f, 0.6f, 0.32f));
        Cassa("Cassa_Carote", carota, "Carota", basePos - dx * 2.3f, new Color(0.95f, 0.45f, 0.1f));
        Cassa("Cassa_Cipolle", cipolla, "Cipolla", basePos - dx * 3.1f, new Color(0.82f, 0.62f, 0.78f));

        // CESTINO
        if (GameObject.Find("Cestino") == null)
        {
            var c = new GameObject("Cestino");
            c.transform.position = basePos + dx * 3f;
            Prim(c.transform, PrimitiveType.Cylinder, new Vector3(0, 0.35f, 0), new Vector3(0.45f, 0.35f, 0.45f), new Color(0.25f, 0.18f, 0.1f), "Botte");
            var bc = c.AddComponent<BoxCollider>();
            bc.center = new Vector3(0, 0.35f, 0);
            bc.size = new Vector3(0.45f, 0.7f, 0.45f);
            c.AddComponent<NetworkObject>();
            c.AddComponent<PuntoServizio>().cestino = true;
        }

        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        AssetDatabase.SaveAssets();
        Debug.Log("[SAGRA] Cucina montata: calderone, 3 casse, cestino, consegna. " +
                  "Il cliente ora si serve con E. Sposta le postazioni dove vuoi.");
    }


    // ==================================================================
    //  SAGRA > Monta clienti: clienti che arrivano, fanno la fila e ordinano
    // ==================================================================
    [MenuItem("SAGRA/Monta clienti")]
    static void MontaClienti()
    {
        var scene = SceneManager.GetActiveScene();
        if (scene.name != "Borgo") { EditorUtility.DisplayDialog("SAGRA", "Apri prima la scena Borgo.", "OK"); return; }
        Directory.CreateDirectory(Dir);

        // prefab del cliente, dal modello del cavaliere
        string path = Dir + "/Cliente_NPC.prefab";
        var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (pf == null)
        {
            var root = new GameObject("Cliente_NPC");
            var vis = new GameObject("Modello").transform;
            vis.SetParent(root.transform, false);
            var modello = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Models/Sagra/Cavaliere_Affamato.fbx");
            if (modello != null) ((GameObject)PrefabUtility.InstantiatePrefab(modello)).transform.SetParent(vis, false);
            else Prim(vis, PrimitiveType.Capsule, new Vector3(0, 0.9f, 0), new Vector3(0.6f, 0.9f, 0.6f), new Color(0.7f, 0.7f, 0.75f), "Cliente");
            foreach (var c in vis.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
            // alto 1.8 m, piedi a terra, centrato
            var b = Limiti(root);
            if (b.size.y > 0.01f) vis.localScale *= 1.8f / b.size.y;
            b = Limiti(root);
            vis.localPosition += new Vector3(-b.center.x, -b.min.y, -b.center.z);
            var cap = root.AddComponent<CapsuleCollider>();
            cap.center = new Vector3(0, 0.9f, 0); cap.height = 1.8f; cap.radius = 0.35f;
            root.AddComponent<NetworkObject>();
            root.AddComponent<NetworkTransform>();
            root.AddComponent<ClienteNPC>();
            pf = PrefabUtility.SaveAsPrefabAsset(root, path);
            Object.DestroyImmediate(root);
        }
        RegistraNetwork(pf);

        // il vecchio cavaliere fisso va in pensione
        Vector3 bancone = new Vector3(0.8f, 0f, 7f);
        foreach (var go in scene.GetRootGameObjects())
            if (go.name == "Cliente" && go.GetComponent<Customer>() != null)
            {
                bancone = new Vector3(go.transform.position.x, 0f, go.transform.position.z);
                go.SetActive(false);
            }

        var g = GameObject.Find("GestoreClienti");
        if (g == null) { g = new GameObject("GestoreClienti"); g.AddComponent<NetworkObject>(); }
        var gc = g.GetComponent<GestoreClienti>();
        if (gc == null) gc = g.AddComponent<GestoreClienti>();
        gc.prefabCliente = pf;
        gc.bancone = bancone;
        gc.direzioneFila = Vector3.forward;
        gc.ingresso = new Vector3(0f, 0f, 60f);
        gc.menu = new List<Ricetta>();
        foreach (var guid in AssetDatabase.FindAssets("t:Ricetta", new[] { RicDir }))
        {
            var r = AssetDatabase.LoadAssetAtPath<Ricetta>(AssetDatabase.GUIDToAssetPath(guid));
            if (r != null && r.risultato != null && r.ingredienti.Count > 1) gc.menu.Add(r);   // solo piatti del calderone
        }
        EditorUtility.SetDirty(gc);
        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        AssetDatabase.SaveAssets();
        Debug.Log($"[SAGRA] Clienti montati: arrivano da {gc.ingresso}, fila al bancone {gc.bancone}, menu di {gc.menu.Count} piatti.");
    }

    // ------------------------------------------------------------------
    static void Cassa(string nome, GameObject prefab, string etichetta, Vector3 pos, Color col)
    {
        if (GameObject.Find(nome) != null) return;
        var c = new GameObject(nome);
        c.transform.position = pos;
        Prim(c.transform, PrimitiveType.Cube, new Vector3(0, 0.3f, 0), new Vector3(0.6f, 0.6f, 0.6f), new Color(0.5f, 0.33f, 0.18f), "LegnoCassa");
        for (int i = 0; i < 4; i++)
            Prim(c.transform, PrimitiveType.Sphere, new Vector3((i % 2 - 0.5f) * 0.22f, 0.63f, (i / 2 - 0.5f) * 0.22f), Vector3.one * 0.13f, col, "Mostra_" + etichetta);
        var bc = c.AddComponent<BoxCollider>();
        bc.center = new Vector3(0, 0.35f, 0);
        bc.size = new Vector3(0.6f, 0.7f, 0.6f);
        c.AddComponent<NetworkObject>();
        var ci = c.AddComponent<CassaIngredienti>();
        ci.prefab = prefab;
        ci.nome = etichetta;
    }

    static GameObject Ingr(string file, string id, string nome, bool piatto, float dimensione, System.Action<Transform> visuale)
    {
        string path = $"{Dir}/{file}.prefab";
        var esiste = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (esiste != null) { RegistraNetwork(esiste); return esiste; }

        var root = new GameObject(file);
        var vis = new GameObject("Modello").transform;
        vis.SetParent(root.transform, false);
        visuale(vis);
        foreach (var c in vis.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
        // porta il modello alla dimensione giusta e appoggialo al centro
        var b = Limiti(root);
        float max = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z));
        if (max > 0.0001f) vis.localScale *= dimensione / max;
        b = Limiti(root);
        vis.localPosition -= b.center;
        b = Limiti(root);

        var bc = root.AddComponent<BoxCollider>();
        bc.center = b.center;
        bc.size = Vector3.Max(b.size, Vector3.one * 0.04f);
        var rb = root.AddComponent<Rigidbody>();
        rb.mass = piatto ? 0.5f : 0.3f;
        rb.interpolation = RigidbodyInterpolation.Interpolate;
        rb.collisionDetectionMode = CollisionDetectionMode.ContinuousDynamic;
        root.AddComponent<NetworkObject>();
        root.AddComponent<ClientNetworkTransform>();
        var ing = root.AddComponent<Ingrediente>();
        ing.id = id;
        ing.nome = nome;
        ing.piatto = piatto;

        var pf = PrefabUtility.SaveAsPrefabAsset(root, path);
        Object.DestroyImmediate(root);
        RegistraNetwork(pf);
        return pf;
    }

    static void Modello(Transform t, string path, System.Action fallback)
    {
        var m = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        if (m == null) { fallback(); return; }
        var g = (GameObject)PrefabUtility.InstantiatePrefab(m);
        g.transform.SetParent(t, false);
    }

    static void Ciotola(Transform t, Color cibo, string nomeMat)
    {
        Prim(t, PrimitiveType.Cylinder, Vector3.zero, new Vector3(0.2f, 0.04f, 0.2f), new Color(0.45f, 0.28f, 0.15f), "LegnoCiotola");
        Prim(t, PrimitiveType.Cylinder, new Vector3(0, 0.035f, 0), new Vector3(0.17f, 0.005f, 0.17f), cibo, nomeMat);
    }

    static Ricetta Ric(string file, string nome, string[] ingr, float tempo, float brucia, GameObject res, Color col)
    {
        string path = $"{RicDir}/{file}.asset";
        var r = AssetDatabase.LoadAssetAtPath<Ricetta>(path);
        if (r != null) return r;
        r = ScriptableObject.CreateInstance<Ricetta>();
        r.nome = nome;
        r.ingredienti = new List<string>(ingr);
        r.tempoCottura = tempo;
        r.bruciaDopo = brucia;
        r.risultato = res;
        r.colore = col;
        AssetDatabase.CreateAsset(r, path);
        return r;
    }

    static void RegistraNetwork(GameObject pf)
    {
        foreach (var g in AssetDatabase.FindAssets("t:NetworkPrefabsList"))
        {
            var list = AssetDatabase.LoadAssetAtPath<NetworkPrefabsList>(AssetDatabase.GUIDToAssetPath(g));
            if (list == null) continue;
            foreach (var np in list.PrefabList)
                if (np.Prefab == pf) return;
            list.Add(new NetworkPrefab { Prefab = pf });
            EditorUtility.SetDirty(list);
            return;
        }
        Debug.LogWarning("[SAGRA] Nessuna Network Prefabs List trovata: aggiungi a mano " + pf.name);
    }

    static Transform Prim(Transform p, PrimitiveType tipo, Vector3 pos, Vector3 scala, Color col, string mat, Vector3 euler = default)
    {
        var g = GameObject.CreatePrimitive(tipo);
        Object.DestroyImmediate(g.GetComponent<Collider>());
        g.name = mat;
        g.transform.SetParent(p, false);
        g.transform.localPosition = pos;
        g.transform.localScale = scala;
        g.transform.localEulerAngles = euler;
        g.GetComponent<Renderer>().sharedMaterial = Mat(mat, col);
        return g.transform;
    }

    static Material Mat(string nome, Color c)
    {
        string path = $"{MatDir}/{nome}.mat";
        var m = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (m != null) return m;
        m = new Material(Shader.Find("Universal Render Pipeline/Lit"));
        m.SetColor("_BaseColor", c);
        m.SetFloat("_Smoothness", 0.2f);
        AssetDatabase.CreateAsset(m, path);
        return m;
    }

    static Bounds Limiti(GameObject g)
    {
        var rs = g.GetComponentsInChildren<Renderer>(true);
        if (rs.Length == 0) return new Bounds(g.transform.position, Vector3.one * 0.1f);
        var b = rs[0].bounds;
        foreach (var r in rs) b.Encapsulate(r.bounds);
        return b;
    }

    static Vector3 Div(Vector3 a, Vector3 b) => new Vector3(a.x / b.x, a.y / b.y, a.z / b.z);
}
