from compose_promos import *
OUT_NAME=cfg('video.out_name')
KBPS=4300
red,violet=(s['name'] for s in hero)
SEG=[
 ('a','orchard',0.35,5.25,1,'crop=iw/2:ih/2:iw/4:ih*17/72',cfg('mod.name'),cfg('mod.tagline'),None),
 ('b','guide',1.0,6.5,1,None,'翻开指南，合成'+red,'甜菜根放中间，周围放 8 片闪烁的西瓜片',None),
 ('c','pair',1.1,6.3,1,None,'吃下红果，有机会永久加心','初始概率 10%，每强化一级提高 9 个百分点',None),
 ('d','CARD_LIFE',0,5.3,1,None,None,None,None),
 ('e','guide',10.6,16.9,1,None,'换成发酵蛛眼，合成'+violet,'中心仍然放甜菜根，吃下紫果会降低生命上限',None),
 ('f','pair',13.3,16.0,1,None,'只留一颗心，敢试试吗？','紫果初始减一颗心，最低保留一颗',None),
 ('g','level',2,7.2,1,None,'拿着果实潜行','点击顶部的强化按钮，也可以右键或长按',None),
 ('h','level',8.1,14.2,1,None,'先看数量，再点强化','手里有几颗就强化几颗，只想强化一颗请先拆分',None),
 ('i','level',14.25,19.65,1,None,'两颗果实，消耗两个烈焰粉','失败也会消耗材料，界面显示下一次强化的成功率',None),
 ('j','level',21.25,26.3,1,None,'紫果强化必定成功','每强化一级，吃下去就多减一颗心',None),
 ('k','level',26.35,31.25,1,None,'材料不够，先看还缺多少','背包里有 9 个，还差 53 个才能强化这 62 颗',None),
 ('l','CARD_CMD',0,6,1,None,None,None,None),
 ('m','CARD_OUTRO',0,5.4,1,None,None,None,None)]
STILLS={}
def card(kind,path):
    a=Art(kind,1920,1080)
    if kind=='CARD_OUTRO':
        sky(a,745,20)
        fruit(a,1,598,480,34)
        fruit(a,0,322,324,42)
        line(a,cfg('mod.name'),1280,268,183,coral,edge=13,heavy=True)
        line(a,cfg('mod.tagline'),1280,487,75,edge=7)
        line(a,cfg('mod.entry'),1280,628,47,edge=5)
        lives(a,434,872,7)
        line(a,cfg('author')+'   /   反馈群 '+cfg('feedback.qq'),1280,909,58,edge=6)
    else:
        a.add(BG,'石砖',tile('原版纹理/deepslate_tiles.png',1920,1080,7))
        if kind=='CARD_LIFE':
            fruit(a,0,385,496,43)
            line(a,'第 10 级，吃下红果必定加心',780,259,66,coral,'left',6,True)
            line(a,'10 级',780,474,55,paper,'left')
            lives(a,1050,474,11,1)
            line(a,'上限增加一颗心',1200,474,49,paper,'left')
            line(a,'11 级',780,641,55,paper,'left')
            lives(a,1105,641,11,2)
            line(a,'上限增加两颗心',1300,641,49,paper,'left')
            line(a,'超过 10 级后，每多一级，再多加一颗心',960,905,54,edge=4)
        else:
            sprite(a,tex('book_normal'),323,495,26,'指南')
            line(a,'想恢复到十颗心？',660,240,97,coral,'left',7,True)
            line(a,'/resetmaxhealth',660,467,72,paper,'left')
            line(a,'操作员可重置自己的生命上限',660,592,50,paper,'left')
            line(a,'在指令后加一名在线玩家的名字，即可为对方重置',660,702,45,paper,'left')
            lives(a,945,894,7)
    a.image().save(path)
