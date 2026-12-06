using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

// INTRO ANIMATA di SAGRA (sostituisce lo splash di Unity)
// Si crea da sola all'avvio del gioco, una volta sola. Qualsiasi tasto/click la salta.
//  1) MTDEVSTUDIO: il monogramma esplode dentro con un bagliore d'oro, la scritta si svela, "presenta"
//  2) SAGRA: le lettere cadono dall'alto e rimbalzano (con botta e tremolio), il festone si stende,
//     le bandierine spuntano una a una, coriandoli da tutte e due le parti, "edizione medievale"
//  3) dissolvenza sul menu (che parte solo adesso)
// Suoni generati da codice (niente file). Grafica in Assets/Resources/Splash.
public class IntroSplash : MonoBehaviour
{
    public static bool InCorso { get; private set; }
    static bool giaVista;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Avvia()
    {
        if (giaVista) return;
        giaVista = true;
#if UNITY_EDITOR
        if (!UnityEditor.EditorPrefs.GetBool("SAGRA_IntroEditor", true)) return;
        // niente intro nei giocatori virtuali del Multiplayer Play Mode
        if (Application.dataPath.Replace('\\', '/').Contains("/Library/VP/")) return;
#endif
        if (Resources.Load<Texture2D>("Splash/sagra_0") == null) return;
        InCorso = true;
        new GameObject("IntroSplash").AddComponent<IntroSplash>();
    }

    // ---------------------------------------------------------------- tempi (secondi)
    const float T_MT = 0.25f, T_FUORI_MT = 2.45f, T_SAGRA = 2.95f, T_FINE = 6.6f;
    const float DUR_FADE = 0.6f, DUR_FADE_SALTO = 0.35f;

    // layout del logo SAGRA (pixel del disegno originale, centrato) -> generato col logo
    static readonly float[] LX = { -675.5f, -357.1f, -15.3f, 309.5f, 643.2f };
    static readonly float[] LY = { 0f, 23.4f, -7.8f, 15.6f, -5.2f };
    static readonly Vector2[] PIV = { new Vector2(0.4685f, 0.5566f), new Vector2(0.4724f, 0.5566f), new Vector2(0.4765f, 0.5566f), new Vector2(0.4496f, 0.559f), new Vector2(0.4724f, 0.5566f) };
    const float SCALA_SAGRA = 0.62f, BASE_Y = -10f;

    static readonly Color[] COLORI =
    {
        new Color(0.95f, 0.25f, 0.2f), new Color(1f, 0.78f, 0.22f), new Color(0.25f, 0.5f, 0.85f),
        new Color(0.45f, 0.85f, 0.35f), new Color(1f, 0.93f, 0.78f)
    };

    float t0;
    float tFade = -1f, durFade = DUR_FADE;
    CanvasGroup gruppoTutto;
    RectTransform radice, scossa;
    Image fondo, caldo, vignetta;

    // MTDEVSTUDIO
    RectTransform gMT, icona, maschera, bagliMT, sweep;
    CanvasGroup cgMT;
    Text presenta;
    const float ICONA = 190f, LARG_SCRITTA = 1080f;

    // SAGRA
    RectTransform gSagra;
    readonly RectTransform[] lettere = new RectTransform[5];
    readonly float[] rotIniziale = new float[5];
    readonly bool[] atterrata = new bool[5];
    readonly List<RectTransform> corda = new List<RectTransform>();
    readonly List<RectTransform> bandiere = new List<RectTransform>();
    readonly bool[] bandieraSpuntata = new bool[11];
    Text sottotitolo;
    float tremolio;

    // parte 3D nel borgo
    IntroBorgo3D borgo;
    bool provato3D;
    int fase3D;          // 0 = si apre sul borgo, 1 = in corso, 2 = va a nero, 3 = svela il menu
    float tFase3D;
    Text sotto3D;

    // coriandoli
    class Coriandolo { public RectTransform rt; public Image img; public Vector2 v; public float rot, vrot, vita, fase; }
    readonly List<Coriandolo> coriandoli = new List<Coriandolo>();
    bool coriandoliFatti;

    // suoni
    AudioSource[] sorgenti;
    int prossimaSorgente;
    [System.NonSerialized] public AudioClip sBotta, sPop, sWhoosh, sBrillio, sDing;
    bool sMT, sScritta, sWhooshSagra;

