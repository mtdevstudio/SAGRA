// Assets/Editor/SagraMontaPersonaggi.cs
// Personaggi di Daniele + animazioni KayKit.
//
//  1) IMPORT AUTOMATICO: ogni FBX dentro Assets/Models/Characters viene importato come rig "Generic"
//     (scheletro Rig_Medium); in SAGRA_Animazioni.fbx le camminate/idle/corse vanno in loop.
//  2) Menu  SAGRA > Monta personaggi  (con la scena Borgo aperta):
//     - crea l'Animator Controller (Velocita -> idle/camminata/corsa, trigger Prendi/Lancia/Contento/Arrabbiato)
//     - crea un prefab cliente per ogni personaggio med_cl_* e med_np_servitore e li da' al GestoreClienti
//     - da' ai giocatori un corpo animato (med_pg_*: fornaio, oste, garzone, massaia)
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Unity.Netcode;
using Unity.Netcode.Components;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public class SagraImportPersonaggi : AssetPostprocessor
{
    const string Cartella = "Assets/Models/Characters/";
    public override uint GetVersion() => 3; // cambiato = Unity reimporta i personaggi

    void OnPreprocessModel()
    {
        if (!assetPath.StartsWith(Cartella)) return;
        var mi = (ModelImporter)assetImporter;
        mi.animationType = ModelImporterAnimationType.Generic;
        mi.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
        mi.importCameras = false;
        mi.importLights = false;
        mi.importAnimation = assetPath.Contains("SAGRA_Animazioni");
    }

    void OnPreprocessAnimation()
    {
        if (!assetPath.StartsWith(Cartella) || !assetPath.Contains("SAGRA_Animazioni")) return;
        var mi = (ModelImporter)assetImporter;
        var clips = mi.defaultClipAnimations;
        foreach (var c in clips)
        {
            string n = c.name.Contains("|") ? c.name.Substring(c.name.LastIndexOf('|') + 1) : c.name;
            c.name = n;
            c.loopTime = n.StartsWith("Idle") || n.StartsWith("Walking") || n.StartsWith("Running") || n == "Jump_Idle";
            c.lockRootRotation = c.lockRootHeightY = c.lockRootPositionXZ = true;
        }
        mi.clipAnimations = clips;
    }

    // sicurezza: le animazioni non devono mai spostare/ruotare la radice del modello
    void OnPostprocessAnimation(GameObject root, AnimationClip clip)
    {
        if (!assetPath.Contains("SAGRA_Animazioni")) return;
        foreach (var b in AnimationUtility.GetCurveBindings(clip))
        {
            // Via le curve del nodo radice e dell'oggetto armatura (Rig_Medium):
            // Blender le esporta con una rotazione diversa dal modello e il personaggio si sdraia.
            if (string.IsNullOrEmpty(b.path) || b.path == "Rig_Medium")
                AnimationUtility.SetEditorCurve(clip, b, null);
        }
    }
}

public static class SagraMontaPersonaggi
{
    const string DirPers = "Assets/Models/Characters/Medioevo";
    const string FileAnim = "Assets/Models/Characters/Animazioni/SAGRA_Animazioni.fbx";
    const string DirPrefab = "Assets/Prefabs/Cucina";
    const string PathController = "Assets/Resources/SAGRA/Personaggio.controller";   // in Resources: il gioco lo trova sempre
    const string PathControllerVecchio = "Assets/Models/Characters/Animazioni/Personaggio.controller";
    const float Scala = 0.8f;

    [MenuItem("SAGRA/Monta personaggi")]
    static void Monta()
    {
        var scene = SceneManager.GetActiveScene();
        if (scene.name != "Borgo") { EditorUtility.DisplayDialog("SAGRA", "Apri prima la scena Borgo.", "OK"); return; }

        // reimporta i personaggi con le impostazioni giuste (rig Generic, animazioni in loop)
        foreach (var g in AssetDatabase.FindAssets("t:Model", new[] { "Assets/Models/Characters" }))
            AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(g), ImportAssetOptions.ForceUpdate);

        var ctrl = CreaController();
        if (ctrl == null) return;

        // ---- clienti: un prefab per personaggio
        var clienti = new List<GameObject>();
        foreach (var nome in new[] { "med_cl_contadino_01", "med_cl_frate_01", "med_cl_mercante_01", "med_np_servitore_01" })
        {
            var modello = AssetDatabase.LoadAssetAtPath<GameObject>($"{DirPers}/{nome}.fbx");
            if (modello == null) { Debug.LogWarning("[SAGRA] manca " + nome); continue; }
            var pf = PrefabCliente(nome, modello, ctrl);
            if (pf != null) clienti.Add(pf);
        }
        var gc = Object.FindAnyObjectByType<GestoreClienti>();
        if (gc != null)
        {
            gc.prefabClienti = clienti;
            EditorUtility.SetDirty(gc);
        }
        else Debug.LogWarning("[SAGRA] Nessun GestoreClienti in scena: lancia prima SAGRA > Monta clienti");

