# -*- coding: utf-8 -*-

import random

import mod.server.extraServerApi as serverApi

from originalLifeFruitScripts import modCommon
from originalLifeFruitScripts.modServer import upgrade

SystemName = serverApi.GetEngineSystemName()
Namespace = serverApi.GetEngineNamespace()
enum = serverApi.GetMinecraftEnum()
compFactory = serverApi.GetEngineCompFactory()
levelId = serverApi.GetLevelId()


def _sender(event):
    if not isinstance(event, dict):
        return None
    playerId = event.get('__id__')
    if (isinstance(playerId, basestring) and playerId and event.get('playerId', playerId) == playerId
            and playerId in serverApi.GetPlayerList()):
        return playerId
    return None


class OriginalLifeFruitServerSystem(serverApi.GetServerSystemCls(), object):

    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitServerSystem, self).__init__(namespace, systemName)
        self.sessions = {}
        self.sessionSerial = 0
        compItem = compFactory.CreateItem(levelId)
        compItem.GetUserDataInEvent("ServerItemTryUseEvent")
        compItem.GetUserDataInEvent("ActorUseItemServerEvent")

        self.ListenForEvent(Namespace, SystemName, "ActorUseItemServerEvent", self, self.onUseItem)
        self.ListenForEvent(Namespace, SystemName, "ServerItemTryUseEvent", self, self.onTryUseItem)
        self.ListenForEvent(Namespace, SystemName, "ServerChatEvent", self, self.onChat)
        for name in ('DelServerPlayerEvent', 'MobDieEvent', 'DimensionChangeServerEvent'):
            self.ListenForEvent(Namespace, SystemName, name, self, self.onPlayerUnavailable)
        for name, callback in ((modCommon.EventServerUpgrade, self.onUpgrade),
                               (modCommon.EventClientClickHUD, self.onClickHUD),
                               (modCommon.EventServerCloseIntensify, self.onCloseIntensify)):
            self.ListenForEvent(modCommon.ModName, modCommon.ModClientSystemName, name, self, callback)
        self.registerIntensify()

    def _discardSession(self, playerId):
        session = self.sessions.pop(playerId, None)
        if session:
            session.closed = True

    def onPlayerUnavailable(self, event):
        self._discardSession(event.get('playerId') or event.get('id'))

    def onCloseIntensify(self, event):
        playerId = _sender(event)
        session = self.sessions.get(playerId)
        if session and session.matches(event):
            self._discardSession(playerId)

    def onClickHUD(self, event):
        playerId = _sender(event)
        if playerId and compFactory.CreatePlayer(playerId).isSneaking():
            self._openIntensify(playerId)

    def onTryUseItem(self, event):
        playerId = event.get('playerId')
        item = event.get('itemDict')
        if (playerId and item and item.get("newItemName") in modCommon.Fruits
                and compFactory.CreatePlayer(playerId).isSneaking()):
            event['cancel'] = True
            self._openIntensify(playerId)

    def _openIntensify(self, playerId):
        previous = self.sessions.get(playerId)
        if previous and previous.requestId is None:
            return
        self.sessionSerial += 1
        comp = compFactory.CreateItem(playerId)
        session = upgrade.UpgradeSession(playerId, self.sessionSerial, comp)
        info = session.snapshot(comp)
        if info:
            self._discardSession(playerId)
            self.sessions[playerId] = session
            self.NotifyToClient(playerId, modCommon.EventClientOpenIntensifyUI, {
                'sessionId': session.sessionId, 'requestId': session.requestId, 'infoData': info
            })

    def onUpgrade(self, event):
        playerId = _sender(event)
        session = self.sessions.get(playerId)
        if not session or not session.matches(event):
            return
        requestId = session.requestId
        if not requestId or requestId != event.get('requestId'):
            return

        # 结算前作废本次编号，防止重复消息或同步回调重入。下一次编号只随结果下发。
        session.requestId = None
        try:
            comp = compFactory.CreateItem(playerId)
            msg, canContinue = session.attempt(comp)
            info = session.snapshot(comp) if canContinue else None
        except Exception:
            msg, info = '§4强化异常，请核对背包', None
        if self.sessions.get(playerId) is not session:
            return
        result = {'sessionId': session.sessionId, 'requestId': requestId, 'msg': msg}
        if info:
            session.requestId = session.nextRequest()
            result.update(nextRequestId=session.requestId, infoData=info)
        else:
            self._discardSession(playerId)
        self.NotifyToClient(playerId, modCommon.EventClientIntensifyResult, result)

    @staticmethod
    def onUseItem(event):
        playerId, itemDict, useMethod = event["playerId"], event["itemDict"], event["useMethod"]
        is_fruit = itemDict["itemName"] == modCommon.ItemFruit
        is_fade_fruit = itemDict["itemName"] == modCommon.ItemFadeFruit

        if useMethod == enum.ItemUseMethodEnum.Eat and (is_fruit or is_fade_fruit):
            compPlayer = compFactory.CreatePlayer(playerId)
            if compPlayer.isSneaking():
                return

            level, _ = upgrade.levelAndChance(itemDict)

            compAttr = compFactory.CreateAttr(playerId)
            maxHealth = compAttr.GetAttrMaxValue(enum.AttrType.HEALTH)

            if is_fruit:
                chance = level * 9 + 10
                if chance > random.randint(0, 99):
                    addHealth = (int(2 * (level - 10)) + 2 if level > 10 else 2)
                    compAttr.SetAttrMaxValue(enum.AttrType.HEALTH, maxHealth + addHealth)
                    compFactory.CreateGame(playerId).SetOneTipMessage(playerId,
                        "§a[生命之果] 成功！增加了 {} 颗心！ 当前生命上限: {} 颗心".format(int(addHealth/2), int((maxHealth + addHealth)/2)))
                else:
                    compFactory.CreateGame(playerId).SetOneTipMessage(playerId, "§c[生命之果] 失败！未获得任何效果。")
            elif is_fade_fruit:
                deductHealth = (level + 1) * 2
                newHealth = max(2.0, maxHealth - deductHealth)
                compAttr.SetAttrMaxValue(enum.AttrType.HEALTH, newHealth)
                compFactory.CreateGame(playerId).SetOneTipMessage(playerId,
                    "§5[褪命之果] 生命衰退！减少了 {} 颗心！ 当前生命上限: {} 颗心".format(int((maxHealth - newHealth)/2), int(newHealth/2)))

    @staticmethod
    def onChat(event):
        playerId, message = event['playerId'], event['message']
        if message == "resetmaxhealth":
            compFactory.CreateAttr(playerId).SetAttrMaxValue(enum.AttrType.HEALTH, 20)

    @staticmethod
    def registerIntensify():
        comp = compFactory.CreateExtraData(levelId)
        key = 'CatSeedIntensify:CanIntensify'
        data = comp.GetExtraData(key) or {}
        for fruit in modCommon.Fruits:
            data[fruit] = {"consumeItem": {upgrade.POWDER: 1}, "itemName": {upgrade.POWDER: "烈焰粉"}}
        comp.SetExtraData(key, data)
