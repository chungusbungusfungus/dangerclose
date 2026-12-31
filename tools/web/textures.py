import glob,json,struct,io,sys
from PIL import Image
for f in glob.glob(sys.argv[1]+'/**/*.glb',recursive=True):
    d=open(f,'rb').read(); n=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+n]); b=d[28+n:]
    imgs={i['bufferView']:i for i in j.get('images',[]) if 'bufferView' in i}
    out=bytearray()
    for k,v in enumerate(j['bufferViews']):
        o=v.get('byteOffset',0); data=b[o:o+v['byteLength']]
        if k in imgs:
            im=Image.open(io.BytesIO(data)); im.load()
            small=max(im.size)>1024
            if small: im.thumbnail((1024,1024),Image.LANCZOS)
            alpha=im.mode in ('RGBA','LA','P') and im.convert('RGBA').getextrema()[3][0]<255
            buf=io.BytesIO()
            if alpha: im.save(buf,'PNG',optimize=True); mime='image/png'
            else: im.convert('RGB').save(buf,'JPEG',quality=86); mime='image/jpeg'
            if buf.tell()<len(data): data=buf.getvalue(); imgs[k]['mimeType']=mime
        v['byteOffset']=len(out); v['byteLength']=len(data); out+=data; out+=b'\0'*(-len(out)%4)
    j['buffers']=[{'byteLength':len(out)}]
    js=json.dumps(j,separators=(',',':')).encode(); js+=b' '*(-len(js)%4)
    open(f,'wb').write(b'glTF'+struct.pack('<II',2,28+len(js)+len(out))+struct.pack('<I',len(js))+b'JSON'+js+struct.pack('<I',len(out))+b'BIN\0'+bytes(out))
