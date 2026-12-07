# ESP32 USB 表情同步

支持本项目已验证的微雪 ESP32-S3-LCD-3.16（320×820，16MB Flash，8MB OPI PSRAM）。当前通过 USB 同步，无需 Wi-Fi。

## 使用

1. 运行项目根目录的 `start.command`，或 `.venv/bin/python server.py`。
2. 打开 http://localhost:8766，插入板子的 USB 线，保持电源开关 ON。
3. 在「ESP32 · USB 表情同步」选择串口并点「连接板子」。本机当前为 `/dev/cu.usbmodem2101`。
4. 显示「同步中」后，通过同一区域的「板上小牛性格」下拉框选择个体，眼睛、嘴型、注视和眨眼随网页更新。选择在同一实验内刷新后保留；也可点击「生命观察窗」中的小牛卡片切换。可手动预览表情，或在电脑施加刺激、运行模拟观察自动反应。
5. 「已确认 N 帧」仅在固件接收、校验并提交 LCD 绘制后增长。断开或关闭网页后，板子保留最后一张画面。切换个体时重新发送整张图。

请保持网页打开。运行时生命引擎持续变化；暂停时刺激仍会产生原有的瞬时反应。页面关闭后模拟停止推进，板子不独立运行生命引擎。

## 画面与协议

- 原图备份：`artwork/monster-original.png`，1254×1254。
- 网页底图：`web/assets/monster.png`，1254×1254；逻辑坐标仍为 1254×1254，以保持遮罩和牙齿对齐。
- 设备画面：原生 320×320、RGB565，不再做 2 倍像素放大，居中放在 320×820 屏幕上。
- 首帧或切换个体分 10 个 320×32 条带发送完整画面；后续只发 `(80,118,168,76)` 的脸部区域，目标 8 帧/秒。实际速度受 USB 传输和渲染影响；每次只等待一帧确认，不堆积旧表情。
- 硬件与网页使用同一个 Canvas 渲染器，不在固件中另写表情逻辑。
- 帧请求必须携带 `resolution: 320`，防止旧版网页把低分辨率画面写入新固件。单个区域限制在 51200 字节以内，首次整图分块并逐块确认。
- 二进制帧头为小端 `<4sIHHHHI`：`LEF1`、序号、x/y/width/height、像素 CRC32；后接小端 RGB565。像素数量严格检查，上限 51200 字节。
- 固件就绪回复 `LE_READY 2 320 320`，完成绘制后回复 `LE_ACK <序号>`。校验失败拒绝绘制；掉线或确认超时在网页显示错误，可重新连接。
- 串口通信由本机服务负责，仅允许选择当前枚举到的 USB 串口。帧请求不占用模拟器的状态锁。

## 重新构建和烧录

开发板使用 Arduino ESP32 core 3.1.3，USB Hardware CDC/JTAG、16MB Flash、OPI PSRAM。驱动来自微雪官方示例，保留原文件许可证头。原生 USB 接收缓冲区预留 64KB，避免首帧被默认 256 字节缓冲区截断。背光使用官方 GPIO6 低电平控制；屏幕实验性 C3 指令保持禁用。

```sh
export ARDUINO_CLI=/Users/yunanli/esp32-picture/tools/arduino-cli
./tools/firmware.sh build
# 先在网页点「断开」，再烧录：
./tools/firmware.sh upload /dev/cu.usbmodem2101
```

固件源码在 `firmware/MonsterDisplay/`，默认静态小牛已嵌入固件，未连接电脑也能显示。
`tools/export-display.cjs` 可通过 Playwright 从同一网页渲染器重新生成默认 320×320 图片；使用 `PLAYWRIGHT_MODULE`、`CHROME_PATH`、`LIFEENGINE_URL` 指定本机环境。

首次连接前的原厂完整 16MB Flash 备份仍在 `/Users/yunanli/esp32-picture/backup/original-16MB.bin`。此前静态图片程序保留在 `/Users/yunanli/esp32-picture/`。

本机验证：320×320 固件编译、烧录校验、5 种手动表情、刺激和状态驱动、连续区域确认、断开重连均通过；连续运行 2.2 秒确认 12 次脸部更新，约 5–6 次/秒。服务更新前的现有实验已备份到 `data/backups/`，重启后恢复同一实验和 4 个个体；运行中的模拟继续推进。
