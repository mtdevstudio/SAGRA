using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;

// IL FUOCO! Va sulla stessa postazione del Calderone / Spiedo (stesso NetworkObject).
// Se la roba bruciata resta li' troppo, la postazione prende fuoco:
//  - non si puo' piu' usare e ogni pochi secondi perdete monete
//  - si spegne SOLO col secchio d'acqua del pozzo: guarda le fiamme col secchio in mano e premi E
// La postazione chiama ServerAccendi(); Testo/Interagisci/Riempi le passa lei quando c'e' il fuoco.
public class Incendio : NetworkBehaviour
{
    [Tooltip("Dove stanno le fiamme (posizione LOCALE)")]
    public Vector3 centro = new Vector3(0f, 0.7f, 0f);
    public float dimensione = 1f;
    [Header("Penalita'")]
    public float ogniSecondi = 4f;
    public int monete = 2;

    readonly NetworkVariable<bool> acceso = new NetworkVariable<bool>();
    public bool Acceso => acceso.Value;

    // SERVER: cosa fare quando lo spegnete (di solito: svuota la postazione)
    public System.Action dopoSpento;

    float timerPen;
    float tSpruzzo = -10f;
    float intensita;               // 0..1 grafica
    Transform radice;
    readonly List<Transform> fiamme = new List<Transform>();
    readonly List<float> semi = new List<float>();
    Light luce;
    EffettiPentola fumo;
    AudioSource crepitio;

    public override void OnNetworkSpawn() { if (IsServer) GameManager.NuovaSerata += Spegni; }
    public override void OnNetworkDespawn() { GameManager.NuovaSerata -= Spegni; }
    public override void OnDestroy() { if (fumo) Destroy(fumo.gameObject); base.OnDestroy(); }

    public void ServerAccendi() { if (IsServer && !acceso.Value) { acceso.Value = true; timerPen = 0f; } }
    void Spegni() { if (IsServer) acceso.Value = false; }

    static bool HaSecchio(ManiGiocatore m) { var h = m.InMano; return h != null && h.id == "secchio"; }

    public string Testo(ManiGiocatore m) => Acceso && HaSecchio(m) ? "SPEGNI IL FUOCO!" : null;

    public void Interagisci(ManiGiocatore m)
    {
        if (!Acceso || !HaSecchio(m)) return;
        var secchio = m.InMano;
        secchio.ServerVolaDentro(transform.TransformPoint(centro));
        m.ServerPrendi();
        acceso.Value = false;
        dopoSpento?.Invoke();
        SpruzzoRpc();
    }

    // scheda della postazione mentre brucia
    public void Riempi(DatiPostazione d)
    {
        d.stato = "IN FIAMME!";
        d.coloreStato = UIStile.Rosso;
        d.pulsaStato = true;
        d.trema = true;
        d.chips.Clear();
        d.vuoto = "";
        d.riga1 = "Prendi un secchio d'acqua al POZZO";
        d.coloreRiga1 = UIStile.Giallo;
        d.riga2 = "e premi E sulle fiamme!";
        d.coloreRiga2 = UIStile.Crema;
        d.barra1 = d.barra2 = -1f;
    }

    [Rpc(SendTo.Everyone)]
    void SpruzzoRpc() { tSpruzzo = Time.time; }

    void Update()
    {
        if (IsServer && Acceso)
        {
            timerPen += Time.deltaTime;
            if (timerPen >= ogniSecondi)
            {
                timerPen = 0f;
                var gm = GameManager.Instance;
                if (gm != null && gm.IsPlaying) gm.AddScore(-monete);
            }
        }
        Grafica();
    }

