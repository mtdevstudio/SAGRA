using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;

public class PlayerInteraction : NetworkBehaviour
{
    public static PlayerInteraction Local; // il giocatore di questo PC

    public Transform cameraTransform;
    public Transform holdPoint;
    public float grabDistance = 3f;
    public float throwForce = 12f;
    public float dropForce = 2f;

    Grabbable held;     // cosa ho in mano
    Grabbable pending;  // cosa ho chiesto di prendere

    public override void OnNetworkSpawn()
    {
        if (IsOwner) Local = this;
    }

    public override void OnNetworkDespawn()
    {
        if (Local == this) Local = null;
    }

    void Update()
    {
        if (!IsOwner) return;

        // L'host ha risposto alla mia richiesta?
        if (pending != null)
        {
            if (pending.Holder.Value == NetworkManager.LocalClientId && pending.IsOwner)
            {
                held = pending;
                pending = null;
            }
            else if (pending.IsHeld && pending.Holder.Value != NetworkManager.LocalClientId)
            {
                pending = null; // l'ha presa qualcun altro prima di me
            }
        }

        var kb = Keyboard.current;
        var mouse = Mouse.current;
        if (kb == null || mouse == null) return;

        // E = prendi / lascia
        if (kb.eKey.wasPressedThisFrame)
        {
            if (held != null)
            {
                held.Throw(cameraTransform.forward * dropForce);
                held = null;
            }
            else
            {
                TryPickup();
            }
        }

        // Clic sinistro = lancia
        if (held != null && mouse.leftButton.wasPressedThisFrame
            && Cursor.lockState == CursorLockMode.Locked)
        {
            held.Throw(cameraTransform.forward * throwForce);
            held = null;
        }
    }

    void TryPickup()
    {
        if (Physics.Raycast(cameraTransform.position, cameraTransform.forward,
                            out RaycastHit hit, grabDistance,
                            Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
        {
            var grabbable = hit.collider.GetComponentInParent<Grabbable>();
            if (grabbable != null && !grabbable.IsHeld)
            {
                grabbable.RequestPickupRpc();
                pending = grabbable;
            }
        }
    }
}