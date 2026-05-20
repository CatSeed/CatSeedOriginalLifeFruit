# -*- coding: utf-8 -*-

import mod.client.extraClientApi as clientApi

SystemName = clientApi.GetEngineSystemName()
Namespace = clientApi.GetEngineNamespace()


# 客户端系统
class OriginalLifeFruitClientSystem(clientApi.GetClientSystemCls(), object):

    # 初始化
    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitClientSystem, self).__init__(namespace, systemName)
