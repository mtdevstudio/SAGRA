using System.Collections.Generic;
using System.Text;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;

// IL CALDERONE
//  - E con un ingrediente in mano: lo butti dentro, il livello sale, parte il bollore
//  - Tieni premuto il tasto sinistro e GIRA IL MOUSE IN CERCHIO: impugni il mestolo e mescoli.
//    Se non mescoli cuoce lentissimo e la zuppa "si attacca" sul fondo: se la barra si riempie, bruciata.
//  - Quando e' pronta: E a mani vuote = prendi una porzione
//  - Bruciata: E = svuota. Se la lasci li' troppo... prende fuoco (serve il secchio del pozzo)
// Oggetto in scena: modello del pentolone + Collider + NetworkObject + Calderone
public class Calderone : NetworkBehaviour, IInteragibile, IMescolabile
{
    public enum Stato : byte { Vuoto, Cuoce, Pronto, Bruciato }

    [Header("Ricette")]
    public List<Ricetta> ricette = new List<Ricetta>();
    [Tooltip("Cosa esce se gli ingredienti non fanno nessuna ricetta")]
    public GameObject risultatoGenerico;
    public string nomeGenerico = "Sbobba";
    public int capienza = 4;
    public float tempoBase = 12f;
    public float bruciaDopoBase = 10f;

    [Header("Mescolare")]
    [Tooltip("Senza mescolare cuoce a questa velocita' (0.15 = quasi ferma)")]
    [Range(0f, 1f)] public float velocitaSenzaMescolare = 0.15f;
    [Tooltip("Secondi senza mescolare prima che si attacchi e bruci")]
    public float secondiPrimaCheSiAttacchi = 9f;
    [Tooltip("Lascia vuoto: viene creato un mestolo semplice")]
    public Transform mestolo;

    [Header("Liquido (posizioni LOCALI rispetto al calderone)")]
    public Transform liquido;
    public Vector3 centro = new Vector3(0f, 0f, 0f);
    public float raggio = 0.33f;
    public float altezzaVuoto = 0.5f;
    public float altezzaPieno = 0.84f;
    [Tooltip("Colore del brodo appena butti dentro il primo ingrediente")]
    public Color coloreAcqua = new Color(0.86f, 0.72f, 0.36f);
    public Color coloreBruciato = new Color(0.12f, 0.1f, 0.08f);

    [Header("Fuoco")]
    [Tooltip("Secondi da bruciato prima che prenda fuoco (serve un componente Incendio)")]
    public float secondiPrimaDelFuoco = 6f;

    [Header("UI")]
    public string titolo = "Calderone";
    public float altezzaUI = 1.6f;
    public float distanzaUI = 3.5f;

    [Header("Suoni (opzionali)")]
    public AudioSource sorgenteBollore;
    public AudioClip plop;

    NetworkList<FixedString32Bytes> dentro;
    NetworkVariable<float> progresso = new NetworkVariable<float>();
    NetworkVariable<float> attaccato = new NetworkVariable<float>();
    NetworkVariable<byte> stato = new NetworkVariable<byte>();
    NetworkVariable<int> porzioni = new NetworkVariable<int>();
    NetworkVariable<float> mescolata = new NetworkVariable<float>();

    float ultimaMescolata;          // server
    float tempoBruciato;            // server
    Incendio incendio;
    float livelloVis, angoloMestolo, giroLiquido;
    bool preparato;
    Renderer liqRend;
    Material liqMat;
    EffettiPentola fx;
    readonly List<string> lista = new List<string>();
    readonly StringBuilder sb = new StringBuilder();
    readonly DatiPostazione dati = new DatiPostazione();

    Stato S => (Stato)stato.Value;

    void Awake()
    {
        dentro = new NetworkList<FixedString32Bytes>();
        // misure sbagliate salvate dalla prima versione dello strumento (contava anche il treppiede)
        if (name.StartsWith("Pentolone") && altezzaPieno > 1.2f)
        {
            centro = Vector3.zero; raggio = 0.33f; altezzaVuoto = 0.5f; altezzaPieno = 0.84f;
        }
        // brodo giallino da subito (prima era acqua azzurra)
        if (coloreAcqua.b > coloreAcqua.r) coloreAcqua = new Color(0.86f, 0.72f, 0.36f);
        incendio = GetComponent<Incendio>();
        if (incendio != null) incendio.dopoSpento += Svuota;
    }
    void Start() { Prepara(); }
    public override void OnNetworkSpawn()
    {
        Prepara();
        if (IsServer) GameManager.NuovaSerata += Svuota;
    }
    public override void OnNetworkDespawn() { GameManager.NuovaSerata -= Svuota; }
    public override void OnDestroy() { if (fx) Destroy(fx.gameObject); base.OnDestroy(); }

