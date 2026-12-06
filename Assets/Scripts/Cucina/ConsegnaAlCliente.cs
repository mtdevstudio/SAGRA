using Unity.Netcode;
using UnityEngine;

// Mettilo sul bancone/cubo di consegna: guardandolo con un piatto in mano e premendo E
// il piatto va al cliente in fila che l'ha ordinato.
// Serve anche un NetworkObject e un Collider NON trigger.
public class ConsegnaAlCliente : NetworkBehaviour, IInteragibile
{
    ClienteNPC Chi(ManiGiocatore m)
    {
        var g = GestoreClienti.Istanza;
        var ing = m.InMano;
        return g != null && ing != null ? g.ClientePer(ing) : null;
    }

    public string Testo(ManiGiocatore m)
    {
        var c = Chi(m);
        return c != null ? "Servi " + m.InMano.nome : null;
    }

    public void Interagisci(ManiGiocatore m) => Chi(m)?.Interagisci(m);
}
