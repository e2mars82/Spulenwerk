package de.spulenwerk.nfc;

import android.app.*;
import android.content.*;
import android.os.IBinder;
import android.webkit.CookieManager;
import java.io.*;
import java.net.*;
import java.util.*;
import org.json.*;

/** User-started direct connection to the configured local Spulenwerk server. */
public final class AlertService extends Service {
    private static final String STATUS="connection", ACTION="actions", SILENT="hms_quiet";
    private NotificationManager manager;
    private volatile HttpURLConnection pending;
    private volatile boolean stopped;
    private Thread worker;
    private String origin;
    private final Map<String,String> displayed=new HashMap<>();
    private String status;

    @Override public IBinder onBind(Intent intent){return null;}

    @Override public void onCreate(){
        super.onCreate();
        manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel(STATUS,"Serververbindung",NotificationManager.IMPORTANCE_LOW));
        manager.createNotificationChannel(new NotificationChannel(ACTION,"Aktion erforderlich",NotificationManager.IMPORTANCE_HIGH));
        NotificationChannel quiet=new NotificationChannel(SILENT,"Stumme HMS-Hinweise",NotificationManager.IMPORTANCE_LOW);
        quiet.setSound(null,null);
        quiet.enableVibration(false);
        quiet.enableLights(false);
        manager.createNotificationChannel(quiet);
    }

    private Notification build(String channel,String title,String text,String target){
        Intent open=new Intent(this,MainActivity.class).setAction("de.spulenwerk.OPEN."+target)
                .putExtra("target",target).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
        PendingIntent tap=PendingIntent.getActivity(this,0,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Builder(this,channel)
                .setSmallIcon(STATUS.equals(channel)?android.R.drawable.stat_notify_sync:android.R.drawable.stat_notify_error)
                .setContentTitle(title).setContentText(text).setContentIntent(tap)
                .setVisibility(Notification.VISIBILITY_PRIVATE)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setAutoCancel(!STATUS.equals(channel)).setOngoing(STATUS.equals(channel))
                .setOnlyAlertOnce(STATUS.equals(channel)).build();
    }

    @Override public int onStartCommand(Intent intent,int flags,int id){
        if(worker!=null)return START_STICKY;
        SharedPreferences prefs=getSharedPreferences("MainActivity",MODE_PRIVATE);
        origin=prefs.getString("server","");
        if(!prefs.getBoolean("alerts",false)||origin.isEmpty()){
            stopSelf();return START_NOT_STICKY;
        }
        startForeground(1,build(STATUS,"Spulenwerk","Verbindung wird aufgebaut",""));
        worker=new Thread(this::listen,"Spulenwerk-Meldungen");
        worker.start();
        return START_STICKY;
    }

    private synchronized void connection(String message){
        if(!stopped&&!message.equals(status)){
            status=message;
            manager.notify(1,build(STATUS,"Spulenwerk",message,""));
        }
    }

    private synchronized void update(JSONArray alerts) throws JSONException {
        if(stopped)return;
        SharedPreferences outages=getSharedPreferences("reportedOutages",MODE_PRIVATE);
        Set<String> obsolete=new HashSet<>(displayed.keySet());
        for(int i=0;i<alerts.length();i++){
            JSONObject item=alerts.getJSONObject(i);
            String key=item.getString("key");
            obsolete.remove(key);
            if(item.toString().equals(displayed.get(key)))continue;
            // Only a new outage or HMS incident ID may alert again, even after a service restart.
            String incident=(key.startsWith("connection-")||key.startsWith("hms-"))?item.optString("revision",""):"";
            String slot=origin+"|"+key;
            if(incident.isEmpty()||!incident.equals(outages.getString(slot,""))){
                String channel=key.startsWith("hms-")&&item.optBoolean("silent",false)?SILENT:ACTION;
                manager.notify(key,2,build(channel,item.getString("title"),item.getString("text"),item.getString("target")));
                if(!incident.isEmpty())outages.edit().putString(slot,incident).commit();
            }
            displayed.put(key,item.toString());
        }
        for(String key:obsolete){
            manager.cancel(key,2);
            displayed.remove(key);
        }
    }

    private String session(){
        String cookies=CookieManager.getInstance().getCookie(origin+"/api/notifications");
        if(cookies!=null)for(String part:cookies.split(";")){
            if(part.trim().matches("sid=[A-Za-z0-9_-]+"))return part.trim();
        }
        return "";
    }

    private void listen(){
        String version="";
        int retry=3;
        final String sid=session();
        while(!stopped){
            HttpURLConnection conn=null;
            try{
                if(sid.isEmpty()||!sid.equals(session()))break;
                URL url=new URL(origin+"/api/notifications?silent_hms=1&since="+version);
                pending=conn=(HttpURLConnection)url.openConnection();
                conn.setInstanceFollowRedirects(false);
                conn.setUseCaches(false);
                conn.setConnectTimeout(8000);
                conn.setReadTimeout(40000);
                conn.setRequestProperty("Cookie",sid);
                int code=conn.getResponseCode();
                if(code==401||code==403||!sid.equals(session()))break;
                if(code!=200)throw new IOException();
                StringBuilder body=new StringBuilder();
                try(Reader in=new InputStreamReader(conn.getInputStream(),"UTF-8")){
                    char[] buf=new char[4096];
                    for(int n;(n=in.read(buf))!=-1;){
                        if(body.length()+n>1048576)throw new IOException();
                        body.append(buf,0,n);
                    }
                }
                JSONObject result=new JSONObject(body.toString());
                String next=result.getString("version");
                if(!next.matches("[a-f0-9]{64}"))throw new IOException();
                if(!sid.equals(session()))break;
                update(result.getJSONArray("alerts"));
                connection("Drucker und Buchungen werden überwacht");
                version=next;
                retry=3;
            }catch(Exception e){
                if(stopped)return;
                connection("Server nicht erreichbar · Erneuter Versuch folgt");
                try{Thread.sleep(1000L*retry);}catch(InterruptedException end){return;}
                retry=Math.min(60,retry*2);
            }finally{
                if(conn!=null)conn.disconnect();
                pending=null;
            }
        }
        if(!stopped){
            getSharedPreferences("MainActivity",MODE_PRIVATE).edit().putBoolean("alerts",false).apply();
            stopSelf();
        }
    }

    @Override public synchronized void onDestroy(){
        stopped=true;
        if(worker!=null)worker.interrupt();
        HttpURLConnection conn=pending;
        if(conn!=null)new Thread(conn::disconnect).start();
        manager.cancelAll();
        super.onDestroy();
    }
}
