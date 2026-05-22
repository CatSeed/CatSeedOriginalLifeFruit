# -*- coding: utf-8 -*-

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
        if itemDict and itemDict.get("newItemName") in (modCommon.ItemFruit, modCommon.ItemFadeFruit):
            level, chance = self._getLevelAndChance(itemDict)
            if itemDict.get("newItemName") == modCommon.ItemFadeFruit:
                chance = 100
            self.NotifyToClient(playerId, modCommon.EventClientOpenIntensifyUI, {
                'slot': 0,
                'infoData': {'level': level, 'count': itemDict.get('count', 1), 'chance': chance}
            })

    @staticmethod
    def _getNbtValue(val, defVal):
        if isinstance(val, dict) and '__value__' in val:
            return val['__value__']
        if val is not None:
            return val
        return defVal

    @staticmethod
    def _getLevelAndChance(itemDict):
        level = 0
        chance = 100
        
        userData = itemDict.get('userData')
        if userData:
            level = OriginalLifeFruitServerSystem._getNbtValue(userData.get("OriginalLifeFruit.Level"), 0)
            chance = OriginalLifeFruitServerSystem._getNbtValue(userData.get("OriginalLifeFruit.Chance"), 100)
            return level, chance
            
        extraId = itemDict.get('extraId')
        if extraId:
            try:
                import json
                data = json.loads(extraId)
                level = data.get('level', 0)
                chance = data.get('chance', 100)
            except (ValueError, TypeError):
                pass
        return level, chance

    def onTryUseItem(self, event):
        playerId = event.get('playerId')
        itemDict = event.get('itemDict')
        if not itemDict: return
        
        if itemDict.get("newItemName") in (modCommon.ItemFruit, modCommon.ItemFadeFruit):
            compPlayer = compFactory.CreatePlayer(playerId)
            if compPlayer.isSneaking():
                event['cancel'] = True
                level, chance = self._getLevelAndChance(itemDict)
                if itemDict.get("newItemName") == modCommon.ItemFadeFruit:
                    chance = 100
                # Pass 0 as slot since it is CARRIED
                self.NotifyToClient(playerId, modCommon.EventClientOpenIntensifyUI, {
                    'slot': 0,
                    'infoData': {'level': level, 'count': itemDict.get('count', 1), 'chance': chance}
                })

    @staticmethod
    def onUseItem(event):
        playerId, itemDict, useMethod = event["playerId"], event["itemDict"], event["useMethod"]
        is_fruit = itemDict["itemName"] == modCommon.ItemFruit
        is_fade_fruit = itemDict["itemName"] == modCommon.ItemFadeFruit
        
        if useMethod == enum.ItemUseMethodEnum.Eat and (is_fruit or is_fade_fruit):
            compPlayer = compFactory.CreatePlayer(playerId)
            if compPlayer.isSneaking():
                return
                
            level, _ = OriginalLifeFruitServerSystem._getLevelAndChance(itemDict)
            
            compAttr = compFactory.CreateAttr(playerId)
            maxHealth = compAttr.GetAttrMaxValue(enum.AttrType.HEALTH)
            
            if is_fruit:
                chance = level * 9 + 10
                import random
                if chance > random.randint(0, 99):
                    addHealth = (int(2 * (level - 10)) + 2 if level > 10 else 2)
                    compAttr.SetAttrMaxValue(enum.AttrType.HEALTH, maxHealth + addHealth)
                    compFactory.CreateGame(playerId).SetOneTipMessage(playerId,
                        "§a[强化生命之果] 成功！增加了 {} 颗心！ 当前生命上限: {} 颗心".format(int(addHealth/2), int((maxHealth + addHealth)/2)))
                else:
                    compFactory.CreateGame(playerId).SetOneTipMessage(playerId, "§c[强化生命之果] 失败！未获得任何效果。")
            elif is_fade_fruit:
                deductHealth = (level + 1) * 2
                newHealth = max(2.0, maxHealth - deductHealth)
                compAttr.SetAttrMaxValue(enum.AttrType.HEALTH, newHealth)
                compFactory.CreateGame(playerId).SetOneTipMessage(playerId,
                    "§5[褪命之果] 生命衰退！减少了 {} 颗心！ 当前生命上限: {} 颗心".format(int((maxHealth - newHealth)/2), int(newHealth/2)))

    def onUpgrade(self, eventData):
        playerId = eventData.get('playerId')
        if not playerId:
            return
        compItem = compFactory.CreateItem(playerId)
        itemDict = compItem.GetPlayerItem(enum.ItemPosType.CARRIED, 0, True)
        
        if not itemDict or itemDict.get('newItemName') not in (modCommon.ItemFruit, modCommon.ItemFadeFruit):
            self.NotifyToClient(playerId, 'EventClientIntensifyResult', {'msg': '§c强化失败：请将果实拿在主手中！'})
            return
            
        is_fade_fruit = itemDict.get('newItemName') == modCommon.ItemFadeFruit
        level, chance = self._getLevelAndChance(itemDict)
        if is_fade_fruit:
            chance = 100
            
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
        import random
        success = is_fade_fruit or (chance > random.randint(0, 99))
        
        import json
        if success:
            level += 1
            new_chance = 100 if is_fade_fruit else random.randint(10, 100)
            
            itemDict['extraId'] = json.dumps({'level': level, 'chance': new_chance})
            if 'userData' not in itemDict or not isinstance(itemDict['userData'], dict):
                itemDict['userData'] = {}
            itemDict['userData']['OriginalLifeFruit.Level'] = {'__type__': 3, '__value__': level}
            itemDict['userData']['OriginalLifeFruit.Chance'] = {'__type__': 3, '__value__': new_chance}
            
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
        canIntensifyData["originallifefruit:fade_fruit"] = {
            "consumeItem": {"minecraft:blaze_powder": 1},
            "itemName": {"minecraft:blaze_powder": "烈焰粉"}
        }
        self.compExtraData.SetExtraData('CatSeedIntensify:CanIntensify', canIntensifyData)
