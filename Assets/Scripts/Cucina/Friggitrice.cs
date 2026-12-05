using System.Collections.Generic;
using System.Text;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;

// FRIGGITRICE A IMMERSIONE
//  - E con un ingrediente friggibile in mano: va nel cestello, il cestello si CALA nell'olio e sfrigola
//  - E a mani vuote mentre frigge: ALZA il cestello (si ferma). E di nuovo: lo ricali.
//  - Cotto: alza e prendi. Lasciato giu' troppo: bruciato.
// Oggetto in scena: modello + Collider + NetworkObject + Friggitrice (+ il cestello come figlio, da assegnare)
// Si chiama Friggitrice per non scontrarsi col vostro vecchio Fryer.cs.
public class Friggitrice : NetworkBehaviour, IInteragibile
{
    [Header("Ricette: UN ingrediente -> un fritto (es. patata -> Patatine)")]
    public List<Ricetta> ricette = new List<Ricetta>();
    [Tooltip("Opzionale: piatto 'bruciato' da buttare. Se vuoto, il bruciato si svuota e basta")]
    public GameObject risultatoBruciato;
    [Tooltip("Il cestello risale da solo quando e' cotto (piu' facile, niente bruciato)")]
    public bool alzaDaSola = false;
    public float tempoBase = 8f;
    public float bruciaDopoBase = 6f;

    [Header("Cestello")]
    public Transform cestello;
    [Tooltip("Di quanto scende il cestello (metri)")]
    public float discesa = 0.25f;
    public float velocita = 3f;
    [Tooltip("Dove stanno le patatine dentro il cestello (locale al cestello, o alla friggitrice se non c'e' cestello)")]
    public Vector3 offsetFritti = new Vector3(0f, 0.05f, 0f);

    [Header("Olio (posizione LOCALE rispetto alla friggitrice)")]
    public Vector3 centroOlio = new Vector3(0f, 0.8f, 0f);
    public float raggioOlio = 0.18f;

    [Header("UI")]
    public string titolo = "Friggitrice";
    public float altezzaUI = 1.5f;
    public float distanzaUI = 3.5f;

    [Header("Suoni (opzionali)")]
    public AudioSource sfrigolio;
    public AudioClip plop;

    NetworkVariable<FixedString32Bytes> dentro = new NetworkVariable<FixedString32Bytes>();
    NetworkVariable<bool> giu = new NetworkVariable<bool>();
    NetworkVariable<float> progresso = new NetworkVariable<float>();

    Vector3 posAlto;
    float scesa;      // 0 alto .. 1 giu', animata
    bool preparato;
    Transform fritti;
    readonly List<Renderer> frittiR = new List<Renderer>();
    EffettiPentola fx;
    readonly StringBuilder sb = new StringBuilder();
    readonly DatiPostazione dati = new DatiPostazione();

    string Id => dentro.Value.ToString();

    void Start() { Prepara(); }
    public override void OnNetworkSpawn() { Prepara(); }
    public override void OnDestroy() { if (fx) Destroy(fx.gameObject); base.OnDestroy(); }

    void Prepara()
    {
        if (preparato) return;
        preparato = true;
        if (cestello != null) posAlto = cestello.localPosition;
        // patatine finte: 7 bastoncini che cambiano colore con la cottura
        var parent = cestello != null ? cestello : transform;
        fritti = new GameObject("Fritti").transform;
        fritti.SetParent(parent, false);
        var ls = parent.lossyScale;
        fritti.localScale = new Vector3(1f / ls.x, 1f / ls.y, 1f / ls.z);
        fritti.localPosition = cestello != null ? offsetFritti : centroOlio + offsetFritti;
        for (int i = 0; i < 7; i++)
        {
            var b = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Destroy(b.GetComponent<Collider>());
            b.transform.SetParent(fritti, false);
            b.transform.localScale = new Vector3(0.025f, 0.025f, 0.13f);
            b.transform.localPosition = new Vector3(Random.Range(-0.06f, 0.06f), Random.Range(0f, 0.04f), Random.Range(-0.05f, 0.05f));
            b.transform.localRotation = Quaternion.Euler(Random.Range(-20f, 20f), Random.Range(0f, 180f), Random.Range(-20f, 20f));
            frittiR.Add(b.GetComponent<Renderer>());
        }
        fx = EffettiPentola.Crea(name);
    }

    Ricetta RicettaPer(string id)
    {
        foreach (var r in ricette)
            if (r != null && r.ingredienti.Count == 1 && r.ingredienti[0] == id) return r;
        return null;
    }

    float Tc(Ricetta r) => r != null ? r.tempoCottura : tempoBase;
    float Bd(Ricetta r) => r != null ? r.bruciaDopo : bruciaDopoBase;
    bool Bruciato(Ricetta r) => progresso.Value > 1f && (progresso.Value - 1f) * Tc(r) > Bd(r);

    void Update()
    {
        if (!preparato) return;
        if (IsServer) Logica();
        Grafica();
    }

    // ------------------------------------------------------------------ SERVER
    void Logica()
    {
        if (!giu.Value || Id.Length == 0) return;
        var r = RicettaPer(Id);
        progresso.Value += Time.deltaTime / Tc(r);
        if (alzaDaSola && progresso.Value >= 1f) giu.Value = false;
    }

