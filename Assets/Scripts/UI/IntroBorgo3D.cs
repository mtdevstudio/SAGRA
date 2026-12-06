using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;

// SECONDA PARTE DELL'INTRO, IN 3D NEL BORGO (la lancia IntroSplash dopo il logo MTDEVSTUDIO)
//  - e' notte: la telecamera vola dall'alto giu' per la strada fino alla piazza
//  - le lanterne si accendono una dopo l'altra mentre passa
//  - le lettere S-A-G-R-A cadono giganti davanti alla bancarella... l'ultima A cade storta
//  - arriva il garzone di corsa, le tira una manata e la A si raddrizza (coriandoli)
// Tutto si crea e si distrugge da solo: alla fine rimette luce, nebbia e UI come prima.
public class IntroBorgo3D : MonoBehaviour
{
    // ------------------------------------------------------------ tempi (secondi dall'inizio di questa parte)
    const float VOLO = 4.3f;
    const float T_LETTERE = 3.9f;
    const float T_CORSA = 5.55f;
    const float T_FINE = 10.2f;
    public const float T_SOTTOTITOLO = 8.3f;

    public float T => Time.unscaledTime - t0;
    public bool Finito => T > T_FINE;

    // ------------------------------------------------------------ dove
    static readonly Vector3 ORIGINE = new Vector3(0.8f, 0f, 10.6f);    // base delle lettere, davanti alla bancarella
    static readonly Vector3[] PERCORSO =
    {
        new Vector3(0f, 44f, 92f), new Vector3(0f, 17f, 50f), new Vector3(0.8f, 3.8f, 27f), new Vector3(0.8f, 2.05f, 18.6f)
    };
    static readonly Vector3 GUARDA_DA = new Vector3(0f, 2f, 14f), GUARDA_A = new Vector3(0.8f, 1.15f, 10.6f);

    // layout lettere (pixel del disegno del logo) -> stesso di IntroSplash
    static readonly float[] LX = { -675.5f, -357.1f, -15.3f, 309.5f, 643.2f };
    static readonly Vector2[] PIV = { new Vector2(0.4685f, 0.5566f), new Vector2(0.4724f, 0.5566f), new Vector2(0.4765f, 0.5566f), new Vector2(0.4496f, 0.559f), new Vector2(0.4724f, 0.5566f) };
    const float K = 0.0029f;         // metri per pixel del logo (lettere alte ~1,3 m)
    const float META_LETTERA = 182f; // pixel dal centro della lettera al suo piede
    const float STORTA = -34f;       // di quanto si inclina la A

    static readonly Color[] COLORI =
    {
        new Color(0.95f, 0.25f, 0.2f), new Color(1f, 0.78f, 0.22f), new Color(0.25f, 0.5f, 0.85f),
        new Color(0.45f, 0.85f, 0.35f), new Color(1f, 0.93f, 0.78f)
    };

    IntroSplash intro;
    float t0;
    Camera cam;
    float scossa;

    // lettere
    Transform gruppo;
    readonly Transform[] lettere = new Transform[5];
    readonly bool[] atterrata = new bool[5];
    bool aInclinata, aSistemata;
    float tColpo = -1f;

    // festone
    LineRenderer corda;
    readonly List<Transform> bandiere = new List<Transform>();
    readonly bool[] bandieraFatta = new bool[11];
    Transform paloS, paloD;

    // lanterne
    class Lanterna { public Light luce; public Transform alone, nucleo; public float accensione; public bool suonata; public float seme; }
    readonly List<Lanterna> lanterne = new List<Lanterna>();
    readonly List<Transform> billboard = new List<Transform>();

    // garzone
    Transform garzone;
    Animator anim;
    bool lancioFatto, contentoFatto;
    Vector3 partenza, arrivo;

    // coriandoli
    class Coriandolo { public Transform tr; public SpriteRenderer sr; public Vector3 v; public float vita, fase, rot, vrot; }
    readonly List<Coriandolo> coriandoli = new List<Coriandolo>();

    // cose da rimettere a posto
    Light sole; float soleInt, soleOmbra; Color soleCol;
    AmbientMode ambMode; Color ambLuce, ambCielo, ambEquatore, ambTerra; float ambInt;
    bool nebbia; Color nebbiaCol; float nebbiaInizio, nebbiaFine; FogMode nebbiaModo;
    readonly List<Canvas> canvasSpenti = new List<Canvas>();

