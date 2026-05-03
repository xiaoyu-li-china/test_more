#!/bin/bash

# 启动 TRAE CN 并开启远程调试端口

echo "正在启动 TRAE CN (调试模式)..."

# macOS 路径
TRAE_CN_PATH="/Applications/TRAE CN.app/Contents/MacOS/Electron"
DEBUG_PORT=9222

if [ "$#" -ge 1 ]; then
    TRAE_CN_PATH="$1"
fi

if [ "$#" -ge 2 ]; then
    DEBUG_PORT="$2"
fi

# 检查 TRAE CN 是否存在
if [ ! -f "$TRAE_CN_PATH" ]; then
    echo "错误: 找不到 TRAE CN 应用程序: $TRAE_CN_PATH"
    echo "请确认 TRAE CN 是否已安装，或者使用自定义路径:"
    echo "  $0 /path/to/TRAE\\ CN"
    exit 1
fi

echo "TRAE CN 路径: $TRAE_CN_PATH"
echo "调试端口: $DEBUG_PORT"
echo ""

# 先关闭可能正在运行的 TRAE CN 进程
echo "正在关闭已存在的 TRAE CN 进程..."
pkill -f "TRAE CN" 2>/dev/null
sleep 1

# 启动 TRAE CN 并开启远程调试
echo "正在启动 TRAE CN..."
"$TRAE_CN_PATH" --remote-debugging-port=$DEBUG_PORT &

TRAE_PID=$!
echo "TRAE CN 已启动，PID: $TRAE_PID"
echo ""

echo "等待 TRAE CN 初始化..."
sleep 3

# 检查调试端口是否可用
echo "检查调试端口..."
if command -v curl &> /dev/null; then
    DEBUG_INFO=$(curl -s http://localhost:$DEBUG_PORT/json/version 2>/dev/null)
    if [ -n "$DEBUG_INFO" ]; then
        echo "调试端口已就绪！"
        echo ""
        echo "调试信息:"
        echo "$DEBUG_INFO" | python3 -m json.tool 2>/dev/null || echo "$DEBUG_INFO"
    else
        echo "警告: 无法连接到调试端口，请手动检查 TRAE CN 是否正常启动"
    fi
else
    echo "请在浏览器中访问: http://localhost:$DEBUG_PORT"
fi

echo ""
echo "按 Ctrl+C 停止 TRAE CN"

# 等待用户中断
wait $TRAE_PID
