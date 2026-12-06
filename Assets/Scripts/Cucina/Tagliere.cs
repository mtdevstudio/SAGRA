using System.Collections.Generic;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;

// IL TAGLIERE
//  - E con una carota / cipolla / patata in mano: la appoggi sul tagliere
//  - Tieni premuto il tasto sinistro e muovi il mouse SU E GIU': il coltello taglia davvero
//    (piu' vai veloce, prima e' fatta; l'ingrediente si divide in pezzetti)
//  - Tagliata: E a mani vuote = prendi l'ingrediente tagliato (serve per le zuppe)
// Oggetto in scena: tavolino + Collider + NetworkObject + Tagliere (lo crea SAGRA > Monta postazioni)
public class Tagliere : NetworkBehaviour, IInteragibile, IMescolabile, IGestoSuGiu
{
    [System.Serializable]
    public class Taglio
    {
        public string da = "carota";
        [Tooltip("Prefab dell'ingrediente intero (per mostrarlo sul tagliere)")]
        public GameObject intero;
        public GameObject risultato;
    }

    public List<Taglio> tagli = new List<Taglio>();
    [Tooltip("Secondi di taglio a tutta velocita'")]
    public float lavoro = 2.4f;
    [Tooltip("Dove sta l'ingrediente (posizione LOCALE, sopra il tagliere)")]
    public Vector3 punto = new Vector3(0f, 0.92f, 0f);
    [Tooltip("Modello del coltello (vuoto = coltello semplice)")]
    public GameObject modelloColtello;
    public string titolo = "Tagliere";
    public float distanzaUI = 3.2f;

    NetworkVariable<FixedString32Bytes> sopra = new NetworkVariable<FixedString32Bytes>();
    NetworkVariable<float> progresso = new NetworkVariable<float>();
    NetworkVariable<float> mescolata = new NetworkVariable<float>();

    float ultimaMescolata;
    // grafica
    Transform coltello, contPezzi;
    readonly List<Transform> pezzi = new List<Transform>();
    readonly List<Renderer> pezziR = new List<Renderer>();
    float faseColtello, colpoPrec, scossone;
    // modelli veri sul tagliere: intero -> tagliato
    GameObject visIntero, visTagliato;
    string visPer = "";
    AudioSource audioSrc;
    readonly DatiPostazione dati = new DatiPostazione();

    string Sopra => sopra.Value.ToString();
    bool Vuoto => sopra.Value.Length == 0;
    bool Fatto => !Vuoto && progresso.Value >= 1f;

    Taglio TaglioPer(string id)
    {
        foreach (var t in tagli) if (t != null && t.da == id && t.risultato != null) return t;
        return null;
    }

    public override void OnNetworkSpawn() { if (IsServer) GameManager.NuovaSerata += Pulisci; }
    public override void OnNetworkDespawn() { GameManager.NuovaSerata -= Pulisci; }
    void Pulisci() { if (!IsServer) return; sopra.Value = default; progresso.Value = 0f; }

    // ------------------------------------------------------------------ SERVER
    public void ServerMescola(float velocita)
    {
        if (velocita > 0.05f) ultimaMescolata = Time.time;
        mescolata.Value = Mathf.Max(velocita, mescolata.Value * 0.5f);
    }

