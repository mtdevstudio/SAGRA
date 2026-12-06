using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;

// IL POZZO (minigioco)
//  1) a mani vuote tieni premuto il tasto sinistro e GIRA IL MOUSE IN CERCHIO: giri l'argano e il secchio CALA
//  2) arriva in fondo: SPLASH, il secchio si riempie
//  3) continua a girare per TIRARLO SU (pesa: se smetti di girare scivola giu' di nuovo!)
//  4) arrivato su: E = prendi il secchio d'acqua (serve per spegnere i fuochi)
//  Col secchio in mano: E = lo rimetti giu'.
// Oggetto in scena con Collider + NetworkObject + Pozzo (lo monta SAGRA > Monta postazioni / Usa assets veri)
public class Pozzo : NetworkBehaviour, IInteragibile, IMescolabile
{
    public enum Fase : byte { Su, Risale, Pronto }

    public GameObject prefabSecchio;
    [Header("Misure (posizioni LOCALI, le calcola SAGRA > Usa assets veri)")]
    [Tooltip("Dove la corda esce dall'argano")]
    public Vector3 ancora = new Vector3(0f, 1.15f, 0f);
    [Tooltip("Centro della superficie dell'acqua")]
    public Vector3 acqua = new Vector3(0f, 0.35f, 0f);
    public float raggioAcqua = 0.42f;
    [Tooltip("Quanto sotto l'argano sta il secchio a riposo")]
    public float riposoSottoAncora = 0.55f;
    [Header("Minigioco")]
    public float secondiPerCalare = 1.6f;
    public float secondiPerTirareSu = 2.6f;
    [Tooltip("Se smetti di girare mentre lo tiri su, riscende a questa velocita'")]
    public float scivolaGiu = 0.18f;
    public float distanzaUI = 3.2f;

    readonly NetworkVariable<float> livello = new NetworkVariable<float>();   // 0 = su, 1 = in acqua
    readonly NetworkVariable<byte> fase = new NetworkVariable<byte>();
    readonly NetworkVariable<float> mescolata = new NetworkVariable<float>();
    float ultimaMescolata;

    // grafica
    Transform secchio, corda, acquaT;
    GameObject acquaNelSecchio;
    float livelloVis, tSplash = -10f, ondina;
    bool eraInAcqua;
    AudioSource audioArgano, audioSplash;
    EffettiPentola fx;
    readonly DatiPostazione dati = new DatiPostazione();

    Fase F => (Fase)fase.Value;