    static Sprite bianco;
    Material matSprite;

    // ================================================================ AVVIO
    public static IntroBorgo3D Prova(IntroSplash intro)
    {
        if (FindAnyObjectByType<NetworkManager>() == null) return null;     // solo nella scena di gioco (Borgo)
        if (IntroSplash.Carica("sagra_0") == null) return null;
        var b = new GameObject("IntroBorgo3D").AddComponent<IntroBorgo3D>();
        b.intro = intro;
        b.Prepara();
        return b;
    }

    void Prepara()
    {
        t0 = Time.unscaledTime;
        if (bianco == null) bianco = Sprite.Create(Texture2D.whiteTexture, new Rect(0, 0, 4, 4), new Vector2(0.5f, 0.5f), 4f);

        Notte();
        SpegniUI();

        // telecamera dell'intro (sopra a quella del menu)
        var cgo = new GameObject("CameraIntro");
        cgo.transform.SetParent(transform, false);
        cam = cgo.AddComponent<Camera>();
        cam.depth = 50;
        cam.fieldOfView = 55f;
        cam.nearClipPlane = 0.1f;
        cam.farClipPlane = 1500f;
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = new Color(0.02f, 0.03f, 0.07f);
        cam.GetUniversalAdditionalCameraData().renderPostProcessing = true;
        PosizionaCamera(0f);

        // materiale degli sprite (quello di default, sempre incluso nella build)
        var tmp = new GameObject("tmp").AddComponent<SpriteRenderer>();
        matSprite = tmp.sharedMaterial;
        Destroy(tmp.gameObject);

        CreaCielo();
        CreaLanterne();
        CreaLettere();
        CreaFestone();
        CreaGarzone();
        CreaGrilli();
    }

    // ================================================================ NOTTE
    void Notte()
    {
        sole = RenderSettings.sun;
        if (sole == null)
            foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
                if (l.type == LightType.Directional) { sole = l; break; }
        if (sole != null)
        {
            soleInt = sole.intensity; soleCol = sole.color; soleOmbra = sole.shadowStrength;
            sole.intensity = soleInt * 0.16f;
            sole.color = new Color(0.55f, 0.65f, 1f);
            sole.shadowStrength = 0.6f;
        }
        ambMode = RenderSettings.ambientMode; ambLuce = RenderSettings.ambientLight; ambInt = RenderSettings.ambientIntensity;
        ambCielo = RenderSettings.ambientSkyColor; ambEquatore = RenderSettings.ambientEquatorColor; ambTerra = RenderSettings.ambientGroundColor;
        RenderSettings.ambientMode = AmbientMode.Trilight;
        RenderSettings.ambientSkyColor = new Color(0.12f, 0.14f, 0.26f);
        RenderSettings.ambientEquatorColor = new Color(0.07f, 0.07f, 0.12f);
        RenderSettings.ambientGroundColor = new Color(0.03f, 0.03f, 0.04f);

        nebbia = RenderSettings.fog; nebbiaCol = RenderSettings.fogColor; nebbiaModo = RenderSettings.fogMode;
        nebbiaInizio = RenderSettings.fogStartDistance; nebbiaFine = RenderSettings.fogEndDistance;
        RenderSettings.fog = true;
        RenderSettings.fogMode = FogMode.Linear;
        RenderSettings.fogColor = new Color(0.025f, 0.035f, 0.075f);
        RenderSettings.fogStartDistance = 30f;
        RenderSettings.fogEndDistance = 260f;
    }

    void SpegniUI()
    {
        foreach (var c in FindObjectsByType<Canvas>(FindObjectsSortMode.None))
        {
            if (!c.enabled || !c.isRootCanvas || c.renderMode == RenderMode.WorldSpace) continue;
            if (intro != null && c.gameObject == intro.gameObject) continue;
            c.enabled = false;
            canvasSpenti.Add(c);
        }
    }