    void Prepara()
    {
        if (preparato) return;
        preparato = true;
        if (liquido == null)
        {
            var c = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            Destroy(c.GetComponent<Collider>());
            c.name = "Liquido";
            liquido = c.transform;
            liquido.SetParent(transform, false);
            var ls = transform.lossyScale;
            liquido.localScale = new Vector3(raggio * 2f / ls.x, 0.01f / ls.y, raggio * 2f / ls.z);
        }
        liqRend = liquido.GetComponent<Renderer>();
        if (liqRend) liqMat = liqRend.material;
        if (mestolo == null) mestolo = CreaMestolo();
        fx = EffettiPentola.Crea(name);
    }

    Transform CreaMestolo()
    {
        var root = new GameObject("Mestolo").transform;
        root.SetParent(transform, false);
        var ls = transform.lossyScale;
        root.localScale = new Vector3(1f / ls.x, 1f / ls.y, 1f / ls.z);
        var legno = new Color(0.55f, 0.36f, 0.2f);
        // pivot = paletta (sta nel liquido), il manico sale da li'
        var manico = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
        Destroy(manico.GetComponent<Collider>());
        manico.transform.SetParent(root, false);
        manico.transform.localScale = new Vector3(0.032f, 0.36f, 0.032f);
        manico.transform.localPosition = new Vector3(0f, 0.36f, 0f);
        manico.GetComponent<Renderer>().material.color = legno;
        var paletta = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        Destroy(paletta.GetComponent<Collider>());
        paletta.transform.SetParent(root, false);
        paletta.transform.localScale = new Vector3(0.12f, 0.05f, 0.1f);
        paletta.transform.localPosition = Vector3.zero;
        paletta.GetComponent<Renderer>().material.color = legno;
        return root;
    }

    Vector3 Div(Vector3 v) => v;   // le posizioni sono gia' nello spazio locale del calderone

    // pezzetti degli ingredienti che galleggiano e girano col mestolo
    readonly List<Transform> pezzi = new List<Transform>();
    readonly List<Renderer> pezziR = new List<Renderer>();
    Transform contPezzi;
    void AggiornaPezzi(List<string> l, float yLocale, float m)
    {
        if (contPezzi == null)
        {
            contPezzi = new GameObject("Pezzi").transform;
            contPezzi.SetParent(transform, false);
            var ls = transform.lossyScale;
            contPezzi.localScale = new Vector3(1f / ls.x, 1f / ls.y, 1f / ls.z);
        }
        int serve = Mathf.Min(l.Count * 3, 12);
        while (pezzi.Count < serve)
        {
            var c = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(c.GetComponent<Collider>());
            c.transform.SetParent(contPezzi, false);
            c.transform.localScale = Vector3.one * Random.Range(0.035f, 0.055f);
            pezzi.Add(c.transform);
            pezziR.Add(c.GetComponent<Renderer>());
        }
        var ls2 = transform.lossyScale;
        for (int i = 0; i < pezzi.Count; i++)
        {
            bool on = i < serve && livelloVis > 0.05f;
            pezzi[i].gameObject.SetActive(on);
            if (!on) continue;
            pezziR[i].material.color = S == Stato.Bruciato ? coloreBruciato * 1.5f : Ingrediente.Colore(l[i / 3]);
            float baseAng = i * 137.5f;                       // sparsi bene (angolo aureo)
            float r = raggio * (0.2f + 0.6f * ((i * 0.618f) % 1f));
            float a = (baseAng + giroLiquido * (1.2f - r / raggio * 0.5f)) * Mathf.Deg2Rad;
            float bob = Mathf.Sin(Time.time * 3f + i) * 0.008f + (S == Stato.Cuoce || S == Stato.Pronto ? Mathf.Sin(Time.time * 9f + i * 2f) * 0.006f : 0f);
            var p = new Vector3(centro.x + Mathf.Cos(a) * r, yLocale + 0.012f + bob, centro.z + Mathf.Sin(a) * r);
            pezzi[i].localPosition = new Vector3(p.x * ls2.x, p.y * ls2.y, p.z * ls2.z);
            pezzi[i].localRotation = Quaternion.Euler(i * 40f, giroLiquido * 0.5f + i * 70f, i * 25f);
        }
    }

    List<string> Lista()
    {
        lista.Clear();
        foreach (var s in dentro) lista.Add(s.ToString());
        return lista;
    }

    Ricetta RicettaEsatta(List<string> l)
    {
        foreach (var r in ricette) if (r != null && r.Corrisponde(l)) return r;
        return null;
    }

