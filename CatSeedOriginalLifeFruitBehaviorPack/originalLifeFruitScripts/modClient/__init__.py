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
        self.ListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, modCommon.EventClientOpenIntensifyUI,
                            self, self.onOpenIntensifyUI)
        self.ListenForEvent(Namespace, SystemName, "UiInitFinished", self, self.onUiInit)
        self.ListenForEvent(clientApi.GetEngineNamespace(), clientApi.GetEngineSystemName(), "OnScriptTickClient", self,
                            self.onTick)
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
        if is_sneaking and itemDict and itemDict.get("newItemName") in (modCommon.ItemFruit, modCommon.ItemFadeFruit):
            should_show = True

        if should_show != self.hud_visible:
            self.hud_visible = should_show
            uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitButtonHUD")
            if not uiNode:
                clientApi.CreateUI(modCommon.ModName, "OriginalLifeFruitButtonHUD", {"isHud": 1})
                uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitButtonHUD")

            if isinstance(uiNode, HUD):
                uiNode.SetScreenVisible(should_show)

    @staticmethod
    def onOpenIntensifyUI(eventData):
        clientApi.PushScreen(modCommon.ModName, "OriginalLifeFruitIntensifyUI")
        uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitIntensifyUI")
        if uiNode and hasattr(uiNode, "onGetUIData"):
            uiNode.onGetUIData(eventData)
