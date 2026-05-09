# -*- mode: python ; coding: utf-8 -*-

import os
from PyInstaller.utils.hooks import collect_all

# 1. 自动收集 rembg 和 pymatting 的所有依赖（包括元数据）
# 这能解决 importlib.metadata.PackageNotFoundError
datas_rembg, bin_rembg, hidden_rembg = collect_all('rembg')
datas_pymatting, bin_pymatting, hidden_pymatting = collect_all('pymatting')
datas_ort, bin_ort, hidden_ort = collect_all('onnxruntime')

block_cipher = None

# 合并所有收集到的数据
combined_datas = [
    # 显式包含你的模型文件 (源路径, 目标包内路径)
    ('model/birefnet-general.onnx', 'model'),
] + datas_rembg + datas_pymatting + datas_ort

combined_binaries = bin_rembg + bin_pymatting + bin_ort
combined_hiddenimports = hidden_rembg + hidden_pymatting + hidden_ort


# 1. 增加排除列表
excluded_modules = [
    'torch', 
    'torchvision', 
    'transformers', 
    'timm', 
    'fastapi', 
    'uvicorn', 
    'starlette',
    'click',
    'matplotlib'
]



a = Analysis(
    ['main.py'],  # 确认你的启动文件名是 main.py
    pathex=[],
    binaries=combined_binaries,
    datas=combined_datas,
    hiddenimports=combined_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excluded_modules,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='小工具',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False, # 设置为 False 则双击不弹黑窗口，改为 True 方便调试阶段看报错
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='小工具',
)

app = BUNDLE(
    coll,
    name='小工具.app',
    icon=None, # 如果你有图标，可以写路径，例如 'icon.icns'
    bundle_identifier='com.yourname.rembg-tool',
    info_plist={
        'NSHighResolutionCapable': 'True',
        'LSBackgroundOnly': 'False',
    },
)