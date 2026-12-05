using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Events;

// Dove si consegnano i piatti (bancone, cliente) oppure un cestino per buttare.
// Oggetto in scena con Collider + NetworkObject + PuntoServizio.
// Collega "Al Servito" al vostro GameManager (es. per dare punti): l'evento parte sul SERVER.
public class PuntoServizio : NetworkBehaviour, IInteragibile
{
    [Tooltip("Spunta per farne un cestino: accetta tutto e lo butta")]
    public bool cestino = false;
    [Tooltip("id dei piatti accettati. Vuoto = qualsiasi piatto")]
    public List<string> accetta = new List<string>();

    [Header("Eventi (solo server)")]
    public UnityEvent<string> alServito;   // passa l'id del piatto
    public UnityEvent alServitoSemplice;

    // per gli script: PuntoServizio.QualcunoHaServito += (punto, idPiatto) => ...
    public static event System.Action<PuntoServizio, string> QualcunoHaServito;

    bool Accetta(Ingrediente ing)
    {
        if (cestino) return true;
        if (!ing.piatto) return false;
        return accetta.Count == 0 || accetta.Contains(ing.id);
    }

    public string Testo(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing == null || !Accetta(ing)) return null;
        return (cestino ? "Butta " : "Servi ") + ing.nome;
    }

    public void Interagisci(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (ing == null || !Accetta(ing)) return;
        string id = ing.id;
        ing.ServerVolaDentro(transform.position + Vector3.up * 0.4f);
        m.ServerPrendi();
        if (cestino) return;
        alServito?.Invoke(id);
        alServitoSemplice?.Invoke();
        QualcunoHaServito?.Invoke(this, id);
    }
}
