# -*- coding: utf-8 -*-

import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon
from originalLifeFruitScripts.modClient.ui.IntensifyUI import IntensifyUI
from originalLifeFruitScripts.modClient.ui.HUD import HUD

SystemName = clientApi.GetEngineSystemName()
Namespace = clientApi.GetEngineNamespace()


# 客户端系统
class OriginalLifeFruitClientSystem(clientApi.GetClientSystemCls(), object):

    # 初始化
    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitClientSystem, self).__init__(namespace, systemName)
        self.intensifyUI = None
        self.lastSessionId = 0
        self.ListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, modCommon.EventClientOpenIntensifyUI,
                            self, self.onOpenIntensifyUI)
        self.ListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, modCommon.EventClientIntensifyResult,
                            self, self.onIntensifyResult)
        self.ListenForEvent(Namespace, SystemName, "UiInitFinished", self, self.onUiInit)
        self.ListenForEvent(Namespace, SystemName, "OnScriptTickClient", self, self.onTick)
        self.hud_visible = False
        self.compFactory = clientApi.GetEngineCompFactory()
        self.enum = clientApi.GetMinecraftEnum()
        self.tick_count = 0

    @staticmethod
    def onUiInit(_):
        # 注册UI
        clientApi.RegisterUI(modCommon.ModName, "OriginalLifeFruitIntensifyUI",
                             "originalLifeFruitScripts.modClient.ui.IntensifyUI.IntensifyUI",
                             "OriginalLifeFruitIntensifyUI.main")
        clientApi.RegisterUI(modCommon.ModName, "OriginalLifeFruitButtonHUD",
                             "originalLifeFruitScripts.modClient.ui.HUD.HUD", "OriginalLifeFruitButtonHUD.main")

    def onTick(self):
        self.tick_count += 1
        if self.tick_count % 3 != 0:
            return

        playerId = clientApi.GetLocalPlayerId()
        if not playerId: return

        compPlayer = self.compFactory.CreatePlayer(playerId)
        compItem = self.compFactory.CreateItem(playerId)

        is_sneaking = compPlayer.isSneaking()
        itemDict = compItem.GetPlayerItem(self.enum.ItemPosType.CARRIED, 0, False)

        should_show = False
        if is_sneaking and itemDict and itemDict.get("newItemName") in modCommon.Fruits:
            should_show = True

        if should_show != self.hud_visible:
            self.hud_visible = should_show
            uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitButtonHUD")
            if not uiNode:
                clientApi.CreateUI(modCommon.ModName, "OriginalLifeFruitButtonHUD", {"isHud": 1})
                uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitButtonHUD")

            if isinstance(uiNode, HUD):
                uiNode.SetScreenVisible(should_show)

    def onOpenIntensifyUI(self, eventData):
        sessionId = eventData.get('sessionId', 0)
        if sessionId <= self.lastSessionId:
            return
        self.lastSessionId = sessionId
        if self.intensifyUI is None or self.intensifyUI.closing:
            self.intensifyUI = clientApi.PushScreen(modCommon.ModName, "OriginalLifeFruitIntensifyUI")
        if isinstance(self.intensifyUI, IntensifyUI):
            self.intensifyUI.onGetUIData(eventData)
        else:
            self.intensifyUI = None
            self.NotifyToServer(modCommon.EventServerCloseIntensify, {'sessionId': sessionId})

    def onIntensifyResult(self, eventData):
        if self.intensifyUI is not None:
            self.intensifyUI.onIntensifyResult(eventData)
