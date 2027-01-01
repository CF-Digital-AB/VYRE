package se.cfdigital.vyre;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;

/** Addresses and file names that a stranger has written. Nothing here is Android's, so it is tested on the computer. */
final class Names {
    /** The longest address that the core keeps, LONGEST in store.blood. In a list of many each has to be shorter, ADDRESS_CAP there. */
    static final int LONG = 100_000, LISTED = 8000;
    /** An address that ends in one of these names a program on the server, not the file that came from it. */
    private static final Set<String> SERVER = Set.of("php", "asp", "aspx", "jsp", "do", "cgi", "ashx", "axd");

    private Names() {}

    static String scheme(String url) {
        int at = url.indexOf(':');
        return at < 0 ? "" : url.substring(0, at).toLowerCase(Locale.ROOT);
    }

    static boolean web(String url) {
        return (url.startsWith("https://") || url.startsWith("http://")) && !host(url).isEmpty();
    }

    /** The site alone: no name before @, no port. Empty for an address that has none. */
    static String host(String url) {
        String s = server(url);
        int end = s.startsWith("[") ? s.indexOf(']') + 1 : s.indexOf(':');
        return end <= 0 ? s : s.substring(0, end);
    }

    /** The site as a question names it: with the port if there is one, for that is another site. */
    static String server(String url) {
        String s = url.startsWith("blob:") ? url.substring(5) : url;
        // Only at the very start. Any address can have one more inside it, as in about:blank#https://bank.se/.
        int from = s.startsWith("https://") ? 8 : s.startsWith("http://") ? 7 : 0, end = from;
        if (from == 0) return "";
        while (end < s.length() && "/?#\\".indexOf(s.charAt(end)) < 0) end++;
        s = s.substring(from, end);
        return s.substring(s.lastIndexOf('@') + 1).toLowerCase(Locale.ROOT);
    }

    static String origin(String url) {
        return scheme(url) + "://" + server(url);
    }

    static String bare(String host) {
        return host.startsWith("www.") ? host.substring(4) : host;
    }

    /** This phone or the network at home, where hardly anything has https. */
    static boolean local(String host) {
        if (host.equals("localhost") || host.endsWith(".localhost") || host.endsWith(".local") || host.matches("\\[(::1\\]|f[cd]|fe[89ab]).*") || !host.contains(".")) return true;
        String[] p = host.split("\\.");
        if (p.length != 4) return false;
        int[] n = new int[4];
        for (int i = 0; i < 4; i++) {
            if (!p[i].matches("[0-9]{1,3}")) return false;
            n[i] = Integer.parseInt(p[i]);
        }
        return n[0] == 127 || n[0] == 10 || n[0] == 192 && n[1] == 168 || n[0] == 172 && n[1] >= 16 && n[1] < 32 || n[0] == 169 && n[1] == 254;
    }

    /** This phone itself. The engine trusts it as much as https. */
    static boolean here(String host) {
        return host.equals("localhost") || host.endsWith(".localhost") || host.equals("127.0.0.1") || host.equals("[::1]");
    }

    /** The address without the part that never leaves the phone. */
    static String page(String url) {
        int at = url.indexOf('#');
        return at < 0 ? url : url.substring(0, at);
    }

    /** What a site is told about where a request came from: the page to itself, only the site to others, nothing over an open line. */
    static String referer(String page, String url) {
        if (!web(page) || page.startsWith("https:") && url.startsWith("http:")) return "";
        return origin(page).equals(origin(url)) ? page(page) : origin(page) + "/";
    }

    // --------------------------------------------------------------- Files

    /** A name that is safe to save under and honest to look at. `ending` is what the kind of file is called, or empty. */
    static String file(String disposition, String url, String ending) {
        String name = clean(sent(disposition));
        if (name.isEmpty()) {
            String path = url.startsWith("data:") || url.startsWith("blob:") ? "" : url.substring(Math.min(url.length(), url.indexOf("://") + 3)).split("[?#]", 2)[0];
            name = path.indexOf('/') < 0 ? "" : clean(open(path.substring(path.lastIndexOf('/') + 1)));
            if (!ending.isEmpty() && SERVER.contains(end(name))) name = name.substring(0, name.lastIndexOf('.'));
        }
        if (name.isEmpty()) name = "download";
        // What installs an app has to say so.
        if (!ending.isEmpty() && (end(name).isEmpty() || ending.equals("apk") && !end(name).equals("apk"))) name += "." + ending;
        return cut(name);
    }

    /** The letters after the last dot. */
    static String end(String name) {
        int at = name.lastIndexOf('.');
        return at < 1 || name.length() - at > 12 || !name.substring(at + 1).matches("[A-Za-z0-9]+") ? "" : name.substring(at + 1).toLowerCase(Locale.ROOT);
    }

