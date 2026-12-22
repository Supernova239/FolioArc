"""Local PDF reader. All public positions are in displayed, cropped page points."""
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
import math
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Text
from pdfminer.high_level import extract_pages
from pdfminer.layout import LAParams, LTTextContainer, LTTextLine, LTChar
from PIL import ImageDraw

# PDFium objects, including page and bitmap lifetimes, stay in one critical section.
_lock = RLock()

def Matrix(x,y):
    if not 0 < x == y <= 6:
        raise ValueError("无效的 PDF 渲染比例")
    return x

def Rect(x,y,r,s):
    return SimpleNamespace(x0=x,y0=y,x1=r,y1=s,width=r-x,height=s-y)

class Image:
    def __init__(self, im):
        self.im=im
    def tobytes(self):
        buf=BytesIO()
        self.im.save(buf,"PNG")
        return buf.getvalue()

class Page:
    def __init__(self, doc, n):
        self.doc,self.n=doc,n
        self.marks=[]
        p=doc.reader.pages[n]
        self.angle=int(p.rotation)%360
        c,m=p.cropbox,p.mediabox
        self.l,self.b=max(float(c.left),float(m.left)),max(float(c.bottom),float(m.bottom))
        self.r,self.t=min(float(c.right),float(m.right)),min(float(c.top),float(m.top))
        w,h=self.r-self.l,self.t-self.b
        if self.angle in (90,270):w,h=h,w
        if not (0<w<=12000 and 0<h<=12000):raise ValueError("页面尺寸异常")
        self.rect=Rect(0,0,w,h)
        self.offset={0:(self.l-float(m.left),float(m.top)-self.t),
                     90:(self.b-float(m.bottom),self.l-float(m.left)),
                     180:(float(m.right)-self.r,self.b-float(m.bottom)),
                     270:(float(m.top)-self.t,float(m.right)-self.r)}[self.angle]

    def get_pixmap(self,matrix=1):
        if self.rect.width*self.rect.height*matrix**2>40_000_000:
            raise ValueError("页面像素过多，请降低分辨率")
        with _lock, pdfium.PdfDocument(self.doc.raw) as pdf:
            page=pdf[self.n]
            try:
                bm=page.render(scale=matrix)
                try:im=bm.to_pil().convert("RGB")
                finally:bm.close()
            finally:page.close()
        for r in self.marks:
            ImageDraw.Draw(im,"RGBA").rectangle(
                [round(v*matrix) for v in (r.x0,r.y0,r.x1,r.y1)],fill=(250,199,26,82))
        return Image(im)

    def draw_rect(self,rect,**kwargs):
        self.marks.append(rect)

    def get_text(self,kind="text",sort=False):
        page=next(extract_pages(BytesIO(self.doc.raw),page_numbers=[self.n],
                    laparams=LAParams(detect_vertical=True,boxes_flow=.5)))
        dx,dy=self.offset
        def xy(obj):
            return (max(0,obj.x0-dx),max(0,page.height-obj.y1-dy),
                    min(self.rect.width,obj.x1-dx),min(self.rect.height,page.height-obj.y0-dy))
        def visible(rect):
            return rect[0]<rect[2] and rect[1]<rect[3]
        out=[]
        for i,box in enumerate(page):
            if not isinstance(box,LTTextContainer) or not visible(xy(box)):continue
            chars=[]
            for j,line in enumerate(box):
                if not isinstance(line,LTTextLine):continue
                word=[]
                for ch in list(line)+[None]:
                    txt=ch.get_text() if ch is not None else ""
                    if isinstance(ch,LTChar) and not visible(xy(ch)):continue
                    chars.append(txt)
                    if isinstance(ch,LTChar) and not txt.isspace():
                        word.append(ch)
                    elif word:
                        if kind=="words":
                            a,b,c,d=zip(*(xy(g) for g in word))
                            out.append((min(a),min(b),max(c),max(d),
                                        "".join(g.get_text() for g in word),i,j,len(out)))
                        word=[]
            if kind!="words" and "".join(chars).strip():
                out.append((*xy(box),"".join(chars),i,0))
        if kind=="text":return "\n".join(b[4] for b in out)
        return out

    def search_for(self,s):
        return [Rect(*row[:4]) for row in self.get_text("blocks")
                if "".join(s.split()) in "".join(row[4].split())]

    def add_text_annot(self,point,text):
        x,y=point
        if not (0<=x<=self.rect.width and 0<=y<=self.rect.height):
            raise ValueError("批注位置不在页面内")
        u,v={0:(self.l+x,self.t-y),90:(self.l+y,self.b+x),
             180:(self.r-x,self.b+y),270:(self.r-y,self.t-x)}[self.angle]
        self.doc.notes.append((self.n,Text(rect=(u,v,u+16,v+16),text=text)))

class Document:
    def __init__(self,raw):
        self.raw=raw
        self.reader=PdfReader(BytesIO(raw))
        self.needs_pass=self.reader.is_encrypted
        if self.needs_pass:raise ValueError("请先解锁 PDF")
        self.page_count=len(self.reader.pages)
        self.notes=[]
    def __len__(self):return self.page_count
    def __getitem__(self,n):
        if not 0<=n<len(self):raise IndexError(n)
        return Page(self,n)
    def tobytes(self):
        writer=PdfWriter(clone_from=self.reader)
        for n,annotation in self.notes:writer.add_annotation(page_number=n,annotation=annotation)
        buf=BytesIO()
        writer.write(buf)
        return buf.getvalue()

@contextmanager
def open(path=None,*,stream=None,filetype=None):
    doc=Document(Path(path).read_bytes() if path is not None else stream)
    try:yield doc
    finally:doc.reader.close()
