using System.Collections.Generic;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;

// LO SPIEDO
//  - E con la carne in mano: la infilzi sullo spiedo sopra il fuoco
//  - Tieni premuto il tasto sinistro e GIRA IL MOUSE IN CERCHIO: giri la manovella e l'arrosto ruota.
//    Se non giri, il lato sotto si brucia (barra "Lato sotto"); se gira bene cuoce uniforme.
//  - Pronto: E a mani vuote = prendi l'arrosto. Se lo lasci li' si brucia... e poi prende fuoco.
// Oggetto in scena: forcelle + fuoco + Collider + NetworkObject + Spiedo (+ Incendio)
public class Spiedo : NetworkBehaviour, IInteragibile, IMescolabile
{
    public enum Stato : byte { Vuoto, Cuoce, Pronto, Bruciato }

    [Tooltip("Ricette con UN ingrediente (es. carne -> Arrosto allo spiedo)")]
    public List<Ricetta> ricette = new List<Ricetta>();
    [Header("Cottura")]
    [Tooltip("Senza girare cuoce a questa velocita'")]
    [Range(0f, 1f)] public float velocitaSenzaGirare = 0.4f;
    [Tooltip("Secondi fermi prima che il lato sotto bruci")]
    public float secondiPrimaCheBruci = 7f;
    public float secondiPrimaDelFuoco = 6f;
    [Header("Forma (posizioni LOCALI)")]
    public Vector3 asse = new Vector3(0f, 0.95f, 0f);
    public float lunghezza = 1.3f;
    [Header("Modelli della carne (vuoti = forme semplici)")]
    public GameObject visCruda;
    public GameObject visCotta;
    public GameObject visBruciata;
    public string titolo = "Spiedo";
    public float distanzaUI = 3.2f;

    NetworkVariable<FixedString32Bytes> sopra = new NetworkVariable<FixedString32Bytes>();
    NetworkVariable<byte> stato = new NetworkVariable<byte>();
    NetworkVariable<float> progresso = new NetworkVariable<float>();
    NetworkVariable<float> latoSotto = new NetworkVariable<float>();
    NetworkVariable<float> mescolata = new NetworkVariable<float>();

    float ultimaMescolata, tempoBruciato;      // server
    Incendio incendio;
    // grafica
    Transform asta, manovella, carne, crosta;
    Renderer carneR, crostaR;
    GameObject mCruda, mCotta, mBruciata;
    float angolo;
    readonly List<Transform> fiammelle = new List<Transform>();
    Light luceFuoco;
    EffettiPentola fx;
    readonly DatiPostazione dati = new DatiPostazione();

    Stato S => (Stato)stato.Value;
    string Sopra => sopra.Value.ToString();

    Ricetta RicettaPer(string id)
    {
        foreach (var r in ricette)
            if (r != null && r.risultato != null && r.ingredienti.Count == 1 && r.ingredienti[0] == id) return r;
        return null;
    }

    void Awake()
    {
        incendio = GetComponent<Incendio>();
        if (incendio != null) incendio.dopoSpento += Svuota;
    }
    public override void OnNetworkSpawn() { if (IsServer) GameManager.NuovaSerata += Svuota; }
    public override void OnNetworkDespawn() { GameManager.NuovaSerata -= Svuota; }
    public override void OnDestroy() { if (fx) Destroy(fx.gameObject); base.OnDestroy(); }

    void Svuota()
    {
        if (!IsServer) return;
        sopra.Value = default;
        stato.Value = (byte)Stato.Vuoto;
        progresso.Value = 0f;
        latoSotto.Value = 0f;
        tempoBruciato = 0f;
    }

    // ------------------------------------------------------------------ SERVER
    public void ServerMescola(float velocita)
    {
        if (velocita > 0.05f) ultimaMescolata = Time.time;
        mescolata.Value = Mathf.Max(velocita, mescolata.Value * 0.5f);
    }

    void Logica()
    {
        if (Time.time - ultimaMescolata > 0.25f && mescolata.Value > 0f)
            mescolata.Value = Mathf.MoveTowards(mescolata.Value, 0f, Time.deltaTime * 4f);

        var s = S;
        if (s == Stato.Bruciato && incendio != null && !incendio.Acceso)
        {
            tempoBruciato += Time.deltaTime;
            if (tempoBruciato > secondiPrimaDelFuoco) incendio.ServerAccendi();
        }
        else tempoBruciato = 0f;
        if (s != Stato.Cuoce && s != Stato.Pronto) return;

        var r = RicettaPer(Sopra);
        float tc = r != null ? r.tempoCottura : 15f;
        float m = mescolata.Value;
        if (s == Stato.Cuoce)
        {
            progresso.Value += Time.deltaTime / tc * Mathf.Lerp(velocitaSenzaGirare, 1f, m);
            float delta = (m < 0.2f ? 1f : -1.6f * m) * Time.deltaTime / secondiPrimaCheBruci;
            latoSotto.Value = Mathf.Clamp01(latoSotto.Value + delta);
            if (latoSotto.Value >= 1f) { stato.Value = (byte)Stato.Bruciato; return; }
            if (progresso.Value >= 1f) stato.Value = (byte)Stato.Pronto;
        }
        else
        {
            progresso.Value += Time.deltaTime / tc;
            if ((progresso.Value - 1f) * tc > (r != null ? r.bruciaDopo : 8f)) stato.Value = (byte)Stato.Bruciato;
        }
    }

