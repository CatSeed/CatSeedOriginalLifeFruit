# -*- coding: utf-8 -*-
import os
import zipfile


# 提取独立的打包方法，支持传入覆盖目录 (overrideDir)
def buildZip(zipFilename, packFolders, projectName, overrideDir=None):
    if os.path.exists(zipFilename):
        os.remove(zipFilename)

    try:
        with zipfile.ZipFile(zipFilename, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for packFolder in packFolders:
                # 遍历 Pack 文件夹内的所有文件和子文件夹
                for root, dirs, files in os.walk(packFolder):
                    dirs[:] = [name for name in dirs if name != '__pycache__']
                    for fileName in files:
                        if fileName.lower().endswith('.pyc'):
                            continue
                        # 默认物理路径
                        physicalPath = os.path.join(root, fileName)
                        # 在 zip 包里的相对路径
                        archivePath = os.path.join(projectName, physicalPath)

                        fileToCompress = physicalPath

                        # 如果传入了“Realms”目录，则检查是否有需要替换的文件
                        if overrideDir is not None:
                            # 拼接出Realms中对应的文件路径
                            overrideFilePath = os.path.join(overrideDir, physicalPath)
                            if os.path.exists(overrideFilePath):
                                fileToCompress = overrideFilePath
                                print(u"  [替换] -> 已使用 {} 替换了原文件".format(overrideFilePath))

                        # 将文件写入 zip
                        zipf.write(fileToCompress, archivePath)

        print(u"[成功] 生成完成: {}".format(zipFilename))
    except Exception as e:
        print(u"\n[错误] 打包 {} 过程中出现异常: {}".format(zipFilename, str(e)))


def buildPack():
    print(u"=========================================")
    print(u"      Minecraft 模组 Pack 自动打包工具      ")
    print(u"=========================================\n")

    # 为了更好地兼容 Python 2.7 在 Windows 下的中文路径，尝试使用 getcwdu
    currentDir = os.getcwd()
    if hasattr(os, 'getcwdu'):
        currentDir = os.getcwdu()

    projectName = os.path.basename(currentDir)

    normalZipFilename = projectName + ".zip"
    realmsZipFilename = projectName + "_Realms.zip"

    packFolders = []
    hasRealmsDir = False
    realmsDirName = u"Realms"

    # 查找目标文件夹以及检测是否存在“Realms”
    for item in os.listdir(currentDir):
        if os.path.isdir(item):
            if item.endswith("Pack"):
                packFolders.append(item)
            # 兼容不同系统环境下的字符串对比
            elif item == "Realms" or item == u"Realms":
                hasRealmsDir = True
                realmsDirName = item

    if not packFolders:
        print(u"[警告] 未在当前目录下找到任何以 'Pack' 结尾的文件夹！打包中止。")
        return

    print(u"[信息] 当前项目名称: {}".format(projectName))
    print(u"[信息] 找到目标文件夹: {}".format(", ".join(packFolders)))

    # 1. 生成原本的普通版 ZIP
    print(u"\n[信息] --- 开始生成普通版本 ---")
    buildZip(normalZipFilename, packFolders, projectName)

    # 2. 如果存在“Realms”，则额外生成一份 Realms 版 ZIP
    if hasRealmsDir:
        print(u"\n[信息] --- 检测到 '{}' 文件夹，开始生成 Realms 版本 ---".format(realmsDirName))
        buildZip(realmsZipFilename, packFolders, projectName, realmsDirName)

    print(u"\n=========================================")
    print(u"[完毕] 所有的打包任务均已结束。")
    print(u"=========================================")


if __name__ == "__main__":
    buildPack()

    # 防止在 Windows 环境下双击运行导致控制台一闪而过
    print(u"\n")
    try:
        raw_input(u"按回车键退出...")  # 兼容 Python 2.7
    except NameError:
        input(u"按回车键退出...")  # 兼容 Python 3.x
