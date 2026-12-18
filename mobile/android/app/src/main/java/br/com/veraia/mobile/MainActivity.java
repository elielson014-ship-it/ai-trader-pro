package br.com.veraia.mobile;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import android.view.ViewGroup;
import android.view.View;
import android.graphics.Color;

public class MainActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> upload;
    private static final int FILE_REQUEST=2001;
    private static final int CAMERA_REQUEST=2002;
    private WebChromeClient.PermissionRequest pending;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        android.widget.LinearLayout root=new android.widget.LinearLayout(this);
        root.setOrientation(android.widget.LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(16,12,23));
        EditText address=new EditText(this);
        address.setSingleLine(true);address.setText(getPreferences(0).getString("url","https://ai-trader-pro-ak7hgpgewsmcucmxawqdrj.streamlit.app/"));
        address.setHint("https://seu-app.streamlit.app");address.setTextColor(Color.WHITE);address.setHintTextColor(Color.LTGRAY);
        Button go=new Button(this);go.setText("Abrir V.E.R.A IA");
        root.addView(address);root.addView(go);
        web=new WebView(this);root.addView(web,new android.widget.LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setMediaPlaybackRequiresUserGesture(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest request){
                Uri u=request.getUrl();
                if("https".equals(u.getScheme()))return false;
                return true;
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView view,ValueCallback<Uri[]> callback,FileChooserParams params){
                if(upload!=null)upload.onReceiveValue(null);
                upload=callback;
                try{startActivityForResult(params.createIntent(),FILE_REQUEST);return true;}
                catch(Exception e){upload=null;return false;}
            }
            @Override public void onPermissionRequest(WebChromeClient.PermissionRequest request){
                runOnUiThread(()->{
                    boolean camera=false;
                    for(String resource:request.getResources())if(WebChromeClient.PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resource))camera=true;
                    if(!camera){request.deny();return;}
                    pending=request;
                    if(checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)grantCamera();
                    else requestPermissions(new String[]{Manifest.permission.CAMERA},CAMERA_REQUEST);
                });
            }
        });
        go.setOnClickListener(v->{
            String url=address.getText().toString().trim();
            Uri u=Uri.parse(url);
            if(!"https".equals(u.getScheme())||u.getHost()==null){Toast.makeText(this,"Informe uma URL HTTPS válida",Toast.LENGTH_LONG).show();return;}
            getPreferences(0).edit().putString("url",url).apply();
            web.loadUrl(url);
        });
        String saved=address.getText().toString().trim();
        if(saved.startsWith("https://"))web.loadUrl(saved);
    }
    private void grantCamera(){
        if(pending!=null){pending.grant(new String[]{WebChromeClient.PermissionRequest.RESOURCE_VIDEO_CAPTURE});pending=null;}
    }
    @Override public void onRequestPermissionsResult(int code,String[] permissions,int[] results){
        super.onRequestPermissionsResult(code,permissions,results);
        if(code==CAMERA_REQUEST&&pending!=null){
            if(results.length>0&&results[0]==PackageManager.PERMISSION_GRANTED)grantCamera();
            else{pending.deny();pending=null;}
        }
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==FILE_REQUEST&&upload!=null){
            upload.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(result,data));upload=null;
        }
    }
    @Override public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
}
