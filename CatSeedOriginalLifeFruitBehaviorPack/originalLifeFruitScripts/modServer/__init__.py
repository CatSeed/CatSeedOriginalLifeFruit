# -*- coding: utf-8 -*-
import json
import random

import mod.server.extraServerApi as serverApi

from originalLifeFruitScripts import modCommon

SystemName = serverApi.GetEngineSystemName()
Namespace = serverApi.GetEngineNamespace()
enum = serverApi.GetMinecraftEnum()
compFactory = serverApi.GetEngineCompFactory()
levelId = serverApi.GetLevelId()


# 服务端系统
class OriginalLifeFruitServerSystem(serverApi.GetServerSystemCls(), object):

    # 初始化
    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitServerSystem, self).__init__(namespace, systemName)
        self.compExtraData = compFactory.CreateExtraData(levelId)
        self.ListenForEvent(Namespace, SystemName, "ActorUseItemServerEvent", self, self.onUseItem)
        self.ListenForEvent(Namespace, SystemName, "ServerChatEvent", self, self.onChat)
        self.registerIntensify()

    @staticmethod
    def onUseItem(event):
        playerId, itemDict, useMethod = event["playerId"], event["itemDict"], event["useMethod"]
        if useMethod == enum.ItemUseMethodEnum.Eat and itemDict["itemName"] == modCommon.ItemFruit:
            level = json.loads(itemDict['extraId'] or "{}").get("level", 0)
            chance = level * 9 + 10
            if chance > random.randint(0, 99):
                compAttr = compFactory.CreateAttr(playerId)
                maxHealth = compAttr.GetAttrMaxValue(enum.AttrType.HEALTH)
                addHealth = (int(2 * (level - 10)) + 2 if level > 10 else 2)
                compAttr.SetAttrMaxValue(enum.AttrType.HEALTH, maxHealth + addHealth)
                compFactory.CreateGame(playerId).SetOneTipMessage(playerId,
                                                                  "§a吃下生命果，永久提升了§e%s§a颗心的生命值!" % (
                                                                      str(int(addHealth * 0.5))))
            else:
                compFactory.CreateGame(playerId).SetOneTipMessage(playerId, "§7吃下生命果好像什么也没有发生")

    @staticmethod
    def onChat(event):
        playerId, message = event['playerId'], event['message']
        if message == "resetmaxhealth":
            compFactory.CreateAttr(playerId).SetAttrMaxValue(enum.AttrType.HEALTH, 20)

    def registerIntensify(self):
        canIntensifyData = self.compExtraData.GetExtraData('CatSeedIntensify:CanIntensify') or {}
        canIntensifyData["originallifefruit:fruit"] = {
            "consumeItem": {"minecraft:blaze_powder": 1},
            "itemName": {"minecraft:blaze_powder": "烈焰粉"}
        }
        self.compExtraData.SetExtraData('CatSeedIntensify:CanIntensify', canIntensifyData)
