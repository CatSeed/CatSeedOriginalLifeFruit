# -*- coding: utf-8 -*-

import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon
from originalLifeFruitScripts.modClient.ui.IntensifyUI import IntensifyUI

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
        self.hud = None
        self.tick_count = 0

    @staticmethod
    def onUiInit(_):
        # 注册UI
        clientApi.RegisterUI(modCommon.ModName, "OriginalLifeFruitIntensifyUI",
                             "originalLifeFruitScripts.modClient.ui.IntensifyUI.IntensifyUI",
                             "OriginalLifeFruitIntensifyUI.main")
        clientApi.RegisterUI(modCommon.ModName, "OriginalLifeFruitButtonHUD",
                             "originalLifeFruitScripts.modClient.ui.HUD.HUD", "OriginalLifeFruitButtonHUD.main")
        clientApi.CreateUI(modCommon.ModName, "OriginalLifeFruitButtonHUD", {"isHud": 1})

    def onTick(self):
        self.tick_count += 1
        if self.hud is not None and self.tick_count % 3 == 0:
            self.hud.refresh()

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
