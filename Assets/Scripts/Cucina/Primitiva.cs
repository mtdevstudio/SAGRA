using UnityEngine;

// Forme semplici create da codice (liquido, fiamme, bolle, corde...) con un materiale URP VERO.
// GameObject.CreatePrimitive da solo usa il materiale di default di Unity: nell'editor si vede,
// ma nella build esce VIOLA perche' quello shader non viene incluso. Qui si parte sempre da
// Assets/Resources/SAGRA/MatRuntime.mat (URP Lit), che finisce sempre nella build.
public static class Primitiva
{
    static Material baseMat;

    public static Material Base
    {
        get
        {
            if (baseMat == null)
            {
                baseMat = Resources.Load<Material>("SAGRA/MatRuntime");
                if (baseMat == null)
                {
                    var sh = Shader.Find("Universal Render Pipeline/Lit") ?? Shader.Find("Universal Render Pipeline/Simple Lit");
                    if (sh != null) baseMat = new Material(sh);
                }
            }
            return baseMat;
        }
    }

    public static GameObject Crea(PrimitiveType tipo)
    {
        var g = GameObject.CreatePrimitive(tipo);
        var r = g.GetComponent<Renderer>();
        if (r != null && Base != null) r.sharedMaterial = Base;   // poi .material.color ne fa una copia colorata
        return g;
    }
}
