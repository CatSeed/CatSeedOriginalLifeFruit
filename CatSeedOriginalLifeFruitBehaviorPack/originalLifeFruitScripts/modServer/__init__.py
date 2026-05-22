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

    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitServerSystem, self).__init__(namespace, systemName)
        self.compExtraData = compFactory.CreateExtraData(levelId)
        
        compItem = compFactory.CreateItem(levelId)
        compItem.GetUserDataInEvent("ServerItemTryUseEvent")
        compItem.GetUserDataInEvent("ActorUseItemServerEvent")
        
        self.ListenForEvent(Namespace, SystemName, "ActorUseItemServerEvent", self, self.onUseItem)
        self.ListenForEvent(Namespace, SystemName, "ServerItemTryUseEvent", self, self.onTryUseItem)
        self.ListenForEvent(Namespace, SystemName, "ServerChatEvent", self, self.onChat)
        self.ListenForEvent(modCommon.ModName, modCommon.ModClientSystemName, modCommon.EventServerUpgrade, self, self.onUpgrade)
        self.ListenForEvent(modCommon.ModName, modCommon.ModClientSystemName, modCommon.EventClientClickHUD, self, self.onClickHUD)
        self.registerIntensify()

    def onClickHUD(self, event):
        playerId = event.get('playerId')
        if not playerId: return
        compItem = compFactory.CreateItem(playerId)
        itemDict = compItem.GetPlayerItem(enum.ItemPosType.CARRIED, 0, True)
        if itemDict and itemDict.get("newItemName") == modCommon.ItemFruit:
            level, chance = self._getLevelAndChance(itemDict)
            self.NotifyToClient(playerId, modCommon.EventClientOpenIntensifyUI, {
                'slot': 0,
                'infoData': {'level': level, 'count': itemDict.get('count', 1), 'chance': chance}
            })

    @staticmethod
    def _getNbtValue(val, defVal):
        if isinstance(val, dict) and '__value__' in val:
            return val['__value__']
        return val if val is not None else defVal

    @staticmethod
    def _getLevelAndChance(itemDict):
        level = 0
        chance = 100
        try:
            extra_data = itemDict.get('extraId')
            if extra_data:
                data = json.loads(extra_data)
                level = data.get("level", 0)
                chance = data.get("chance", 100)
        except (ValueError, TypeError):
            pass
        if level <= 0:
            userData = itemDict.get('userData')
            if isinstance(userData, dict):
                level = OriginalLifeFruitServerSystem._getNbtValue(userData.get('OriginalLifeFruit.Level'), 0)
                chance = OriginalLifeFruitServerSystem._getNbtValue(userData.get('OriginalLifeFruit.Chance'), 100)
        return level, chance

    def onTryUseItem(self, event):
        playerId = event.get('playerId')
        itemDict = event.get('itemDict')
        if not itemDict: return
        
        if itemDict.get("newItemName") == modCommon.ItemFruit:
            compPlayer = compFactory.CreatePlayer(playerId)
            if compPlayer.isSneaking():
                event['cancel'] = True
                level, chance = self._getLevelAndChance(itemDict)
                # Pass 0 as slot since it is CARRIED
                self.NotifyToClient(playerId, modCommon.EventClientOpenIntensifyUI, {
                    'slot': 0,
                    'infoData': {'level': level, 'count': itemDict.get('count', 1), 'chance': chance}
                })

    @staticmethod
    def onUseItem(event):
        playerId, itemDict, useMethod = event["playerId"], event["itemDict"], event["useMethod"]
        if useMethod == enum.ItemUseMethodEnum.Eat and itemDict["itemName"] == modCommon.ItemFruit:
            compPlayer = compFactory.CreatePlayer(playerId)
            if compPlayer.isSneaking():
                # Just in case TryUseItem didn't cancel the eat logic
                return
                
            level, _ = OriginalLifeFruitServerSystem._getLevelAndChance(itemDict)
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

    def onUpgrade(self, eventData):
        playerId = eventData.get('playerId')
        if not playerId:
            return
        compItem = compFactory.CreateItem(playerId)
        itemDict = compItem.GetPlayerItem(enum.ItemPosType.CARRIED, 0, True)
        
        if not itemDict or itemDict.get('newItemName') != modCommon.ItemFruit:
            self.NotifyToClient(playerId, 'EventClientIntensifyResult', {'msg': '§c强化失败：请将生命之果拿在主手中！'})
            return
            
        level, chance = self._getLevelAndChance(itemDict)
        fruitCount = itemDict.get('count', 1)

        # Check for blaze powder in inventory
        findCount = 0
        for i in range(36):
            item = compItem.GetPlayerItem(enum.ItemPosType.INVENTORY, i, False)
            if item and item.get('newItemName') == "minecraft:blaze_powder":
                findCount += item.get('count', 0)
                
        if findCount < fruitCount:
            self.NotifyToClient(playerId, 'EventClientIntensifyResult', {'msg': '§c强化失败：缺少烈焰粉(需要%d个)！' % fruitCount})
            return
            
        # Consume blaze powder
        consumeCount = fruitCount
        for i in range(36):
            if consumeCount <= 0: break
            item = compItem.GetPlayerItem(enum.ItemPosType.INVENTORY, i, False)
            if item and item.get('newItemName') == "minecraft:blaze_powder":
                c = item.get('count', 0)
                if c > consumeCount:
                    compItem.SetInvItemNum(i, c - consumeCount)
                    consumeCount = 0
                else:
                    compItem.SetInvItemNum(i, 0)
                    consumeCount -= c

        # Calculate success
        if chance > random.randint(0, 99):
            level += 1
            new_chance = random.randint(10, 100)
            
            # Double storage write
            itemDict['extraId'] = json.dumps({'level': level, 'chance': new_chance})
            if 'userData' not in itemDict or not isinstance(itemDict['userData'], dict):
                itemDict['userData'] = {}
            itemDict['userData']['OriginalLifeFruit.Level'] = level
            itemDict['userData']['OriginalLifeFruit.Chance'] = new_chance
            
            compItem.SpawnItemToPlayerCarried(itemDict, playerId)
            self.NotifyToClient(playerId, 'EventClientIntensifyResult', {'msg': '§a强化成功！当前等级：§e%d' % level, 'level': level, 'chance': new_chance})
        else:
            self.NotifyToClient(playerId, 'EventClientIntensifyResult', {'msg': '§c强化失败！'})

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
