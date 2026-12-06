// Assets/Editor/SagraMontaPostazioni.cs
// Menu  SAGRA > Monta postazioni   (con la scena Borgo aperta)   -- si puo' rilanciare
//  1) PULIZIA del vecchio sistema: patate fisiche, zona olio, vecchio cavaliere, friggitrice,
//     script mancanti su scena e Player, prefab e ricette delle patatine, voci vuote nella lista di rete
//  2) nuovi ingredienti: Carne, Carota/Cipolla/Patata tagliate, Arrosto, Secchio d'acqua
//  3) ricette: le zuppe ora vogliono gli ingredienti TAGLIATI, nuovo Arrosto allo spiedo
//  4) in scena: Tagliere, Spiedo, Cassa della carne, Pozzo; il fuoco (Incendio) su calderone e spiedo
//  5) clienti: menu con 3 piatti + il SOVRANO come ospite VIP
using System.Collections.Generic;
using System.Linq;
using Unity.Netcode;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using M = SagraMontaCucina;

public static class SagraMontaPostazioni
{
    const string Dir = "Assets/Prefabs/Cucina";

    [MenuItem("SAGRA/Monta postazioni")]
    static void Monta()
    {
        var scene = SceneManager.GetActiveScene();
        if (scene.name != "Borgo") { EditorUtility.DisplayDialog("SAGRA", "Apri prima la scena Borgo.", "OK"); return; }

        Pulizia(scene);

        // ---------------- INGREDIENTI ----------------
        var legno = new Color(0.62f, 0.44f, 0.26f);
        var carne = M.Ingr("Ingr_Carne", "carne", "Carne", false, 0.26f, t =>
        {
            M.Prim(t, PrimitiveType.Capsule, Vector3.zero, new Vector3(0.12f, 0.1f, 0.12f), new Color(0.82f, 0.32f, 0.3f), "Carne", new Vector3(0, 0, 90));
            M.Prim(t, PrimitiveType.Cylinder, new Vector3(0.15f, 0, 0), new Vector3(0.03f, 0.06f, 0.03f), new Color(0.95f, 0.92f, 0.85f), "Osso", new Vector3(0, 0, 90));
            M.Prim(t, PrimitiveType.Sphere, new Vector3(0.21f, 0, 0), new Vector3(0.05f, 0.05f, 0.07f), new Color(0.95f, 0.92f, 0.85f), "Osso");
        });
        var carotaT = Tagliato("Ingr_CarotaTagliata", "carota_tagliata", "Carota tagliata", new Color(1f, 0.5f, 0.12f), "CarotaT", legno);
        var cipollaT = Tagliato("Ingr_CipollaTagliata", "cipolla_tagliata", "Cipolla tagliata", new Color(0.88f, 0.7f, 0.85f), "CipollaT", legno);
        var patataT = Tagliato("Ingr_PatataTagliata", "patata_tagliata", "Patata tagliata", new Color(0.92f, 0.78f, 0.48f), "PatataT", legno);
        var arrosto = M.Ingr("Piatto_Arrosto", "arrosto", "Arrosto allo spiedo", true, 0.26f, t =>
        {
            M.Prim(t, PrimitiveType.Cylinder, Vector3.zero, new Vector3(0.26f, 0.015f, 0.26f), new Color(0.45f, 0.28f, 0.15f), "LegnoCiotola");
            M.Prim(t, PrimitiveType.Capsule, new Vector3(0, 0.06f, 0), new Vector3(0.11f, 0.09f, 0.11f), new Color(0.55f, 0.28f, 0.12f), "Arrosto", new Vector3(0, 0, 90));
            M.Prim(t, PrimitiveType.Sphere, new Vector3(0.09f, 0.04f, 0.06f), Vector3.one * 0.04f, new Color(0.3f, 0.55f, 0.2f), "Rosmarino");
        });
        var secchio = M.Ingr("Utensile_Secchio", "secchio", "Secchio d'acqua", false, 0.3f, t =>
        {
            M.Prim(t, PrimitiveType.Cylinder, Vector3.zero, new Vector3(0.24f, 0.13f, 0.24f), new Color(0.45f, 0.3f, 0.16f), "LegnoSecchio");
            M.Prim(t, PrimitiveType.Cylinder, new Vector3(0, 0.12f, 0), new Vector3(0.21f, 0.01f, 0.21f), new Color(0.3f, 0.55f, 0.8f), "Acqua");
            M.Prim(t, PrimitiveType.Cube, new Vector3(0, 0.2f, 0), new Vector3(0.24f, 0.015f, 0.015f), new Color(0.3f, 0.3f, 0.32f), "Ferro");
        });
        var ingS = secchio.GetComponent<Ingrediente>();
        if (!ingS.utensile) { ingS.utensile = true; EditorUtility.SetDirty(secchio); }
        var patata = AssetDatabase.LoadAssetAtPath<GameObject>(Dir + "/Ingr_Patata.prefab");
        var zuppa = AssetDatabase.LoadAssetAtPath<GameObject>(Dir + "/Piatto_Zuppa.prefab");
        var zuppaCip = AssetDatabase.LoadAssetAtPath<GameObject>(Dir + "/Piatto_ZuppaCipolle.prefab");

        // ---------------- RICETTE ----------------
        var rZuppa = M.Ric("ZuppaDelBorgo", "Zuppa del Borgo", new[] { "carota_tagliata", "cipolla_tagliata", "patata" }, 14f, 10f, zuppa, new Color(0.9f, 0.5f, 0.15f));
        Ingredienti(rZuppa, "carota_tagliata", "cipolla_tagliata", "patata");
        var rCipolle = M.Ric("ZuppaDiCipolle", "Zuppa di Cipolle", new[] { "cipolla_tagliata", "cipolla_tagliata" }, 10f, 10f, zuppaCip, new Color(0.85f, 0.72f, 0.45f));
        Ingredienti(rCipolle, "cipolla_tagliata", "cipolla_tagliata");
        var rArrosto = M.Ric("ArrostoAlloSpiedo", "Arrosto allo spiedo", new[] { "carne" }, 16f, 8f, arrosto, new Color(0.55f, 0.28f, 0.12f));

        // ---------------- SCENA ----------------
        var pent = GameObject.Find("Pentolone");
        Vector3 basePos = pent != null ? new Vector3(pent.transform.position.x, 0f, pent.transform.position.z) : new Vector3(-1.8f, 0f, 4.15f);
        if (pent != null)
        {
            var inc = pent.GetComponent<Incendio>();
            if (inc == null) inc = pent.AddComponent<Incendio>();
            inc.centro = new Vector3(0f, 0.75f, 0f);
            inc.dimensione = 1.1f;
            EditorUtility.SetDirty(pent);
        }

        // TAGLIERE: tavolino tra il calderone e il cestino
        var tag = GameObject.Find("Tagliere");
        if (tag == null)
        {
            tag = new GameObject("Tagliere");
            tag.transform.position = basePos + new Vector3(1.5f, 0f, 0f);
            var tav = new Color(0.5f, 0.33f, 0.18f);
            M.Prim(tag.transform, PrimitiveType.Cube, new Vector3(0, 0.8f, 0), new Vector3(0.9f, 0.06f, 0.6f), tav, "LegnoTavolo");
            for (int i = 0; i < 4; i++)
                M.Prim(tag.transform, PrimitiveType.Cube, new Vector3((i % 2 - 0.5f) * 0.78f, 0.39f, (i / 2 - 0.5f) * 0.48f), new Vector3(0.06f, 0.78f, 0.06f), tav, "LegnoTavolo");
            M.Prim(tag.transform, PrimitiveType.Cube, new Vector3(0, 0.845f, 0), new Vector3(0.55f, 0.03f, 0.34f), new Color(0.78f, 0.6f, 0.38f), "LegnoTagliere");
            var bc = tag.AddComponent<BoxCollider>();
            bc.center = new Vector3(0, 0.45f, 0); bc.size = new Vector3(0.9f, 0.9f, 0.6f);
            tag.AddComponent<NetworkObject>();
            tag.AddComponent<Tagliere>();
        }
        var tg = tag.GetComponent<Tagliere>();
        tg.punto = new Vector3(0f, 0.865f, 0f);
        tg.tagli = new List<Tagliere.Taglio>
        {
            new Tagliere.Taglio { da = "carota", risultato = carotaT },
            new Tagliere.Taglio { da = "cipolla", risultato = cipollaT },
            new Tagliere.Taglio { da = "patata", risultato = patataT },
        };
        EditorUtility.SetDirty(tg);

        // SPIEDO: a destra del cestino
        var spi = GameObject.Find("Spiedo");
        if (spi == null)
        {
            spi = new GameObject("Spiedo");
            spi.transform.position = basePos + new Vector3(4.6f, 0f, 0f);
            var tronco = new Color(0.4f, 0.26f, 0.13f);
            foreach (float x in new[] { -0.62f, 0.62f })
            {
                M.Prim(spi.transform, PrimitiveType.Cylinder, new Vector3(x, 0.48f, 0), new Vector3(0.06f, 0.48f, 0.06f), tronco, "LegnoForcella");
                M.Prim(spi.transform, PrimitiveType.Cylinder, new Vector3(x, 1.0f, 0.06f), new Vector3(0.04f, 0.09f, 0.04f), tronco, "LegnoForcella", new Vector3(35, 0, 0));
                M.Prim(spi.transform, PrimitiveType.Cylinder, new Vector3(x, 1.0f, -0.06f), new Vector3(0.04f, 0.09f, 0.04f), tronco, "LegnoForcella", new Vector3(-35, 0, 0));
            }
            for (int i = 0; i < 9; i++)
            {
                float a = i / 9f * Mathf.PI * 2f;
                M.Prim(spi.transform, PrimitiveType.Sphere, new Vector3(Mathf.Cos(a) * 0.38f, 0.06f, Mathf.Sin(a) * 0.3f), new Vector3(0.16f, 0.12f, 0.14f), new Color(0.5f, 0.5f, 0.5f), "PietraFuoco");
            }
            var bc = spi.AddComponent<BoxCollider>();
            bc.center = new Vector3(0, 0.55f, 0); bc.size = new Vector3(1.5f, 1.1f, 0.6f);
            spi.AddComponent<NetworkObject>();
            spi.AddComponent<Spiedo>();
            var inc = spi.AddComponent<Incendio>();
            inc.centro = new Vector3(0f, 0.45f, 0f);
            inc.dimensione = 1.2f;
        }
        var sp = spi.GetComponent<Spiedo>();
        sp.ricette = new List<Ricetta> { rArrosto };
        sp.asse = new Vector3(0f, 0.98f, 0f);
        EditorUtility.SetDirty(sp);

        // CASSA della carne, accanto alle altre
        M.Cassa("Cassa_Carne", carne, "Carne", basePos + new Vector3(-3.9f, 0f, 0f), new Color(0.82f, 0.32f, 0.3f));

        // POZZO dietro la cucina
        var poz = GameObject.Find("Pozzo");
        if (poz == null)
        {
            poz = new GameObject("Pozzo");
            poz.transform.position = basePos + new Vector3(-1.8f, 0f, -3f);
            var pietra = new Color(0.55f, 0.53f, 0.5f);
            var trave = new Color(0.38f, 0.24f, 0.12f);
            M.Prim(poz.transform, PrimitiveType.Cylinder, new Vector3(0, 0.35f, 0), new Vector3(1.1f, 0.35f, 1.1f), pietra, "PietraPozzo");
            M.Prim(poz.transform, PrimitiveType.Cylinder, new Vector3(0, 0.66f, 0), new Vector3(0.9f, 0.02f, 0.9f), new Color(0.12f, 0.22f, 0.35f), "AcquaPozzo");
            M.Prim(poz.transform, PrimitiveType.Cube, new Vector3(-0.5f, 1.05f, 0), new Vector3(0.08f, 1.4f, 0.08f), trave, "LegnoPozzo");
            M.Prim(poz.transform, PrimitiveType.Cube, new Vector3(0.5f, 1.05f, 0), new Vector3(0.08f, 1.4f, 0.08f), trave, "LegnoPozzo");
            M.Prim(poz.transform, PrimitiveType.Cylinder, new Vector3(0, 1.45f, 0), new Vector3(0.06f, 0.52f, 0.06f), trave, "LegnoPozzo", new Vector3(0, 0, 90));
            M.Prim(poz.transform, PrimitiveType.Cube, new Vector3(0, 1.82f, 0.2f), new Vector3(1.3f, 0.04f, 0.55f), new Color(0.6f, 0.25f, 0.15f), "TettoPozzo", new Vector3(30, 0, 0));
            M.Prim(poz.transform, PrimitiveType.Cube, new Vector3(0, 1.82f, -0.2f), new Vector3(1.3f, 0.04f, 0.55f), new Color(0.6f, 0.25f, 0.15f), "TettoPozzo", new Vector3(-30, 0, 0));
            M.Prim(poz.transform, PrimitiveType.Cylinder, new Vector3(0.3f, 0.78f, 0.3f), new Vector3(0.22f, 0.12f, 0.22f), new Color(0.45f, 0.3f, 0.16f), "LegnoSecchio");
            var bc = poz.AddComponent<BoxCollider>();
            bc.center = new Vector3(0, 0.9f, 0); bc.size = new Vector3(1.15f, 1.8f, 1.15f);
            poz.AddComponent<NetworkObject>();
            poz.AddComponent<Pozzo>();
        }
        var pz = poz.GetComponent<Pozzo>();
        pz.prefabSecchio = secchio;
        EditorUtility.SetDirty(pz);

        // ---------------- CLIENTI ----------------
        var gc = Object.FindAnyObjectByType<GestoreClienti>();
        if (gc != null)
        {
            gc.menu = new List<Ricetta> { rZuppa, rCipolle, rArrosto };
            var sovrano = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Models/Characters/Medioevo/med_np_sovrano_01.fbx");
            var ctrl = AssetDatabase.LoadAssetAtPath<RuntimeAnimatorController>("Assets/Resources/SAGRA/Personaggio.controller");
            if (sovrano != null && ctrl != null) gc.prefabVIP = SagraMontaPersonaggi.PrefabCliente("med_np_sovrano_01", sovrano, ctrl);
            else Debug.LogWarning("[SAGRA] Sovrano o controller animazioni non trovati: niente VIP (lancia prima Monta personaggi)");
            EditorUtility.SetDirty(gc);
        }

        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        AssetDatabase.SaveAssets();
        SagraRete.Sistema();
        Debug.Log("[SAGRA] Postazioni montate: tagliere, spiedo, cassa carne, pozzo, fuoco, VIP. Le zuppe ora vogliono gli ingredienti tagliati!");
        EditorUtility.DisplayDialog("SAGRA", "Postazioni montate!\n\n• Tagliere (carote, cipolle, patate)\n• Spiedo + cassa della carne\n• Pozzo col secchio per i fuochi\n• Il sovrano arriva come VIP\n\nSe qualcosa e' messo male, spostalo pure in scena.", "Top");
    }

