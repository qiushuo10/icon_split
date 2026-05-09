#!/usr/bin/env bash




PyInstaller --clean "小工具.spec"

echo
echo "打包完成。产物位置："
echo "  ${PROJECT_DIR}/dist/小工具.app"
