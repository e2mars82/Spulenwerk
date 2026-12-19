package de.spulenwerk.nfc;

import java.net.URI;

final class TagId {
    static String valid(String id) {
        if(id==null || id.isEmpty() || id.length()>120 || !id.trim().equals(id)
                || id.matches("(?s).*[<>\\x00-\\x1f\\ufffd].*")) return null;
        return id;
    }

    static String parse(String raw) {
        if(raw.startsWith("FS1:") || raw.startsWith("FS2|")) {
            int end=raw.indexOf('|',4);
            if(end<0 && raw.startsWith("FS2|")) return null;
            return valid(raw.substring(4,end<0?raw.length():end));
        }
        try {
            URI uri=URI.create(raw);
            String fragment=uri.getFragment();
            if(("https".equalsIgnoreCase(uri.getScheme()) || "http".equalsIgnoreCase(uri.getScheme()))
                    && uri.getHost()!=null && "/".equals(uri.getPath())
                    && fragment!=null && fragment.startsWith("nfc=")) return valid(fragment.substring(4));
        } catch(IllegalArgumentException ignored) {}
        return null;
    }

    static String uid(byte[] bytes) {
        if(bytes==null || bytes.length<4 || bytes.length>10) return null;
        String hex="0123456789abcdef";
        StringBuilder id=new StringBuilder("UID-");
        for(byte b:bytes) id.append(hex.charAt((b&255)>>4)).append(hex.charAt(b&15));
        return id.toString();
    }

    static String origin(String input) {
        URI u=URI.create(input.trim());
        String host=u.getHost();
        if(host==null || u.getUserInfo()!=null || u.getQuery()!=null || u.getFragment()!=null ||
                !u.getPath().matches("/?") || u.getPort()==0 || u.getPort()>65535)
            throw new IllegalArgumentException();
        if(!"https".equals(u.getScheme()) && !("http".equals(u.getScheme()) &&
                host.matches("(10\\.|192\\.168\\.|172\\.(1[6-9]|2[0-9]|3[01])\\.).*") &&
                host.matches("(0|[1-9][0-9]{0,2})(\\.(0|[1-9][0-9]{0,2})){3}")))
            throw new IllegalArgumentException();
        int port=u.getPort();
        boolean standard=port<0 || port==("https".equals(u.getScheme())?443:80);
        return u.getScheme()+"://"+host.toLowerCase(java.util.Locale.ROOT)+(standard?"":":"+port);
    }
}
