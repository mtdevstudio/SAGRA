using Unity.Netcode;
using UnityEngine;

// Cassa/cesto da cui si prendono gli ingredienti all'infinito.
// Oggetto in scena con Collider + NetworkObject + CassaIngredienti.
public class CassaIngredienti : NetworkBehaviour, IInteragibile
{
    public GameObject prefab;
    public string nome = "Patata";

    string Id => prefab != null ? prefab.GetComponent<Ingrediente>()?.id : null;

    public string Testo(ManiGiocatore m)
    {
        if (prefab == null) return null;
        var h = m.InMano;
        if (h == null) return "Prendi " + nome;
        if (h.id == Id) return "Rimetti " + nome;
        return null;
    }

    public void Interagisci(ManiGiocatore m)
    {
        if (prefab == null) return;
        var h = m.InMano;
        if (h == null) m.ServerCreaInMano(prefab);
        else if (h.id == Id)
        {
            h.ServerVolaDentro(transform.position + Vector3.up * 0.5f);
            m.ServerPrendi();
        }
    }
}