    // chiamata da IntroSplash quando lo schermo e' tutto nero
    public void Chiudi()
    {
        if (sole != null) { sole.intensity = soleInt; sole.color = soleCol; sole.shadowStrength = soleOmbra; }
        RenderSettings.ambientMode = ambMode; RenderSettings.ambientLight = ambLuce; RenderSettings.ambientIntensity = ambInt;
        RenderSettings.ambientSkyColor = ambCielo; RenderSettings.ambientEquatorColor = ambEquatore; RenderSettings.ambientGroundColor = ambTerra;
        RenderSettings.fog = nebbia; RenderSettings.fogColor = nebbiaCol; RenderSettings.fogMode = nebbiaModo;
        RenderSettings.fogStartDistance = nebbiaInizio; RenderSettings.fogEndDistance = nebbiaFine;
        foreach (var c in canvasSpenti) if (c != null) c.enabled = true;
        Destroy(gameObject);
    }

    void OnDestroy()
    {
        // se la scena si chiude a meta' intro, rimetto comunque la luce
        if (sole != null && sole.intensity < soleInt * 0.5f) { sole.intensity = soleInt; sole.color = soleCol; }
    }

    // ================================================================ COSTRUZIONE
    SpriteRenderer NuovoSprite(Transform parent, string nome, Sprite sp, Color col)
    {
        var go = new GameObject(nome);
        go.transform.SetParent(parent, false);
        var sr = go.AddComponent<SpriteRenderer>();
        sr.sprite = sp; sr.color = col;
        if (matSprite != null) sr.sharedMaterial = matSprite;
        sr.shadowCastingMode = ShadowCastingMode.Off;
        sr.receiveShadows = false;
        return sr;
    }

    void CreaCielo()
    {
        var cielo = new GameObject("Cielo").transform;
        cielo.SetParent(transform, false);
        var glow = IntroSplash.Carica("bagliore");
        var rnd = new System.Random(3);
        for (int i = 0; i < 220; i++)
        {
            // stelle su una cupola lontana, soprattutto davanti alla telecamera (verso -z)
            float az = (float)(rnd.NextDouble() * Mathf.PI * 2.0);
            float el = Mathf.Lerp(0.12f, 1.35f, Mathf.Pow((float)rnd.NextDouble(), 0.7f));
            var dir = new Vector3(Mathf.Cos(el) * Mathf.Sin(az), Mathf.Sin(el), Mathf.Cos(el) * Mathf.Cos(az));
            var s = NuovoSprite(cielo, "Stella", glow, new Color(0.85f, 0.9f, 1f, Mathf.Lerp(0.35f, 1f, (float)rnd.NextDouble())));
            s.transform.position = dir * 420f;
            s.transform.localScale = Vector3.one * Mathf.Lerp(0.25f, 0.8f, (float)rnd.NextDouble());
            billboard.Add(s.transform);
        }
        var luna = NuovoSprite(cielo, "Luna", glow, new Color(0.8f, 0.86f, 1f, 0.9f));
        luna.transform.position = new Vector3(-110f, 150f, -330f);
        luna.transform.localScale = Vector3.one * 9f;
        billboard.Add(luna.transform);
        var disco = NuovoSprite(cielo, "LunaDisco", glow, new Color(1f, 1f, 1f, 1f));
        disco.transform.position = new Vector3(-110f, 150f, -329f);
        disco.transform.localScale = Vector3.one * 3.2f;
        billboard.Add(disco.transform);
    }

    void CreaLanterne()
    {
        var pos = new List<Vector3>();
        for (int i = 0; i < 8; i++)
        {
            float z = 58f - i * 6f;
            pos.Add(new Vector3(i % 2 == 0 ? 3.0f : -3.0f, 3.1f, z));
            pos.Add(new Vector3(i % 2 == 0 ? -3.0f : 3.0f, 3.1f, z - 3f));
        }
        pos.Add(new Vector3(-2.8f, 2.9f, 12.2f));
        pos.Add(new Vector3(4.4f, 2.9f, 12.2f));
        var glow = IntroSplash.Carica("bagliore");
        var radiceL = new GameObject("Lanterne").transform;
        radiceL.SetParent(transform, false);
        for (int i = 0; i < pos.Count; i++)
        {
            var go = new GameObject("Lanterna");
            go.transform.SetParent(radiceL, false);
            go.transform.position = pos[i];
            var l = go.AddComponent<Light>();
            l.type = LightType.Point;
            l.color = new Color(1f, 0.62f, 0.3f);
            l.range = 8.5f;
            l.intensity = 0f;
            l.shadows = LightShadows.None;
            var alone = NuovoSprite(go.transform, "Alone", glow, new Color(1f, 0.6f, 0.25f, 0f));
            alone.transform.localScale = Vector3.one * 0.38f;
            var nucleo = NuovoSprite(go.transform, "Fiamma", glow, new Color(1f, 0.92f, 0.7f, 0f));
            nucleo.transform.localScale = Vector3.one * 0.08f;
            billboard.Add(alone.transform); billboard.Add(nucleo.transform);
            lanterne.Add(new Lanterna
            {
                luce = l, alone = alone.transform, nucleo = nucleo.transform,
                accensione = 0.45f + i * 0.21f, seme = i * 1.7f
            });
        }
    }

