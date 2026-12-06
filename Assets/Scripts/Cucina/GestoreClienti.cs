using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;

// Fa arrivare i clienti dalla via d'ingresso, li mette in fila davanti al bancone,
// sceglie cosa ordinano dal menu (le ricette) e da' o toglie punti.
// Col passare della serata arrivano piu' spesso e hanno meno pazienza.
// Oggetto in scena con NetworkObject + GestoreClienti (lo crea SAGRA > Monta clienti).
public class GestoreClienti : NetworkBehaviour
{
    public static GestoreClienti Istanza;

    [Header("Clienti")]
    public GameObject prefabCliente;
    [Tooltip("Se pieno, ogni cliente e' scelto a caso da qui (personaggi diversi)")]
    public List<GameObject> prefabClienti = new List<GameObject>();
    [Tooltip("Cosa possono ordinare: le ricette con un piatto come risultato")]
    public List<Ricetta> menu = new List<Ricetta>();

    [Header("Ospite VIP (il sovrano)")]
    [Tooltip("Prefab del cliente VIP: paga di piu' ma ha poca pazienza")]
    public GameObject prefabVIP;
    [Range(0f, 1f)] public float probabilitaVIP = 0.15f;
    [Tooltip("Il VIP non arriva prima di questi secondi di serata")]
    public float vipDopo = 30f;
    public float moltiplicatoreVIP = 2.5f;
    [Range(0.2f, 1f)] public float pazienzaVIP = 0.7f;

    [Header("Posizioni")]
    [Tooltip("Dove si ferma il primo della fila")]
    public Vector3 bancone = new Vector3(0.8f, 0f, 7f);
    [Tooltip("Verso dove si allunga la fila (dal bancone verso l'ingresso)")]
    public Vector3 direzioneFila = new Vector3(0f, 0f, 1f);
    public float spazioFila = 1.4f;
    [Tooltip("Da dove arrivano e dove tornano")]
    public Vector3 ingresso = new Vector3(0f, 0f, 60f);

    [Header("Difficolta'")]
    public int maxInFila = 4;
    public float primoClienteDopo = 4f;
    public float intervalloIniziale = 16f;
    public float intervalloMinimo = 7f;
    public float pazienzaIniziale = 70f;
    public float pazienzaMinima = 35f;
    [Tooltip("Secondi per arrivare alla difficolta' massima")]
    public float durataRampa = 160f;

    [Header("Punti")]
    public int premio = 10;
    public int bonusVelocita = 5;
    public int penalita = 5;

    public NetworkVariable<int> serviti = new NetworkVariable<int>();
    public NetworkVariable<int> arrabbiati = new NetworkVariable<int>();

    readonly List<ClienteNPC> fila = new List<ClienteNPC>();
    float timer, tempo;

    void Awake() { Istanza = this; }
    public override void OnNetworkSpawn() { timer = primoClienteDopo; direzioneFila.y = 0f; direzioneFila.Normalize(); }

    void Update()
    {
        if (!IsServer || !IsSpawned) return;
        var gm = GameManager.Instance;
        if (gm != null && !gm.IsPlaying)
        {
            foreach (var c in fila) if (c != null) c.VaiVia();
            fila.Clear();
            return;
        }

        fila.RemoveAll(c => c == null || !c.IsSpawned);
        tempo += Time.deltaTime;
        timer -= Time.deltaTime;
        float k = Mathf.Clamp01(tempo / durataRampa);
        if (timer <= 0f && fila.Count < maxInFila && (prefabCliente != null || prefabClienti.Count > 0))
        {
            bool vip = prefabVIP != null && tempo > vipDopo && !fila.Exists(c => c != null && c.Vip) && Random.value < probabilitaVIP;
            float pz = Mathf.Lerp(pazienzaIniziale, pazienzaMinima, k);
            Spawna(vip ? pz * pazienzaVIP : pz, vip);
            timer = Mathf.Lerp(intervalloIniziale, intervalloMinimo, k) * Random.Range(0.8f, 1.2f);
        }
        for (int i = 0; i < fila.Count; i++)
            fila[i].destinazione = bancone + direzioneFila * (spazioFila * i);
    }

    void Spawna(float pazienza, bool vip = false)
    {
        var scelte = new List<Ricetta>();
        foreach (var r in menu) if (r != null && r.risultato != null) scelte.Add(r);
        if (scelte.Count == 0) return;
        var ric = scelte[Random.Range(0, scelte.Count)];
        var piatto = ric.risultato.GetComponent<Ingrediente>();
        if (piatto == null) return;

        var laterale = Vector3.Cross(Vector3.up, direzioneFila) * Random.Range(-1.2f, 1.2f);
        var pos = ingresso + laterale;
        var pf = vip ? prefabVIP : prefabClienti.Count > 0 ? prefabClienti[Random.Range(0, prefabClienti.Count)] : prefabCliente;
        if (pf == null) return;
        var go = Instantiate(pf, pos, Quaternion.LookRotation(-direzioneFila));
        var c = go.GetComponent<ClienteNPC>();
        c.Prepara(this, piatto.id, ric.nome, pazienza, pos, vip);
        go.GetComponent<NetworkObject>().Spawn(true);
        fila.Add(c);
    }

    public void Servito(ClienteNPC c)
    {
        fila.Remove(c);
        serviti.Value++;
        var gm = GameManager.Instance;
        int punti = premio + Mathf.RoundToInt(bonusVelocita * c.pazienza.Value);
        if (c.Vip) punti = Mathf.RoundToInt(punti * moltiplicatoreVIP);
        if (gm != null) gm.AddScore(punti);
    }

    public void Arrabbiato(ClienteNPC c)
    {
        fila.Remove(c);
        arrabbiati.Value++;
        var gm = GameManager.Instance;
        if (gm != null) gm.AddScore(c.Vip ? -penalita * 2 : -penalita);
    }

    // nuova serata (RIGIOCA)
    public void ServerReset()
    {
        foreach (var c in fila) if (c != null) c.VaiVia();
        fila.Clear();
        serviti.Value = 0;
        arrabbiati.Value = 0;
        tempo = 0f;
        timer = primoClienteDopo;
    }

    // il cliente in fila che vuole questo piatto (il piu' vicino al bancone). Funziona anche sui client.
    public ClienteNPC ClientePer(Ingrediente piatto)
    {
        ClienteNPC best = null;
        float bd = float.MaxValue;
        foreach (var c in ClienteNPC.Tutti)
        {
            if (c == null || !c.VuoleQuesto(piatto)) continue;
            float d = Vector3.Distance(c.transform.position, bancone);
            if (d < bd) { bd = d; best = c; }
        }
        return best;
    }
}
