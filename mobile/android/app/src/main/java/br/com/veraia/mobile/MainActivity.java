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
    private PermissionRequest pending;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        android.widget.LinearLayout root=new android.widget.LinearLayout(this);
        root.setOrientation(android.widget.LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(16,12,23));
        // Launch the official HTTPS app directly; never ask for a URL.
        final String appUrl="https://ai-trader-pro-ak7hgpgewsmcucmxawqdrj.streamlit.app/";
        web=new WebView(this);root.addView(web,new android.widget.LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setSupportZoom(true);
        web.getSettings().setBuiltInZoomControls(false);
        web.getSettings().setMediaPlaybackRequiresUserGesture(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest request){
                Uri u=request.getUrl();
                if("https".equals(u.getScheme()))return false;
                if("http".equals(u.getScheme()))return true;
                try {startActivity(new Intent(Intent.ACTION_VIEW,u));} catch(Exception ignored) {}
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
            @Override public void onPermissionRequest(PermissionRequest request){
                runOnUiThread(()->{
                    boolean camera=false;
                    for(String resource:request.getResources())if(PermissionRequest.RESOURCE_VIDEO_CAPTURE.equals(resource))camera=true;
                    if(!camera){request.deny();return;}
                    pending=request;
                    if(checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)grantCamera();
                    else requestPermissions(new String[]{Manifest.permission.CAMERA},CAMERA_REQUEST);
                });
            }
        });
        web.loadUrl(appUrl);
    }
    private void grantCamera(){
        if(pending!=null){pending.grant(new String[]{PermissionRequest.RESOURCE_VIDEO_CAPTURE});pending=null;}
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
