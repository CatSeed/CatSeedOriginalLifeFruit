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


def _isOperator(playerId):
    if not playerId or playerId not in serverApi.GetPlayerList():
        return False
    player = compFactory.CreatePlayer(playerId)
    # 2 表示操作员，3 是自定义权限，不能用 >= 2 判断。
    return (player.GetPlayerOperation() == 2
            and (player.GetPlayerAbilities() or {}).get('op') is True)


def _resetTarget(args, sender):
    if not isinstance(args, (list, tuple)) or len(args) != 1:
        return None
    arg = args[0]
    if not isinstance(arg, dict) or arg.get('type') != 'target':
        return None
    # 未传参时引擎给出 JSON 默认值，选择器未匹配时为 None，不能回退到发送者。
    targets = arg.get('value')
    if targets == '@s':
        return sender
    if isinstance(targets, (tuple, list)) and len(targets) == 1:
        target = targets[0]
        if isinstance(target, basestring) and target in serverApi.GetPlayerList():
            return target
    return None


def _changeMaxHealth(playerId, delta=None):
    """delta 是生命值点数，省略时重置为原版 20 点。"""
    health = enum.AttrType.HEALTH
    try:
        attr = compFactory.CreateAttr(playerId)
        before = attr.GetAttrMaxValue(health)
        if not _validHealth(before):
            return False, '§c无法读取当前生命上限'
        if delta is None:
            if before == 20:
                return True, '生命上限已是 10 颗心'
            target = 20.0
        elif delta < 0 and before <= 2:
            return False, '§5[褪命之果] 生命上限已达下限'
        else:
            target = max(2.0, before + delta)

        written = attr.SetAttrMaxValue(health, target)
        actual = attr.GetAttrMaxValue(health)
    except Exception:
        return False, '§c无法确认生命上限，请检查当前生命值'

    if not _validHealth(actual):
        return False, '§c无法确认修改后的生命上限'
    if not written or actual != target:
        return False, '§c未能按预期修改生命上限，当前为 %g 颗心' % (actual / 2.0)
    if delta is None:
        return True, '生命上限已重置为 10 颗心'
    change = '§a[生命之果] 增加' if actual > before else '§5[褪命之果] 减少'
    return True, '%s了 %g 颗心，当前生命上限为 %g 颗心' % (
        change, abs(actual - before) / 2.0, actual / 2.0)


def _validHealth(value):
    return (isinstance(value, (int, long, float)) and not isinstance(value, bool)
            and 0 < value < float('inf'))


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
        self.ListenForEvent(Namespace, SystemName, "CustomCommandTriggerServerEvent", self, self.onCommand)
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
        if event.get('useMethod') != enum.ItemUseMethodEnum.Eat:
            return
        item = event.get('itemDict') or {}
        name = item.get('newItemName') or item.get('itemName')
        playerId = event.get('playerId')
        if name not in modCommon.Fruits or playerId not in serverApi.GetPlayerList():
            return
        if compFactory.CreatePlayer(playerId).isSneaking():
            return

        level, _ = upgrade.levelAndChance(item)
        if level is None:
            message = '§c果实等级异常，未修改生命上限'
        elif name == modCommon.ItemFadeFruit:
            _, message = _changeMaxHealth(playerId, -2 * (level + 1))
        elif random.randint(0, 99) < level * 9 + 10:
            _, message = _changeMaxHealth(playerId, 2 * (1 + max(0, level - 10)))
        else:
            message = '§c[生命之果] 失败！未获得任何效果。'
        compFactory.CreateGame(playerId).SetOneTipMessage(playerId, message)

    @staticmethod
    def onCommand(event):
        if event.get('command') != 'resetmaxhealth':
            return
        sender = (event.get('origin') or {}).get('entityId')
        event['return_failed'] = True
        if not _isOperator(sender):
            event['return_msg_key'] = '仅在线操作员可重置生命上限'
            return
        target = _resetTarget(event.get('args'), sender)
        if event.get('variant', 0) != 0 or not target:
            event['return_msg_key'] = '请指定一名在线玩家，省略玩家名则重置自己'
            return
        if not compFactory.CreateGame(levelId).IsEntityAlive(target):
            event['return_msg_key'] = '请等目标玩家复活后再试'
            return
        ok, message = _changeMaxHealth(target)
        event['return_failed'] = not ok
        if target == sender:
            event['return_msg_key'] = message
            return
        name = compFactory.CreateName(target).GetName() or '目标玩家'
        if isinstance(name, unicode):
            name = name.encode('utf-8')
        event['return_msg_key'] = '[%s] %s' % (name, message)
        if ok:
            compFactory.CreateGame(target).SetOneTipMessage(target, '§e[生命之果] ' + message)

    @staticmethod
    def registerIntensify():
        comp = compFactory.CreateExtraData(levelId)
        key = 'CatSeedIntensify:CanIntensify'
        data = comp.GetExtraData(key) or {}
        for fruit in modCommon.Fruits:
            data[fruit] = {"consumeItem": {upgrade.POWDER: 1}, "itemName": {upgrade.POWDER: "烈焰粉"}}
        comp.SetExtraData(key, data)
