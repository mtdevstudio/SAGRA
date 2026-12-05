using Unity.Netcode;
using UnityEngine;

public class Customer : NetworkBehaviour, IInteragibile
{
    public BoxCollider deliveryZone;
    public float patience = 30f;
    public int rewardCooked = 10;
    public int penaltyBurnt = 5;
    public int penaltyAngry = 5;

    public NetworkVariable<float> PatienceLeft = new NetworkVariable<float>(30f);

    [Tooltip("Pallina sopra la testa che cambia colore con la pazienza")]
    public Renderer patienceIndicator;

    Renderer rend;

    void Awake()
    {
        rend = patienceIndicator != null ? patienceIndicator : GetComponentInChildren<Renderer>();
    }

    public override void OnNetworkSpawn()
    {
        if (IsServer) PatienceLeft.Value = patience;
    }

    void Update()
    {
        // Colore: verde = felice, rosso = sta per andarsene
        if (rend != null)
            rend.material.color = Color.Lerp(Color.red, Color.green, PatienceLeft.Value / patience);

        if (!IsServer) return;
        var gm = GameManager.Instance;
        if (gm == null || !gm.IsPlaying) return;

        PatienceLeft.Value -= Time.deltaTime;
        if (PatienceLeft.Value <= 0f)
        {
            gm.AddScore(-penaltyAngry);
            NewOrder();
            return;
        }

        // C'è qualcosa nella zona di consegna?
        Bounds b = deliveryZone.bounds;
        foreach (Collider hit in Physics.OverlapBox(b.center, b.extents))
        {
            // piatti del nuovo sistema posati o lanciati sul bancone
            var ing = hit.GetComponentInParent<Ingrediente>();
            if (ing != null && ing.piatto && !ing.Tenuto && !ing.InVolo)
            {
                if (ing.id.Contains("bruciat")) gm.AddScore(-penaltyBurnt);
                else if (ing.id == "sbobba") gm.AddScore(Mathf.Max(1, rewardCooked / 3));
                else gm.AddScore(rewardCooked);
                ing.ServerVolaDentro(transform.position + Vector3.up * 1.2f);
                NewOrder();
                return;
            }

            var item = hit.GetComponentInParent<CookableItem>();
            if (item == null) continue;

            var grab = item.GetComponent<Grabbable>();
            if (grab != null && grab.IsHeld) continue;

            if (item.State.Value == CookState.Cotta)
            {
                gm.AddScore(rewardCooked);
                Consume(item, grab);
                NewOrder();
                return;
            }
            if (item.State.Value == CookState.Bruciata)
            {
                gm.AddScore(-penaltyBurnt);
                Consume(item, grab);
                NewOrder();
                return;
            }
            // Le patate crude vengono ignorate
        }
    }

    void NewOrder()
    {
        PatienceLeft.Value = patience;
    }

    void Consume(CookableItem item, Grabbable grab)
    {
        item.ServerResetCook();
        if (grab != null) grab.ServerResetToSpawn();
    }

    // ---------- NUOVO SISTEMA: guardi il cliente con un piatto in mano e premi E ----------
    public string Testo(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing == null || !ing.piatto) return null;
        var gm = GameManager.Instance;
        if (gm != null && !gm.IsPlaying) return null;
        return "Servi " + ing.nome;
    }

    public void Interagisci(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing == null || !ing.piatto) return;
        var gm = GameManager.Instance;
        if (gm == null || !gm.IsPlaying) return;
        string id = ing.id;
        ing.ServerVolaDentro(transform.position + Vector3.up * 1.2f);
        m.ServerPrendi();
        if (id.Contains("bruciat")) gm.AddScore(-penaltyBurnt);
        else if (id == "sbobba") gm.AddScore(Mathf.Max(1, rewardCooked / 3));
        else gm.AddScore(rewardCooked);
        NewOrder();
    }
}
