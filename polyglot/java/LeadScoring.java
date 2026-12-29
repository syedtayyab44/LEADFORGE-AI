public final class LeadScoring {
    private LeadScoring() {}
    public static int evidenceScore(boolean website, boolean officialEmail,
            boolean syntax, boolean mx, boolean phone, boolean source, boolean contactPage) {
        int score = (website ? 35 : 0)
                + (officialEmail && syntax && mx ? 30 : 0)
                + (phone ? 15 : 0) + (source ? 10 : 0) + (contactPage ? 10 : 0);
        return Math.max(0, Math.min(100, score));
    }
    public static void main(String[] args) {
        if (args.length != 7) throw new IllegalArgumentException("expected seven boolean arguments");
        boolean[] v = new boolean[7];
        for (int i = 0; i < 7; i++) v[i] = Boolean.parseBoolean(args[i]);
        System.out.println(evidenceScore(v[0], v[1], v[2], v[3], v[4], v[5], v[6]));
    }
}
