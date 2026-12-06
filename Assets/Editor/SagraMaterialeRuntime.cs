using UnityEditor;
using UnityEngine;

// Crea (una volta) Assets/Resources/SAGRA/MatRuntime.mat: il materiale URP usato dalle forme create da codice.
// Senza, nella build liquidi, fiamme e bolle escono viola.
public static class SagraMaterialeRuntime
{
    const string Path = "Assets/Resources/SAGRA/MatRuntime.mat";

    [InitializeOnLoadMethod]
    static void Controlla()
    {
        EditorApplication.delayCall += () =>
        {
            if (AssetDatabase.LoadAssetAtPath<Material>(Path) != null) return;
            var sh = Shader.Find("Universal Render Pipeline/Lit");
            if (sh == null) return;
            System.IO.Directory.CreateDirectory("Assets/Resources/SAGRA");
            var m = new Material(sh);
            m.SetFloat("_Smoothness", 0.3f);
            AssetDatabase.CreateAsset(m, Path);
            AssetDatabase.SaveAssets();
            Debug.Log("[SAGRA] Creato " + Path + " (materiale per le forme create da codice: niente piu' viola nella build)");
        };
    }
}