    void CreaLettere()
    {
        gruppo = new GameObject("LettereSAGRA").transform;
        gruppo.SetParent(transform, false);
        gruppo.position = ORIGINE;
        gruppo.rotation = Quaternion.Euler(0f, 180f, 0f); // la "destra" del gruppo e' la destra della telecamera

        for (int i = 0; i < 5; i++)
        {
            var sp = IntroSplash.Carica("sagra_" + i);
            var piede = new GameObject("Lettera" + i).transform;
            piede.SetParent(gruppo, false);
            piede.localPosition = new Vector3(LX[i] * K, 30f, 0f);
            if (sp != null)
            {
                float w = sp.rect.width, h = sp.rect.height;
                var s = NuovoSprite(piede, "Sprite", sp, Color.white);
                s.transform.localPosition = new Vector3((0.5f - PIV[i].x) * w * K, ((0.5f - PIV[i].y) * h + META_LETTERA) * K, 0f);
                s.transform.localScale = Vector3.one * (K * sp.pixelsPerUnit);
            }
            lettere[i] = piede;
        }

        // luce calda davanti alle lettere
        var lg = new GameObject("LuceInsegna");
        lg.transform.SetParent(transform, false);
        lg.transform.position = ORIGINE + new Vector3(0f, 2.6f, 2.2f);
        var luce = lg.AddComponent<Light>();
        luce.type = LightType.Point; luce.color = new Color(1f, 0.7f, 0.4f); luce.range = 9f; luce.intensity = 0f;
        luceInsegna = luce;
    }
    Light luceInsegna;

    Vector3 PuntoCorda(float u, float t)
    {
        float x = Mathf.Lerp(-900f, 900f, u) * K;
        float y = (447f + META_LETTERA - 95f * Mathf.Sin(Mathf.PI * u)) * K + Mathf.Sin(t * 1.3f) * 0.03f * Mathf.Sin(Mathf.PI * u);
        return new Vector3(x, y, 0.05f);
    }

    void CreaFestone()
    {
        var go = new GameObject("Corda");
        go.transform.SetParent(gruppo, false);
        corda = go.AddComponent<LineRenderer>();
        corda.useWorldSpace = false;
        corda.positionCount = 0;
        corda.widthMultiplier = 0.035f;
        corda.sharedMaterial = matSprite;
        corda.startColor = corda.endColor = new Color(0.12f, 0.07f, 0.03f);
        corda.shadowCastingMode = ShadowCastingMode.Off;
        corda.numCapVertices = 2;

        // due pali di legno ai lati
        float hPalo = (447f + META_LETTERA) * K + 0.05f;
        paloS = NuovoSprite(gruppo, "PaloS", bianco, new Color(0.25f, 0.15f, 0.07f)).transform;
        paloD = NuovoSprite(gruppo, "PaloD", bianco, new Color(0.25f, 0.15f, 0.07f)).transform;
        foreach (var (p, u) in new[] { (paloS, 0f), (paloD, 1f) })
        {
            p.localPosition = new Vector3(Mathf.Lerp(-900f, 900f, u) * K, hPalo / 2f, 0.06f);
            p.localScale = new Vector3(0.07f, 0f, 1f);
        }

        var spBand = IntroSplash.Carica("bandierina");
        for (int i = 0; i < 11; i++)
        {
            var b = new GameObject("Bandierina").transform;
            b.SetParent(gruppo, false);
            if (spBand != null)
            {
                var s = NuovoSprite(b, "Sprite", spBand, COLORI[i % COLORI.Length]);
                float hh = spBand.rect.height / spBand.pixelsPerUnit;
                float sc = 0.24f / hh;
                s.transform.localScale = Vector3.one * sc;
                s.transform.localPosition = new Vector3(0f, -hh * sc / 2f, 0.04f);
            }
            b.localScale = Vector3.zero;
            bandiere.Add(b);
        }
    }

