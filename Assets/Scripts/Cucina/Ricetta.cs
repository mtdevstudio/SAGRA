using System.Collections.Generic;
using UnityEngine;

// Crea con: tasto destro nel Project > Create > SAGRA > Ricetta
[CreateAssetMenu(menuName = "SAGRA/Ricetta", fileName = "Ricetta")]
public class Ricetta : ScriptableObject
{
    public string nome = "Zuppa di verdure";
    [Tooltip("id degli ingredienti (quelli scritti nel componente Ingrediente). Ripeti un id per metterne due.")]
    public List<string> ingredienti = new List<string> { "carota", "cipolla" };
    [Tooltip("Secondi di cottura (mescolando bene)")]
    public float tempoCottura = 12f;
    [Tooltip("Secondi dopo che e' pronta prima che si bruci")]
    public float bruciaDopo = 10f;
    [Tooltip("Prefab del piatto pronto (con Ingrediente, 'piatto' spuntato)")]
    public GameObject risultato;
    [Tooltip("Quante porzioni escono. 0 = una per ingrediente")]
    public int porzioni = 0;
    public Color colore = new Color(0.85f, 0.55f, 0.2f);

    // ingredienti che mancano per completarla; null se dentro c'e' qualcosa che non c'entra.
    // Un ingrediente TAGLIATO va bene anche dove la ricetta chiede quello intero
    // (es. patata tagliata al posto della patata), non il contrario.
    public List<string> Mancanti(IList<string> dentro)
    {
        var resto = new List<string>(ingredienti);
        foreach (var d in dentro)
        {
            if (resto.Remove(d)) continue;
            if (d.EndsWith("_tagliata") && resto.Remove(d.Substring(0, d.Length - "_tagliata".Length))) continue;
            return null;
        }
        return resto;
    }

    public bool Corrisponde(IList<string> dentro)
    {
        var m = Mancanti(dentro);
        return m != null && m.Count == 0;
    }

    public string ElencoIngredienti()
    {
        var nomi = new List<string>();
        foreach (var i in ingredienti) nomi.Add(Ingrediente.Nome(i));
        return string.Join(" + ", nomi);
    }
}