    // ================================================================ COSTRUZIONE
    void Start()
    {
        t0 = Time.unscaledTime;
        CreaSuoni();
        Costruisci();
    }

    void Costruisci()
    {
        var canvas = gameObject.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.sortingOrder = 32000;
        var scaler = gameObject.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920, 1080);
        scaler.matchWidthOrHeight = 0.5f;
        gameObject.AddComponent<GraphicRaycaster>(); // blocca i click sul menu sotto
        gruppoTutto = gameObject.AddComponent<CanvasGroup>();
        radice = (RectTransform)transform;

        fondo = Piena(radice, "Fondo", null, new Color(0.035f, 0.03f, 0.04f, 1f));
        fondo.raycastTarget = true;
        caldo = Img(radice, "Caldo", Carica("bagliore"), new Vector2(2600, 1700), new Color(0.85f, 0.42f, 0.12f, 0f)).GetComponent<Image>();
        vignetta = Piena(radice, "Vignetta", Carica("vignetta"), new Color(0, 0, 0, 0f));

        scossa = Nodo(radice, "Scossa");
        Stira(scossa);

        // ---- MTDEVSTUDIO
        gMT = Nodo(scossa, "MTDEVSTUDIO");
        cgMT = gMT.gameObject.AddComponent<CanvasGroup>();
        float gap = ICONA * 0.55f;
        float totale = ICONA + gap + LARG_SCRITTA;
        float xIcona = -totale / 2f + ICONA / 2f;
        bagliMT = Img(gMT, "Bagliore", Carica("bagliore"), new Vector2(900, 900), new Color(1f, 0.78f, 0.3f, 0f));
        bagliMT.anchoredPosition = new Vector2(xIcona, 0);
        sweep = Img(gMT, "Luce", Carica("bagliore"), new Vector2(700, 340), new Color(1f, 0.85f, 0.5f, 0f));
        icona = Img(gMT, "Icona", Carica("mt_icona"), new Vector2(ICONA, ICONA), Color.white);
        icona.anchoredPosition = new Vector2(xIcona, 0);
        var scrittaSp = Carica("mt_scritta");
        float hScritta = scrittaSp != null ? LARG_SCRITTA * scrittaSp.rect.height / scrittaSp.rect.width : 80f;
        maschera = Nodo(gMT, "Maschera");
        maschera.gameObject.AddComponent<RectMask2D>();
        maschera.pivot = new Vector2(0, 0.5f);
        maschera.sizeDelta = new Vector2(0, hScritta + 20);
        maschera.anchoredPosition = new Vector2(xIcona + ICONA / 2f + gap, 0);
        var scritta = Img(maschera, "Scritta", scrittaSp, new Vector2(LARG_SCRITTA, hScritta), Color.white);
        scritta.anchorMin = scritta.anchorMax = new Vector2(0, 0.5f);
        scritta.pivot = new Vector2(0, 0.5f);
        scritta.anchoredPosition = Vector2.zero;
        presenta = Testo(gMT, "P R E S E N T A", 30, new Color(1f, 1f, 1f, 0f));
        presenta.rectTransform.anchoredPosition = new Vector2(0, -ICONA * 0.5f - 70f);

        // ---- SAGRA
        gSagra = Nodo(scossa, "SAGRA");
        gSagra.localRotation = Quaternion.Euler(0, 0, 3f);
        // festone: corda a segmenti + bandierine
        for (int i = 0; i < 48; i++)
        {
            var seg = Img(gSagra, "Corda", null, new Vector2(10, 9), new Color(0.11f, 0.06f, 0.03f, 1f));
            seg.gameObject.SetActive(false);
            corda.Add(seg);
        }
        var spBand = Carica("bandierina");
        for (int i = 0; i < 11; i++)
        {
            var b = Img(gSagra, "Bandierina", spBand, new Vector2(66, 88), COLORI[i % COLORI.Length]);
            b.pivot = new Vector2(0.5f, 1f);
            b.localScale = Vector3.zero;
            bandiere.Add(b);
        }
        for (int i = 0; i < 5; i++)
        {
            var sp = Carica("sagra_" + i);
            var size = sp != null ? new Vector2(sp.rect.width, sp.rect.height) * SCALA_SAGRA : new Vector2(200, 260);
            var l = Img(gSagra, "Lettera" + i, sp, size, Color.white);
            l.pivot = PIV[i];
            l.anchoredPosition = Posizione(i) + new Vector2(0, 2000);
            rotIniziale[i] = Random.Range(-28f, 28f);
            lettere[i] = l;
        }
        sottotitolo = Testo(gSagra, "~  EDIZIONE MEDIEVALE  ~", 46, new Color(1f, 0.93f, 0.78f, 0f));
        var ol = sottotitolo.gameObject.AddComponent<Outline>();
        ol.effectColor = new Color(0.11f, 0.06f, 0.03f, 1f); ol.effectDistance = new Vector2(3, -3);
        sottotitolo.rectTransform.anchoredPosition = new Vector2(0, -250f);
        gSagra.gameObject.SetActive(false);