    void CreaGarzone()
    {
        var nm = NetworkManager.Singleton != null ? NetworkManager.Singleton : FindAnyObjectByType<NetworkManager>();
        var pp = nm != null && nm.NetworkConfig != null ? nm.NetworkConfig.PlayerPrefab : null;
        var corpo = pp != null ? pp.GetComponent<CorpoGiocatore>() : null;
        if (corpo == null || corpo.personaggi.Count == 0) return;
        var modello = corpo.personaggi[Mathf.Min(2, corpo.personaggi.Count - 1)]; // il garzone (bandana rossa)
        if (modello == null) return;

        float xA = LX[4] * K;
        partenza = gruppo.TransformPoint(new Vector3(xA + 8.5f, 0f, -0.7f));
        arrivo = gruppo.TransformPoint(new Vector3(xA + 0.78f, 0f, -0.55f));
        var go = Instantiate(modello, partenza, Quaternion.LookRotation(arrivo - partenza), transform);
        go.name = "Garzone";
        go.transform.localScale = Vector3.one * 0.8f;
        foreach (var c in go.GetComponentsInChildren<Collider>()) Destroy(c);
        anim = go.GetComponentInChildren<Animator>();
        if (anim == null) anim = go.AddComponent<Animator>();
        anim.runtimeAnimatorController = corpo.animazioni != null ? corpo.animazioni : Resources.Load<RuntimeAnimatorController>("SAGRA/Personaggio");
        anim.applyRootMotion = false;
        anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;
        garzone = go.transform;
        garzone.gameObject.SetActive(false);
    }

    void CreaGrilli()
    {
        // grilli nella notte (generati da codice)
        const int sr = 44100; float dur = 2.4f; int n = (int)(dur * sr);
        var d = new float[n];
        for (int i = 0; i < n; i++)
        {
            float x = i / (float)sr;
            float cicloA = x % 0.8f, cicloB = (x + 0.37f) % 1.1f;
            float a = cicloA < 0.18f ? Mathf.Abs(Mathf.Sin(cicloA / 0.18f * Mathf.PI * 3f)) : 0f;
            float b = cicloB < 0.15f ? Mathf.Abs(Mathf.Sin(cicloB / 0.15f * Mathf.PI * 3f)) : 0f;
            d[i] = (Mathf.Sin(2f * Mathf.PI * 4400f * x) * a + Mathf.Sin(2f * Mathf.PI * 3900f * x) * b * 0.7f) * 0.25f;
        }
        var clip = AudioClip.Create("grilli", n, 1, sr, false);
        clip.SetData(d, 0);
        grilli = gameObject.AddComponent<AudioSource>();
        grilli.clip = clip; grilli.loop = true; grilli.volume = 0f; grilli.spatialBlend = 0f;
        grilli.Play();
    }
    AudioSource grilli;

    // ================================================================ ANIMAZIONE
    void Update()
    {
        float t = T;
        float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);
        if (grilli != null) grilli.volume = Mathf.Clamp01(t / 1.5f) * 0.12f;

        AnimaLanterne(t);
        AnimaLettere(t);
        AnimaFestone(t);
        AnimaGarzone(t);
        AnimaCoriandoli(t, dt);
        if (luceInsegna != null) luceInsegna.intensity = Mathf.Clamp01((t - T_LETTERE) / 0.6f) * 3.2f;

