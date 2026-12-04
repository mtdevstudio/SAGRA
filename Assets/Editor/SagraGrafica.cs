// Assets/Editor/SagraGrafica.cs
// Menu  SAGRA > Migliora grafica  (con la scena Borgo aperta)
//
// Sistema in un colpo le cose che rendono la mappa "brutta" in Unity
// rispetto al render di Blender:
//  1. normal map importate come immagini normali -> luce sbagliata, pietre bluastre
//  2. smoothness 0.5 su tutto -> pietre e legno sembrano bagnati/plastica
//  3. antialiasing spento (MSAA 1x) -> bordi seghettati
//  4. niente post-processing (tonemapping, bloom, colore)
//  5. luce e ambiente di default, ombre corte, niente foschia sulle montagne
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;

public static class SagraGrafica
{
    const string ModelsDir = "Assets/Models/Sagra";
    const string PlayerPrefab = "Assets/Prefabs/Player.prefab";
    const string VolumePath = "Assets/Settings/BorgoVolume.asset";

    [MenuItem("SAGRA/Migliora grafica")]
    public static void Run()
    {
        int normals = FixNormalTextures();
        int mats = FixMaterials();
        FixPipeline();
        FixVolume();
        FixLighting();
        bool cam = FixPlayerCamera();

        EditorSceneManager.MarkSceneDirty(SceneManager.GetActiveScene());
        EditorSceneManager.SaveOpenScenes();
        AssetDatabase.SaveAssets();
        Debug.Log($"[SAGRA] Grafica: {normals} normal map, {mats} materiali, MSAA 4x, ombre 90 m, " +
                  $"post-processing {(cam ? "attivo sulla camera del Player" : "-> ATTENZIONE: camera del Player non trovata")}");
    }

    // 1. normal map: devono essere di tipo "Normal map" o Unity le legge come colori
    static int FixNormalTextures()
    {
        int n = 0;
        foreach (var g in AssetDatabase.FindAssets("_Normal t:Texture2D", new[] { ModelsDir }))
        {
            var path = AssetDatabase.GUIDToAssetPath(g);
            if (AssetImporter.GetAtPath(path) is TextureImporter ti && ti.textureType != TextureImporterType.NormalMap)
            {
                ti.textureType = TextureImporterType.NormalMap;
                ti.SaveAndReimport();
                n++;
            }
        }
        return n;
    }

    // 2. materiali del kit: opachi (non bagnati) e con la loro normal map
    static int FixMaterials()
    {
        int n = 0;
        foreach (var g in AssetDatabase.FindAssets("t:Material", new[] { ModelsDir }))
        {
            var m = AssetDatabase.LoadAssetAtPath<Material>(AssetDatabase.GUIDToAssetPath(g));
            if (m == null || !m.HasProperty("_Smoothness")) continue;
            string name = m.name;
            if (name.StartsWith("MI_WindowGlass")) continue;          // i vetri restano lucidi

            m.SetFloat("_Smoothness", name.StartsWith("Acqua") ? 0.9f : 0.12f);
            if (m.HasProperty("_Metallic") && !name.StartsWith("MI_MetalOrnaments")) m.SetFloat("_Metallic", 0f);

            if (name.StartsWith("MI_"))
            {
                // MI_UnevenBrick.003 -> T_UnevenBrick_Normal
                string baseName = name.Substring(3);
                int dot = baseName.IndexOf('.');
                if (dot >= 0) baseName = baseName.Substring(0, dot);
                if (baseName.EndsWith("_Wear")) baseName = baseName.Substring(0, baseName.Length - 5);
                var nrm = AssetDatabase.LoadAssetAtPath<Texture2D>($"{ModelsDir}/T_{baseName}_Normal.png");
                if (nrm != null && m.HasProperty("_BumpMap"))
                {
                    m.SetTexture("_BumpMap", nrm);
                    m.SetFloat("_BumpScale", 1f);
                    m.EnableKeyword("_NORMALMAP");
                }
            }
            EditorUtility.SetDirty(m);
            n++;
        }
        return n;
    }