        // ---- giocatori: corpo animato
        var pgs = new List<GameObject>();
        foreach (var nome in new[] { "med_pg_fornaio_01", "med_pg_oste_01", "med_pg_garzone_01", "med_pg_massaia_01" })
        {
            var m = AssetDatabase.LoadAssetAtPath<GameObject>($"{DirPers}/{nome}.fbx");
            if (m != null) pgs.Add(m);
        }
        const string playerPath = "Assets/Prefabs/Player.prefab";
        var root = PrefabUtility.LoadPrefabContents(playerPath);
        // via il vecchio modello statico del cuoco (Garzone.fbx dei primi weekend): ora il corpo lo crea CorpoGiocatore
        foreach (Transform figlio in root.GetComponentsInChildren<Transform>(true))
            if (figlio != null && figlio != root.transform && figlio.name == "Garzone")
                Object.DestroyImmediate(figlio.gameObject);
        var corpo = root.GetComponent<CorpoGiocatore>();
        if (corpo == null) corpo = root.AddComponent<CorpoGiocatore>();
        corpo.personaggi = pgs;
        corpo.animazioni = ctrl;
        corpo.scala = Scala;
        var cc = root.GetComponent<CharacterController>();
        corpo.piediY = cc != null ? cc.center.y - cc.height / 2f : -1f;
        PrefabUtility.SaveAsPrefabAsset(root, playerPath);
        PrefabUtility.UnloadPrefabContents(root);

        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        AssetDatabase.SaveAssets();
        SagraRete.Sistema();
        Debug.Log($"[SAGRA] Personaggi montati: {clienti.Count} tipi di cliente, {pgs.Count} personaggi giocabili.");
    }

    internal static GameObject PrefabCliente(string nome, GameObject modello, RuntimeAnimatorController ctrl)
    {
        string corto = nome.Replace("med_cl_", "").Replace("med_np_", "").Replace("_01", "");
        string path = $"{DirPrefab}/Cliente_{char.ToUpper(corto[0]) + corto.Substring(1)}.prefab";
        var root = new GameObject(Path.GetFileNameWithoutExtension(path));
        var vis = new GameObject("Modello").transform;
        vis.SetParent(root.transform, false);
        var inst = (GameObject)PrefabUtility.InstantiatePrefab(modello);
        inst.transform.SetParent(vis, false);
        inst.transform.localScale = Vector3.one * Scala;
        foreach (var c in inst.GetComponentsInChildren<Collider>(true)) Object.DestroyImmediate(c);
        var anim = inst.GetComponent<Animator>();
        if (anim == null) anim = inst.AddComponent<Animator>();
        anim.runtimeAnimatorController = ctrl;
        anim.applyRootMotion = false;
        var cap = root.AddComponent<CapsuleCollider>();
        cap.center = new Vector3(0, 0.9f, 0); cap.height = 1.8f; cap.radius = 0.35f;
        root.AddComponent<NetworkObject>();
        root.AddComponent<NetworkTransform>();
        root.AddComponent<ClienteNPC>();
        var pf = PrefabUtility.SaveAsPrefabAsset(root, path);
        Object.DestroyImmediate(root);
        Registra(pf);
        return pf;
    }

    static AnimatorController CreaController()
    {
        var clips = AssetDatabase.LoadAllAssetsAtPath(FileAnim).OfType<AnimationClip>()
                    .Where(c => !c.name.StartsWith("__preview__")).ToList();
        if (clips.Count == 0)
        {
            EditorUtility.DisplayDialog("SAGRA", "Non trovo le animazioni in " + FileAnim, "OK");
            return null;
        }
        AnimationClip C(string n) => clips.FirstOrDefault(c => c.name == n || c.name.EndsWith("|" + n));

        // mai cancellarlo e ricrearlo: cambierebbe identita' e i prefab resterebbero agganciati a quello vecchio
        Directory.CreateDirectory("Assets/Resources/SAGRA");
        if (AssetDatabase.LoadAssetAtPath<AnimatorController>(PathControllerVecchio) != null &&
            AssetDatabase.LoadAssetAtPath<AnimatorController>(PathController) == null)
            AssetDatabase.MoveAsset(PathControllerVecchio, PathController);
        var esistente = AssetDatabase.LoadAssetAtPath<AnimatorController>(PathController);
        if (esistente != null && esistente.layers.Length > 0 && esistente.layers[0].stateMachine.states.Length > 0)
            return esistente;
        AssetDatabase.Refresh();
        var ctrl = AnimatorController.CreateAnimatorControllerAtPath(PathController);
        ctrl.AddParameter("Velocita", AnimatorControllerParameterType.Float);
        var sm = ctrl.layers[0].stateMachine;

        var loc = ctrl.CreateBlendTreeInController("Locomozione", out var albero, 0);
        albero.blendType = BlendTreeType.Simple1D;
        albero.blendParameter = "Velocita";
        albero.useAutomaticThresholds = false;
        albero.AddChild(C("Idle_A"), 0f);
        albero.AddChild(C("Walking_A"), 1.8f);
        albero.AddChild(C("Running_A"), 5f);
        sm.defaultState = loc;

        void Azione(string trigger, string clip)
        {
            var c = C(clip);
            if (c == null) return;
            ctrl.AddParameter(trigger, AnimatorControllerParameterType.Trigger);
            var st = sm.AddState(trigger);
            st.motion = c;
            var t = sm.AddAnyStateTransition(st);
            t.AddCondition(AnimatorConditionMode.If, 0, trigger);
            t.duration = 0.1f;
            t.canTransitionToSelf = false;
            var back = st.AddTransition(loc);
            back.hasExitTime = true;
            back.exitTime = 0.85f;
            back.duration = 0.2f;
        }
        Azione("Prendi", "PickUp");
        Azione("Lancia", "Throw");
        Azione("Interagisci", "Interact");
        Azione("Contento", "Interact");
        Azione("Arrabbiato", "Hit_B");
        AssetDatabase.SaveAssets();
        return ctrl;
    }

    static void Registra(GameObject pf)
    {
        foreach (var g in AssetDatabase.FindAssets("t:NetworkPrefabsList"))
        {
            var list = AssetDatabase.LoadAssetAtPath<NetworkPrefabsList>(AssetDatabase.GUIDToAssetPath(g));
            if (list == null) continue;
            foreach (var np in list.PrefabList) if (np.Prefab == pf) return;
            list.Add(new NetworkPrefab { Prefab = pf });
            EditorUtility.SetDirty(list);
            return;
        }
    }
}