    float TempoCottura(Ricetta r) => r != null ? r.tempoCottura : tempoBase;
    float BruciaDopo(Ricetta r) => r != null ? r.bruciaDopo : bruciaDopoBase;
    int PorzioniTotali(Ricetta r, int n) => r != null && r.porzioni > 0 ? r.porzioni : n;

    void Update()
    {
        if (!preparato) return;
        if (IsServer) Logica();
        Grafica();
    }

    // ------------------------------------------------------------------ SERVER
    public void ServerMescola(float velocita)
    {
        if (velocita > 0.05f) ultimaMescolata = Time.time;
        mescolata.Value = Mathf.Max(velocita, mescolata.Value * 0.5f);
    }

    void Logica()
    {
        // la mescolata decade se nessuno gira piu'
        if (Time.time - ultimaMescolata > 0.25f && mescolata.Value > 0f)
            mescolata.Value = Mathf.MoveTowards(mescolata.Value, 0f, Time.deltaTime * 4f);

        var s = S;
        // lasciato bruciato troppo a lungo: prende fuoco
        if (s == Stato.Bruciato && incendio != null && !incendio.Acceso)
        {
            tempoBruciato += Time.deltaTime;
            if (tempoBruciato > secondiPrimaDelFuoco) incendio.ServerAccendi();
        }
        else tempoBruciato = 0f;
        if (s != Stato.Cuoce && s != Stato.Pronto) return;
        var r = RicettaEsatta(Lista());
        float tc = TempoCottura(r);
        float m = mescolata.Value;

        if (s == Stato.Cuoce)
        {
            progresso.Value += Time.deltaTime / tc * Mathf.Lerp(velocitaSenzaMescolare, 1f, m);
            // se non mescoli si attacca, se mescoli si stacca
            float delta = (m < 0.2f ? 1f : -1.5f * m) * Time.deltaTime / secondiPrimaCheSiAttacchi;
            attaccato.Value = Mathf.Clamp01(attaccato.Value + delta);
            if (attaccato.Value >= 1f) { stato.Value = (byte)Stato.Bruciato; return; }
            if (progresso.Value >= 1f)
            {
                stato.Value = (byte)Stato.Pronto;
                porzioni.Value = PorzioniTotali(r, dentro.Count);
            }
        }
        else // Pronto: se lo lasci li', brucia
        {
            progresso.Value += Time.deltaTime / tc;
            if ((progresso.Value - 1f) * tc > BruciaDopo(r)) stato.Value = (byte)Stato.Bruciato;
        }
    }

    public void Interagisci(ManiGiocatore m)
    {
        if (incendio != null && incendio.Acceso) { incendio.Interagisci(m); return; }
        var s = S;
        var ing = m.InMano;
        if (ing != null)
        {
            if (ing.piatto || ing.utensile || dentro.Count >= capienza || s == Stato.Pronto || s == Stato.Bruciato) return;
            ing.ServerVolaDentro(PuntoLiquido());
            m.ServerPrendi();
            dentro.Add(new FixedString32Bytes(ing.id));
            if (s == Stato.Vuoto) { stato.Value = (byte)Stato.Cuoce; progresso.Value = 0f; attaccato.Value = 0f; }
            else progresso.Value *= 0.6f;     // ingrediente freddo: rallenta un po'
            PlopRpc();
            return;
        }
        if (s == Stato.Pronto)
        {
            var r = RicettaEsatta(Lista());
            var pref = r != null && r.risultato != null ? r.risultato : risultatoGenerico;
            if (pref != null) m.ServerCreaInMano(pref);
            porzioni.Value--;
            if (porzioni.Value <= 0) Svuota();
        }
        else if (s == Stato.Bruciato) Svuota();
    }

    void Svuota()
    {
        if (!IsServer) return;
        tempoBruciato = 0f;
        dentro.Clear();
        stato.Value = (byte)Stato.Vuoto;
        progresso.Value = 0f;
        attaccato.Value = 0f;
        porzioni.Value = 0;
    }

    [Rpc(SendTo.Everyone)]
    void PlopRpc()
    {
        if (plop != null) AudioSource.PlayClipAtPoint(plop, PuntoLiquido());
    }

    // ------------------------------------------------------------------ CLIENT
    public string Testo(ManiGiocatore m)
    {
        if (incendio != null && incendio.Acceso) return incendio.Testo(m);
        var s = S;
        var ing = m.InMano;
        if (ing != null)
        {
            if (ing.piatto || ing.utensile || s == Stato.Pronto || s == Stato.Bruciato || dentro.Count >= capienza) return null;
            return "Butta dentro " + ing.nome;
        }
        if (s == Stato.Pronto)
        {
            var r = RicettaEsatta(Lista());
            return "Prendi " + (r != null ? r.nome : nomeGenerico);
        }
        if (s == Stato.Bruciato) return "Svuota";
        return null;
    }