    public void Interagisci(ManiGiocatore m)
    {
        if (incendio != null && incendio.Acceso) { incendio.Interagisci(m); return; }
        var ing = m.InMano;
        var s = S;
        if (ing != null)
        {
            if (s != Stato.Vuoto || ing.piatto || ing.utensile || RicettaPer(ing.id) == null) return;
            ing.ServerVolaDentro(transform.TransformPoint(asse));
            m.ServerPrendi();
            sopra.Value = new FixedString32Bytes(ing.id);
            stato.Value = (byte)Stato.Cuoce;
            progresso.Value = 0f;
            latoSotto.Value = 0f;
            return;
        }
        if (s == Stato.Pronto)
        {
            var r = RicettaPer(Sopra);
            if (r != null) m.ServerCreaInMano(r.risultato);
            Svuota();
        }
        else if (s == Stato.Bruciato) Svuota();
    }

    void Update()
    {
        if (IsServer && IsSpawned) Logica();
        Grafica();
    }

    // ------------------------------------------------------------------ CLIENT
    public string Testo(ManiGiocatore m)
    {
        if (incendio != null && incendio.Acceso) return incendio.Testo(m);
        var ing = m.InMano;
        var s = S;
        if (ing != null)
        {
            if (s != Stato.Vuoto || ing.piatto || ing.utensile || RicettaPer(ing.id) == null) return null;
            return "Infilza sullo spiedo: " + ing.nome;
        }
        if (s == Stato.Pronto) { var r = RicettaPer(Sopra); return "Prendi " + (r != null ? r.nome : "l'arrosto"); }
        if (s == Stato.Bruciato) return "Butta via il carbone";
        return null;
    }

    public string TestoMescola(ManiGiocatore m) =>
        (S == Stato.Cuoce || S == Stato.Pronto) && (incendio == null || !incendio.Acceso) ? "Gira la manovella" : null;