    // 3. pipeline URP: antialiasing e ombre
    static void FixPipeline()
    {
        var rp = QualitySettings.renderPipeline != null ? QualitySettings.renderPipeline : GraphicsSettings.defaultRenderPipeline;
        if (rp == null) return;
        var so = new SerializedObject(rp);
        void SetInt(string p, int v) { var x = so.FindProperty(p); if (x != null) x.intValue = v; }
        void SetFloat(string p, float v) { var x = so.FindProperty(p); if (x != null) x.floatValue = v; }
        void SetBool(string p, bool v) { var x = so.FindProperty(p); if (x != null) x.boolValue = v; }
        SetInt("m_MSAA", 4);
        SetFloat("m_ShadowDistance", 90f);
        SetInt("m_MainLightShadowmapResolution", 4096);
        SetBool("m_SoftShadowsSupported", true);
        SetBool("m_SupportsHDR", true);
        so.ApplyModifiedProperties();
        EditorUtility.SetDirty(rp);
    }

    // 4. post-processing: tonemapping + bloom leggero + colore + vignetta
    static void FixVolume()
    {
        var profile = AssetDatabase.LoadAssetAtPath<VolumeProfile>(VolumePath);
        if (profile == null)
        {
            profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, VolumePath);
        }
        T Get<T>() where T : VolumeComponent
        {
            if (!profile.TryGet(out T c))
            {
                c = profile.Add<T>(true);
                c.name = typeof(T).Name;
                AssetDatabase.AddObjectToAsset(c, profile);
            }
            c.active = true;
            return c;
        }
        var tm = Get<Tonemapping>();      tm.mode.Override(TonemappingMode.Neutral);
        var bl = Get<Bloom>();            bl.intensity.Override(0.25f); bl.threshold.Override(1.0f); bl.scatter.Override(0.6f);
        var ca = Get<ColorAdjustments>(); ca.postExposure.Override(0.3f); ca.contrast.Override(12f); ca.saturation.Override(14f);
        var vg = Get<Vignette>();         vg.intensity.Override(0.2f); vg.smoothness.Override(0.4f);
        EditorUtility.SetDirty(profile);

        Volume vol = null;
        foreach (var v in Object.FindObjectsByType<Volume>(FindObjectsSortMode.None))
            if (v.isGlobal) { vol = v; break; }
        if (vol == null)
        {
            var go = new GameObject("Global Volume");
            vol = go.AddComponent<Volume>();
            vol.isGlobal = true;
        }
        vol.sharedProfile = profile;
        vol.priority = 10;
    }

    // 5. sole, ambiente, foschia
    static void FixLighting()
    {
        foreach (var l in Object.FindObjectsByType<Light>(FindObjectsSortMode.None))
        {
            if (l.type != LightType.Directional) continue;
            l.intensity = 1.8f;
            l.color = new Color(1f, 0.94f, 0.85f);
            l.shadows = LightShadows.Soft;
            l.shadowStrength = 0.85f;
            l.transform.rotation = Quaternion.Euler(48f, -35f, 0f);
            EditorUtility.SetDirty(l);
        }
        RenderSettings.ambientMode = AmbientMode.Skybox;
        RenderSettings.ambientIntensity = 1.1f;
        RenderSettings.fog = true;                       // foschia: montagne lontane e morbide
        RenderSettings.fogMode = FogMode.Linear;
        RenderSettings.fogColor = new Color(0.74f, 0.82f, 0.9f);
        RenderSettings.fogStartDistance = 80f;
        RenderSettings.fogEndDistance = 480f;
        DynamicGI.UpdateEnvironment();
    }

    // post-processing va acceso anche sulla camera, altrimenti il Volume non si vede
    static bool FixPlayerCamera()
    {
        bool found = false;
        if (AssetDatabase.LoadAssetAtPath<GameObject>(PlayerPrefab) != null)
        {
            var root = PrefabUtility.LoadPrefabContents(PlayerPrefab);
            foreach (var cam in root.GetComponentsInChildren<Camera>(true))
            {
                var data = cam.GetUniversalAdditionalCameraData();
                data.renderPostProcessing = true;
                cam.allowMSAA = true;
                cam.allowHDR = true;
                cam.farClipPlane = Mathf.Max(cam.farClipPlane, 800f);   // per vedere le montagne
                found = true;
            }
            PrefabUtility.SaveAsPrefabAsset(root, PlayerPrefab);
            PrefabUtility.UnloadPrefabContents(root);
        }
        foreach (var cam in Object.FindObjectsByType<Camera>(FindObjectsSortMode.None))
        {
            cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
            cam.farClipPlane = Mathf.Max(cam.farClipPlane, 800f);
            found = true;
        }
        return found;
    }
}
