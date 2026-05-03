#!/bin/bash

# 启动 MCP Server 连接到 TRAE CN

echo "正在启动 MCP Server (ElectroMCP)..."

# 设置环境变量
export ELECTRON_APP_PATH="/Applications/TRAE CN.app/Contents/MacOS/Electron"
export DEBUG="electromcp:*"

echo "TRAE CN 路径: $ELECTRON_APP_PATH"
echo ""

# 检查 Node.js 是否安装
if ! command -v node &> /dev/null; then
    echo "错误: 请先安装 Node.js"
    echo "推荐使用 nvm 安装: https://github.com/nvm-sh/nvm"
    exit 1
fi

echo "Node.js 版本:"
node --version
echo ""

# 检查 npm/npx
if ! command -v npx &> /dev/null; then
    echo "错误: 找不到 npx，请确保 Node.js 安装正确"
    exit 1
fi

echo "启动 ElectroMCP..."
echo ""
echo "MCP Server 已就绪，可以接收来自客户端的连接。"
echo "按 Ctrl+C 停止 MCP Server"
echo ""

# 启动 ElectroMCP
npx electromcp
