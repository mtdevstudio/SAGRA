// SPLASH / INTRO di SAGRA
//  - SAGRA > Togli splash Unity        : niente "Made with Unity" (Unity 6 lo permette anche in Personal);
//                                         al suo posto parte la nostra intro animata (IntroSplash.cs)
//  - SAGRA > Intro nell'editor (on-off) : per non vedersela a ogni Play mentre sviluppi
// Le immagini dell'intro stanno in Assets/Resources/Splash e vengono importate come Sprite senza compressione.
using UnityEditor;
using UnityEngine;

public static class SagraSplash
{
    const string ChiaveIntro = "SAGRA_IntroEditor";

    [MenuItem("SAGRA/Togli splash Unity")]
    public static void TogliSplash()
    {
        PlayerSettings.SplashScreen.show = false;
        PlayerSettings.SplashScreen.showUnityLogo = false;
        PlayerSettings.SplashScreen.logos = new PlayerSettings.SplashScreenLogo[0];
        AssetDatabase.SaveAssets();
        EditorUtility.DisplayDialog("SAGRA", "Splash di Unity tolto.\nAll'avvio del .exe parte la nostra intro (MTDEVSTUDIO → SAGRA).", "Top");
    }

    [MenuItem("SAGRA/Intro nell'editor (on-off)")]
    static void InverteIntro()
    {
        bool on = !EditorPrefs.GetBool(ChiaveIntro, true);
        EditorPrefs.SetBool(ChiaveIntro, on);
        Debug.Log("[SAGRA] Intro nell'editor: " + (on ? "ACCESA" : "SPENTA (nella build parte sempre)"));
    }

    [MenuItem("SAGRA/Intro nell'editor (on-off)", true)]
    static bool InverteIntroCheck()
    {
        Menu.SetChecked("SAGRA/Intro nell'editor (on-off)", EditorPrefs.GetBool(ChiaveIntro, true));
        return true;
    }
}

public class SagraImportSplash : AssetPostprocessor
{
    void OnPreprocessTexture()
    {
        if (!assetPath.Replace('\\', '/').StartsWith("Assets/Resources/Splash/")) return;
        var ti = (TextureImporter)assetImporter;
        ti.textureType = TextureImporterType.Sprite;
        ti.spriteImportMode = SpriteImportMode.Single;
        ti.mipmapEnabled = false;
        ti.alphaIsTransparency = true;
        ti.wrapMode = TextureWrapMode.Clamp;
        ti.textureCompression = TextureImporterCompression.Uncompressed;
        ti.maxTextureSize = 2048;
    }
}
