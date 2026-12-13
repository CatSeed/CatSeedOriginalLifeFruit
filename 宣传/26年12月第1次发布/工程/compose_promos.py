"""用本地游戏素材排版。运行 python -B compose_promos.py icon 或 all。"""
from kit import *
import sys

hero=cfg('promo.hero')
ink='#2b1724'
paper='#fff8e4'
coral=C['red']

def tex(key):
    return asset('原版纹理/'+key+'.png')

def sprite(a,im,cx,cy,k,label,group=ASSETS):
    img=px(im,k)
    a.add(group,label,img,cx-img.width//2,cy-img.height//2,clip=True)

def fruit(a,i,cx,cy,k):
    frame=(0,9)[i]
    source=asset(hero[i]['file'].replace('.png','_frames.png'))
    sprite(a,source.crop((0,16*frame,16,16*frame+16)),cx,cy,k,hero[i]['name'])

def line(a,t,x,y,size,color=paper,align='center',edge=0,heavy=False):
    # 以字形可见边界定位，中文和数字共享视觉中心
    f=render_line(t,size,color,'Black' if heavy else 'Bold',edge=edge,edge_color=ink)
    f=crop_alpha(f)
    x=int(x-{'center':f.width//2,'left':0,'right':f.width}[align])
    y=int(y-f.height//2)
    if edge:
        sh=Image.new('RGBA',f.size,ink)
        sh.putalpha(f.getchannel('A'))
        a.add(TEXT,t+' · 字底',sh,x,y+max(3,edge))
    a.add(TEXT,t,f,x,y)
    a.texts.append(dict(name=t,text=t,box=[x,y,x+f.width,y+f.height],size=size))
    return f.width

def sky(a,ground,k):
    w,h=a.w,a.h
    sc=vgrad(w,h,'#488fec','#c0f4fa')
    a.add(BG,'晴空',sc)
    im=Image.new('RGBA',(w,h))
    d=ImageDraw.Draw(im)
    for x,y,n in [(0,.18,13),(.52,.08,8),(.94,.34,14),(.14,.44,7),(.61,.39,4)]:
        x,y=int(w*x),int(ground*y)
        d.rectangle((x-n*k,y,x+n*k,y+2*k),fill='#ffffff99')
        d.rectangle((x-n*k//2,y-2*k,x+n*k//3,y),fill='#ffffff99')
    for j,col in enumerate(['#70b4c0','#529c8b','#478554']):
        step=k*4
        for i,x in enumerate(range(0,w,step)):
            v=(i*3+j*7)%14
            base=ground-k*(12-4*j+abs(7-v)//2+int(abs(x/w-.5)*11))
            d.rectangle((x,base,x+step,ground),fill=col)
    a.add(BG,'方云与远山',im)
    size=16*k
    for y in range(ground,h,size):
        a.add(BG,'草方块' if y==ground else '泥土',tile(cfg('promo.style.texture') if y==ground else '原版纹理/dirt.png',w,size,k),0,y,clip=True)
    for x,p in [(0.041,'flower_rose'),(.953,'flower_dandelion')]:
        sprite(a,tex(p),w*x,ground-5*k,max(3,k-4),'野花',BG)

def lives(a,cx,y,k,n=10,empty=0):
    for j in range(n):
        sprite(a,tex('heart_new' if j<n-empty else 'heart_background'),cx+(2*j+1-n)*5*k,y,k,'生命栏')

def build_icon(show_update_date=True):
    a=Art('ICON_1000x1000',1000,1000)
    sky(a,614,14)
    fruit(a,1,706,357,33)
    fruit(a,0,313,296,42)
    line(a,cfg('mod.name'),500,671,183,coral,edge=12,heavy=True)
    lives(a,500,830,6)
    # 品牌外框内含半透明黑色蒙层，日期条在它上方排版。
    icon_border(a)
    if show_update_date and not cfg('release.is_new_work'):
        update_banner(a,92,867,816)
    else:
        line(a,cfg('mod.tagline'),500,926,54,edge=4)
    return a

def bg(a,key='deepslate_tiles'):
    a.add(BG,'方块墙',tile('原版纹理/'+key+'.png',a.w,a.h,5))

def shot(a,key,x,y,w,crop=None,h=None):
    return a.shot(key,x,y,w,crop=crop,h=h,border=False,shadow_on=False)

def wide(name,w,h,idx):
    a=Art(name,w,h)
    sky(a,int(h*.74),8)
    k=min(21,round(h/24))
    fruit(a,1,w-143,int(h*.495),k-4)
    fruit(a,0,w-327,int(h*.395),k)
    line(a,cfg('mod.name'),38,int(h*.335),100 if idx!=0 else 94,coral,'left',8,True)
    line(a,cfg('mod.tagline'),44,int(h*.559),43,paper,'left',4)
    lives(a,234,int(h*.839),4)
    line(a,cfg('mod.subtitle'),w-37,int(h*.862),37,paper,'right',4)
    brand_badge(a,w-187,0,187)
    return a

def slide(i):
    a=Art(('轮播0%d_'%(i+1)+['生命之果','果实强化','褪命之果'][i] if i<3 else '视频封面')+'_992x558',992,558)
    t=cfg('promo.carousels')[i] if i<3 else cfg('promo.cover')
    if i==0:
        shot(a,'red',0,0,992)
        line(a,t,38,126,95,coral,'left',8,True)
        line(a,'把红果强化到 10 级',42,248,48,paper,'left',5)
        line(a,'吃下必定多一颗心',42,324,48,paper,'left',5)
        fruit(a,0,732,170,21)
    elif i==1:
        bg(a)
        line(a,'烈焰粉怎么用？',34,92,45,coral,'left',4,True)
        line(a,t,36,190,38,paper,'left',3)
        sprite(a,tex('blaze_powder'),205,354,14,'烈焰粉')
        shot(a,'success',384,72,588,(700,305,1860,1080))
        line(a,'手持果实潜行，打开强化界面',493,504,35,edge=3)
    elif i==2:
        bg(a)
        line(a,t,46,138,63,paper,'left',6,True)
        line(a,'只留一颗心',47,255,88,coral,'left',6,True)
        lives(a,293,380,5,10,9)
        line(a,'吃下紫果，降低生命上限',47,475,37,paper,'left',3)
        fruit(a,1,756,265,30)
    else:
        sky(a,400,8)
        fruit(a,0,291,186,25)
        fruit(a,1,689,183,25)
        line(a,t,496,398,77,coral,edge=7,heavy=True)
        line(a,cfg('mod.name')+'  ·  合成与强化',496,503,41,edge=4)
    return a

if __name__=='__main__':
    if 'icon' in sys.argv:
        build_icon().save()
    else:
        for idx,(name,w,h) in enumerate([('POS',900,580),('banner_迭代ICON',992,558),('资源中心首页轮播',940,450)]):
            wide(name+'_%dx%d'%(w,h),w,h,idx).save()
        for i in range(4):
            slide(i).save()