    public void Interagisci(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing != null)
        {
            if (ing.piatto || Id.Length > 0 || giu.Value || RicettaPer(ing.id) == null) return;
            ing.ServerVolaDentro(transform.TransformPoint(centroOlio));
            m.ServerPrendi();
            dentro.Value = new FixedString32Bytes(ing.id);
            progresso.Value = 0f;
            giu.Value = true;
            PlopRpc();
            return;
        }
        if (Id.Length == 0) return;
        if (giu.Value) { giu.Value = false; return; }              // alza
        var r = RicettaPer(Id);
        if (progresso.Value < 1f) { giu.Value = true; return; }     // non e' cotto: ricala
        if (Bruciato(r)) { if (risultatoBruciato != null) m.ServerCreaInMano(risultatoBruciato); }
        else if (r != null && r.risultato != null) m.ServerCreaInMano(r.risultato);
        dentro.Value = default;
        progresso.Value = 0f;
    }

    [Rpc(SendTo.Everyone)]
    void PlopRpc()
    {
        if (plop != null) AudioSource.PlayClipAtPoint(plop, transform.TransformPoint(centroOlio));
    }

    // ------------------------------------------------------------------ CLIENT
    public string Testo(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing != null)
        {
            if (ing.piatto || Id.Length > 0 || giu.Value) return null;
            return RicettaPer(ing.id) != null ? "Friggi " + ing.nome : null;
        }
        if (Id.Length == 0) return null;
        if (giu.Value) return "Alza il cestello";
        var r = RicettaPer(Id);
        if (progresso.Value < 1f) return "Cala il cestello";
        if (Bruciato(r)) return risultatoBruciato != null ? "Prendi (bruciato)" : "Svuota";
        return "Prendi " + (r != null ? r.nome : Ingrediente.Nome(Id));
    }

    void Grafica()
    {
        var id = Id;
        var r = id.Length > 0 ? RicettaPer(id) : null;
        bool bruciato = id.Length > 0 && Bruciato(r);

        // cestello che scende e sale
        scesa = Mathf.MoveTowards(scesa, giu.Value ? 1f : 0f, Time.deltaTime * velocita);
        if (cestello != null)
        {
            float k = scesa * scesa * (3f - 2f * scesa);
            cestello.localPosition = posAlto + Vector3.down * (discesa * k / Mathf.Max(0.0001f, cestello.parent ? cestello.parent.lossyScale.y : 1f));
        }

        // patatine: crudo -> dorato -> carbone
        fritti.gameObject.SetActive(id.Length > 0);
        if (id.Length > 0)
        {
            float p = progresso.Value;
            Color crudo = new Color(0.95f, 0.88f, 0.6f), cotto = new Color(0.9f, 0.62f, 0.18f), carbone = new Color(0.12f, 0.08f, 0.05f);
            Color c = p < 1f ? Color.Lerp(crudo, cotto, p)
                    : Color.Lerp(cotto, carbone, Mathf.Clamp01((p - 1f) * Tc(r) / Bd(r)));
            foreach (var rr in frittiR) rr.material.color = c;
        }

        bool frigge = giu.Value && id.Length > 0 && scesa > 0.8f;
        fx.Aggiorna(transform.TransformPoint(centroOlio), raggioOlio,
                    frigge ? 1.6f : 0f, new Color(1f, 0.9f, 0.5f),
                    bruciato ? 1.2f : (frigge ? 0.25f : 0f),
                    bruciato ? new Color(0.1f, 0.1f, 0.1f) : new Color(0.95f, 0.95f, 0.95f), 0.7f);

        if (sfrigolio != null)
        {
            if (frigge && !sfrigolio.isPlaying) sfrigolio.Play();
            if (!frigge && sfrigolio.isPlaying) sfrigolio.Stop();
        }

        // scheda sopra la friggitrice
        float dist = UIPostazione.Distanza(transform);
        if (dist > distanzaUI) return;
        var d = dati;
        d.Pulisci();
        d.titolo = titolo;
        if (id.Length == 0)
        {
            sb.Clear();
            foreach (var ric in ricette)
                if (ric != null) sb.Append(ric.ElencoIngredienti()).Append("  >  ").Append(ric.nome).Append('\n');
            d.vuoto = sb.ToString().TrimEnd();
            d.stato = "VUOTA"; d.coloreStato = UIStile.Grigio;
        }
        else
        {
            d.chips.Add((Ingrediente.Nome(id), Ingrediente.Colore(id)));
            if (r != null) { d.riga1 = "Diventa: " + r.nome; d.coloreRiga1 = UIStile.Verde; }
            float p = progresso.Value;
            if (bruciato) { d.stato = "BRUCIATO"; d.coloreStato = new Color(0.25f, 0.08f, 0.06f); }
            else if (p < 1f)
            {
                d.stato = giu.Value ? "FRIGGE" : "ALZATO"; d.coloreStato = giu.Value ? UIStile.Arancio : UIStile.Grigio;
                d.barra1 = p; d.coloreBarra1 = UIStile.Giallo; d.testoBarra1 = "Cottura " + Mathf.RoundToInt(p * 100) + "%";
            }
            else
            {
                float b = Mathf.Clamp01((p - 1f) * Tc(r) / Bd(r));
                d.stato = giu.Value && b > 0.4f ? "ALZALO!" : "PRONTO!";
                d.coloreStato = giu.Value && b > 0.4f ? UIStile.Rosso : UIStile.Verde;
                d.pulsaStato = true; d.trema = giu.Value && b > 0.6f;
                d.barra1 = 1f - b; d.coloreBarra1 = Color.Lerp(UIStile.Verde, UIStile.Rosso, b); d.testoBarra1 = giu.Value ? "Si sta bruciando" : "Pronto";
            }
        }
        UIPostazione.Proponi(d, dist);
    }

    void OnDrawGizmosSelected()
    {
        Gizmos.color = new Color(1f, 0.8f, 0.2f);
        Gizmos.DrawWireSphere(transform.TransformPoint(centroOlio), raggioOlio);
    }
}