    // ------------------------------------------------------------------
    static GameObject Tagliato(string file, string id, string nome, Color col, string mat, Color legno)
    {
        return M.Ingr(file, id, nome, false, 0.22f, t =>
        {
            M.Prim(t, PrimitiveType.Cube, Vector3.zero, new Vector3(0.22f, 0.015f, 0.14f), legno, "LegnoTaglieretto");
            for (int i = 0; i < 6; i++)
                M.Prim(t, PrimitiveType.Cube, new Vector3((i % 3 - 1) * 0.06f, 0.025f, (i / 3 - 0.5f) * 0.05f), Vector3.one * 0.035f, col, mat, new Vector3(0, i * 23f, 0));
        });
    }

    static void Ingredienti(Ricetta r, params string[] ids)
    {
        if (r == null) return;
        r.ingredienti = new List<string>(ids);
        EditorUtility.SetDirty(r);
    }

    // ------------------------------------------------------------------ PULIZIA
    static void Pulizia(Scene scene)
    {
        int tolti = 0;
        foreach (var go in scene.GetRootGameObjects())
        {
            bool vecchio = (go.name.StartsWith("Patata") && go.GetComponentInChildren<Ingrediente>(true) == null)
                           || go.name == "ZonaOlio" || go.name == "Friggitrice"
                           || (go.name == "Cliente" && go.GetComponent<ClienteNPC>() == null);
            if (vecchio) { Object.DestroyImmediate(go); tolti++; }
        }
        int mancanti = 0;
        foreach (var go in scene.GetRootGameObjects())
            foreach (var t in go.GetComponentsInChildren<Transform>(true))
                mancanti += GameObjectUtility.RemoveMonoBehavioursWithMissingScript(t.gameObject);

        const string playerPath = "Assets/Prefabs/Player.prefab";
        var root = PrefabUtility.LoadPrefabContents(playerPath);
        int mp = 0;
        foreach (var t in root.GetComponentsInChildren<Transform>(true))
            mp += GameObjectUtility.RemoveMonoBehavioursWithMissingScript(t.gameObject);
        if (mp > 0) PrefabUtility.SaveAsPrefabAsset(root, playerPath);
        PrefabUtility.UnloadPrefabContents(root);

        // prefab e ricette del vecchio sistema (patate fisiche, patatine della friggitrice)
        foreach (var p in new[] { "Assets/Prefabs/Patata.prefab", Dir + "/Piatto_Patatine.prefab", "Assets/Ricette/Patatine.asset" })
            if (AssetDatabase.LoadMainAssetAtPath(p) != null) { AssetDatabase.DeleteAsset(p); tolti++; }

        // voci vuote nella lista dei prefab di rete
        foreach (var g in AssetDatabase.FindAssets("t:NetworkPrefabsList"))
        {
            var list = AssetDatabase.LoadAssetAtPath<NetworkPrefabsList>(AssetDatabase.GUIDToAssetPath(g));
            if (list == null) continue;
            foreach (var np in list.PrefabList.Where(x => x == null || x.Prefab == null).ToList()) list.Remove(np);
            EditorUtility.SetDirty(list);
        }
        Debug.Log($"[SAGRA] Pulizia: {tolti} oggetti/asset vecchi tolti, {mancanti + mp} script mancanti rimossi.");
    }
}