    public void Interagisci(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing != null)
        {
            if (!Vuoto || ing.piatto || ing.utensile || TaglioPer(ing.id) == null) return;
            ing.ServerVolaDentro(transform.TransformPoint(punto));
            m.ServerPrendi();
            sopra.Value = new FixedString32Bytes(ing.id);
            progresso.Value = 0f;
            return;
        }
        if (Fatto)
        {
            var t = TaglioPer(Sopra);
            if (t != null) m.ServerCreaInMano(t.risultato);
            Pulisci();
        }
    }

    void Update()
    {
        if (IsServer && IsSpawned)
        {
            if (Time.time - ultimaMescolata > 0.25f && mescolata.Value > 0f)
                mescolata.Value = Mathf.MoveTowards(mescolata.Value, 0f, Time.deltaTime * 4f);
            if (!Vuoto && progresso.Value < 1f)
                progresso.Value = Mathf.Min(1f, progresso.Value + Time.deltaTime * mescolata.Value / lavoro);
        }
        Grafica();
    }

    // ------------------------------------------------------------------ CLIENT
    public string Testo(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing != null)
        {
            if (!Vuoto || ing.piatto || ing.utensile || TaglioPer(ing.id) == null) return null;
            return "Metti sul tagliere: " + ing.nome;
        }
        if (Fatto)
        {
            var t = TaglioPer(Sopra);
            var r = t != null ? t.risultato.GetComponent<Ingrediente>() : null;
            return "Prendi " + (r != null ? r.nome : Ingrediente.Nome(Sopra) + " tagliata");
        }
        return null;
    }

    public string TestoMescola(ManiGiocatore m) => !Vuoto && !Fatto ? "Taglia" : null;

    void Grafica()
    {
        if (coltello == null) CreaGrafica();
        var p = transform.TransformPoint(punto);
        float m = mescolata.Value;

        // il coltello: su e giu' quando tagliate, sennò riposa di lato
        if (m > 0.04f && !Vuoto && !Fatto)
        {
            faseColtello += Time.deltaTime * Mathf.Lerp(5f, 16f, m);
            float su = Mathf.Abs(Mathf.Sin(faseColtello));
            coltello.position = p + transform.right * 0.02f + Vector3.up * (0.03f + su * 0.16f);
            coltello.rotation = transform.rotation * Quaternion.Euler(0f, 90f, -10f + su * 25f);
            // "toc" ogni volta che la lama tocca il tagliere
            if (colpoPrec > 0.25f && su <= 0.25f) { Toc(); scossone = 1f; }
            colpoPrec = su;
        }
        else
        {
            coltello.position = Vector3.Lerp(coltello.position, p + transform.right * 0.26f + Vector3.up * 0.012f, Time.deltaTime * 10f);
            coltello.rotation = Quaternion.Slerp(coltello.rotation, transform.rotation * Quaternion.Euler(0f, 15f, 90f), Time.deltaTime * 10f);
        }

        // l'ingrediente: se ci sono i modelli veri, intero e poi tagliato; sennò cubetti
        var col = Ingrediente.Colore(Sopra);
        scossone = Mathf.MoveTowards(scossone, 0f, Time.deltaTime * 6f);
        if (AggiornaModelli(p)) { SchedaTagliere(m, col); return; }
        int n = Vuoto ? 0 : 1 + Mathf.FloorToInt(Mathf.Clamp01(progresso.Value) * 6.99f);
        while (pezzi.Count < 8)
        {
            var c = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(c.GetComponent<Collider>());
            c.transform.SetParent(contPezzi, false);
            c.GetComponent<Renderer>().shadowCastingMode = ShadowCastingMode.Off;
            pezzi.Add(c.transform);
            pezziR.Add(c.GetComponent<Renderer>());
        }
        contPezzi.position = p;
        contPezzi.rotation = transform.rotation;
        for (int i = 0; i < pezzi.Count; i++)
        {
            bool on = i < n;
            pezzi[i].gameObject.SetActive(on);
            if (!on) continue;
            pezziR[i].material.color = col;
            if (n == 1)
            {
                pezzi[i].localPosition = new Vector3(0f, 0.045f, 0f);
                pezzi[i].localScale = new Vector3(0.2f, 0.09f, 0.09f);
                pezzi[i].localRotation = Quaternion.identity;
            }
            else
            {
                float x = Mathf.Lerp(-0.12f, 0.12f, i / (float)(n - 1)) + (i % 2) * 0.01f;
                pezzi[i].localPosition = new Vector3(x, 0.025f, (i % 3 - 1) * 0.015f);
                pezzi[i].localScale = new Vector3(0.24f / n, 0.05f, 0.08f);
                pezzi[i].localRotation = Quaternion.Euler(0f, i * 17f, 0f);
            }
        }

        SchedaTagliere(m, col);
    }

    // mostra il modello dell'ingrediente (intero finche' non e' tagliato a meta', poi quello tagliato)
    bool AggiornaModelli(Vector3 p)
    {
        var t = Vuoto ? null : TaglioPer(Sopra);
        if (t == null || t.intero == null) { Nascondi(); return t != null ? false : Vuoto && visIntero != null; }
        if (visPer != Sopra)
        {
            Nascondi();
            visIntero = Copia(t.intero);
            visTagliato = Copia(t.risultato);
            visPer = Sopra;
        }
        bool tagliato = progresso.Value >= 0.5f;
        foreach (var r in pezzi) r.gameObject.SetActive(false);
        if (visIntero) visIntero.SetActive(!tagliato);
        if (visTagliato) visTagliato.SetActive(tagliato);
        var vis = tagliato ? visTagliato : visIntero;
        if (vis != null)
        {
            // salta un pochino a ogni colpo di coltello
            vis.transform.position = p + Vector3.up * (0.05f + scossone * 0.02f);
            vis.transform.rotation = transform.rotation * Quaternion.Euler(0f, 90f + scossone * 6f, 0f);
        }
        return true;
    }

    void Nascondi()
    {
        if (visIntero) Destroy(visIntero);
        if (visTagliato) Destroy(visTagliato);
        visIntero = visTagliato = null;
        visPer = "";
    }

    // copia solo la parte grafica di un prefab ingrediente (il figlio "Modello")
    GameObject Copia(GameObject prefab)
    {
        if (prefab == null) return null;
        var m = prefab.transform.Find("Modello");
        var g = Instantiate(m != null ? m.gameObject : prefab);
        foreach (var c in g.GetComponentsInChildren<Collider>()) Destroy(c);
        foreach (var b in g.GetComponentsInChildren<MonoBehaviour>()) Destroy(b);
        g.transform.SetParent(transform, true);
        return g;
    }

    void SchedaTagliere(float m, Color col)
    {
        // scheda
        float dist = UIPostazione.Distanza(transform);
        if (dist > distanzaUI) return;
        var d = dati;
        d.Pulisci();
        d.titolo = titolo;
        if (Vuoto)
        {
            var nomi = new List<string>();
            foreach (var t in tagli) if (t != null) nomi.Add(Ingrediente.Nome(t.da));
            d.vuoto = "Porta qui: " + string.Join(", ", nomi) + "\nPoi tieni premuto e muovi il mouse su e giu'!";
            d.stato = "VUOTO"; d.coloreStato = UIStile.Grigio;
        }
        else
        {
            d.chips.Add((Ingrediente.Nome(Sopra), col));
            var t = TaglioPer(Sopra);
            var r = t != null ? t.risultato.GetComponent<Ingrediente>() : null;
            if (r != null) { d.riga1 = "Diventa: " + r.nome; d.coloreRiga1 = UIStile.Verde; }
            d.barra1 = progresso.Value; d.coloreBarra1 = UIStile.Giallo;
            d.testoBarra1 = "Taglio " + Mathf.RoundToInt(progresso.Value * 100) + "%";
            if (Fatto) { d.stato = "TAGLIATO!"; d.coloreStato = UIStile.Verde; d.pulsaStato = true; }
            else if (m > 0.3f) { d.stato = "TAGLIA!"; d.coloreStato = UIStile.Arancio; }
            else { d.stato = "TAGLIA!"; d.coloreStato = UIStile.Rosso; d.pulsaStato = true; }
        }
        UIPostazione.Proponi(d, dist);
    }

    void CreaGrafica()
    {
        if (modelloColtello != null)
        {
            coltello = Instantiate(modelloColtello).transform;
            coltello.name = "Coltello";
            foreach (var c in coltello.GetComponentsInChildren<Collider>()) Destroy(c);
            coltello.SetParent(transform, true);
            contPezzi = new GameObject("Pezzi").transform;
            contPezzi.SetParent(transform, true);
            var ls0 = transform.lossyScale;
            contPezzi.localScale = new Vector3(1f / ls0.x, 1f / ls0.y, 1f / ls0.z);
            audioSrc = gameObject.AddComponent<AudioSource>();
            audioSrc.spatialBlend = 1f; audioSrc.maxDistance = 20f; audioSrc.playOnAwake = false;
            return;
        }
        coltello = new GameObject("Coltello").transform;
        var lama = GameObject.CreatePrimitive(PrimitiveType.Cube);
        Destroy(lama.GetComponent<Collider>());
        lama.transform.SetParent(coltello, false);
        lama.transform.localScale = new Vector3(0.012f, 0.06f, 0.22f);
        lama.transform.localPosition = new Vector3(0f, 0f, 0.08f);
        lama.GetComponent<Renderer>().material.color = new Color(0.78f, 0.8f, 0.82f);
        var manico = GameObject.CreatePrimitive(PrimitiveType.Cube);
        Destroy(manico.GetComponent<Collider>());
        manico.transform.SetParent(coltello, false);
        manico.transform.localScale = new Vector3(0.025f, 0.035f, 0.12f);
        manico.transform.localPosition = new Vector3(0f, 0.01f, -0.09f);
        manico.GetComponent<Renderer>().material.color = new Color(0.4f, 0.24f, 0.12f);
        coltello.SetParent(transform, true);
        contPezzi = new GameObject("Pezzi").transform;
        contPezzi.SetParent(transform, true);
        // le scale del tavolo non devono deformare coltello e pezzi
        var ls = transform.lossyScale;
        coltello.localScale = contPezzi.localScale = new Vector3(1f / ls.x, 1f / ls.y, 1f / ls.z);
        audioSrc = gameObject.AddComponent<AudioSource>();
        audioSrc.spatialBlend = 1f; audioSrc.maxDistance = 20f; audioSrc.playOnAwake = false;
    }

    static AudioClip clipToc;
    void Toc()
    {
        if (clipToc == null)
        {
            const int sr = 22050; int n = sr / 10;
            var d = new float[n];
            var rnd = new System.Random(2);
            for (int i = 0; i < n; i++)
            {
                float x = i / (float)sr;
                d[i] = (Mathf.Sin(2f * Mathf.PI * 900f * x) * 0.6f + ((float)rnd.NextDouble() * 2f - 1f) * 0.4f) * Mathf.Exp(-60f * x);
            }
            clipToc = AudioClip.Create("toc", n, 1, sr, false);
            clipToc.SetData(d, 0);
        }
        audioSrc.pitch = Random.Range(0.9f, 1.15f);
        audioSrc.PlayOneShot(clipToc, 0.6f);
    }
}
