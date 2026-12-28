package de.spulenwerk.nfc;

import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.net.Uri;
import android.net.Network;
import android.net.ConnectivityManager;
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
    private TextView status, pullHint;
    private ScrollView offline;
    private boolean failed;
    private String retryUrl;
    private ProgressBar progress;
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

    private int dp(int value){
        return Math.round(value*getResources().getDisplayMetrics().density);
    }

    private TextView label(String text,int size,int color){
        TextView view=new TextView(this);
        view.setText(text);
        view.setTextColor(color);
        view.setTextSize(size);
        view.setGravity(Gravity.CENTER);
        view.setPadding(dp(12),dp(5),dp(12),dp(5));
        return view;
    }

    private ScrollView errorScreen(){
        ScrollView screen=new ScrollView(this);
        screen.setFillViewport(true);
        screen.setBackgroundColor(Color.rgb(13,23,34));
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setPadding(dp(16),dp(16),dp(16),dp(20));
        ImageView spool=new ImageView(this);
        spool.setImageResource(R.drawable.broken_spool);
        spool.setContentDescription("Eine weinende, zerbrochene Filamentrolle");
        spool.setScaleType(ImageView.ScaleType.FIT_CENTER);
        box.addView(spool,new LinearLayout.LayoutParams(-1,dp(232)));
        TextView title=label("Der Server ist aktuell leider broken.",23,Color.WHITE);
        title.setTypeface(null,android.graphics.Typeface.BOLD);
        if(Build.VERSION.SDK_INT>=28)title.setAccessibilityHeading(true);
        box.addView(title);
        TextView tip=label("Da ist wohl der Faden gerissen. Prüfe dein WLAN und die Serveradresse.",16,Color.rgb(178,199,215));
        tip.setPadding(dp(12),dp(6),dp(12),dp(22));
        box.addView(tip);
        Button retry=new Button(this);
        retry.setText("Erneut versuchen");
        retry.setAllCaps(false);
        retry.setTextColor(Color.rgb(13,23,34));
        retry.setBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.rgb(87,228,187)));
        retry.setOnClickListener(v->reloadPage());
        box.addView(retry,new LinearLayout.LayoutParams(dp(220),dp(54)));
        Button settings=new Button(this,null,android.R.attr.borderlessButtonStyle);
        settings.setText("Servereinstellungen");
        settings.setAllCaps(false);
        settings.setTextColor(Color.rgb(87,228,187));
        settings.setOnClickListener(v->configure());
        box.addView(settings,new LinearLayout.LayoutParams(dp(220),dp(48)));
        screen.addView(box,new ScrollView.LayoutParams(-1,-2));
        screen.setVisibility(View.GONE);
        return screen;
    }

    private final Handler connectionHandler=new Handler(Looper.getMainLooper());
    private final Runnable checkConnection=this::probeServer;
    private Runnable deadline;
    private int generation;
    private boolean registered;
    private final ConnectivityManager.NetworkCallback networks=new ConnectivityManager.NetworkCallback(){
        @Override public void onAvailable(Network network){scheduleCheck(400);}
        @Override public void onLost(Network network){scheduleCheck(400);}
    };

    private void cancelCheck(){
        generation++;
        connectionHandler.removeCallbacks(checkConnection);
        if(deadline!=null)connectionHandler.removeCallbacks(deadline);
        deadline=null;
    }

    private void scheduleCheck(long delay){
        cancelCheck();
        if(foreground&&!origin.isEmpty())connectionHandler.postDelayed(checkConnection,delay);
    }

    private void probeServer(){
        if(!foreground||origin.isEmpty()||deadline!=null)return;
        final String server=origin;
        final int request=++generation;
        // A DNS lookup or a dropped mobile route may outlast WebView's page load.
        deadline=()->finishCheck(request,server,false);
        connectionHandler.postDelayed(deadline,5000);
        new Thread(()->{
            boolean ok=ServerProbe.reachable(server);
            connectionHandler.post(()->finishCheck(request,server,ok));
        },"Spulenwerk-Status").start();
    }

    private void finishCheck(int request,String server,boolean ok){
        if(!foreground||request!=generation||!server.equals(origin))return;
        cancelCheck();
        if(!ok){
            if(!failed)showError(Uri.parse(server+"/"));
            scheduleCheck(15000);
        }else if(failed&&!configuring){
            // Preserve a previously loaded inventory, including an open editor.
            final int current=generation;
            web.evaluateJavascript("!!document.querySelector('#login,#dock')",value->{
                if(current!=generation||!foreground||!failed||configuring)return;
                if("true".equals(value)&&web.getUrl()!=null&&allowed(Uri.parse(web.getUrl()))){
                    offline.setVisibility(View.GONE);
                    web.setVisibility(View.VISIBLE);
                    failed=false;
                    ready=true;
                    deliver();
                }else reloadPage();
            });
        }
    }

    private void showError(Uri target){
        if(!allowed(target)||isFinishing()||isDestroyed())return;
        failed=true;
        ready=false;
        progress.setVisibility(View.GONE);
        web.setVisibility(View.INVISIBLE);
        offline.setVisibility(View.VISIBLE);
        offline.scrollTo(0,0);
        if(foreground&&deadline==null)scheduleCheck(15000);
    }

    private void reloadPage(){
        if(origin.isEmpty()||configuring)return;
        if(failed){
            scheduleCheck(250);
            web.loadUrl(retryUrl!=null&&allowed(Uri.parse(retryUrl))?retryUrl:origin+"/");
        }else web.reload();
    }

    // Observe the first movement before intercepting. A gesture that started
    // below the top, horizontally, or with multiple fingers stays with WebView.
    private final class PullFrame extends FrameLayout {
        private float startX,startY;
        private boolean eligible,pulling,blocked;
        private int gesture;

        PullFrame(){super(MainActivity.this);}

        @Override public boolean dispatchTouchEvent(MotionEvent event){
            int action=event.getActionMasked();
            if(action==MotionEvent.ACTION_DOWN){
                pullHint.setVisibility(View.GONE);
                final int id=++gesture;
                startX=event.getX();
                startY=event.getY();
                eligible=false;
                pulling=false;
                blocked=origin.isEmpty()||configuring||(!ready&&!failed);
                if(!blocked&&failed)eligible=!offline.canScrollVertically(-1);
                else if(!blocked&&!web.canScrollVertically(-1)&&web.getScrollY()==0){
                    float x=startX/Math.max(1,getWidth()),y=startY/Math.max(1,getHeight());
                    String hit="(function(){if(scrollY>0||document.querySelector('dialog[open],#accountMenu[open],.materialMenu[open]'))return false;"
                        +"var el=document.elementFromPoint("+x+"*innerWidth,"+y+"*innerHeight);"
                        +"if(!el||el.closest('input,textarea,select,[draggable=true],[contenteditable=true],[role=separator],.splitHandle'))return false;"
                        +"for(;el;el=el.parentElement)if(el.scrollTop>0)return false;return true})()";
                    web.evaluateJavascript(hit,result->{if(id==gesture)eligible="true".equals(result);});
                }
            }
            float dx=Math.abs(event.getX()-startX),dy=event.getY()-startY;
            if(event.getPointerCount()!=1||action==MotionEvent.ACTION_CANCEL||
                    (failed?offline:web).canScrollVertically(-1))blocked=true;
            if(!pulling&&(dy < -dp(6)||(dx>dp(9)&&dx>dy*.7f)))blocked=true;
            if(action==MotionEvent.ACTION_MOVE&&!blocked&&eligible&&!pulling&&dy>dp(16)){
                pulling=true;
                MotionEvent cancel=MotionEvent.obtain(event);
                cancel.setAction(MotionEvent.ACTION_CANCEL);
                super.dispatchTouchEvent(cancel);
                cancel.recycle();
            }
            boolean end=action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_CANCEL;
            if(end)gesture++;
            if(!pulling)return super.dispatchTouchEvent(event);
            boolean reload=!blocked&&dy>=dp(84)&&dy>dx*1.5f;
            pullHint.setVisibility(end||blocked?View.GONE:View.VISIBLE);
            if(end){
                pulling=false;
                if(reload)reloadPage();
            }else pullHint.setText(reload?"Loslassen zum Neuladen":"↓  Zum Neuladen ziehen");
            return true;
        }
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
            popup.getMenu().add(0,3,2,getPreferences(0).getBoolean("alerts",false)?
                    "Benachrichtigungen ausschalten":"Benachrichtigungen einschalten").setEnabled(!origin.isEmpty());
            popup.setOnMenuItemClickListener(item->{
                if(item.getItemId()==1) reloadPage();
                else if(item.getItemId()==3) toggleAlerts();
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
        settings.setUserAgentString(settings.getUserAgentString()+" SpulenwerkNFC/1.4");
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
                if(allowed(r.getUrl())&&"/api/logout".equals(r.getUrl().getPath())&&"POST".equals(r.getMethod()))
                    runOnUiThread(MainActivity.this::disableAlerts);
                return allowed(r.getUrl())?null:new WebResourceResponse("text/plain","utf-8",new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onPageStarted(WebView w,String url,android.graphics.Bitmap icon){
                ready=false;
                failed=false;
                retryUrl=url;
                scheduleCheck(250);
                progress.setVisibility(View.VISIBLE);
            }
            @Override public void onPageFinished(WebView w,String url){
                if(!failed&&allowed(Uri.parse(url))&&w.getUrl()!=null&&allowed(Uri.parse(w.getUrl()))){
                    progress.setVisibility(View.GONE);
                    offline.setVisibility(View.GONE);
                    web.setVisibility(View.VISIBLE);
                    ready=true;
                    deliver();
                }
            }
            @Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame())showError(r.getUrl());
                else if(e.getErrorCode()==ERROR_CONNECT||e.getErrorCode()==ERROR_HOST_LOOKUP||
                        e.getErrorCode()==ERROR_TIMEOUT||e.getErrorCode()==ERROR_IO)checkServerRequest(r);
            }
            @Override public void onReceivedHttpError(WebView w,WebResourceRequest r,WebResourceResponse response){
                if(response.getStatusCode()<500)return;
                if(r.isForMainFrame())showError(r.getUrl());
                else checkServerRequest(r);
            }
            private void checkServerRequest(WebResourceRequest r){
                String path=r.getUrl().getPath();
                if(!allowed(r.getUrl())||!"GET".equals(r.getMethod())||
                        !("/api/auth".equals(path)||"/api/state".equals(path)||"/static/app.js".equals(path)))return;
                // A failed bootstrap can also leave a blank page when /health still works.
                web.evaluateJavascript("!document.querySelector('#login,#dock,dialog[open]')",value->{
                    if(!failed&&"true".equals(value))showError(r.getUrl());
                });
                if(!failed&&foreground&&deadline==null){
                    connectionHandler.removeCallbacks(checkConnection);
                    probeServer();
                }
            }
        });
        PullFrame content=new PullFrame();
        content.addView(web,new FrameLayout.LayoutParams(-1,-1));
        offline=errorScreen();
        content.addView(offline,new FrameLayout.LayoutParams(-1,-1));
        pullHint=label("",15,Color.rgb(87,228,187));
        pullHint.setBackgroundColor(Color.rgb(22,37,48));
        pullHint.setVisibility(View.GONE);
        content.addView(pullHint,new FrameLayout.LayoutParams(-1,dp(44),Gravity.TOP));
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(true);
        progress.setVisibility(View.GONE);
        content.addView(progress,new FrameLayout.LayoutParams(-1,dp(4),Gravity.TOP));
        root.addView(content,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        if(origin.isEmpty()) configure();
        else {
            openAction(getIntent());
            if(getPreferences(0).getBoolean("alerts",false)) enableAlerts();
        }
    }

    private void openAction(Intent intent){
        String action=intent.getStringExtra("target");
        intent.removeExtra("target");
        String suffix=action!=null&&action.matches("reviews|printer-[0-9]+")?
                "?alert="+System.currentTimeMillis()+"#action="+action:"";
        web.loadUrl(origin+"/"+suffix);
    }

    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);
        if(!origin.isEmpty()&&intent.hasExtra("target"))openAction(intent);
    }

    private void disableAlerts(){
        getPreferences(0).edit().putBoolean("alerts",false).apply();
        stopService(new Intent(this,AlertService.class));
        getSystemService(NotificationManager.class).cancelAll();
    }

    private void enableAlerts(){
        String cookie=CookieManager.getInstance().getCookie(origin+"/api/notifications");
        if(cookie==null||!cookie.contains("sid=")){
            disableAlerts();
            message("Zuerst bei Spulenwerk anmelden.");
            return;
        }
        if(!getSystemService(NotificationManager.class).areNotificationsEnabled()){
            disableAlerts();
            message("Bitte Benachrichtigungen in Android erlauben.");
            return;
        }
        CookieManager.getInstance().flush();
        getPreferences(0).edit().putBoolean("alerts",true).apply();
        startForegroundService(new Intent(this,AlertService.class));
    }

    private void toggleAlerts(){
        if(getPreferences(0).getBoolean("alerts",false)){disableAlerts();return;}
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=0){
            requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},45);
        }else enableAlerts();
    }

    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] result){
        super.onRequestPermissionsResult(code,permissions,result);
        if(code==45)enableAlerts();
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
                if(!address.equals(origin))disableAlerts();
                getPreferences(0).edit().putString("server",address).apply();
                pending=null;
                ready=false;
                cancelCheck();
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
        try{
            getSystemService(ConnectivityManager.class).registerDefaultNetworkCallback(networks,connectionHandler);
            registered=true;
        }catch(RuntimeException ignored){ /* The direct probe still works. */ }
        scheduleCheck(250);
        status.setText(nfc==null?"Kein NFC":nfc.isEnabled()?"NFC bereit":"NFC aktivieren");
        if(nfc!=null) nfc.enableReaderMode(this,this,NfcAdapter.FLAG_READER_NFC_A|
                NfcAdapter.FLAG_READER_NFC_B|NfcAdapter.FLAG_READER_NFC_F|NfcAdapter.FLAG_READER_NFC_V,null);
    }
    @Override protected void onPause(){
        foreground=false;
        if(registered){
            getSystemService(ConnectivityManager.class).unregisterNetworkCallback(networks);
            registered=false;
        }
        cancelCheck();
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
