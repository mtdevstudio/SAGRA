using Unity.Netcode;
using UnityEngine;

// Mettilo sul bancone/cubo di consegna: guardandolo con un piatto in mano e premendo E
// il piatto va al cliente in fila che l'ha ordinato (o, senza GestoreClienti, al vecchio cliente).
// Serve anche un NetworkObject e un Collider NON trigger.
public class ConsegnaAlCliente : NetworkBehaviour, IInteragibile
{
    public Customer cliente;

    void Awake() { if (cliente == null) cliente = FindAnyObjectByType<Customer>(); }

    ClienteNPC Chi(ManiGiocatore m)
    {
        var g = GestoreClienti.Istanza;
        var ing = m.InMano;
        return g != null && ing != null ? g.ClientePer(ing) : null;
    }

    public string Testo(ManiGiocatore m)
    {
        if (GestoreClienti.Istanza != null)
        {
            var c = Chi(m);
            return c != null ? "Servi " + m.InMano.nome : null;
        }
        return cliente != null && cliente.isActiveAndEnabled ? cliente.Testo(m) : null;
    }

    public void Interagisci(ManiGiocatore m)
    {
        if (GestoreClienti.Istanza != null) { Chi(m)?.Interagisci(m); return; }
        if (cliente != null && cliente.isActiveAndEnabled) cliente.Interagisci(m);
    }
}