    /** The name in the header Content-Disposition. filename* goes before filename. */
    private static String sent(String s) {
        if (s == null) return "";
        String plain = "";
        for (int at = 0; at < s.length();) {
            int end = at;
            boolean quoted = false;
            while (end < s.length() && (quoted || s.charAt(end) != ';')) {
                if (s.charAt(end) == '\\' && quoted) end++;
                else if (s.charAt(end) == '"') quoted = !quoted;
                end++;
            }
            String part = s.substring(at, Math.min(end, s.length())).trim();
            at = end + 1;
            int is = part.indexOf('=');
            if (is < 0) continue;
            String key = part.substring(0, is).trim().toLowerCase(Locale.ROOT), value = part.substring(is + 1).trim();
            if (key.equals("filename*")) {
                String[] p = value.split("'", 3);
                if (p.length == 3) return open(p[2]);
            } else if (key.equals("filename")) {
                if (value.startsWith("\"")) value = value.substring(1, value.length() > 1 && value.endsWith("\"") ? value.length() - 1 : value.length()).replaceAll("\\\\(.)", "$1");
                plain = open(value);
            }
        }
        return plain;
    }

    /** %C3%A5 becomes å. What is not written that way stays as it is. */
    private static String open(String s) {
        if (s.indexOf('%') < 0) return s;
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (int i = 0; i < s.length();) {
            int c = s.codePointAt(i);
            if (c == '%' && i + 2 < s.length() && Character.digit(s.charAt(i + 1), 16) >= 0 && Character.digit(s.charAt(i + 2), 16) >= 0) {
                out.write(Integer.parseInt(s.substring(i + 1, i + 3), 16));
                i += 3;
            } else {
                byte[] b = new String(Character.toChars(c)).getBytes(StandardCharsets.UTF_8);
                out.write(b, 0, b.length);
                i += Character.charCount(c);
            }
        }
        String text = new String(out.toByteArray(), StandardCharsets.UTF_8);
        return text.indexOf(0xfffd) < 0 ? text : s;
    }

    /** No folders, no signs that a file system or an eye reads as something else, and no hidden files. */
    private static String clean(String s) {
        StringBuilder out = new StringBuilder();
        s.codePoints().limit(1000).forEach(c -> {
            int kind = Character.getType(c);
            if (kind == Character.CONTROL || kind == Character.FORMAT || kind == Character.SURROGATE || kind == Character.PRIVATE_USE || kind == Character.UNASSIGNED
                    || kind == Character.LINE_SEPARATOR || kind == Character.PARAGRAPH_SEPARATOR) return;
            if (kind == Character.SPACE_SEPARATOR) {
                if (out.length() > 0 && out.charAt(out.length() - 1) != ' ') out.append(' ');
            } else if (out.length() > 0 || c != '.') {
                out.appendCodePoint("\\/:*?\"<>|".indexOf(c) < 0 ? c : '_');
            }
        });
        int end = out.length();
        while (end > 0 && (out.charAt(end - 1) == '.' || out.charAt(end - 1) == ' ')) end--;
        return out.substring(0, end);
    }

    /** Android's files can have 255 bytes in their name, and one may get " (2)" after it. The ending is kept. */
    private static String cut(String name) {
        String end = end(name).isEmpty() ? "" : name.substring(name.lastIndexOf('.')), stem = name.substring(0, name.length() - end.length());
        while (stem.getBytes(StandardCharsets.UTF_8).length > 160) stem = stem.substring(0, stem.offsetByCodePoints(stem.length(), -1));
        return stem + end;
    }

    // --------------------------------------------------------------- Texts

    /** A text from a page that VYRE shows as its own: no signs that turn it around, and not without end. */
    static String text(String s, int most) {
        if (s == null) return "";
        StringBuilder out = new StringBuilder();
        s.codePoints().limit(most).forEach(c -> {
            if (c == '\n' || c == '\t' || Character.getType(c) != Character.CONTROL && !(c == 0x61c || c == 0x200e || c == 0x200f || c >= 0x2028 && c <= 0x202e || c >= 0x2066 && c <= 0x2069)) out.appendCodePoint(c);
        });
        return out.toString();
    }

    static String cut(String s, int most) {
        return s.length() <= most ? s : s.substring(0, most);
    }

    /** An address for the core. One that is too long still is so when it gets there, and then no part of it is ever opened. */
    static String told(String url) {
        return cut(url, LONG + 1);
    }

    /** An address in a list for the core. It knows that an empty one is a page that it cannot open. */
    static String listed(String url) {
        return url.length() > LISTED ? "" : url;
    }
}
