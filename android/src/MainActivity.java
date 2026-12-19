package de.spulenwerk.nfc;

import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.net.Uri;
import android.nfc.*;
import android.nfc.tech.*;
import android.os.*;
import android.provider.Settings;
import android.provider.MediaStore;
import android.text.InputType;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class MainActivity extends Activity implements NfcAdapter.ReaderCallback {
    private WebView web;
    private TextView status;
    private NfcAdapter nfc;
    private volatile String origin;
    private boolean ready, configuring, foreground;
    private String previous, pending;
    private long last;
    private AlertDialog config;
    private ValueCallback<Uri[]> chooser;
    private Uri capture;
    private String photoOrigin;
    private static final int CAMERA=30, GALLERY=31;
    private static final int APK=32;
    private String apkUrl;
    private static final String APK_TYPE="application/vnd.android.package-archive";

    private void saveApp(Uri target){
        final String url=apkUrl;
        if(url==null || !url.equals(origin+"/api/android.apk") ||
                !"content".equals(target.getScheme()) || PhotoProvider.AUTHORITY.equals(target.getAuthority()))return;
        final String cookie=CookieManager.getInstance().getCookie(url);
        if(cookie==null){message("Bitte erneut anmelden.");return;}
        new Thread(()->{
            java.net.HttpURLConnection connection=null;
            try{
                connection=(java.net.HttpURLConnection)new java.net.URL(url).openConnection();
                connection.setInstanceFollowRedirects(false);
                connection.setConnectTimeout(10000);
                connection.setReadTimeout(30000);
                connection.setRequestProperty("Cookie",cookie);
                if(connection.getResponseCode()!=200 || !APK_TYPE.equals(connection.getContentType()))throw new IOException();
                try(InputStream input=connection.getInputStream();
                    OutputStream output=getContentResolver().openOutputStream(target,"wt")){
                    if(output==null)throw new IOException();
                    byte[] buf=new byte[16384];
                    int count;
                    while((count=input.read(buf))!=-1)output.write(buf,0,count);
                }
                runOnUiThread(()->message("Android-App gespeichert."));
            }catch(IOException|RuntimeException ex){
                runOnUiThread(()->message("Download fehlgeschlagen. Bitte Anmeldung und Verbindung prüfen."));
            }finally{if(connection!=null)connection.disconnect();}
        }).start();
    }

    private void choosePhoto(ValueCallback<Uri[]> callback,boolean camera){
        if(chooser!=null) chooser.onReceiveValue(null);
        chooser=callback;
        photoOrigin=origin;
        try {
            if(camera){
                capture=PhotoProvider.create(this);
                Intent intent=new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
                intent.putExtra(MediaStore.EXTRA_OUTPUT,capture);
                intent.setClipData(ClipData.newRawUri("Spulenfoto",capture));
                intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);
                startActivityForResult(intent,CAMERA);
            }else{
                Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*");
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                startActivityForResult(intent,GALLERY);
            }
        }catch(IOException|RuntimeException ex){
            chooser=null;
            callback.onReceiveValue(null);
            message("Kamera oder Bildauswahl nicht verfügbar.");
        }
    }

    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==APK){
            if(result==RESULT_OK && data!=null && data.getData()!=null)saveApp(data.getData());
            apkUrl=null;
            return;
        }
        if(chooser==null || (request!=CAMERA && request!=GALLERY))return;
        Uri uri=null;
        if(request==CAMERA && capture!=null){
            revokeUriPermission(capture,Intent.FLAG_GRANT_WRITE_URI_PERMISSION|Intent.FLAG_GRANT_READ_URI_PERMISSION);
            if(result==RESULT_OK) uri=capture;
            else getContentResolver().delete(capture,null,null);
            capture=null;
        }else if(result==RESULT_OK && data!=null){
            Uri selected=data.getData();
            if(selected!=null && "content".equals(selected.getScheme()) &&
                    !PhotoProvider.AUTHORITY.equals(selected.getAuthority())){
                String type=getContentResolver().getType(selected);
                if(type!=null && type.startsWith("image/")) uri=selected;
            }
        }
        ValueCallback<Uri[]> callback=chooser;
        chooser=null;
        callback.onReceiveValue(uri!=null && photoOrigin.equals(origin)?new Uri[]{uri}:null);
    }

    private void message(String s) { Toast.makeText(this,s,Toast.LENGTH_LONG).show(); }
    private boolean allowed(Uri url) {
        return !origin.isEmpty() && url.toString().startsWith(origin+"/");
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        origin=getPreferences(0).getString("server","");
        nfc=NfcAdapter.getDefaultAdapter(this);
        LinearLayout root=new LinearLayout(this), bar=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(13,23,34));
        root.setOnApplyWindowInsetsListener((v,i)->{
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                    i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i;
        });
        status=new TextView(this);
        status.setTextColor(Color.rgb(53,227,178));
        status.setPadding(24,0,4,0);
        status.setOnClickListener(v->{
            if(nfc!=null && !nfc.isEnabled()) startActivity(new Intent(Settings.ACTION_NFC_SETTINGS));
            else message("Tag an die Rückseite halten. "+origin);
        });
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.addView(status,new LinearLayout.LayoutParams(0,-2,1));
        Button menu=new Button(this,null,android.R.attr.borderlessButtonStyle);
        menu.setText("⋮");
        menu.setTextSize(26);
        menu.setContentDescription("Menü");
        int side=Math.round(48*getResources().getDisplayMetrics().density);
        menu.setPadding(0,0,0,0);
        menu.setOnClickListener(v->{
            PopupMenu popup=new PopupMenu(this,v,Gravity.END);
            popup.getMenu().add(0,1,0,"Neu laden").setEnabled(!origin.isEmpty());
            popup.getMenu().add(0,2,1,"Servereinstellungen");
            popup.setOnMenuItemClickListener(item->{
                if(item.getItemId()==1) web.reload();
                else configure();
                return true;
            });
            popup.show();
        });
        bar.addView(menu,new LinearLayout.LayoutParams(side,side));
        root.addView(bar);
        web=new WebView(this);
        web.setDownloadListener((url,agent,disposition,mime,length)->{
            if(!url.equals(origin+"/api/android.apk")){
                message("Für Sicherungen und CSV bitte den Browser verwenden.");
                return;
            }
            apkUrl=url;
            Intent intent=new Intent(Intent.ACTION_CREATE_DOCUMENT).setType(APK_TYPE);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.putExtra(Intent.EXTRA_TITLE,"Spulenwerk-NFC.apk");
            try{startActivityForResult(intent,APK);}
            catch(ActivityNotFoundException ex){message("Bitte im Browser herunterladen.");}
        });
        web.setBackgroundColor(Color.rgb(13,23,34));
        WebSettings settings=web.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setUserAgentString(settings.getUserAgentString()+" SpulenwerkNFC/1.1");
        web.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> result,FileChooserParams params){
                if(!foreground || w.getUrl()==null || !allowed(Uri.parse(w.getUrl()))) return false;
                choosePhoto(result,params.isCaptureEnabled());
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
                return !allowed(r.getUrl());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest r){
                return allowed(r.getUrl())?null:new WebResourceResponse("text/plain","utf-8",new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageStarted(WebView w,String url,android.graphics.Bitmap icon){
                ready=false;
            }
            @Override public void onPageFinished(WebView w,String url){
                if(allowed(Uri.parse(url))){
                    ready=true;
                    deliver();
                }
            }
            @Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame()) message("Server nicht erreichbar. WLAN, Adresse und Zertifikat prüfen.");
            }
        });
        root.addView(web,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        if(origin.isEmpty()) configure();
        else web.loadUrl(origin+"/");
    }

    private void configure(){
        configuring=true;
        EditText input=new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_URI);
        input.setSingleLine(true);
        input.setHint("https://192.168.1.20:8080");
        input.setText(origin);
        config=new AlertDialog.Builder(this).setTitle("Spulenwerk verbinden")
            .setMessage("Serveradresse vom PC mit Port eingeben. HTTPS empfohlen. HTTP über private IPv4 nur im vertrauten WLAN verwenden. Dabei werden Passwort und Daten unverschlüsselt übertragen.")
            .setView(input).setPositiveButton("Verbinden",null).setNegativeButton("Abbrechen",null).create();
        config.setOnDismissListener(d->configuring=false);
        config.show();
        config.getButton(-1).setOnClickListener(v->{
            try {
                String address=TagId.origin(input.getText().toString());
                getPreferences(0).edit().putString("server",address).apply();
                pending=null;
                ready=false;
                origin=address;
                web.loadUrl(origin+"/");
                config.dismiss();
            } catch(IllegalArgumentException ex){
                input.setError("HTTPS-Adresse oder lokale HTTP-Adresse mit privater IPv4 eingeben.");
            }
        });
    }

    @Override protected void onResume(){
        super.onResume();
        foreground=true;
        status.setText(nfc==null?"Kein NFC":nfc.isEnabled()?"NFC bereit":"NFC aktivieren");
        if(nfc!=null) nfc.enableReaderMode(this,this,NfcAdapter.FLAG_READER_NFC_A|
                NfcAdapter.FLAG_READER_NFC_B|NfcAdapter.FLAG_READER_NFC_F|NfcAdapter.FLAG_READER_NFC_V,null);
    }
    @Override protected void onPause(){
        foreground=false;
        if(nfc!=null) nfc.disableReaderMode(this);
        super.onPause();
    }
    @Override protected void onDestroy(){
        if(chooser!=null) chooser.onReceiveValue(null);
        File[] images=getCacheDir().listFiles((dir,name)->name.matches("spool-[0-9]+\\.jpg"));
        if(images!=null) for(File image:images) image.delete();
        web.destroy();
        super.onDestroy();
    }
    @Override public void onBackPressed(){
        web.evaluateJavascript("(function(){var d=document.querySelector('dialog[open]');if(d){d.close();return true}return false})()",
                result->{if(!"true".equals(result)) moveTaskToBack(true);});
    }

    private static String read(Tag tag) throws IOException {
        Ndef ndef=Ndef.get(tag);
        NdefMessage msg=ndef==null?null:ndef.getCachedNdefMessage();
        if(msg!=null) for(NdefRecord record:msg.getRecords()){
            Uri link=record.toUri();
            String id=link==null?null:TagId.parse(link.toString());
            if(id!=null) return id;
            if(record.getTnf()==NdefRecord.TNF_WELL_KNOWN && Arrays.equals(record.getType(),NdefRecord.RTD_TEXT)){
                byte[] p=record.getPayload();
                if(p.length==0) continue;
                int start=1+(p[0]&63);
                if(start>=p.length) continue;
                id=TagId.parse(new String(p,start,p.length-start,(p[0]&128)==0?StandardCharsets.UTF_8:StandardCharsets.UTF_16));
                if(id!=null) return id;
            }
        }
        // The scale's original FS tags are raw Type 2 pages rather than NDEF.
        NfcA a=NfcA.get(tag);
        if(msg==null && a!=null && a.getSak()==0 && tag.getId().length==7){
            try(NfcA reader=a){
                reader.connect();
                ByteArrayOutputStream data=new ByteArrayOutputStream();
                for(int page=4;page<40;page+=4){
                    byte[] block=reader.transceive(new byte[]{0x30,(byte)page});
                    if(block.length!=16) throw new IOException();
                    data.write(block);
                    String raw=new String(data.toByteArray(),StandardCharsets.UTF_8);
                    if(!raw.startsWith("FS1:") && !raw.startsWith("FS2|")){
                        if((block[0]&255)==3 && block[1]!=0) throw new IOException();
                        break;
                    }
                    int end=raw.indexOf(0);
                    if(end>=0 || raw.indexOf('|',4)>4 || page==36){
                        String id=TagId.parse(end<0?raw:raw.substring(0,end));
                        if(id==null) throw new IOException();
                        return id;
                    }
                }
            }
        }
        return TagId.uid(tag.getId());
    }
    @Override public void onTagDiscovered(Tag tag){
        String source=origin;
        try {
            String id=read(tag);
            if(id==null) throw new IOException();
            runOnUiThread(()->{
                if(!foreground || configuring || !source.equals(origin) || source.isEmpty()) return;
                long now=SystemClock.elapsedRealtime();
                if(id.equals(previous) && now-last<1800) return;
                previous=id;
                last=now;
                pending=id;
                deliver();
            });
        } catch(IOException | RuntimeException e){
            runOnUiThread(()->message("Tag nicht lesbar. Bitte erneut ruhig an das Handy halten."));
        }
    }

    private void deliver(){
        if(!ready || pending==null || web.getUrl()==null || !allowed(Uri.parse(web.getUrl()))) return;
        // Only send the identifier to the configured site. Never navigate to a tag's URL.
        String id=pending;
        pending=null;
        web.evaluateJavascript("location.hash=\"nfc="+Uri.encode(id)+"\";",null);
    }
}
