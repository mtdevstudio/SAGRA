using Unity.Netcode;
using UnityEngine;

[RequireComponent(typeof(Rigidbody))]
public class Grabbable : NetworkBehaviour
{
    public const ulong Nobody = ulong.MaxValue;

    // Chi tiene in mano l'oggetto (lo decide solo l'host)
    public NetworkVariable<ulong> Holder = new NetworkVariable<ulong>(Nobody);

    Rigidbody rb;
    Collider col;
    bool pendingRelease;
    Vector3 spawnPosition;

    public bool IsHeld => Holder.Value != Nobody;

    void Awake()
    {
        rb = GetComponent<Rigidbody>();
        col = GetComponent<Collider>();
    }

    public override void OnNetworkSpawn()
    {
        spawnPosition = transform.position;
        Holder.OnValueChanged += (oldValue, newValue) => pendingRelease = false;
    }

    // Un giocatore chiede all'host di prendere l'oggetto
    [Rpc(SendTo.Server)]
    public void RequestPickupRpc(RpcParams rpcParams = default)
    {
        if (IsHeld) return; // già in mano a qualcuno
        ulong sender = rpcParams.Receive.SenderClientId;
        NetworkObject.ChangeOwnership(sender);
        Holder.Value = sender;
    }

    // Il giocatore che lo tiene dice all'host che l'ha lasciato
    [Rpc(SendTo.Server)]
    public void ReleaseRpc(RpcParams rpcParams = default)
    {
        if (Holder.Value != rpcParams.Receive.SenderClientId) return;
        Holder.Value = Nobody;
    }

    // Chiamato dal giocatore che lo tiene in mano
    public void Throw(Vector3 velocity)
    {
        pendingRelease = true;
        rb.isKinematic = false;
        rb.linearVelocity = velocity;
        ReleaseRpc();
    }

    // Chiamato dall'host quando l'oggetto viene consegnato
    public void ServerResetToSpawn()
    {
        if (!IsServer) return;

        Holder.Value = Nobody;
        if (!IsOwner) NetworkObject.RemoveOwnership(); // l'host torna proprietario

        rb.isKinematic = false;
        rb.linearVelocity = Vector3.zero;
        rb.angularVelocity = Vector3.zero;
        transform.position = spawnPosition;
    }

    void Update()
    {
        // Mentre è in mano niente collisioni, così non spinge il giocatore
        if (col != null) col.enabled = !IsHeld || pendingRelease;

        if (!IsSpawned) return;

        bool heldByMe = IsOwner
                        && Holder.Value == NetworkManager.LocalClientId
                        && !pendingRelease;

        if (heldByMe && PlayerInteraction.Local != null)
        {
            rb.isKinematic = true;
            Transform hold = PlayerInteraction.Local.holdPoint;
            transform.SetPositionAndRotation(hold.position, hold.rotation);
        }

        // Se cade fuori dal mondo, torna dove è nata
        if (IsOwner && !IsHeld && transform.position.y < -5f)
        {
            rb.linearVelocity = Vector3.zero;
            rb.angularVelocity = Vector3.zero;
            transform.position = spawnPosition;
        }
    }
}