    public override void OnNetworkSpawn() { if (IsServer) GameManager.NuovaSerata += Ricomincia; }
    public override void OnNetworkDespawn() { GameManager.NuovaSerata -= Ricomincia; }
    public override void OnDestroy() { if (fx) Destroy(fx.gameObject); base.OnDestroy(); }
    void Ricomincia() { if (!IsServer) return; livello.Value = 0f; fase.Value = (byte)Fase.Su; }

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
        float m = mescolata.Value;
        switch (F)
        {
            case Fase.Su:          // giri = il secchio vuoto scende
                livello.Value = Mathf.Min(1f, livello.Value + m * Time.deltaTime / secondiPerCalare);
                if (livello.Value >= 1f) { fase.Value = (byte)Fase.Risale; SplashRpc(); }
                break;
            case Fase.Risale:      // giri = sale pieno; se molli riscende
                if (m > 0.05f) livello.Value = Mathf.Max(0f, livello.Value - m * Time.deltaTime / secondiPerTirareSu);
                else livello.Value = Mathf.Min(1f, livello.Value + scivolaGiu * Time.deltaTime);
                if (livello.Value <= 0f) fase.Value = (byte)Fase.Pronto;
                break;
        }
    }

    public void Interagisci(ManiGiocatore m)
    {
        var h = m.InMano;
        if (h == null)
        {
            if (F == Fase.Pronto && prefabSecchio != null)
            {
                m.ServerCreaInMano(prefabSecchio);
                fase.Value = (byte)Fase.Su;
                livello.Value = 0f;
            }
            return;
        }
        if (h.id == "secchio")
        {
            h.ServerVolaDentro(transform.TransformPoint(acqua) + Vector3.up * 0.3f);
            m.ServerPrendi();
        }
    }

    [Rpc(SendTo.Everyone)]
    void SplashRpc() { tSplash = Time.time; }

    void Update()
    {
        if (IsServer && IsSpawned) Logica();
        Grafica();
    }

    // ------------------------------------------------------------------ CLIENT
    public string Testo(ManiGiocatore m)
    {
        var h = m.InMano;
        if (h == null) return F == Fase.Pronto ? "Prendi il secchio d'acqua" : null;
        if (h.id == "secchio") return "Rimetti il secchio";
        return null;
    }

    public string TestoMescola(ManiGiocatore m)
    {
        if (m.InMano != null) return null;
        if (F == Fase.Su) return "Gira l'argano: cala il secchio";
        if (F == Fase.Risale) return "Gira l'argano: tira su il secchio!";
        return null;
    }

    void Grafica()
    {
        if (secchio == null) Crea();
        float m = mescolata.Value;
        livelloVis = Mathf.Lerp(livelloVis, livello.Value, Time.deltaTime * 12f);

        // posizione del secchio: dal riposo (sotto l'argano) fino a toccare l'acqua
        var a = transform.TransformPoint(ancora);
        var riposo = a + Vector3.down * riposoSottoAncora;
        var fondo = transform.TransformPoint(acqua) + Vector3.down * 0.08f;
        var p = Vector3.Lerp(riposo, fondo, livelloVis);
        // dondola un po' mentre si muove
        float dondolo = Mathf.Sin(Time.time * 3.1f) * 2.5f * Mathf.Clamp01(m * 2f) + Mathf.Sin(Time.time * 1.3f) * 1f;
        secchio.position = p;
        secchio.rotation = transform.rotation * Quaternion.Euler(dondolo, Time.time * 15f * m, dondolo * 0.6f);
        bool pieno = F != Fase.Su;
        if (acquaNelSecchio) acquaNelSecchio.SetActive(pieno);

        // corda dall'argano al manico
        var cima = p + Vector3.up * 0.18f;
        var d = a - cima;
        corda.position = (a + cima) / 2f;
        corda.up = d.normalized;
        corda.localScale = new Vector3(0.018f, d.magnitude / 2f, 0.018f);

        // acqua del pozzo: increspature dopo lo splash
        float ts = Time.time - tSplash;
        ondina = ts < 2f ? Mathf.Exp(-2.5f * ts) : 0f;
        acquaT.localScale = new Vector3(raggioAcqua * 2f * (1f + 0.04f * ondina * Mathf.Sin(ts * 25f)), 0.01f, raggioAcqua * 2f);
        bool inAcqua = livello.Value > 0.97f;
        if (ts < 0.6f) fx.Aggiorna(transform.TransformPoint(acqua) + Vector3.up * 0.02f, raggioAcqua * 0.7f, 4f, new Color(0.7f, 0.85f, 1f), 0f, Color.white, 1.2f);
        else fx.Aggiorna(transform.TransformPoint(acqua), raggioAcqua, 0f, Color.white, 0f, Color.white);
        if (inAcqua && !eraInAcqua && audioSplash) audioSplash.PlayOneShot(ClipSplash(), 0.8f);
        eraInAcqua = inAcqua;

        // cigolio dell'argano
        if (audioArgano)
        {
            bool gira = m > 0.08f && F != Fase.Pronto;
            audioArgano.volume = Mathf.MoveTowards(audioArgano.volume, gira ? 0.35f : 0f, Time.deltaTime * 2f);
            audioArgano.pitch = Mathf.Lerp(0.8f, 1.25f, m) * (F == Fase.Risale ? 0.85f : 1f);
            if (!audioArgano.isPlaying) audioArgano.Play();
        }

        // scheda
        float dist = UIPostazione.Distanza(transform);
        if (dist > distanzaUI) return;
        var dd = dati;
        dd.Pulisci();
        dd.titolo = "Pozzo";
        switch (F)
        {
            case Fase.Su:
                dd.stato = livello.Value > 0.01f ? "CALA..." : "SECCHIO SU";
                dd.coloreStato = UIStile.Arancio;
                dd.riga1 = "Tieni premuto e gira il mouse in cerchio"; dd.coloreRiga1 = UIStile.Crema;
                dd.riga2 = "per calare il secchio nel pozzo"; dd.coloreRiga2 = UIStile.CremaScura;
                dd.barra1 = livello.Value; dd.coloreBarra1 = new Color(0.3f, 0.6f, 0.9f); dd.testoBarra1 = "Profondita'";
                break;
            case Fase.Risale:
                dd.stato = m > 0.05f ? "TIRA SU!" : "SCIVOLA GIU'!";
                dd.coloreStato = m > 0.05f ? UIStile.Verde : UIStile.Rosso;
                dd.pulsaStato = m <= 0.05f; dd.trema = m <= 0.05f && livello.Value > 0.2f;
                dd.riga1 = "Pieno d'acqua: gira per tirarlo su!"; dd.coloreRiga1 = UIStile.Giallo;
                dd.barra1 = 1f - livello.Value; dd.coloreBarra1 = UIStile.Verde; dd.testoBarra1 = "Su " + Mathf.RoundToInt((1f - livello.Value) * 100) + "%";
                break;
            case Fase.Pronto:
                dd.stato = "PRONTO!"; dd.coloreStato = UIStile.Verde; dd.pulsaStato = true;
                dd.riga1 = "Premi E per prendere il secchio d'acqua"; dd.coloreRiga1 = UIStile.Crema;
                dd.riga2 = "Serve per spegnere i fuochi!"; dd.coloreRiga2 = UIStile.CremaScura;
                break;
        }
        UIPostazione.Proponi(dd, dist);
    }

    void Crea()
    {
        // secchio appeso: copia della grafica del prefab del secchio
        GameObject vis = null;
        if (prefabSecchio != null)
        {
            var mod = prefabSecchio.transform.Find("Modello");
            vis = Instantiate(mod != null ? mod.gameObject : prefabSecchio);
            foreach (var c in vis.GetComponentsInChildren<Collider>()) Destroy(c);
            foreach (var b in vis.GetComponentsInChildren<MonoBehaviour>()) Destroy(b);
            var w = vis.transform.Find("Acqua");
            if (w == null) foreach (Transform t in vis.GetComponentsInChildren<Transform>()) if (t.name == "Acqua") { w = t; break; }
            if (w != null) acquaNelSecchio = w.gameObject;
        }
        if (vis == null)
        {
            vis = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            Destroy(vis.GetComponent<Collider>());
            vis.transform.localScale = new Vector3(0.25f, 0.13f, 0.25f);
            vis.GetComponent<Renderer>().material.color = new Color(0.45f, 0.3f, 0.16f);
        }
        vis.name = "SecchioAppeso";
        secchio = vis.transform;
        secchio.SetParent(transform, true);

        var cg = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        Destroy(cg.GetComponent<Collider>());
        cg.name = "Corda";
        cg.GetComponent<Renderer>().material.color = new Color(0.6f, 0.5f, 0.32f);
        cg.GetComponent<Renderer>().shadowCastingMode = ShadowCastingMode.Off;
        corda = cg.transform;
        corda.SetParent(transform, true);

        // l'acqua dentro il pozzo (prima si vedeva il pavimento)
        var ag = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        Destroy(ag.GetComponent<Collider>());
        ag.name = "AcquaDelPozzo";
        var mat = ag.GetComponent<Renderer>().material;
        mat.color = new Color(0.1f, 0.24f, 0.36f);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", 0.9f);
        acquaT = ag.transform;
        acquaT.SetParent(transform, false);
        var ls = transform.lossyScale;
        acquaT.localPosition = acqua;
        acquaT.localScale = new Vector3(raggioAcqua * 2f / ls.x, 0.01f / ls.y, raggioAcqua * 2f / ls.z);
        // fondo scuro sotto l'acqua: sembra profondo
        var buio = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        Destroy(buio.GetComponent<Collider>());
        buio.name = "BuioDelPozzo";
        buio.GetComponent<Renderer>().material.color = new Color(0.02f, 0.03f, 0.04f);
        buio.transform.SetParent(transform, false);
        buio.transform.localPosition = acqua + Vector3.down * 0.03f;
        buio.transform.localScale = new Vector3(raggioAcqua * 2.05f / ls.x, 0.01f / ls.y, raggioAcqua * 2.05f / ls.z);

        fx = EffettiPentola.Crea("Pozzo");
        audioArgano = gameObject.AddComponent<AudioSource>();
        audioArgano.clip = ClipArgano(); audioArgano.loop = true; audioArgano.volume = 0f;
        audioArgano.spatialBlend = 1f; audioArgano.maxDistance = 20f;
        audioSplash = gameObject.AddComponent<AudioSource>();
        audioSplash.spatialBlend = 1f; audioSplash.maxDistance = 25f; audioSplash.playOnAwake = false;
    }

    static AudioClip clipArgano, clipSplash;
    static AudioClip ClipArgano()
    {
        if (clipArgano != null) return clipArgano;
        const int sr = 22050; int n = sr;   // 1 secondo: cigolio legno + "tic" del cricchetto
        var d = new float[n];
        for (int i = 0; i < n; i++)
        {
            float x = i / (float)sr;
            float cig = Mathf.Sin(2f * Mathf.PI * (380f + 60f * Mathf.Sin(x * 6.28f * 2f)) * x) * 0.25f * (0.5f + 0.5f * Mathf.Sin(x * 6.28f * 4f));
            float tic = (x * 8f % 1f) < 0.04f ? Mathf.Sin(2f * Mathf.PI * 1800f * x) * 0.5f : 0f;
            d[i] = cig + tic;
        }
        clipArgano = AudioClip.Create("argano", n, 1, sr, false);
        clipArgano.SetData(d, 0);
        return clipArgano;
    }
    static AudioClip ClipSplash()
    {
        if (clipSplash != null) return clipSplash;
        const int sr = 22050; int n = sr * 6 / 10;
        var d = new float[n];
        var rnd = new System.Random(9);
        float lp = 0f;
        for (int i = 0; i < n; i++)
        {
            float x = i / (float)sr;
            lp += (((float)rnd.NextDouble() * 2f - 1f) - lp) * Mathf.Lerp(0.5f, 0.05f, x / 0.6f);
            d[i] = lp * Mathf.Exp(-6f * x) * 1.6f + Mathf.Sin(2f * Mathf.PI * (300f - 200f * x) * x) * Mathf.Exp(-10f * x) * 0.3f;
        }
        clipSplash = AudioClip.Create("splash", n, 1, sr, false);
        clipSplash.SetData(d, 0);
        return clipSplash;
    }
}