        scossa = Mathf.MoveTowards(scossa, 0f, dt * 0.9f);
        PosizionaCamera(t);
    }

    void LateUpdate()
    {
        if (cam == null) return;
        var r = cam.transform.rotation;
        foreach (var b in billboard) if (b != null) b.rotation = r;
    }

    void PosizionaCamera(float t)
    {
        if (cam == null) return;
        float k = Mathf.Clamp01(t / VOLO);
        float e = k < 0.5f ? 4f * k * k * k : 1f - Mathf.Pow(-2f * k + 2f, 3f) / 2f;  // parte e arriva piano
        e = Mathf.Lerp(k, e, 0.75f);
        Vector3 p = Bezier(PERCORSO[0], PERCORSO[1], PERCORSO[2], PERCORSO[3], e);
        // dopo l'arrivo si avvicina pianissimo
        float spinta = Mathf.Max(0f, t - VOLO);
        p += new Vector3(0f, -0.04f, -1f) * (1f - Mathf.Exp(-spinta * 0.35f)) * 1.1f;
        Vector3 guarda = Vector3.Lerp(GUARDA_DA, GUARDA_A, Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((t - 0.6f) / (VOLO - 0.6f))));
        if (scossa > 0.001f) p += Random.insideUnitSphere * scossa;
        cam.transform.position = p;
        cam.transform.rotation = Quaternion.LookRotation(guarda - p);
        // leggero rollio durante il volo
        cam.transform.Rotate(0f, 0f, Mathf.Sin(k * Mathf.PI) * 4f, Space.Self);
    }

    static Vector3 Bezier(Vector3 a, Vector3 b, Vector3 c, Vector3 d, float u)
    {
        float v = 1f - u;
        return v * v * v * a + 3f * v * v * u * b + 3f * v * u * u * c + u * u * u * d;
    }

    void AnimaLanterne(float t)
    {
        foreach (var l in lanterne)
        {
            float k = Mathf.Clamp01((t - l.accensione) / 0.25f);
            if (k > 0f && !l.suonata) { l.suonata = true; intro?.Suona(intro.sPop, 0.18f, 0.55f); }
            // si accende con uno sfarfallio, poi tremola come una fiamma
            float flick = k < 1f ? (Mathf.PerlinNoise(t * 40f, l.seme) > 0.35f ? 1f : 0.2f) : 1f;
            float vivo = 1f + (Mathf.PerlinNoise(t * 6f, l.seme) - 0.5f) * 0.22f;
            float a = k * flick * vivo;
            l.luce.intensity = 3.2f * a;
            SetAlpha(l.alone, 0.8f * a);
            SetAlpha(l.nucleo, a);
            l.alone.localScale = Vector3.one * (0.38f * (0.9f + 0.15f * vivo));
        }
    }

    static void SetAlpha(Transform tr, float a)
    {
        var sr = tr.GetComponent<SpriteRenderer>();
        var c = sr.color; c.a = Mathf.Clamp01(a); sr.color = c;
    }

    void AnimaLettere(float t)
    {
        const float caduta = 0.32f;
        for (int i = 0; i < 5; i++)
        {
            float inizio = T_LETTERE + i * 0.14f + (i == 4 ? 0.15f : 0f);
            float ti = t - inizio;
            var l = lettere[i];
            var basePos = new Vector3(LX[i] * K, 0f, 0f);
            if (ti < 0f) { l.localPosition = basePos + Vector3.up * 30f; continue; }
            if (ti < caduta)
            {
                float k = ti / caduta;
                l.localPosition = basePos + Vector3.up * 7f * (1f - k * k);
                l.localRotation = Quaternion.Euler(0, 0, (i % 2 == 0 ? 18f : -18f) * (1f - k));
                l.localScale = new Vector3(0.92f, 1.1f, 1f);
                continue;
            }
            if (!atterrata[i])
            {
                atterrata[i] = true;
                scossa = Mathf.Max(scossa, 0.05f + i * 0.012f);
                intro?.Suona(intro.sBotta, 0.8f, Random.Range(0.85f, 1.0f) - i * 0.03f);
            }
            float a = ti - caduta;
            float rimb = Mathf.Exp(-7f * a) * Mathf.Cos(17f * a);
            var scala = new Vector3(1f + 0.25f * rimb, 1f - 0.25f * rimb, 1f);

            if (i < 4)
            {
                l.localScale = scala;
                l.localPosition = basePos;
                l.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 1.4f + i) * 1f * Mathf.Clamp01(a - 1f));
                continue;
            }

            // --- la A: cade, si inclina storta... finche' non arriva la manata
            if (tColpo < 0f)
            {
                float kInc = Mathf.Clamp01((a - 0.12f) / 0.45f);
                float rot = STORTA * RimbalzoUscita(kInc);
                if (kInc >= 1f && !aInclinata) { aInclinata = true; intro?.Suona(intro.sBotta, 0.55f, 1.35f); scossa = Mathf.Max(scossa, 0.035f); }
                // traballa un po' quando e' storta
                if (aInclinata) rot += Mathf.Sin(t * 9f) * 0.6f * Mathf.Exp(-(a - 0.6f) * 2f);
                l.localRotation = Quaternion.Euler(0, 0, rot);
                l.localScale = kInc > 0f ? Vector3.one : scala;
                l.localPosition = basePos + new Vector3(0.18f * kInc, 0f, 0f);
            }
            else
            {
                // manata! torna dritta con una molla, saltando un po'
                float c = t - tColpo;
                float molla = Mathf.Exp(-5.5f * c) * Mathf.Cos(13f * c);
                l.localRotation = Quaternion.Euler(0, 0, STORTA * molla * 0.85f + Mathf.Sin(t * 1.4f + 4f) * 1f * Mathf.Clamp01(c - 1.5f));
                float salto = Mathf.Max(0f, Mathf.Sin(Mathf.Clamp01(c / 0.38f) * Mathf.PI)) * 0.45f;
                l.localPosition = basePos + new Vector3(0.18f * Mathf.Exp(-6f * c), salto, 0f);
                float squash = c > 0.38f ? Mathf.Exp(-7f * (c - 0.38f)) * Mathf.Cos(17f * (c - 0.38f)) : 0f;
                l.localScale = new Vector3(1f + 0.22f * squash, 1f - 0.22f * squash, 1f);
                if (c > 0.38f && !aSistemata)
                {
                    aSistemata = true;
                    intro?.Suona(intro.sBotta, 0.7f, 1.05f);
                    scossa = Mathf.Max(scossa, 0.05f);
                }
            }
        }
    }

    void AnimaFestone(float t)
    {
        float kf = Mathf.Clamp01((t - (T_LETTERE + 0.95f)) / 0.45f);
        float hPalo = (447f + META_LETTERA) * K + 0.05f;
        float kp = Mathf.Clamp01((t - (T_LETTERE + 0.75f)) / 0.25f);
        foreach (var p in new[] { paloS, paloD })
        {
            p.localScale = new Vector3(0.07f, hPalo * BackOut(kp), 1f);
            p.localPosition = new Vector3(p.localPosition.x, hPalo * BackOut(kp) / 2f, 0.06f);
        }
        int n = Mathf.CeilToInt(40 * kf);
        corda.positionCount = n > 1 ? n : 0;
        for (int i = 0; i < corda.positionCount; i++) corda.SetPosition(i, PuntoCorda(i / 39f, t));

        for (int i = 0; i < bandiere.Count; i++)
        {
            float u = (i + 0.5f) / bandiere.Count;
            float tb = t - (T_LETTERE + 1.05f) - i * 0.05f;
            var b = bandiere[i];
            if (tb < 0f || u > kf) { b.localScale = Vector3.zero; continue; }
            if (!bandieraFatta[i]) { bandieraFatta[i] = true; intro?.Suona(intro.sPop, 0.3f, 0.9f + i * 0.06f); }
            b.localPosition = PuntoCorda(u, t);
            float swing = Mathf.Sin(t * 2.4f + i * 0.8f) * 8f + Mathf.Exp(-5f * tb) * Mathf.Sin(tb * 20f) * 22f;
            b.localRotation = Quaternion.Euler(0, 0, swing);
            b.localScale = Vector3.one * BackOut(Mathf.Clamp01(tb / 0.3f));
        }
    }

    void AnimaGarzone(float t)
    {
        if (garzone == null)
        {
            // niente personaggio: la A si raddrizza da sola con un "boing"
            if (tColpo < 0f && t > T_CORSA + 1.2f) { tColpo = t; Festa(); }
            return;
        }
        float tc = t - T_CORSA;
        if (tc < 0f) return;
        if (!garzone.gameObject.activeSelf) garzone.gameObject.SetActive(true);

        float dist = Vector3.Distance(partenza, arrivo);
        const float vel = 4.4f;
        float durCorsa = dist / vel;
        if (tc < durCorsa)
        {
            garzone.position = Vector3.Lerp(partenza, arrivo, tc / durCorsa);
            garzone.rotation = Quaternion.LookRotation(arrivo - partenza);
            anim.SetFloat("Velocita", 5f);
            return;
        }
        anim.SetFloat("Velocita", 0f);
        garzone.position = arrivo;
        float dopo = tc - durCorsa;
        if (!lancioFatto) { lancioFatto = true; anim.SetTrigger("Lancia"); intro?.Suona(intro.sWhoosh, 0.35f, 1.4f); }
        if (dopo > 0.33f && tColpo < 0f) { tColpo = t; Festa(); }
        if (dopo > 0.85f && !contentoFatto) { contentoFatto = true; anim.SetTrigger("Contento"); }
        // poi si gira verso la telecamera, tutto fiero
        if (dopo > 1.1f)
        {
            var verso = cam.transform.position - garzone.position; verso.y = 0f;
            garzone.rotation = Quaternion.Slerp(garzone.rotation, Quaternion.LookRotation(verso), Time.unscaledDeltaTime * 5f);
        }
    }

    void Festa()
    {
        intro?.Suona(intro.sPop, 0.7f, 0.7f);
        intro?.Suona(intro.sBrillio, 0.45f, 1.2f);
        intro?.Suona(intro.sDing, 0.3f, 1.25f);
        var centro = gruppo.TransformPoint(new Vector3(LX[4] * K, 1.2f, 0f));
        for (int i = 0; i < 90; i++)
        {
            var s = NuovoSprite(transform, "Coriandolo", bianco, COLORI[Random.Range(0, COLORI.Length)]);
            s.transform.position = centro + Random.insideUnitSphere * 0.3f;
            s.transform.localScale = new Vector3(0.045f, 0.075f, 1f);
            var dir = (Random.insideUnitSphere + Vector3.up * 1.6f).normalized;
            coriandoli.Add(new Coriandolo
            {
                tr = s.transform, sr = s, v = dir * Random.Range(3.5f, 7f),
                vita = Random.Range(2f, 3.2f), fase = Random.Range(0f, 6.3f),
                rot = Random.Range(0f, 360f), vrot = Random.Range(-600f, 600f)
            });
        }
        // anche dai lati, per esagerare
        for (int lato = -1; lato <= 1; lato += 2)
            for (int i = 0; i < 40; i++)
            {
                var s = NuovoSprite(transform, "Coriandolo", bianco, COLORI[Random.Range(0, COLORI.Length)]);
                s.transform.position = gruppo.TransformPoint(new Vector3(lato * 3.4f, 0.2f, -0.3f));
                s.transform.localScale = new Vector3(0.045f, 0.075f, 1f);
                var dir = gruppo.TransformDirection(new Vector3(-lato * Random.Range(0.2f, 0.7f), 1f, Random.Range(-0.4f, 0.1f))).normalized;
                coriandoli.Add(new Coriandolo
                {
                    tr = s.transform, sr = s, v = dir * Random.Range(5f, 8.5f),
                    vita = Random.Range(2f, 3.2f), fase = Random.Range(0f, 6.3f),
                    rot = Random.Range(0f, 360f), vrot = Random.Range(-600f, 600f)
                });
            }
    }

    void AnimaCoriandoli(float t, float dt)
    {
        if (cam == null) return;
        var rotCam = cam.transform.rotation;
        foreach (var c in coriandoli)
        {
            if (c.tr == null) continue;
            c.v += Vector3.down * 9f * dt;
            c.v *= 1f - 2.2f * dt;
            if (c.v.y < -1.1f) c.v.y = -1.1f;          // carta: cade piano
            c.tr.position += (c.v + new Vector3(Mathf.Sin(t * 5f + c.fase), 0f, Mathf.Cos(t * 4f + c.fase)) * 0.35f) * dt;
            c.rot += c.vrot * dt;
            c.tr.rotation = rotCam * Quaternion.Euler(0, 0, c.rot);
            var s = c.tr.localScale; s.x = 0.045f * Mathf.Cos(t * 7f + c.fase); c.tr.localScale = s;
            c.vita -= dt;
            var col = c.sr.color; col.a = Mathf.Clamp01(c.vita / 0.6f); c.sr.color = col;
        }
    }

    static float BackOut(float k) { const float c1 = 1.9f, c3 = c1 + 1f; k -= 1f; return 1f + c3 * k * k * k + c1 * k * k; }
    static float RimbalzoUscita(float x)
    {
        const float n1 = 7.5625f, d1 = 2.75f;
        if (x < 1f / d1) return n1 * x * x;
        if (x < 2f / d1) { x -= 1.5f / d1; return n1 * x * x + 0.75f; }
        if (x < 2.5f / d1) { x -= 2.25f / d1; return n1 * x * x + 0.9375f; }
        x -= 2.625f / d1; return n1 * x * x + 0.984375f;
    }
}
