using Unity.Netcode;
using UnityEngine;

public class Customer : NetworkBehaviour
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
}