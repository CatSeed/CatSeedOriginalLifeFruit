"""详情图按游戏的探索、合成、强化、管理四个场景组织。"""
from compose_promos import *

def page(i,key,h):
    return Art('详情%02d_%s_1000x%d'%(i,key,h),1000,h)

def text(a,t,x,y,z=37,c=paper):
    return line(a,t,x,y,z,c,'left')

def book(a):
    bg(a,'planks_oak')
    a.add(PANELS,'原版书页',nineslice('原版纹理/book_back.png',1000,a.h,5))

def opening():
    a=page(1,'两种果实',1510)
    shot(a,'redDuo',0,0,1000,(682,300,1878,1010))
    a.add(BG,'地底',tile('原版纹理/deepslate_tiles.png',1000,920,6),0,590)
    line(a,cfg('mod.name'),500,109,128,coral,edge=9,heavy=True)
    line(a,'想多几颗心，还是只留一颗？',500,520,58,edge=5)
    fruit(a,0,178,801,19)
    text(a,hero[0]['name'],354,707,60,coral)
    text(a,'吃下去有机会永久增加生命上限。',354,801,35)
    text(a,'初始有 10% 的概率多一颗心。',354,864,35)
    fruit(a,1,178,1124,19)
    text(a,hero[1]['name'],354,1017,60,'#dcafff')
    text(a,'吃下去会降低生命上限。',354,1110,35)
    text(a,'没强化时减一颗心，最低留一颗。',354,1174,35)
    lives(a,500,1334,7,10,9)
    line(a,'想挑战一颗心生存？吃紫果前先备份世界。',500,1434,37)
    a.save()

def craft():
    a=page(2,'合成配方',1530)
    book(a)
    line(a,'同一颗甜菜根',500,142,76,ink,heavy=True)
    line(a,'换掉外圈的材料，就能做出另一种果实。',500,248,39,ink)
    for j,(ingredient,caption) in enumerate([('melon_speckled','闪烁的西瓜片'),('spider_eye_fermented','发酵蛛眼')]):
        y=352+j*463
        text(a,hero[j]['name'],102,y,51,'#982030' if not j else '#68238b')
        line(a,caption+' × 8',890,y,38,ink,'right')
        for row in range(3):
            for col in range(3):
                x0,y0=116+col*108,y+62+row*108
                a.add(PANELS,'工作台槽',mc_slot(106,106,6),x0,y0)
                center=row==col==1
                sprite(a,tex('beetroot' if center else ingredient),x0+53,y0+53,5,'甜菜根' if center else caption)
        line(a,'→',539,y+211,91,ink,heavy=True)
        a.add(PANELS,'合成结果',mc_slot(196,196,10),650,y+120)
        fruit(a,j,748,y+218,11)
    line(a,'游戏里也能查配方',500,1316,50,ink,heavy=True)
    line(a,'打开组件说明书，选择「指南」里的「模组机制」。',500,1403,32,ink)
    a.save()

def upgrade():
    a=page(3,'强化操作',2370)
    bg(a)
    shot(a,'entry',0,0,1000,(420,0,2140,620))
    line(a,'手持果实，潜行强化',500,256,72,coral,edge=6,heavy=True)
    line(a,'潜行时点上方按钮，也可右键或长按屏幕。',500,440,39)
    shot(a,'ready',72,520,856,(700,305,1860,1080))
    text(a,'想强化几颗，就拿几颗',72,1180,60,coral)
    text(a,'每颗消耗 1 个烈焰粉，失败也会消耗材料。',74,1280,39)
    text(a,'本次拿了 2 颗，点一次就消耗 2 个烈焰粉。',74,1352,39)
    text(a,'只想强化 1 颗时，先把它从手中这组拆出来。',74,1424,37)
    shot(a,'success',72,1514,856,(700,305,1860,1080))
    sprite(a,tex('blaze_powder'),143,2230,8,'烈焰粉')
    text(a,'背包里的烈焰粉从 11 个变为 9 个。',242,2197,37)
    text(a,'界面里的 40% 是下一次强化的成功率。',242,2272,35)
    a.save()

def rules():
    a=page(4,'等级与重置',1820)
    book(a)
    line(a,'强化成功后，能加几颗心？',500,156,62,ink,heavy=True)
    text(a,'红果每升一级，吃下后加心的概率提高 9 个百分点。',92,271,32,ink)
    text(a,'达到 10 级必定生效。此后每升一级，再多加一颗心。',92,336,32,ink)
    for j,t in enumerate(['果实等级','食用生效概率','生效后增加']):
        line(a,t,[212,495,774][j],466,37,'#8c2d25')
    for j,(lv,pc,n) in enumerate([(0,10,1),(5,55,1),(10,100,1),(11,100,2),(12,100,3)]):
        y=560+88*j
        line(a,str(lv)+' 级',212,y,41,ink)
        line(a,str(pc)+'%',495,y,41,ink)
        lives(a,774,y,6,n)
    line(a,'紫果强化必定成功',500,1080,58,'#68238b',heavy=True)
    text(a,'每升一级，吃下后多减一颗心。',102,1185,39,ink)
    text(a,'例如 2 级紫果减三颗心，最低仍保留一颗。',102,1254,36,ink)
    line(a,'操作员可以重置上限',500,1417,54,ink,heavy=True)
    line(a,'/resetmaxhealth',500,1517,52,'#8c2d25')
    line(a,'不带参数，自己的生命上限会恢复到十颗心。',500,1612,34,ink)
    line(a,'在指令后加空格和一名在线玩家的名字，可为对方重置。',500,1682,31,ink)
    a.save()

def feedback():
    a=Art('反馈群与B站_1000x720',1000,720)
    sky(a,500,10)
    line(a,'有问题，来找'+cfg('author'),500,148,86,coral,edge=7,heavy=True)
    fruit(a,0,164,348,13)
    fruit(a,1,814,348,13)
    line(a,'反馈 QQ 群',500,292,47,edge=4)
    line(a,cfg('feedback.qq'),500,389,76,edge=6,heavy=True)
    line(a,'B 站   '+cfg('feedback.bilibili'),500,622,56,edge=4)
    a.save()

if __name__=='__main__':
    opening()
    craft()
    upgrade()
    rules()
    feedback()
