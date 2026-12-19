package de.spulenwerk.nfc;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.*;

public final class PhotoProvider extends ContentProvider {
    static final String AUTHORITY="de.spulenwerk.nfc.camera";
    static Uri create(Context context) throws IOException {
        File file=File.createTempFile("spool-", ".jpg",context.getCacheDir());
        return Uri.parse("content://"+AUTHORITY+"/"+file.getName());
    }
    private File image(Uri uri) {
        String name=uri.getLastPathSegment();
        if(!AUTHORITY.equals(uri.getAuthority()) || uri.getPathSegments().size()!=1 ||
                name==null || !name.matches("spool-[0-9]+\\.jpg")) throw new SecurityException();
        return new File(getContext().getCacheDir(),name);
    }
    @Override public boolean onCreate(){return true;}
    @Override public String getType(Uri uri){return "image/jpeg";}
    @Override public ParcelFileDescriptor openFile(Uri uri,String mode) throws FileNotFoundException {
        return ParcelFileDescriptor.open(image(uri),ParcelFileDescriptor.parseMode(mode));
    }
    @Override public Cursor query(Uri uri,String[] fields,String filter,String[] args,String order){
        File file=image(uri);
        if(fields==null) fields=new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE};
        MatrixCursor cursor=new MatrixCursor(fields);
        MatrixCursor.RowBuilder row=cursor.newRow();
        for(String key:fields){
            if(OpenableColumns.DISPLAY_NAME.equals(key)) row.add(file.getName());
            else if(OpenableColumns.SIZE.equals(key)) row.add(file.length());
            else row.add(null);
        }
        return cursor;
    }
    @Override public int delete(Uri uri,String filter,String[] args){return image(uri).delete()?1:0;}
    @Override public int update(Uri uri,ContentValues data,String filter,String[] args){return 0;}
    @Override public Uri insert(Uri uri,ContentValues data){return null;}
}
