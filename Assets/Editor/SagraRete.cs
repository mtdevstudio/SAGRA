// SAGRA > Sistema rete
// Mette TUTTI i prefab con NetworkObject (giocatore, ingredienti, piatti, clienti) in DefaultNetworkPrefabs,
// collega quella lista al NetworkManager della scena aperta e salva tutto su disco.
// Serve perche' il secondo giocatore (o il Player 2 del Multiplayer Play Mode) legge i file dal disco:
// se un prefab non e' nella lista salvata, lui non riesce a crearlo e non vede/usa patate, piatti, clienti.
using System.Linq;
using Unity.Netcode;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class SagraRete
{
    const string PathLista = "Assets/DefaultNetworkPrefabs.asset";

    [MenuItem("SAGRA/Sistema rete")]
    public static void Sistema()
    {
        var lista = AssetDatabase.LoadAssetAtPath<NetworkPrefabsList>(PathLista);
        if (lista == null)
        {
            lista = ScriptableObject.CreateInstance<NetworkPrefabsList>();
            AssetDatabase.CreateAsset(lista, PathLista);
        }

        int aggiunti = 0;
        foreach (var g in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/Prefabs" }))
        {
            var path = AssetDatabase.GUIDToAssetPath(g);
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null || pf.GetComponent<NetworkObject>() == null) continue;
            if (lista.PrefabList.Any(np => np.Prefab == pf)) continue;
            lista.Add(new NetworkPrefab { Prefab = pf });
            aggiunti++;
        }
        EditorUtility.SetDirty(lista);

        // il NetworkManager della scena deve usare questa lista (prima era vuota)
        var nm = Object.FindFirstObjectByType<NetworkManager>();
        if (nm != null)
        {
            var liste = nm.NetworkConfig.Prefabs.NetworkPrefabsLists;
            if (!liste.Contains(lista)) { liste.Add(lista); EditorUtility.SetDirty(nm); }
            EditorSceneManager.MarkSceneDirty(nm.gameObject.scene);
            EditorSceneManager.SaveScene(nm.gameObject.scene);
        }

        AssetDatabase.SaveAssets();
        Debug.Log($"[SAGRA] Rete sistemata: {lista.PrefabList.Count} prefab in lista ({aggiunti} nuovi), NetworkManager collegato, tutto salvato.");
    }
}
