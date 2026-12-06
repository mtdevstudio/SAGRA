// Tutto quello con cui si interagisce con E (casse, calderone, tagliere, spiedo, pozzo,
// ingredienti a terra, punto di consegna...) implementa questa interfaccia.
public interface IInteragibile
{
    // Lato client: cosa scrivere a schermo dopo "[E]". null = niente.
    string Testo(ManiGiocatore mani);

    // Lato server: cosa succede quando il giocatore preme E.
    void Interagisci(ManiGiocatore mani);
}

// Postazioni che si "lavorano" tenendo premuto il tasto sinistro e muovendo il mouse:
// calderone (cerchi = mescoli), spiedo (cerchi = giri la manovella), tagliere (su e giu' = tagli)
public interface IMescolabile
{
    string TestoMescola(ManiGiocatore mani);   // lato client: null = non si puo' lavorare ora
    void ServerMescola(float velocita);        // lato server: 0..1 quanto stai lavorando forte
}

// Se la postazione implementa anche questa, il gesto e' SU E GIU' (il coltello) invece dei cerchi
public interface IGestoSuGiu { }
