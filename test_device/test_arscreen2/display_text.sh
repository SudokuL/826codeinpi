#!/bin/bash
# 参数说明：<文字内容> [字体路径] [字体大小] [显示秒数]
TEXT="$1"
FONT_PATH="${2:-msyh.ttc}"  # 默认字体
FONT_SIZE="${3:-100}"       # 默认字号
DURATION="${4:-5}"          # 默认显示5秒
TEXT_BIN="text.bin"         # 文字临时文件
CLEAR_BIN="clear.bin"       # 清屏临时文件

# 生成文字图像
python3 encoder.py text "$TEXT" $TEXT_BIN \
    --font_path "$FONT_PATH" \
    --font_size "$FONT_SIZE"

# 生成清屏图像（空格字符）
python3 encoder.py text " " $CLEAR_BIN \
    --font_path "$FONT_PATH" \
    --font_size 1 > /dev/null  # 字号设为1加速生成

# 发送文字到设备显示
/home/arglasses/iot/myenv/bin/python \
    /home/arglasses/iot/test_device/test_arscreen2/sender.py $TEXT_BIN --baud 921600

# 显示倒计时
echo -n "? 显示倒计时: "
for ((i=$DURATION; i>0; i--)); do
    echo -n "$i.."
    sleep 1
done
echo "0"

python3 encoder.py text " " $TEXT_BIN \
    --font_path "$FONT_PATH" \
    --font_size "$FONT_SIZE"

# 发送清屏指令
/home/arglasses/iot/myenv/bin/python \
    /home/arglasses/iot/test_device/test_arscreen2/sender.py $CLEAR_BIN


# 清理临时文件
rm -f $TEXT_BIN $CLEAR_BIN
echo "? 显示完成！5秒后已清屏"