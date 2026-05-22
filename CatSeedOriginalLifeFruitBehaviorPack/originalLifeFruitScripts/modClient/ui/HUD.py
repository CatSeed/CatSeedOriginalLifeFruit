# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon
ViewBinder = clientApi.GetViewBinderCls()
ViewRequest = clientApi.GetViewViewRequestCls()
ScreenNode = clientApi.GetScreenNodeCls()

class HUD(ScreenNode):
    def __init__(self, namespace, name, param):
        super(HUD, self).__init__(namespace, name, param)
        self.client = clientApi.GetSystem(modCommon.ModName, modCommon.ModClientSystemName)

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, '#button_open')
    def onButtonOpenTouch(self, _):
        playerId = clientApi.GetLocalPlayerId()
        # notify server to open Intensify UI via event EventClientClickHUD
        self.client.NotifyToServer(modCommon.EventClientClickHUD, {'playerId': playerId})