    public string TestoMescola(ManiGiocatore m) => S == Stato.Cuoce && (incendio == null || !incendio.Acceso) ? "Mescola" : null;

    Vector3 PuntoLiquido()
    {
        var p = centro;
        p.y = Mathf.Lerp(altezzaVuoto, altezzaPieno, Mathf.Max(livelloVis, 0.3f));
        return transform.TransformPoint(p);
    }

    void Grafica()
    {
        var s = S;
        var l = Lista();
        var r = RicettaEsatta(l);
        float tc = TempoCottura(r);

        // livello: sale con gli ingredienti, scende con le porzioni prese
        float liv = (float)l.Count / capienza;
        if (s == Stato.Pronto) liv *= (float)porzioni.Value / Mathf.Max(1, PorzioniTotali(r, l.Count));
        float target = l.Count == 0 ? 0f : Mathf.Lerp(0.2f, 1f, liv);
        livelloVis = Mathf.MoveTowards(livelloVis, target, Time.deltaTime * 0.8f);
        liquido.gameObject.SetActive(livelloVis > 0.01f);
        var lp = centro;
        lp.y = Mathf.Lerp(altezzaVuoto, altezzaPieno, livelloVis);
        liquido.localPosition = lp;

        // il liquido gira quando mescoli
        float m = mescolata.Value;
        giroLiquido += (m * 360f + (s == Stato.Cuoce || s == Stato.Pronto ? 14f : 0f)) * Time.deltaTime;
        liquido.localRotation = Quaternion.Euler(0f, giroLiquido, 0f);

        // colore
        Color colRicetta = r != null ? r.colore : new Color(0.55f, 0.47f, 0.3f);
        Color c = s == Stato.Bruciato ? coloreBruciato
                : Color.Lerp(coloreAcqua, colRicetta, s == Stato.Vuoto ? 0f : Mathf.Clamp01(progresso.Value));
        if (s == Stato.Cuoce) c = Color.Lerp(c, coloreBruciato, attaccato.Value * 0.5f);
        if (s == Stato.Pronto) c = Color.Lerp(c, coloreBruciato, Mathf.Clamp01((progresso.Value - 1f) * tc / BruciaDopo(r)) * 0.6f);
        if (liqMat) liqMat.color = c;

        // mestolo: la paletta gira dentro il liquido, il manico inclinato verso il bordo
        if (mestolo != null)
        {
            float vel = s == Stato.Vuoto ? 0f : Mathf.Lerp(25f, 560f, m);
            angoloMestolo += vel * Time.deltaTime;
            float rad = angoloMestolo * Mathf.Deg2Rad;
            var radiale = new Vector3(Mathf.Cos(rad), 0f, Mathf.Sin(rad));
            var tangente = new Vector3(-Mathf.Sin(rad), 0f, Mathf.Cos(rad));
            float yPaletta = Mathf.Lerp(altezzaVuoto, altezzaPieno, Mathf.Max(livelloVis, 0.25f)) - 0.07f;
            var mp = centro + radiale * (raggio * 0.42f);
            mp.y = yPaletta;
            mestolo.localPosition = Div(mp);
            // inclinazione verso l'esterno + un po' di "trascinamento" nella direzione del giro
            mestolo.localRotation = Quaternion.AngleAxis(-22f, tangente) * Quaternion.AngleAxis(-8f * m, radiale)
                                    * Quaternion.Euler(0f, -angoloMestolo, 0f);
        }

        AggiornaPezzi(l, lp.y, m);

        // effetti
        float bolle = s == Stato.Cuoce ? 0.45f + m : s == Stato.Pronto ? 1.2f : 0f;
        float fumo = s == Stato.Bruciato ? 1.3f : s == Stato.Cuoce ? 0.2f + attaccato.Value * 0.8f : s == Stato.Pronto ? 0.5f : 0f;
        Color colFumo = s == Stato.Bruciato || attaccato.Value > 0.6f ? new Color(0.1f, 0.1f, 0.1f) : new Color(0.95f, 0.95f, 0.95f);
        fx.Aggiorna(PuntoLiquido(), raggio, bolle, c, fumo, colFumo);

        if (sorgenteBollore != null)
        {
            bool suona = s == Stato.Cuoce || s == Stato.Pronto;
            if (suona && !sorgenteBollore.isPlaying) sorgenteBollore.Play();
            if (!suona && sorgenteBollore.isPlaying) sorgenteBollore.Stop();
        }

        // scheda sopra il calderone
        float dist = UIPostazione.Distanza(transform);
        if (dist > distanzaUI) return;
        var d = dati;
        d.Pulisci();
        d.titolo = titolo;
        foreach (var id in l) d.chips.Add((Ingrediente.Nome(id), Ingrediente.Colore(id)));
        if (l.Count == 0)
        {
            sb.Clear();
            foreach (var ric in ricette)
                if (ric != null) sb.Append(ric.nome).Append(":  ").Append(ric.ElencoIngredienti()).Append('\n');
            d.vuoto = sb.ToString().TrimEnd();
            d.stato = "VUOTO"; d.coloreStato = UIStile.Grigio;
        }
        else
        {
            if (r != null) { d.riga1 = "Ricetta: " + r.nome; d.coloreRiga1 = UIStile.Verde; }
            else
            {
                Ricetta verso = null; List<string> manca = null;
                foreach (var ric in ricette)
                {
                    if (ric == null) continue;
                    var mm = ric.Mancanti(l);
                    if (mm != null && (manca == null || mm.Count < manca.Count)) { verso = ric; manca = mm; }
                }
                if (verso != null)
                {
                    d.riga1 = "Verso: " + verso.nome;
                    sb.Clear();
                    sb.Append("Manca: ");
                    for (int i = 0; i < manca.Count; i++) { if (i > 0) sb.Append(", "); sb.Append(Ingrediente.Nome(manca[i])); }
                    d.riga2 = sb.ToString(); d.coloreRiga2 = UIStile.Giallo;
                }
                else { d.riga1 = "Nessuna ricetta... viene la " + nomeGenerico; d.coloreRiga1 = UIStile.Arancio; }
            }
            if (l.Count >= capienza && s == Stato.Cuoce) d.riga2 = string.IsNullOrEmpty(d.riga2) ? "Pieno" : d.riga2;
        }

        if (incendio != null && incendio.Acceso) { incendio.Riempi(d); UIPostazione.Proponi(d, dist); return; }
        switch (s)
        {
            case Stato.Cuoce:
                d.stato = m > 0.3f ? "BOLLE" : "MESCOLA!";
                d.coloreStato = m > 0.3f ? UIStile.Arancio : UIStile.Rosso;
                d.pulsaStato = m <= 0.3f;
                d.barra1 = progresso.Value; d.coloreBarra1 = UIStile.Giallo;
                d.testoBarra1 = "Cottura " + Mathf.RoundToInt(progresso.Value * 100) + "%";
                d.barra2 = attaccato.Value;
                d.coloreBarra2 = Color.Lerp(UIStile.Arancio, UIStile.Rosso, attaccato.Value);
                d.testoBarra2 = attaccato.Value > 0.6f ? "SI ATTACCA!!" : "Fondo";
                d.trema = attaccato.Value > 0.75f;
                break;
            case Stato.Pronto:
                float b = Mathf.Clamp01((progresso.Value - 1f) * tc / BruciaDopo(r));
                d.stato = b > 0.5f ? "SI BRUCIA!" : "PRONTO!";
                d.coloreStato = b > 0.5f ? UIStile.Rosso : UIStile.Verde;
                d.pulsaStato = true;
                d.trema = b > 0.7f;
                d.barra1 = 1f - b; d.coloreBarra1 = Color.Lerp(UIStile.Verde, UIStile.Rosso, b);
                d.testoBarra1 = "Porzioni: " + porzioni.Value;
                break;
            case Stato.Bruciato:
                d.stato = "BRUCIATO"; d.coloreStato = new Color(0.25f, 0.08f, 0.06f);
                d.riga2 = "Premi E per svuotare"; d.coloreRiga2 = UIStile.CremaScura;
                break;
        }
        UIPostazione.Proponi(d, dist);
    }

    void OnDrawGizmosSelected()
    {
        Gizmos.color = Color.cyan; Cerchio(altezzaVuoto);
        Gizmos.color = Color.yellow; Cerchio(altezzaPieno);
    }

    void Cerchio(float y)
    {
        Vector3 prev = Vector3.zero;
        for (int i = 0; i <= 24; i++)
        {
            float a = i / 24f * Mathf.PI * 2f;
            var p = transform.TransformPoint(new Vector3(centro.x, y, centro.z)) + new Vector3(Mathf.Cos(a), 0, Mathf.Sin(a)) * raggio;
            if (i > 0) Gizmos.DrawLine(prev, p);
            prev = p;
        }
    }
}