        sotto3D = Testo(radice, "~  EDIZIONE MEDIEVALE  ~", 52, new Color(1f, 0.93f, 0.78f, 0f));
        var ol3 = sotto3D.gameObject.AddComponent<Outline>();
        ol3.effectColor = new Color(0.11f, 0.06f, 0.03f, 1f); ol3.effectDistance = new Vector2(3, -3);
        var rt3 = sotto3D.rectTransform;
        rt3.anchorMin = rt3.anchorMax = new Vector2(0.5f, 0f);
        rt3.anchoredPosition = new Vector2(0, 120f);
    }

    Vector2 Posizione(int i) => new Vector2(LX[i] * SCALA_SAGRA, LY[i] * SCALA_SAGRA + BASE_Y);

    // punto sulla corda del festone (u da 0 a 1)
    static Vector2 PuntoCorda(float u)
    {
        float x = Mathf.Lerp(-900f, 900f, u) * SCALA_SAGRA;
        float y = (447f - 95f * Mathf.Sin(Mathf.PI * u)) * SCALA_SAGRA + BASE_Y;
        return new Vector2(x, y);
    }

    // ================================================================ ANIMAZIONE
    void Update()
    {
        float t = Time.unscaledTime - t0;
        float dt = Mathf.Min(Time.unscaledDeltaTime, 0.05f);

        // dopo il logo MTDEVSTUDIO: se siamo nel borgo, la seconda parte e' in 3D
        if (!provato3D && tFade < 0f && t >= T_SAGRA)
        {
            provato3D = true;
            borgo = IntroBorgo3D.Prova(this);
            if (borgo != null) { fase3D = 0; tFase3D = t; }
        }
        if (borgo != null || fase3D >= 2)
        {
            AnimaMT(t);
            Aggiorna3D(t);
            return;
        }

        if (tFade < 0f && t > 0.4f && Premuto()) { tFade = t; durFade = DUR_FADE_SALTO; }
        if (tFade < 0f && t >= T_FINE) { tFade = t; durFade = DUR_FADE; }

        AnimaMT(t);
        AnimaSagra(t, dt);
        AnimaCoriandoli(t, dt);

        // tremolio dello schermo
        tremolio = Mathf.MoveTowards(tremolio, 0f, dt * 60f);
        scossa.anchoredPosition = tremolio > 0.01f ? Random.insideUnitCircle * tremolio : Vector2.zero;

        if (tFade >= 0f)
        {
            float k = Mathf.Clamp01((t - tFade) / durFade);
            gruppoTutto.alpha = 1f - k * k;
            gSagra.localScale = Vector3.one * (1f + 0.08f * k);
            if (k >= 1f) { InCorso = false; Destroy(gameObject); }
        }
    }

    void Aggiorna3D(float t)
    {
        float k;
        switch (fase3D)
        {
            case 0: // il nero si apre sul borgo di notte
                k = Mathf.Clamp01((t - tFase3D) / 0.8f);
                fondo.color = new Color(fondo.color.r, fondo.color.g, fondo.color.b, 1f - k);
                if (k >= 1f) fase3D = 1;
                if (Premuto()) { fase3D = 2; tFase3D = t; }
                break;
            case 1:
                if (Premuto() || borgo.Finito) { fase3D = 2; tFase3D = t; }
                break;
            case 2: // va a nero, poi rimette tutto com'era
            {
                k = Mathf.Clamp01((t - tFase3D) / 0.45f);
                var c = fondo.color; c.a = Mathf.Max(c.a, k); fondo.color = c;
                if (k >= 1f)
                {
                    if (borgo != null) borgo.Chiudi();
                    borgo = null;
                    InCorso = false;          // il menu parte adesso, mentre si svela
                    fase3D = 3; tFase3D = t;
                }
                break;
            }
            case 3: // svela il menu
                k = Mathf.Clamp01((t - tFase3D) / 0.6f);
                gruppoTutto.alpha = 1f - k;
                if (k >= 1f) Destroy(gameObject);
                break;
        }

        // sottotitolo in basso durante la parte 3D
        if (borgo != null)
        {
            float ks = Mathf.Clamp01((borgo.T - IntroBorgo3D.T_SOTTOTITOLO) / 0.45f);
            sotto3D.color = new Color(1f, 0.93f, 0.78f, ks);
            sotto3D.rectTransform.localScale = Vector3.one * (0.85f + 0.15f * BackOut(ks));
        }
    }

    void AnimaMT(float t)
    {
        float tl = t - T_MT;
        if (tl < 0f) { icona.localScale = Vector3.zero; return; }

        if (!sMT) { sMT = true; Suona(sWhoosh, 0.5f, 1.15f); Suona(sBotta, 0.45f, 1.5f); }
        // icona: elastica + rotazione
        float ki = Mathf.Clamp01(tl / 0.7f);
        icona.localScale = Vector3.one * ElasticOut(ki);
        icona.localRotation = Quaternion.Euler(0, 0, Mathf.Lerp(-35f, 0f, EaseOutCubic(ki)) + Mathf.Sin(t * 1.6f) * 1.2f * ki);
        // bagliore d'oro che pulsa
        float bg = tl < 0.35f ? tl / 0.35f * 0.75f : Mathf.Lerp(0.75f, 0.22f, (tl - 0.35f) / 0.8f);
        bagliMT.GetComponent<Image>().color = new Color(1f, 0.78f, 0.3f, Mathf.Clamp(bg, 0.22f, 0.75f) + Mathf.Sin(t * 3f) * 0.03f);
        bagliMT.localScale = Vector3.one * (0.8f + 0.25f * EaseOutCubic(ki));

        // scritta che si svela da sinistra
        float ks = Mathf.Clamp01((tl - 0.45f) / 0.6f);
        if (ks > 0f && !sScritta) { sScritta = true; Suona(sBrillio, 0.5f, 1f); Suona(sDing, 0.35f, 1f); }
        maschera.sizeDelta = new Vector2(LARG_SCRITTA * EaseOutCubic(ks), maschera.sizeDelta.y);

        // luce che passa dietro tutto il logo
        float kl = Mathf.Clamp01((tl - 0.9f) / 1.0f);
        sweep.anchoredPosition = new Vector2(Mathf.Lerp(-950f, 950f, EaseInOut(kl)), 0f);
        sweep.GetComponent<Image>().color = new Color(1f, 0.85f, 0.5f, Mathf.Sin(kl * Mathf.PI) * 0.45f);

        // "presenta"
        float kp = Mathf.Clamp01((tl - 1.05f) / 0.4f);
        presenta.color = new Color(1f, 1f, 1f, 0.6f * kp);
        presenta.rectTransform.anchoredPosition = new Vector2(0, -ICONA * 0.5f - 70f - 12f * (1f - kp));

        // uscita
        float ku = Mathf.Clamp01((t - T_FUORI_MT) / 0.4f);
        cgMT.alpha = 1f - ku;
        gMT.localScale = Vector3.one * (1f + 0.012f * tl + 0.06f * ku * ku);
        if (ku >= 1f && gMT.gameObject.activeSelf) gMT.gameObject.SetActive(false);
    }

    void AnimaSagra(float t, float dt)
    {
        float tl = t - T_SAGRA;
        if (tl < 0f) return;
        if (!gSagra.gameObject.activeSelf) gSagra.gameObject.SetActive(true);
        if (!sWhooshSagra) { sWhooshSagra = true; Suona(sWhoosh, 0.35f, 0.8f); }

        // sfondo caldo da sagra
        float kc = Mathf.Clamp01(tl / 0.8f);
        caldo.color = new Color(0.85f, 0.42f, 0.12f, 0.5f * kc + Mathf.Sin(t * 2.1f) * 0.02f * kc);
        caldo.rectTransform.localScale = Vector3.one * (0.9f + 0.1f * kc);
        vignetta.color = new Color(0, 0, 0, 0.9f * kc);

        // lettere che cadono e rimbalzano
        const float caduta = 0.3f;
        for (int i = 0; i < 5; i++)
        {
            float ti = tl - 0.12f - i * 0.12f;
            var l = lettere[i];
            if (ti < 0f) { l.anchoredPosition = Posizione(i) + new Vector2(0, 2000); continue; }
            if (ti < caduta)
            {
                float k = ti / caduta;
                l.anchoredPosition = Posizione(i) + new Vector2(0, 900f * (1f - k * k));
                l.localRotation = Quaternion.Euler(0, 0, rotIniziale[i] * (1f - k));
                l.localScale = new Vector3(0.9f, 1.12f, 1f);
            }
            else
            {
                if (!atterrata[i])
                {
                    atterrata[i] = true;
                    tremolio = Mathf.Max(tremolio, 9f + i * 2.5f);
                    Suona(sBotta, 0.75f, Random.Range(0.85f, 1.05f) - i * 0.03f);
                }
                float a = ti - caduta;
                float rimb = Mathf.Exp(-7f * a) * Mathf.Cos(17f * a);
                l.localScale = new Vector3(1f + 0.28f * rimb, 1f - 0.28f * rimb, 1f);
                float idle = tl > 2f ? Mathf.Sin(t * 2.2f + i * 0.9f) * 4f : 0f;
                l.anchoredPosition = Posizione(i) + new Vector2(0, Mathf.Max(0f, -rimb) * 22f + idle);
                l.localRotation = Quaternion.Euler(0, 0, Mathf.Sin(t * 1.5f + i) * 1.2f * Mathf.Clamp01(tl - 1.5f));
            }
        }

        // festone che si stende da sinistra a destra
        float kf = Mathf.Clamp01((tl - 0.85f) / 0.45f);
        int nSeg = corda.Count;
        for (int s = 0; s < nSeg; s++)
        {
            float u0 = s / (float)nSeg, u1 = (s + 1) / (float)nSeg;
            bool on = u1 <= kf + 0.0001f;
            corda[s].gameObject.SetActive(on);
            if (!on) continue;
            Vector2 a = PuntoCorda(u0), b = PuntoCorda(u1);
            // ondeggia un po' col vento
            float vento = Mathf.Sin(t * 1.3f) * 6f * Mathf.Sin(Mathf.PI * u0);
            a.y += vento; b.y += Mathf.Sin(t * 1.3f) * 6f * Mathf.Sin(Mathf.PI * u1);
            var d = b - a;
            corda[s].anchoredPosition = (a + b) / 2f;
            corda[s].sizeDelta = new Vector2(d.magnitude + 2f, 9f);
            corda[s].localRotation = Quaternion.Euler(0, 0, Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg);
        }
        for (int i = 0; i < bandiere.Count; i++)
        {
            float u = (i + 0.5f) / bandiere.Count;
            var b = bandiere[i];
            float tb = tl - 0.95f - i * 0.055f;
            if (tb < 0f || u > kf) { b.localScale = Vector3.zero; continue; }
            if (!bandieraSpuntata[i]) { bandieraSpuntata[i] = true; Suona(sPop, 0.35f, 0.9f + i * 0.06f); }
            var p = PuntoCorda(u);
            p.y += Mathf.Sin(t * 1.3f) * 6f * Mathf.Sin(Mathf.PI * u);
            b.anchoredPosition = p;
            float pend = Mathf.Cos(Mathf.PI * u) * -0.35f * Mathf.Rad2Deg * 0.5f;
            float swing = Mathf.Sin(t * 2.4f + i * 0.8f) * 9f + Mathf.Exp(-5f * tb) * Mathf.Sin(tb * 20f) * 25f;
            b.localRotation = Quaternion.Euler(0, 0, pend + swing);
            b.localScale = Vector3.one * BackOut(Mathf.Clamp01(tb / 0.3f));
        }

        // coriandoli!
        if (!coriandoliFatti && tl > 1.15f) { coriandoliFatti = true; SparaCoriandoli(); }

        // sottotitolo
        float ks = Mathf.Clamp01((tl - 1.45f) / 0.45f);
        sottotitolo.color = new Color(1f, 0.93f, 0.78f, ks);
        sottotitolo.rectTransform.anchoredPosition = new Vector2(0, -250f - 25f * (1f - EaseOutCubic(ks)));
        sottotitolo.rectTransform.localScale = Vector3.one * (0.85f + 0.15f * BackOut(ks));
    }

    void SparaCoriandoli()
    {
        Suona(sPop, 0.6f, 0.7f);
        Suona(sBrillio, 0.35f, 1.3f);
        for (int lato = -1; lato <= 1; lato += 2)
            for (int i = 0; i < 55; i++)
            {
                var c = new Coriandolo();
                c.rt = Img(scossa, "Coriandolo", null, new Vector2(Random.Range(9f, 14f), Random.Range(16f, 24f)), COLORI[Random.Range(0, COLORI.Length)]);
                c.img = c.rt.GetComponent<Image>();
                c.rt.anchoredPosition = new Vector2(lato * 1000f, -580f);
                c.v = new Vector2(-lato * Random.Range(250f, 950f), Random.Range(1000f, 1650f));
                c.rot = Random.Range(0f, 360f); c.vrot = Random.Range(-720f, 720f);
                c.vita = Random.Range(2.2f, 3.4f); c.fase = Random.Range(0f, 6.3f);
                coriandoli.Add(c);
            }
    }

    void AnimaCoriandoli(float t, float dt)
    {
        foreach (var c in coriandoli)
        {
            if (c.rt == null) continue;
            c.v.y -= 1500f * dt;
            c.v *= 1f - 1.6f * dt;               // aria
            if (c.v.y < -260f) c.v.y = -260f;    // cadono piano come carta
            c.rt.anchoredPosition += (c.v + new Vector2(Mathf.Sin(t * 5f + c.fase) * 60f, 0f)) * dt;
            c.rot += c.vrot * dt;
            c.rt.localRotation = Quaternion.Euler(0, 0, c.rot);
            c.rt.localScale = new Vector3(Mathf.Cos(t * 7f + c.fase), 1f, 1f); // giravolta
            c.vita -= dt;
            var col = c.img.color; col.a = Mathf.Clamp01(c.vita / 0.6f); c.img.color = col;
        }
    }

    // ================================================================ SUONI (generati)
    void CreaSuoni()
    {
        sorgenti = new AudioSource[8];
        for (int i = 0; i < sorgenti.Length; i++)
        {
            sorgenti[i] = gameObject.AddComponent<AudioSource>();
            sorgenti[i].playOnAwake = false;
            sorgenti[i].spatialBlend = 0f;
        }
        var rnd = new System.Random(7);
        float Rumore() => (float)(rnd.NextDouble() * 2.0 - 1.0);
        const float P2 = Mathf.PI * 2f;

        // botta sorda (lettera che atterra): sinusoide che scende + colpo di rumore
        sBotta = Clip("botta", 0.35f, x => Mathf.Sin(P2 * (48f * x + 70f * (1f - Mathf.Exp(-28f * x)) / 28f)) * Mathf.Exp(-11f * x) * 0.9f
                                          + Rumore() * Mathf.Exp(-70f * x) * 0.35f);
        // pop (bandierina)
        sPop = Clip("pop", 0.12f, x => Mathf.Sin(P2 * (520f * x + 900f * (1f - Mathf.Exp(-45f * x)) / 45f)) * Mathf.Exp(-30f * x) * 0.6f);
        // whoosh: rumore filtrato che sale e scende
        float lp = 0f;
        sWhoosh = Clip("whoosh", 0.5f, x =>
        {
            float cut = Mathf.Lerp(0.02f, 0.25f, Mathf.Sin(Mathf.PI * x / 0.5f));
            lp += (Rumore() - lp) * cut;
            return lp * Mathf.Sin(Mathf.PI * x / 0.5f) * 1.4f;
        });
        // brillio: campanellini alti
        sBrillio = Clip("brillio", 1.1f, x =>
        {
            float s = 0f; float[] fr = { 1568f, 2093f, 2637f, 3136f, 4186f };
            for (int k = 0; k < fr.Length; k++)
            {
                float tk = x - k * 0.06f; if (tk < 0f) continue;
                s += Mathf.Sin(P2 * fr[k] * tk) * Mathf.Exp(-6f * tk);
            }
            return s * 0.12f;
        });
        // ding: campana dorata
        sDing = Clip("ding", 1.4f, x => (Mathf.Sin(P2 * 880f * x) + 0.5f * Mathf.Sin(P2 * 1760f * x * 1.002f) + 0.25f * Mathf.Sin(P2 * 2640f * x))
                                          * Mathf.Exp(-3.5f * x) * Mathf.Min(1f, x * 400f) * 0.22f);
    }

    static AudioClip Clip(string nome, float durata, System.Func<float, float> f)
    {
        const int sr = 44100;
        int n = (int)(durata * sr);
        var d = new float[n];
        for (int i = 0; i < n; i++) d[i] = Mathf.Clamp(f(i / (float)sr), -1f, 1f);
        var c = AudioClip.Create(nome, n, 1, sr, false);
        c.SetData(d, 0);
        return c;
    }

    public void Suona(AudioClip c, float vol, float pitch)
    {
        if (c == null || sorgenti == null) return;
        var s = sorgenti[prossimaSorgente++ % sorgenti.Length];
        s.pitch = pitch;
        s.PlayOneShot(c, vol);
    }

    // ================================================================ UTILITA'
    static bool Premuto()
    {
#if ENABLE_INPUT_SYSTEM
        return (Keyboard.current != null && Keyboard.current.anyKey.wasPressedThisFrame)
            || (Mouse.current != null && (Mouse.current.leftButton.wasPressedThisFrame || Mouse.current.rightButton.wasPressedThisFrame))
            || (Gamepad.current != null && Gamepad.current.buttonSouth.wasPressedThisFrame);
#else
        return Input.anyKeyDown;
#endif
    }

    static readonly Dictionary<string, Sprite> cache = new Dictionary<string, Sprite>();
    public static Sprite Carica(string nome)
    {
        if (cache.TryGetValue(nome, out var s)) return s;
        s = Resources.Load<Sprite>("Splash/" + nome);
        if (s == null)
        {
            var tex = Resources.Load<Texture2D>("Splash/" + nome);
            if (tex != null) s = Sprite.Create(tex, new Rect(0, 0, tex.width, tex.height), new Vector2(0.5f, 0.5f), 100f);
        }
        cache[nome] = s;
        return s;
    }

    static RectTransform Nodo(Transform parent, string nome)
    {
        var go = new GameObject(nome, typeof(RectTransform));
        go.transform.SetParent(parent, false);
        return (RectTransform)go.transform;
    }

    static void Stira(RectTransform rt)
    {
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = rt.offsetMax = Vector2.zero;
    }

    static RectTransform Img(Transform parent, string nome, Sprite sp, Vector2 size, Color col)
    {
        var rt = Nodo(parent, nome);
        var img = rt.gameObject.AddComponent<Image>();
        img.sprite = sp; img.color = col; img.raycastTarget = false;
        rt.sizeDelta = size;
        return rt;
    }

    static Image Piena(Transform parent, string nome, Sprite sp, Color col)
    {
        var rt = Nodo(parent, nome);
        Stira(rt);
        rt.offsetMin = new Vector2(-60, -60); rt.offsetMax = new Vector2(60, 60); // margine per il tremolio
        var img = rt.gameObject.AddComponent<Image>();
        img.sprite = sp; img.color = col; img.raycastTarget = false;
        return img;
    }

    static Text Testo(Transform parent, string testo, int size, Color col)
    {
        var rt = Nodo(parent, "Testo");
        rt.sizeDelta = new Vector2(1600, 120);
        var t = rt.gameObject.AddComponent<Text>();
        t.font = UIStile.Font; t.fontSize = size; t.color = col; t.text = testo;
        t.alignment = TextAnchor.MiddleCenter;
        t.horizontalOverflow = HorizontalWrapMode.Overflow; t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        return t;
    }

    static float EaseOutCubic(float k) { k = 1f - k; return 1f - k * k * k; }
    static float EaseInOut(float k) => k < 0.5f ? 4f * k * k * k : 1f - Mathf.Pow(-2f * k + 2f, 3f) / 2f;
    static float BackOut(float k) { const float c1 = 1.9f, c3 = c1 + 1f; k -= 1f; return 1f + c3 * k * k * k + c1 * k * k; }
    static float ElasticOut(float k)
    {
        if (k <= 0f) return 0f; if (k >= 1f) return 1f;
        return Mathf.Pow(2f, -10f * k) * Mathf.Sin((k * 10f - 0.75f) * (2f * Mathf.PI / 3f)) + 1f;
    }
}