    void Grafica()
    {
        if (asta == null) CreaGrafica();
        var s = S;
        float m = mescolata.Value;
        bool fuoco = true;   // il fuoco sotto lo spiedo e' sempre acceso

        // rotazione: gira con la manovella, pianissimo da solo
        angolo += (m * 540f) * Time.deltaTime;
        asta.localRotation = Quaternion.Euler(angolo, 0f, 0f);

        bool c = s != Stato.Vuoto;
        bool modelli = mCruda != null;
        carne.gameObject.SetActive(c && !modelli);
        crosta.gameObject.SetActive(c && !modelli);
        if (modelli)
        {
            // cruda -> cotta a meta' cottura -> carbone se brucia (o se il sotto e' quasi nero)
            bool bruc = s == Stato.Bruciato || latoSotto.Value > 0.85f;
            bool cotta = !bruc && progresso.Value >= 0.5f;
            mCruda.SetActive(c && !bruc && !cotta);
            mCotta.SetActive(c && cotta);
            mBruciata.SetActive(c && bruc);
        }
        if (c && !modelli)
        {
            var cruda = new Color(0.82f, 0.32f, 0.3f);
            var cotta = new Color(0.58f, 0.3f, 0.12f);
            var nera = new Color(0.08f, 0.06f, 0.05f);
            float p = Mathf.Clamp01(progresso.Value);
            Color col = Color.Lerp(cruda, cotta, p);
            if (s == Stato.Pronto)
            {
                var r = RicettaPer(Sopra);
                float tc = r != null ? r.tempoCottura : 15f;
                col = Color.Lerp(cotta, nera, Mathf.Clamp01((progresso.Value - 1f) * tc / (r != null ? r.bruciaDopo : 8f)) * 0.7f);
            }
            if (s == Stato.Bruciato) col = nera;
            carneR.material.color = col;
            // la crosta e' "il lato che sta sotto": se non giri si annerisce
            crostaR.material.color = Color.Lerp(col, nera, s == Stato.Bruciato ? 1f : latoSotto.Value);
            crosta.localScale = Vector3.one * (latoSotto.Value > 0.02f || s == Stato.Bruciato ? 1f : 0.001f);
        }

        // fiammelle del fuoco di cottura
        float t = Time.time;
        for (int i = 0; i < fiammelle.Count; i++)
        {
            float h = 0.12f + 0.12f * Mathf.PerlinNoise(t * 4f, i * 1.7f);
            fiammelle[i].localScale = new Vector3(0.09f, h, 0.09f);
            fiammelle[i].localPosition = new Vector3((i - 2f) * 0.12f, 0.1f + h * 0.5f, Mathf.Sin(i * 2.1f) * 0.05f);
        }
        if (luceFuoco) luceFuoco.intensity = fuoco ? 1.6f + Mathf.PerlinNoise(t * 8f, 0.3f) * 0.8f : 0f;
        float fumo = s == Stato.Bruciato ? 1.4f : latoSotto.Value > 0.5f ? latoSotto.Value : 0.15f;
        fx.Aggiorna(transform.TransformPoint(asse), 0.2f, 0f, Color.white, fumo,
                    s == Stato.Bruciato || latoSotto.Value > 0.6f ? new Color(0.12f, 0.12f, 0.12f) : new Color(0.9f, 0.9f, 0.9f), 0.8f);

        // scheda
        float dist = UIPostazione.Distanza(transform);
        if (dist > distanzaUI) return;
        var d = dati;
        d.Pulisci();
        d.titolo = titolo;
        if (incendio != null && incendio.Acceso) { incendio.Riempi(d); UIPostazione.Proponi(d, dist); return; }
        if (s == Stato.Vuoto)
        {
            var nomi = new List<string>();
            foreach (var r in ricette) if (r != null && r.ingredienti.Count == 1) nomi.Add(Ingrediente.Nome(r.ingredienti[0]) + " = " + r.nome);
            d.vuoto = string.Join("\n", nomi) + "\nGira la manovella col mouse, o il sotto si brucia!";
            d.stato = "VUOTO"; d.coloreStato = UIStile.Grigio;
        }
        else
        {
            d.chips.Add((Ingrediente.Nome(Sopra), Ingrediente.Colore(Sopra)));
            var r = RicettaPer(Sopra);
            if (r != null) { d.riga1 = "Diventa: " + r.nome; d.coloreRiga1 = UIStile.Verde; }
            switch (s)
            {
                case Stato.Cuoce:
                    d.stato = m > 0.3f ? "ARROSTISCE" : "GIRA!";
                    d.coloreStato = m > 0.3f ? UIStile.Arancio : UIStile.Rosso;
                    d.pulsaStato = m <= 0.3f;
                    d.barra1 = progresso.Value; d.coloreBarra1 = UIStile.Giallo;
                    d.testoBarra1 = "Cottura " + Mathf.RoundToInt(progresso.Value * 100) + "%";
                    d.barra2 = latoSotto.Value;
                    d.coloreBarra2 = Color.Lerp(UIStile.Arancio, UIStile.Rosso, latoSotto.Value);
                    d.testoBarra2 = latoSotto.Value > 0.6f ? "IL SOTTO BRUCIA!!" : "Lato sotto";
                    d.trema = latoSotto.Value > 0.75f;
                    break;
                case Stato.Pronto:
                    float tc = r != null ? r.tempoCottura : 15f;
                    float b = Mathf.Clamp01((progresso.Value - 1f) * tc / (r != null ? r.bruciaDopo : 8f));
                    d.stato = b > 0.5f ? "SI BRUCIA!" : "PRONTO!";
                    d.coloreStato = b > 0.5f ? UIStile.Rosso : UIStile.Verde;
                    d.pulsaStato = true; d.trema = b > 0.7f;
                    d.barra1 = 1f - b; d.coloreBarra1 = Color.Lerp(UIStile.Verde, UIStile.Rosso, b);
                    d.testoBarra1 = "Prendilo prima che bruci!";
                    break;
                case Stato.Bruciato:
                    d.stato = "CARBONE"; d.coloreStato = new Color(0.25f, 0.08f, 0.06f);
                    d.riga2 = "Premi E per buttarlo (o prende fuoco!)"; d.coloreRiga2 = UIStile.CremaScura;
                    break;
            }
        }
        UIPostazione.Proponi(d, dist);
    }

    Transform Prim(Transform parent, PrimitiveType tipo, Vector3 pos, Vector3 scala, Color col, Vector3 euler = default)
    {
        var g = GameObject.CreatePrimitive(tipo);
        Destroy(g.GetComponent<Collider>());
        g.transform.SetParent(parent, false);
        g.transform.localPosition = pos;
        g.transform.localScale = scala;
        g.transform.localEulerAngles = euler;
        g.GetComponent<Renderer>().material.color = col;
        return g.transform;
    }