    void Grafica()
    {
        intensita = Mathf.MoveTowards(intensita, Acceso ? 1f : 0f, Time.deltaTime * (Acceso ? 1.5f : 4f));
        bool spruzzo = Time.time - tSpruzzo < 1.4f;
        if (intensita <= 0.001f && !spruzzo)
        {
            // lascia finire (e sparire) il fumo e il vapore rimasti in aria
            if (fumo != null) fumo.Aggiorna(transform.position, 0.3f, 0f, Color.white, 0f, Color.white);
            if (radice != null && radice.gameObject.activeSelf) radice.gameObject.SetActive(false);
            if (crepitio != null && crepitio.isPlaying) crepitio.Stop();
            return;
        }
        if (radice == null) Crea();
        radice.gameObject.SetActive(true);
        var c = transform.TransformPoint(centro);
        radice.position = c;
        float t = Time.time;
        for (int i = 0; i < fiamme.Count; i++)
        {
            float s = semi[i];
            float h = (0.35f + 0.35f * Mathf.PerlinNoise(t * 3f, s)) * dimensione * intensita;
            float w = (0.16f + 0.1f * Mathf.PerlinNoise(s, t * 2f)) * dimensione * intensita;
            var f = fiamme[i];
            float ang = s * 2.4f;
            float r = (i == 0 ? 0f : 0.22f) * dimensione;
            f.localPosition = new Vector3(Mathf.Cos(ang) * r, h * 0.5f, Mathf.Sin(ang) * r);
            f.localScale = new Vector3(w, h, w);
            f.localRotation = Quaternion.Euler(Mathf.Sin(t * 5f + s) * 8f, s * 50f, Mathf.Cos(t * 4f + s) * 8f);
        }
        luce.intensity = intensita * (3f + Mathf.PerlinNoise(t * 9f, 1.3f) * 2f);
        if (crepitio != null)
        {
            crepitio.volume = intensita * 0.5f;
            if (Acceso && !crepitio.isPlaying) crepitio.Play();
            if (!Acceso && crepitio.isPlaying && intensita < 0.05f) crepitio.Stop();
        }
        // fumo nero mentre brucia, vapore bianco quando lo spegnete
        if (spruzzo) fumo.Aggiorna(c, 0.45f * dimensione, 3f, new Color(0.7f, 0.85f, 1f), 3.5f, new Color(0.92f, 0.94f, 0.96f), 1.4f * dimensione);
        else fumo.Aggiorna(c + Vector3.up * 0.4f * dimensione, 0.35f * dimensione, 0f, Color.black, 2.2f * intensita, new Color(0.12f, 0.11f, 0.1f), 1.5f * dimensione);
    }

    void Crea()
    {
        radice = new GameObject("Fiamme_" + name).transform;
        Color[] col = { new Color(1f, 0.85f, 0.25f), new Color(1f, 0.55f, 0.1f), new Color(0.95f, 0.3f, 0.08f) };
        for (int i = 0; i < 7; i++)
        {
            var g = GameObject.CreatePrimitive(PrimitiveType.Sphere);
            Destroy(g.GetComponent<Collider>());
            g.transform.SetParent(radice, false);
            var r = g.GetComponent<Renderer>();
            r.shadowCastingMode = ShadowCastingMode.Off;
            var m = r.material;
            m.color = col[i % col.Length];
            // un po' di luce propria, se lo shader la supporta
            if (m.HasProperty("_EmissionColor")) { m.EnableKeyword("_EMISSION"); m.SetColor("_EmissionColor", col[i % col.Length] * 2f); }
            fiamme.Add(g.transform);
            semi.Add(i * 1.37f + 0.5f);
        }
        var lg = new GameObject("Luce");
        lg.transform.SetParent(radice, false);
        lg.transform.localPosition = Vector3.up * 0.5f;
        luce = lg.AddComponent<Light>();
        luce.type = LightType.Point; luce.color = new Color(1f, 0.55f, 0.2f); luce.range = 6f * dimensione;
        fumo = EffettiPentola.Crea("Incendio_" + name);
        crepitio = radice.gameObject.AddComponent<AudioSource>();
        crepitio.clip = Crepitio();
        crepitio.loop = true; crepitio.spatialBlend = 1f; crepitio.maxDistance = 25f; crepitio.volume = 0f;
    }

    static AudioClip clipCrepitio;
    static AudioClip Crepitio()
    {
        if (clipCrepitio != null) return clipCrepitio;
        const int sr = 22050; int n = sr * 2;
        var d = new float[n];
        var rnd = new System.Random(5);
        float lp = 0f;
        for (int i = 0; i < n; i++)
        {
            lp += ((float)rnd.NextDouble() * 2f - 1f - lp) * 0.08f;   // fruscio
            float v = lp * 0.5f;
            if (rnd.NextDouble() < 0.0015) v += ((float)rnd.NextDouble() * 2f - 1f) * 0.9f;   // scoppiettii
            d[i] = v;
        }
        clipCrepitio = AudioClip.Create("crepitio", n, 1, sr, false);
        clipCrepitio.SetData(d, 0);
        return clipCrepitio;
    }
}
