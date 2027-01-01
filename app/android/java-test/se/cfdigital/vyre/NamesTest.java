package se.cfdigital.vyre;

/** Runs on the computer: javac Names.java NamesTest.java, java se.cfdigital.vyre.NamesTest. */
final class NamesTest {
    private static int checks;

    private static void same(String got, String want) {
        checks++;
        if (!got.equals(want)) throw new AssertionError("got " + got + ", wanted " + want);
    }

    private static void is(boolean ok, String what) {
        checks++;
        if (!ok) throw new AssertionError(what);
    }

    private static void addresses() {
        same(Names.host("https://user:pass@Exempel.se:8443/a@b?c#d"), "exempel.se");
        same(Names.host("https://bank.se@evil.example/"), "evil.example");
        same(Names.host("https://evil.example\\@bank.se/"), "evil.example");
        same(Names.server("http://exempel.se:81/x"), "exempel.se:81");
        same(Names.host("http://[::1]:8402/"), "[::1]");
        same(Names.host("blob:https://exempel.se/1-2"), "exempel.se");
        same(Names.host("about:blank"), "");
        same(Names.host("about:blank#https://bank.se/"), "");
        same(Names.host("data:text/html,https://bank.se/"), "");
        same(Names.server("intent://bank.se/#Intent;end"), "");
        same(Names.host("blob:about:blank/https://bank.se/"), "");
        same(Names.host("mailto:nn@exempel.se"), "");
        is(Names.web("https://a.se") && !Names.web("https:///") && !Names.web("ftp://a.se/") && !Names.web("javascript:'http://a.se'") && !Names.web("HTTPS"), "web");
        for (String h : "localhost a.localhost router.local 127.0.0.1 10.1.2.3 192.168.0.1 172.16.0.1 172.31.9.9 169.254.1.1 [fe80::1] nas".split(" ")) is(Names.local(h), h);
        for (String h : "exempel.se 172.32.0.1 11.0.0.1 192.169.0.1 10.evil.example 127.0.0.1.evil.example 1.2.3".split(" ")) is(!Names.local(h), h);
        is(Names.here("127.0.0.1") && !Names.here("192.168.0.1") && !Names.here("localhost.evil.example"), "here");
        same(Names.referer("https://a.se/b?c#d", "https://a.se/fil"), "https://a.se/b?c");
        same(Names.referer("https://a.se/hemligt", "https://b.se/fil"), "https://a.se/");
        same(Names.referer("https://a.se/", "http://a.se/fil"), "");
        same(Names.referer("about:blank", "https://a.se/"), "");
    }

    private static void files() {
        same(Names.file("attachment; filename=\"rapport.pdf\"", "https://a.se/x", "pdf"), "rapport.pdf");
        same(Names.file("attachment; filename=\"a.txt\"; filename*=UTF-8''r%C3%A4kor%20%E6%96%B0.pdf", "https://a.se/x", "pdf"), "räkor 新.pdf");
        same(Names.file("attachment; filename=\"a;b \\\"c\\\".txt\"", "https://a.se/x", ""), "a;b _c_.txt");
        same(Names.file("attachment; filename=\"../../../data/data/x.so\"", "https://a.se/", ""), "_.._.._data_data_x.so");
        same(Names.file("attachment; filename=\"..\"", "https://a.se/", ""), "download");
        same(Names.file("attachment; filename=\".bashrc\"", "https://a.se/", ""), "bashrc");
        same(Names.file("attachment; filename=\"%2e%2e%2f%2e%2e%2fx.txt\"", "https://a.se/", ""), "_.._x.txt");
        same(Names.file("attachment; filename=\"bild\u202egpj.apk\"", "https://a.se/", ""), "bildgpj.apk");
        same(Names.file("attachment; filename=\"a\u0000b\r\nc.txt\"", "https://a.se/", ""), "abc.txt");
        same(Names.file("attachment; filename=\"100% #1 å.txt\"", "https://a.se/", ""), "100% #1 å.txt");
        same(Names.file("attachment; filename=\"a.txt. . .\"", "https://a.se/", ""), "a.txt");
        same(Names.file("attachment; filename=\"", "https://a.se/fil.zip", ""), "fil.zip");
        same(Names.file("attachment; filename", "https://a.se/fil.zip", ""), "fil.zip");
        same(Names.file(";;;=;\"", "https://a.se/fil.zip", ""), "fil.zip");
        same(Names.file(null, "https://a.se/a/b%20c.zip?d=/e.exe#/f", "zip"), "b c.zip");
        same(Names.file(null, "https://a.se", "html"), "download.html");
        same(Names.file(null, "https://a.se/", ""), "download");
        same(Names.file(null, "https://a.se/hamta.php?id=1", "pdf"), "hamta.pdf");
        same(Names.file(null, "https://a.se/bild.jpg", "apk"), "bild.jpg.apk");
        same(Names.file("inline; filename=spel.APK", "https://a.se/", "apk"), "spel.APK");
        same(Names.file(null, "data:text/plain,hej", "txt"), "download.txt");
        same(Names.file(null, "data:", ""), "download");
        same(Names.file(null, "", ""), "download");
        String big = Names.file("attachment; filename=\"" + "å".repeat(5000) + ".jpeg\"", "https://a.se/", "");
        is(big.endsWith("å.jpeg") || big.endsWith("å"), "a long name keeps whole letters");
        is(big.getBytes(java.nio.charset.StandardCharsets.UTF_8).length <= 200, "a long name is cut");
        String kept = Names.file("attachment; filename=\"" + "新".repeat(300) + ".tar.gz\"", "https://a.se/", "");
        is(kept.endsWith(".gz") && kept.getBytes(java.nio.charset.StandardCharsets.UTF_8).length <= 200, "the ending is kept");
    }

    private static void texts() {
        same(Names.text("a\u202eb\u0007c\nd", 100), "abc\nd");
        same(Names.text("👍👍👍", 2), "👍👍");
        same(Names.text(null, 5), "");
        String whole = "a".repeat(Names.LONG);
        same(Names.told(whole), whole);
        is(Names.told(whole + "bcd").length() == Names.LONG + 1, "an address that is too long still is so when it is told");
        same(Names.listed("a".repeat(Names.LISTED)), "a".repeat(Names.LISTED));
        same(Names.listed("a".repeat(Names.LISTED + 1)), "");
    }

    public static void main(String[] args) {
        addresses();
        files();
        texts();
        System.out.println("NamesTest: " + checks + " checks, ok");
    }
}