    // mette un modello sull'asta (gira con lei)
    GameObject Infilza(GameObject prefab)
    {
        var g = Instantiate(prefab, asta);
        g.transform.localPosition = Vector3.zero;
        g.transform.localRotation = Quaternion.identity;
        foreach (var col in g.GetComponentsInChildren<Collider>()) Destroy(col);
        g.SetActive(false);
        return g;
    }

    void CreaGrafica()
    {
        // contenitore che annulla la scala dell'oggetto
        var radice = new GameObject("SpiedoVivo").transform;
        radice.SetParent(transform, false);
        var ls = transform.lossyScale;
        radice.localScale = new Vector3(1f / ls.x, 1f / ls.y, 1f / ls.z);
        var ax = new Vector3(asse.x * ls.x, asse.y * ls.y, asse.z * ls.z);

        // l'asta gira attorno all'asse X locale
        asta = new GameObject("Asta").transform;
        asta.SetParent(radice, false);
        asta.localPosition = ax;
        var ferro = new Color(0.35f, 0.35f, 0.38f);
        Prim(asta, PrimitiveType.Cylinder, Vector3.zero, new Vector3(0.025f, lunghezza / 2f, 0.025f), ferro, new Vector3(0, 0, 90));
        // manovella all'estremita' destra
        manovella = new GameObject("Manovella").transform;
        manovella.SetParent(asta, false);
        manovella.localPosition = new Vector3(lunghezza / 2f, 0f, 0f);
        Prim(manovella, PrimitiveType.Cube, new Vector3(0.02f, 0.09f, 0f), new Vector3(0.025f, 0.2f, 0.025f), ferro);
        Prim(manovella, PrimitiveType.Cylinder, new Vector3(0.07f, 0.18f, 0f), new Vector3(0.035f, 0.06f, 0.035f), new Color(0.45f, 0.28f, 0.14f), new Vector3(0, 0, 90));
        // la carne infilzata (+ la crosta sul lato "sotto", che gira con lei)
        carne = Prim(asta, PrimitiveType.Capsule, Vector3.zero, new Vector3(0.24f, 0.22f, 0.24f), Color.red, new Vector3(0, 0, 90));
        carneR = carne.GetComponent<Renderer>();
        crosta = Prim(asta, PrimitiveType.Sphere, new Vector3(0f, -0.075f, 0f), new Vector3(0.36f, 0.1f, 0.2f), Color.black);
        crostaR = crosta.GetComponent<Renderer>();
        if (visCruda != null && visCotta != null && visBruciata != null)
        {
            mCruda = Infilza(visCruda); mCotta = Infilza(visCotta); mBruciata = Infilza(visBruciata);
        }
        // la crosta deve restare sotto quando l'asta e' ferma: e' figlia dell'asta, quindi gira solo se giri tu

        // fuoco di cottura
        var fuoco = new GameObject("Fuoco").transform;
        fuoco.SetParent(radice, false);
        fuoco.localPosition = new Vector3(ax.x, 0f, ax.z);
        var legno = new Color(0.32f, 0.2f, 0.1f);
        Prim(fuoco, PrimitiveType.Cylinder, new Vector3(0, 0.05f, 0), new Vector3(0.07f, 0.28f, 0.07f), legno, new Vector3(0, 30, 90));
        Prim(fuoco, PrimitiveType.Cylinder, new Vector3(0, 0.05f, 0), new Vector3(0.07f, 0.28f, 0.07f), legno, new Vector3(0, -40, 90));
        Color[] colF = { new Color(1f, 0.8f, 0.2f), new Color(1f, 0.5f, 0.1f), new Color(0.95f, 0.3f, 0.08f) };
        for (int i = 0; i < 5; i++)
        {
            var f = Prim(fuoco, PrimitiveType.Sphere, Vector3.zero, Vector3.one * 0.1f, colF[i % 3]);
            f.GetComponent<Renderer>().shadowCastingMode = ShadowCastingMode.Off;
            var mat = f.GetComponent<Renderer>().material;
            if (mat.HasProperty("_EmissionColor")) { mat.EnableKeyword("_EMISSION"); mat.SetColor("_EmissionColor", colF[i % 3] * 1.5f); }
            fiammelle.Add(f);
        }
        var lg = new GameObject("Luce");
        lg.transform.SetParent(fuoco, false);
        lg.transform.localPosition = Vector3.up * 0.4f;
        luceFuoco = lg.AddComponent<Light>();
        luceFuoco.type = LightType.Point; luceFuoco.color = new Color(1f, 0.55f, 0.2f); luceFuoco.range = 4f;
        fx = EffettiPentola.Crea(name);
    }
}
