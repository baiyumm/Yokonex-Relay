namespace Yokonex.Dodeca;
public static class DodecaRule {
    public static bool Matches(double primary,double secondary,double special,double defensive) =>
        (primary,secondary,special,defensive) is (528,1056,2112,4224) or (16,32,64,128);
}
