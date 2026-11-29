using Unity.Netcode;
using UnityEngine;

public enum CookState { Cruda = 0, Cotta = 1, Bruciata = 2 }

public class CookableItem : NetworkBehaviour
{
    public float timeToCook = 5f;
    public float timeToBurn = 12f;

    public Color rawColor = new Color(0.55f, 0.4f, 0.2f);
    public Color cookedColor = new Color(1f, 0.8f, 0.2f);
    public Color burntColor = new Color(0.1f, 0.08f, 0.05f);

    public NetworkVariable<CookState> State = new NetworkVariable<CookState>(CookState.Cruda);

    float cookTime; // lo conosce solo l'host
    Renderer rend;

    void Awake()
    {
        rend = GetComponentInChildren<Renderer>();
    }

    public override void OnNetworkSpawn()
    {
        State.OnValueChanged += (oldValue, newValue) => ApplyColor();
        ApplyColor();
    }

    public void ServerCook(float deltaTime)
    {
        if (!IsServer) return;
        cookTime += deltaTime;

        CookState newState = CookState.Cruda;
        if (cookTime >= timeToBurn) newState = CookState.Bruciata;
        else if (cookTime >= timeToCook) newState = CookState.Cotta;

        if (State.Value != newState) State.Value = newState;
    }

    public void ServerResetCook()
    {
        if (!IsServer) return;
        cookTime = 0f;
        State.Value = CookState.Cruda;
    }

    void ApplyColor()
    {
        if (rend == null) return;
        rend.material.color = State.Value switch
        {
            CookState.Cotta => cookedColor,
            CookState.Bruciata => burntColor,
            _ => rawColor
        };
    }
}