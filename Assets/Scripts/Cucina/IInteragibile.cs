// Tutto quello con cui si interagisce con E (casse, calderone, friggitrice,
// ingredienti a terra, punto di consegna...) implementa questa interfaccia.
public interface IInteragibile
{
    // Lato client: cosa scrivere a schermo dopo "[E]". null = niente.
    string Testo(ManiGiocatore mani);

    // Lato server: cosa succede quando il giocatore preme E.
    void Interagisci(ManiGiocatore mani);
}

// Opzionale: postazioni che si "lavorano" tenendo premuto (es. girare il calderone)
public interface IMescolabile
{
    string TestoMescola(ManiGiocatore mani);   // null = non si puo' mescolare ora
}
