using System.Collections;
using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

// Qualsiasi cosa si tiene in mano: ingredienti crudi e piatti pronti.
// Prefab: modello + Collider + Rigidbody + NetworkObject + ClientNetworkTransform + Ingrediente
// (NIENTE NetworkRigidbody: la fisica la gestisce questo script)
[RequireComponent(typeof(Rigidbody))]
public class Ingrediente : NetworkBehaviour, IInteragibile
{
    static readonly Dictionary<string, string> nomi = new Dictionary<string, string>();
    static readonly Dictionary<string, Color> colori = new Dictionary<string, Color>
    {
        { "patata", new Color(0.85f, 0.66f, 0.38f) }, { "carota", new Color(1f, 0.5f, 0.12f) },
        { "cipolla", new Color(0.85f, 0.62f, 0.82f) }, { "carne", new Color(0.8f, 0.3f, 0.28f) },
        { "pane", new Color(0.9f, 0.72f, 0.42f) }, { "fagioli", new Color(0.6f, 0.35f, 0.25f) },
        { "zuppa", new Color(0.95f, 0.5f, 0.15f) }, { "zuppa_cipolle", new Color(0.9f, 0.75f, 0.45f) },
        { "sbobba", new Color(0.5f, 0.5f, 0.32f) },
        { "carota_tagliata", new Color(1f, 0.55f, 0.15f) }, { "cipolla_tagliata", new Color(0.92f, 0.75f, 0.9f) },
        { "patata_tagliata", new Color(0.95f, 0.8f, 0.5f) }, { "arrosto", new Color(0.55f, 0.28f, 0.12f) },
    };
    public static Color Colore(string id)
    {
        if (!string.IsNullOrEmpty(id) && colori.TryGetValue(id, out var c)) return c;
        return new Color(0.75f, 0.75f, 0.7f);
    }
    public static string Nome(string id)
    {
        if (string.IsNullOrEmpty(id)) return "";
        if (nomi.TryGetValue(id, out var n)) return n;
        return char.ToUpper(id[0]) + id.Substring(1);
    }

    [Tooltip("Identificativo usato nelle ricette, minuscolo: patata, carota, cipolla...")]
    public string id = "patata";
    public string nome = "Patata";
    [Tooltip("Piatto pronto: si serve ai clienti, non si rimette in pentola")]
    public bool piatto = false;
    [Tooltip("Attrezzo (es. secchio d'acqua): non si cucina e non fa scivolare")]
    public bool utensile = false;
    [Tooltip("Colore del pallino nella scheda delle pentole (alpha 0 = automatico)")]
    public Color colore = new Color(1f, 1f, 1f, 0f);
    [Header("Come sta in mano")]
    public Vector3 offsetInMano = Vector3.zero;
    public Vector3 rotazioneInMano = Vector3.zero;

    public NetworkVariable<ulong> possessore = new NetworkVariable<ulong>(ManiGiocatore.NESSUNO);
    NetworkVariable<bool> volando = new NetworkVariable<bool>(false);
    NetworkVariable<Vector3> bersaglio = new NetworkVariable<Vector3>();

    Rigidbody rb;
    Collider[] cols;
    Vector3 scalaBase, partenza, posIniziale;
    float t;
    bool rilasciatoLocale;

    public bool Tenuto => possessore.Value != ManiGiocatore.NESSUNO;
    public bool InVolo => volando.Value;

    void Awake()
    {
        rb = GetComponent<Rigidbody>();
        cols = GetComponentsInChildren<Collider>(true);
        scalaBase = transform.localScale;
        if (!string.IsNullOrEmpty(id))
        {
            nomi[id] = nome;
            if (colore.a > 0f) colori[id] = colore;
        }
    }

    public override void OnNetworkSpawn()
    {
        posIniziale = transform.position;
        possessore.OnValueChanged += (a, b) => { if (b != ManiGiocatore.NESSUNO) rilasciatoLocale = false; Applica(); };
        volando.OnValueChanged += (a, b) => { if (b) { t = 0f; partenza = transform.position; } Applica(); };
        Applica();
    }

    public override void OnGainedOwnership() => Applica();
    public override void OnLostOwnership() => Applica();

    void Applica()
    {
        bool inMano = Tenuto && !rilasciatoLocale;
        bool bloccato = inMano || volando.Value;
        rb.isKinematic = !IsOwner || bloccato;
        rb.interpolation = rb.isKinematic ? RigidbodyInterpolation.None : RigidbodyInterpolation.Interpolate;
        foreach (var c in cols) if (c) c.enabled = !bloccato;
    }

    void LateUpdate()
    {
        if (!IsSpawned) return;

        if (volando.Value)
        {
            if (IsOwner)
            {
                t += Time.deltaTime / 0.4f;
                float k = Mathf.Clamp01(t);
                var p = Vector3.Lerp(partenza, bersaglio.Value, k);
                p.y += Mathf.Sin(k * Mathf.PI) * 0.35f;      // piccolo arco
                transform.position = p;
                transform.Rotate(Vector3.right, 720f * Time.deltaTime);
                transform.localScale = scalaBase * Mathf.Lerp(1f, 0.5f, k);
            }
            return;
        }

        if (IsOwner && Tenuto && !rilasciatoLocale && ManiGiocatore.Locale != null
            && possessore.Value == NetworkManager.LocalClientId && ManiGiocatore.Locale.mano != null)
        {
            var m = ManiGiocatore.Locale.mano;
            transform.SetPositionAndRotation(m.TransformPoint(offsetInMano), m.rotation * Quaternion.Euler(rotazioneInMano));
        }

        // caduto fuori dalla mappa: torna dov'era
        if (IsOwner && !Tenuto && transform.position.y < -10f)
        {
            rb.linearVelocity = Vector3.zero;
            transform.position = posIniziale + Vector3.up;
        }
    }

    // chiamato dal proprietario quando posa o lancia
    public void RilascioLocale(Vector3 velocita)
    {
        rilasciatoLocale = true;
        Applica();
        rb.linearVelocity = velocita;
        rb.angularVelocity = Random.insideUnitSphere * 6f;
    }

    // SERVER: vola dentro una pentola/cliente e sparisce
    public void ServerVolaDentro(Vector3 punto)
    {
        // da qui in poi lo muove il server: cosi' il client non manda piu' posizioni di un oggetto che sta per sparire
        if (NetworkObject.OwnerClientId != NetworkManager.ServerClientId) NetworkObject.RemoveOwnership();
        bersaglio.Value = punto;
        volando.Value = true;
        StartCoroutine(Sparisci());
    }

    IEnumerator Sparisci()
    {
        yield return new WaitForSeconds(0.45f);
        if (IsSpawned) NetworkObject.Despawn(true);
    }

    // SERVER: nuova serata, via tutto quello che c'e' in giro (anche in mano ai giocatori)
    public static void ServerRipulisciTutto()
    {
        foreach (var m in FindObjectsByType<ManiGiocatore>(FindObjectsSortMode.None)) m.ServerPrendi();
        foreach (var i in FindObjectsByType<Ingrediente>(FindObjectsSortMode.None))
            if (i.IsSpawned) i.NetworkObject.Despawn(true);
    }

    // a terra: si raccoglie con E
    public string Testo(ManiGiocatore m) =>
        (!Tenuto && !volando.Value && m.InMano == null) ? "Prendi " + nome : null;

    public void Interagisci(ManiGiocatore m)
    {
        if (!Tenuto && !volando.Value && m.InMano == null) m.ServerDai(this);
    }
}
