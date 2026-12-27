package de.spulenwerk.nfc;

import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

final class ServerProbe {
    // No credentials, cached responses or redirects to captive portals.
    static boolean reachable(String origin){
        HttpURLConnection connection=null;
        try{
            connection=(HttpURLConnection)new URL(origin+"/health").openConnection();
            connection.setInstanceFollowRedirects(false);
            connection.setUseCaches(false);
            connection.setConnectTimeout(3000);
            connection.setReadTimeout(2000);
            connection.setRequestProperty("Cache-Control","no-cache");
            if(connection.getResponseCode()!=200)return false;
            byte[] data=new byte[4096];
            try(InputStream in=connection.getInputStream()){
                int size=0,n;
                while(size<data.length&&(n=in.read(data,size,data.length-size))!=-1)size+=n;
                String body=new String(data,0,size,StandardCharsets.UTF_8).trim();
                return body.startsWith("{")&&body.endsWith("}")&&body.matches("(?s).*\"ok\"\\s*:\\s*true\\s*[,}].*");
            }
        }catch(IOException|RuntimeException ex){
            return false;
        }finally{
            if(connection!=null)connection.disconnect();
        }
    }
}
